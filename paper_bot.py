import yfinance as yf
import pandas as pd
import ta
import numpy as np
import json
import os
from datetime import datetime
from xgboost import XGBClassifier
import warnings

warnings.filterwarnings('ignore')

# ==============================
# ⚙️ 1. SETUP & LEDGER MANAGEMENT
# ==============================
ticker = "MAHABANK.NS"
ledger_file = "virtual_ledger.json"

# Load or create the virtual bank account
if os.path.exists(ledger_file):
    with open(ledger_file, "r") as f:
        ledger = json.load(f)
else:
    ledger = {
        "balance": 5000.0,
        "position": 0, # 0 = Flat, 1 = Long
        "shares": 0,
        "entry_price": 0.0,
        "highest_seen": 0.0
    }

print("="*50)
print(f" 👻 GHOST BROKER: LIVE PAPER TRADING ({ticker})")
print("="*50)
print(f"💰 Current Virtual Cash: ₹{ledger['balance']:.2f}")

# ==============================
# 🧠 2. LOAD THE AI BRAIN
# ==============================
try:
    model = XGBClassifier()
    model.load_model("mahabank_brain.json")
    print("🧠 AI Brain loaded successfully.")
except:
    print("❌ ERROR: Could not find 'mahabank_brain.json'. Run main.py first to save the model!")
    exit()

# ==============================
# 📡 3. FETCH LIVE MARKET DATA
# ==============================
print("📡 Fetching live market data...")
data = yf.download(ticker, period="2y", progress=False)

if isinstance(data.columns, pd.MultiIndex):
    data.columns = data.columns.get_level_values(0)
close = data['Close']

# Calculate God Mode Features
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
data = data.dropna()

# ==============================
# 🔮 4. PREDICT TODAY'S SIGNAL
# ==============================
features = ['RSI', 'ADX', 'Price_vs_SMA', 'BB_Width', 'Price_vs_BB', 'MACD_Hist', 'Returns', 'Volatility', 'Vol_Surge', 'Nifty_Trend']
# Note: For simplicity in the live bot, we are bypassing Nifty_Trend. 
# Let's drop it from the required features just for this single-stock live execution, 
# or we use a dummy 1 if it's generally a bull market to keep the brain happy.
X_live = data[['RSI', 'ADX', 'Price_vs_SMA', 'BB_Width', 'Price_vs_BB', 'MACD_Hist', 'Returns', 'Volatility', 'Vol_Surge']]
# The brain expects 10 features, so we add the Nifty_Trend back manually based on Nifty's live price
nifty = yf.download("^NSEI", period="1y", progress=False)
if isinstance(nifty.columns, pd.MultiIndex): nifty.columns = nifty.columns.get_level_values(0)
nifty_trend = 1 if nifty['Close'].iloc[-1] > nifty['Close'].rolling(50).mean().iloc[-1] else 0
X_live['Nifty_Trend'] = nifty_trend

live_candle = X_live.iloc[-1:]
live_price = float(data['Close'].iloc[-1])
live_atr = float(data['ATR'].iloc[-1])

ai_confidence = model.predict_proba(live_candle)[:, 1][0]
print(f"📈 Live Price: ₹{live_price:.2f} | AI Confidence: {ai_confidence*100:.1f}%")

# ==============================
# 🚀 5. EXECUTION & RISK ENGINE
# ==============================
fee_rate = 0.0015
trade_executed = False

# --- EXIT LOGIC (If we already own it) ---
if ledger['position'] == 1:
    ledger['highest_seen'] = max(ledger['highest_seen'], live_price)
    
    # Dynamic Risk Engine
    atr_multiplier = 2.5 if ledger['entry_price'] < 500 else 4.0
    trailing_stop = ledger['highest_seen'] - (live_atr * atr_multiplier)
    
    print(f"🛡️ Active Stop-Loss: ₹{trailing_stop:.2f}")
    
    if live_price <= trailing_stop or ai_confidence < 0.40:
        print(f"🔴 AI SIGNAL: SELL! Trigger hit at ₹{live_price:.2f}")
        gross_value = live_price * ledger['shares']
        invested_value = ledger['entry_price'] * ledger['shares']
        fee = (gross_value + invested_value) * fee_rate
        net_profit = (gross_value - invested_value) - fee
        
        ledger['balance'] += (invested_value + net_profit)
        ledger['position'] = 0
        ledger['shares'] = 0
        trade_executed = True
        print(f"💸 Trade Closed. Net Profit: ₹{net_profit:.2f}")
    else:
        print("🟢 HOLDING POSITION. Let the profits run.")

# --- ENTRY LOGIC (If we are sitting in cash) ---
elif ledger['position'] == 0:
    if ai_confidence > 0.65:
        print(f"🟢 AI SIGNAL: BUY! Executing virtual order at ₹{live_price:.2f}")
        ledger['position'] = 1
        ledger['entry_price'] = live_price
        ledger['highest_seen'] = live_price
        ledger['shares'] = int(ledger['balance'] // live_price)
        ledger['balance'] -= (ledger['shares'] * live_price)
        trade_executed = True
    else:
        print("⚪ NO ACTION. Sitting on hands today.")

# Save the ledger back to the file
with open(ledger_file, "w") as f:
    json.dump(ledger, f, indent=4)

print("="*50)
if trade_executed:
    print("✅ Virtual Ledger Updated.")
else:
    print("💤 Ledger unchanged.")