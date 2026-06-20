import yfinance as yf
import pandas as pd
import ta
import numpy as np
from xgboost import XGBClassifier
import warnings

# Hide annoying warnings to keep our terminal clean
warnings.filterwarnings('ignore')

print("🐙 WAKING UP THE OCTOPUS BOT...")
print("Fetching market data. This might take a minute...\n")

# 1. THE HIT LIST (Now with Bank of Maharashtra)
nifty_list = [
    "RELIANCE.NS", "HDFCBANK.NS", "ICICIBANK.NS", "INFY.NS", 
    "MARUTI.NS", "ADANIENT.NS", "TCS.NS", "ITC.NS", 
    "SBIN.NS", "LT.NS", "MAHABANK.NS"
]

hot_trades = []

# 2. THE SCANNER LOOP
for stock in nifty_list:
    try:
        # Download 2 years of data silently
        data = yf.download(stock, period="2y", progress=False)
        
        if isinstance(data.columns, pd.MultiIndex):
            data.columns = data.columns.get_level_values(0)
            
        if len(data) < 200: # Skip if the stock doesn't have enough history
            continue
            
        close = data['Close']

        # Calculate God Mode Features
        data['RSI'] = ta.momentum.RSIIndicator(close=close).rsi()
        data['ADX'] = ta.trend.ADXIndicator(data['High'], data['Low'], close).adx()
        data['SMA_14'] = close.rolling(14).mean()
        data['Price_vs_SMA'] = (close / data['SMA_14']) - 1 
        
        bb = ta.volatility.BollingerBands(close)
        data['BB_Width'] = (bb.bollinger_hband() - bb.bollinger_lband()) / close
        data['Price_vs_BB'] = (close - bb.bollinger_lband()) / (bb.bollinger_hband() - bb.bollinger_lband())
        
        macd = ta.trend.MACD(close)
        data['MACD_Hist'] = macd.macd_diff() / close
        data['Returns'] = close.pct_change()
        data['Volatility'] = data['Returns'].rolling(10).std()
        
        data['Vol_SMA_14'] = data['Volume'].rolling(14).mean()
        data['Vol_Surge'] = data['Volume'] / data['Vol_SMA_14'] 
        
        # Target creation & Drop NAs
        data['Target'] = (close.shift(-3) > close).astype(int)
        data = data.dropna()

        # The features the AI needs
        features = ['RSI', 'ADX', 'Price_vs_SMA', 'BB_Width', 'Price_vs_BB', 'MACD_Hist', 'Returns', 'Volatility', 'Vol_Surge']
        
        # We separate the VERY LAST row (Today) to predict on
        historical_data = data.iloc[:-1] 
        today_data = data.iloc[-1:]
        
        X_train = historical_data[features]
        y_train = historical_data['Target']
        X_today = today_data[features]

        # 🧠 Train a specific brain just for this stock
        model = XGBClassifier(n_estimators=100, max_depth=5, learning_rate=0.05, random_state=42)
        model.fit(X_train, y_train)

        # 🔮 Ask the AI for its confidence on TOMORROW
        ai_confidence = model.predict_proba(X_today)[:, 1][0]
        
        # Get today's closing price just for the printout
        current_price = float(today_data['Close'].iloc[0])

        # If it's highly confident (>65%), add it to our hit list!
        if ai_confidence > 0.65:
            hot_trades.append({
                "Stock": stock.replace(".NS", ""),
                "Price": f"₹{current_price:.2f}",
                "Win Probability": round(ai_confidence * 100, 1)
            })
            
    except Exception as e:
        print(f"⚠️ Skipped {stock} due to an error.")
        continue

# ==============================
# 📊 3. THE FINAL REPORT
# ==============================
print("="*50)
print(" 🔥 OCTOPUS BOT: TOP BUY SETUPS FOR TOMORROW 🔥")
print("="*50)

if len(hot_trades) > 0:
    # Convert to a DataFrame just to make it print beautifully
    results_df = pd.DataFrame(hot_trades)
    results_df = results_df.sort_values(by="Win Probability", ascending=False).reset_index(drop=True)
    
    # Adding a clean rank column
    results_df.index = results_df.index + 1
    print(results_df.to_string())
    print("-" * 50)
    print("🟢 ACTION: Consider taking long positions on these tickers.")
else:
    print("⚪ ZERO SETUPS FOUND. The AI says the market is garbage right now.")
    print("⚪ ACTION: Sit on your cash and wait for a better day.")
print("="*50 + "\n")