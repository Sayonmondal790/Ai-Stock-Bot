import yfinance as yf
import pandas as pd
import ta
import json
import itertools
from xgboost import XGBClassifier
import warnings

warnings.filterwarnings('ignore')

# ==============================
# ⚙️ 1. THE UPDATED HIT LIST (2026 Sweeper Edition)
# ==============================
volatile_list = [
    "ADANIENT.NS", 
    "MAZDOCK.NS", 
    "ETERNAL.NS",   
    "BHEL.NS", 
    "RVNL.NS",
    "TATASTEEL.NS", # 🧹 NEW: Low Price Sweeper (~₹150)
    "IRFC.NS",      # 🧹 NEW: Low Price Sweeper (~₹140)
    "SUZLON.NS"     # 🧹 NEW: Micro Price Sweeper (~₹40)
]

results_file = "optimized_configs.json"
atr_options = [2.5, 3.5, 4.5, 5.5]
depth_options = [3, 5, 7]
final_configs = {}

print("🚀 STARTING BULLETPROOF UNIVERSAL OPTIMIZATION...")

for ticker in volatile_list:
    try:
        print(f"\n🔍 Analyzing {ticker}...")
        
        # Download Data
        data = yf.download(ticker, period="2y", progress=False)
        
        # 🛡️ CRASH GUARD: Check if data actually exists
        if data.empty or len(data) < 50:
            print(f"⚠️ Skipping {ticker}: No data found (Check ticker or connectivity).")
            continue

        if isinstance(data.columns, pd.MultiIndex): 
            data.columns = data.columns.get_level_values(0)
        
        close = data['Close']
        data['RSI'] = ta.momentum.RSIIndicator(close=close).rsi()
        data['ATR'] = ta.volatility.AverageTrueRange(data['High'], data['Low'], close).average_true_range()
        data['Returns'] = close.pct_change()
        data['Volatility'] = data['Returns'].rolling(10).std()
        data['SMA_14'] = close.rolling(14).mean()
        data['Price_vs_SMA'] = (close / data['SMA_14']) - 1 
        data['Target'] = (close.shift(-3) > close).astype(int)
        data = data.dropna()

        features = ['RSI', 'Price_vs_SMA', 'Returns', 'Volatility']
        X = data[features]
        y = data['Target']
        split = int(len(data) * 0.8)
        X_train, X_test = X.iloc[:split], X.iloc[split:]
        y_train, y_test = y.iloc[:split], y.iloc[split:]
        test_data = data.iloc[split:].copy()

        best_profit = -99999
        best_params = {"atr": 3.5, "depth": 5}

        for atr_mult, depth in itertools.product(atr_options, depth_options):
            model = XGBClassifier(n_estimators=100, max_depth=depth, learning_rate=0.05, random_state=42)
            model.fit(X_train, y_train)
            test_data['Prob'] = model.predict_proba(X_test)[:, 1]
            
            balance = 5000
            position = 0
            for i in range(1, len(test_data)):
                price = test_data['Close'].iloc[i]
                if position == 0 and test_data['Prob'].iloc[i-1] > 0.65:
                    position = 1; entry = price; shares = int(balance // price); high = price
                elif position == 1:
                    high = max(high, price)
                    if price <= (high - (test_data['ATR'].iloc[i] * atr_mult)) or test_data['Prob'].iloc[i-1] < 0.4:
                        balance += ((price - entry) * shares) - (balance * 0.0015)
                        position = 0
            
            if (balance - 5000) > best_profit:
                best_profit = balance - 5000
                best_params = {"atr": atr_mult, "depth": depth}

        final_configs[ticker] = best_params
        print(f"✅ {ticker} Fixed! Best ATR: {best_params['atr']} | Profit: ₹{best_profit:.2f}")

    except Exception as e:
        print(f"❌ Error optimizing {ticker}: {e}")
        continue

# Save the Master Config File
with open(results_file, "w") as f:
    json.dump(final_configs, f, indent=4)

print("\n" + "="*40)
print("🏆 OPTIMIZATION COMPLETE! 'optimized_configs.json' created.")
print("="*40)