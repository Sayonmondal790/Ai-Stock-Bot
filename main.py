import yfinance as yf
import pandas as pd
import ta
import numpy as np
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from sklearn.model_selection import train_test_split
from xgboost import XGBClassifier
from sklearn.utils import resample

# ==============================
# 📥 1. DATA (THE VOLATILITY HUNT)
# ==============================
ticker = "ETERNAL.NS" # 🚀 TARGET ACQUIRED
nifty_ticker = "^NSEI"

data = yf.download(ticker, start="2018-01-01", end="2024-01-01")
nifty = yf.download(nifty_ticker, start="2018-01-01", end="2024-01-01")

if isinstance(data.columns, pd.MultiIndex):
    data.columns = data.columns.get_level_values(0)
if isinstance(nifty.columns, pd.MultiIndex):
    nifty.columns = nifty.columns.get_level_values(0)
    
close = data['Close']

# ==============================
# 📊 2. FEATURES + GOD MODE COMPONENTS
# ==============================
data['RSI'] = ta.momentum.RSIIndicator(close=close).rsi()
data['ADX'] = ta.trend.ADXIndicator(data['High'], data['Low'], close).adx()
data['ATR'] = ta.volatility.AverageTrueRange(data['High'], data['Low'], close).average_true_range()
data['Returns'] = close.pct_change()
data['Volatility'] = data['Returns'].rolling(10).std()

data['SMA_14'] = close.rolling(14).mean()
data['Price_vs_SMA'] = (close / data['SMA_14']) - 1 

bb = ta.volatility.BollingerBands(close)
data['BB_Width'] = (bb.bollinger_hband() - bb.bollinger_lband()) / close
data['Price_vs_BB'] = (close - bb.bollinger_lband()) / (bb.bollinger_hband() - bb.bollinger_lband())

macd = ta.trend.MACD(close)
data['MACD_Hist'] = macd.macd_diff() / close

data['Vol_SMA_14'] = data['Volume'].rolling(14).mean()
data['Vol_Surge'] = data['Volume'] / data['Vol_SMA_14'] 

nifty['SMA_50'] = nifty['Close'].rolling(50).mean()
data['Nifty_Trend'] = (nifty['Close'] > nifty['SMA_50']).astype(int)

# ==============================
# 🎯 3. TARGET & SPLIT
# ==============================
data['Target'] = (close.shift(-3) > close).astype(int)
data = data.dropna()

features = ['RSI', 'ADX', 'Price_vs_SMA', 'BB_Width', 'Price_vs_BB', 'MACD_Hist', 'Returns', 'Volatility', 'Vol_Surge', 'Nifty_Trend']
X = data[features]
y = data['Target']

X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, shuffle=False)

train_df = pd.concat([X_train, y_train], axis=1)
up, down = train_df[train_df['Target'] == 1], train_df[train_df['Target'] == 0]
down_upsampled = resample(down, replace=True, n_samples=len(up), random_state=42)
train_balanced = pd.concat([up, down_upsampled])

X_train, y_train = train_balanced[features], train_balanced['Target']

# ==============================
# 🤖 4. AI BRAIN (XGBOOST)
# ==============================
model = XGBClassifier(n_estimators=200, max_depth=5, learning_rate=0.05, random_state=42)
model.fit(X_train, y_train)

model.save_model("mahabank_brain.json")


# ==============================
# 🔮 5. THE MATRIX FIX (OUT-OF-SAMPLE)
# ==============================
test_data = data.loc[X_test.index].copy()
test_data['Prob'] = model.predict_proba(X_test)[:, 1]
test_data['Go_Long'] = test_data['Prob'] > 0.65 

# ==============================
# 💰 6. BACKTEST (TRUE SIMULATION)
# ==============================
initial_balance = 5000  
balance = initial_balance
position = 0 
shares = 0
entry_price = 0
highest_seen = 0

equity = [balance]
trades = []

test_data['Long_Mark'] = np.nan
test_data['Exit_Mark'] = np.nan

fee_rate = 0.0015 

for i in range(1, len(test_data)):
    price = test_data['Close'].iloc[i]
    atr = test_data['ATR'].iloc[i]
    
    # --- ENTRY ---
    if position == 0 and test_data['Go_Long'].iloc[i-1]:
        position = 1
        entry_price = price
        highest_seen = price 
        shares = int(balance // price)
        test_data.loc[test_data.index[i], 'Long_Mark'] = price
            
    # --- EXIT ---
    # --- EXIT (DYNAMIC RISK ENGINE) ---
    elif position == 1:
        highest_seen = max(highest_seen, price) 
        
        # 🧠 THE FIX: Context-Aware Stop Loss
        if entry_price < 500:
            # For cheap stocks (like MAHABANK), use a tighter leash
            atr_multiplier = 2.5 
        else:
            # For heavy stocks (like ADANI/L&T), give them room to breathe
            atr_multiplier = 4.0 
            
        trailing_stop = highest_seen - (atr * atr_multiplier) 
        
        if price <= trailing_stop or test_data['Prob'].iloc[i-1] < 0.40:
            gross_value = price * shares
            invested_value = entry_price * shares
            
            fee = (gross_value + invested_value) * fee_rate
            net_profit = (gross_value - invested_value) - fee
            
            balance += net_profit
            position = 0
            trades.append(net_profit)
            test_data.loc[test_data.index[i], 'Exit_Mark'] = price
            
    equity.append(balance)

test_data['Equity'] = equity

# ==============================
# 📊 7. THE RECEIPTS & DASHBOARD
# ==============================
total_pnl = balance - initial_balance
pnl_percent = (total_pnl / initial_balance) * 100
win_rate = sum(1 for t in trades if t > 0) / len(trades) if trades else 0

print("\n" + "="*45)
print(f" 🌋 VOLATILITY TEST: {ticker} 🌋")
print("="*45)
print(f"🗓️ Testing Period:  {test_data.index[0].date()} to {test_data.index[-1].date()}")
print(f"💵 Initial Capital: ₹{initial_balance:,.2f}")
print(f"🏦 Final Capital:   ₹{balance:,.2f}")

if total_pnl > 0:
    print(f"🟢 Net Profit:      +₹{total_pnl:,.2f} (+{pnl_percent:.1f}%)")
elif total_pnl < 0:
    print(f"🔴 Net Loss:        -₹{abs(total_pnl):,.2f} ({pnl_percent:.1f}%)")
else:
    print(f"⚪ Breakeven:       ₹0.00 (0.00%)")

print(f"📈 Total Trades:    {len(trades)}")
print(f"🎯 Win Rate:        {win_rate*100:.1f}%")
print("="*45 + "\n")

fig = make_subplots(rows=2, cols=1, shared_xaxes=True, row_heights=[0.7, 0.3])
fig.add_trace(go.Candlestick(x=test_data.index, open=test_data['Open'], high=test_data['High'], low=test_data['Low'], close=test_data['Close'], name='Price'), row=1, col=1)
fig.add_trace(go.Scatter(x=test_data.index, y=test_data['Long_Mark'], mode='markers', marker=dict(color='lime', symbol='triangle-up', size=14, line=dict(color='black', width=1)), name='Buy'), row=1, col=1)
fig.add_trace(go.Scatter(x=test_data.index, y=test_data['Exit_Mark'], mode='markers', marker=dict(color='red', symbol='triangle-down', size=14, line=dict(color='black', width=1)), name='Sell'), row=1, col=1)
fig.add_trace(go.Scatter(x=test_data.index, y=test_data['Equity'], name='Account Value (INR)', line=dict(color='gold', width=2)), row=2, col=1)

fig.update_layout(title=f'AI Out-Of-Sample Validation ({ticker})', xaxis_rangeslider_visible=True, hovermode='x unified')
fig.show()