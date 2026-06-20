import yfinance as yf
import pandas as pd
import ta
import json
import os
from xgboost import XGBClassifier
import warnings

warnings.filterwarnings('ignore')

# ==============================
# ⚙️ 1. HEDGE FUND SETUP
# ==============================
ledger_file = "master_portfolio.json"
config_file = "optimized_configs.json"
max_allocation_per_trade = 5000.0 
fee_rate = 0.0015

# The Upgraded Hit List (Added Low-Price Sweepers)
nifty_list = [
    "ADANIENT.NS",  # High Price (~₹1760)
    "MAZDOCK.NS",   # High Price (~₹2068)
    "ETERNAL.NS",   # Mid Price (~₹230)
    "BHEL.NS",      # Mid Price (~₹250)
    "RVNL.NS",      # Mid Price (~₹250)
    "TATASTEEL.NS", # Low Price (~₹150) - Great for spare change
    "IRFC.NS",      # Low Price (~₹140) - Great for spare change
    "SUZLON.NS"     # Micro Price (~₹40) - Ultimate sweeper
]

# 🧠 NEW: LOAD THE GOD-MODE CONFIGS (The Optimizer Results)
try:
    if os.path.exists(config_file):
        with open(config_file, "r") as f:
            optimized_configs = json.load(f)
        print("✅ Optimized Configs Loaded successfully.")
    else:
        optimized_configs = {}
        print("⚠️ optimized_configs.json not found. Using standard defaults.")
except Exception as e:
    optimized_configs = {}
    print(f"❌ Error loading configs: {e}. Using defaults.")

# Initialize or Load the Master Ledger
if os.path.exists(ledger_file):
    with open(ledger_file, "r") as f:
        portfolio = json.load(f)
else:
    portfolio = {"cash": 5000.0, "positions": {}}

print("="*60)
print(" 🏢 SMART MASTER PORTFOLIO BROKER ONLINE")
print("="*60)
print(f"💰 Available Cash: ₹{portfolio['cash']:,.2f}")
print("-" * 60)

potential_buys = []

# ==============================
# 🐙 2. THE SMART SCANNER LOOP
# ==============================
for stock in nifty_list:
    try:
        # 🎯 Get this stock's specific settings from the optimizer
        # Default: ATR 3.5, Depth 5 if not in the JSON
        settings = optimized_configs.get(stock, {"atr": 3.5, "depth": 5})
        
        data = yf.download(stock, period="2y", progress=False)
        if data.empty or len(data) < 100: continue
        if isinstance(data.columns, pd.MultiIndex): data.columns = data.columns.get_level_values(0)
            
        close = data['Close']
        data['RSI'] = ta.momentum.RSIIndicator(close=close).rsi()
        data['ADX'] = ta.trend.ADXIndicator(data['High'], data['Low'], close).adx()
        data['ATR'] = ta.volatility.AverageTrueRange(data['High'], data['Low'], close).average_true_range()
        data['Returns'] = close.pct_change()
        data['Volatility'] = data['Returns'].rolling(10).std()
        data['SMA_14'] = close.rolling(14).mean()
        data['Price_vs_SMA'] = (close / data['SMA_14']) - 1 
        data['Target'] = (close.shift(-3) > close).astype(int)
        data = data.dropna()

        live_price = float(data['Close'].iloc[-1])
        live_atr = float(data['ATR'].iloc[-1])

        # 🛡️ SMART EXIT LOGIC (Using Optimized ATR)
        # 🛡️ SMART EXIT & PROFIT LOCKING LOGIC
        if stock in portfolio["positions"]:
            pos = portfolio["positions"][stock]
            pos["highest"] = max(pos["highest"], live_price)
            
            # --- 🚀 NEW: PROFIT LOCKING (The 5% Rule) ---
            # Calculate gain since you bought the stock
            gain_since_entry = (live_price - pos["entry"]) / pos["entry"]
            
            # If gain > 5% and we haven't locked profit yet for this trade
            if gain_since_entry >= 0.05 and not pos.get("profit_locked", False):
                shares_to_sell = pos["shares"] // 2  # Calculate 50%
                
                if shares_to_sell > 0:
                    gross_sell_value = shares_to_sell * live_price
                    # Add money to cash (minus fees)
                    portfolio["cash"] += (gross_sell_value - (gross_sell_value * fee_rate))
                    # Update share count
                    pos["shares"] -= shares_to_sell
                    # Set the flag so we don't sell again for this specific trade
                    pos["profit_locked"] = True 
                    
                    print(f"💰 PROFIT LOCKED: Sold 50% ({shares_to_sell} shares) of {stock} at ₹{live_price:.2f} (+{gain_since_entry*100:.1f}%)")

            # --- 📉 TRAILING STOP LOGIC (Standard Exit) ---
            trailing_stop = pos["highest"] - (live_atr * settings["atr"])
            
            if live_price <= trailing_stop:
                gross_value = live_price * pos["shares"]
                portfolio["cash"] += (gross_value - (gross_value * fee_rate))
                print(f"🔴 FINAL EXIT: {stock} hit Stop-Loss at ₹{live_price:.2f}. Total position closed.")
                del portfolio["positions"][stock]
                continue

        # 🧠 SMART ENTRY LOGIC (Using Optimized Depth)
        if stock not in portfolio["positions"]:
            features = ['RSI', 'Price_vs_SMA', 'Returns', 'Volatility']
            X_train = data.iloc[:-1][features]
            y_train = data.iloc[:-1]['Target']
            X_today = data.iloc[-1:][features]

            # Use the Depth the optimizer said was best!
            model = XGBClassifier(n_estimators=100, max_depth=settings["depth"], learning_rate=0.05, random_state=42)
            model.fit(X_train, y_train)
            
            ai_confidence = model.predict_proba(X_today)[:, 1][0]
            
            if ai_confidence > 0.70:
                potential_buys.append({"stock": stock, "price": live_price, "confidence": ai_confidence})
                
    except Exception as e:
        print(f"⚠️ Error scanning {stock}: {e}")
        continue

# ==============================
# 🚀 3. EXECUTION (Confidence-Weighted)
# ==============================
if potential_buys:
    # 1. Sort by highest confidence
    potential_buys = sorted(potential_buys, key=lambda x: x['confidence'], reverse=True)
    
    # 2. Calculate the "Total Confidence Pool"
    total_confidence = sum([setup['confidence'] for setup in potential_buys])
    starting_cash = portfolio["cash"]
    
    print(f"📊 AI found {len(potential_buys)} setups. Allocating funds proportionally...")

    # --- PHASE 1: Proportional Buying ---
    for setup in potential_buys:
        stock = setup['stock']
        price = setup['price']
        
        # Calculate the exact slice of the pie this stock deserves
        weight = setup['confidence'] / total_confidence
        allocated_budget = starting_cash * weight
        
        # Calculate how many shares that budget can actually buy
        shares_to_buy = int(allocated_budget // price)
        
        if shares_to_buy > 0:
            cost = shares_to_buy * price
            portfolio["cash"] -= cost
            portfolio["positions"][stock] = {"shares": shares_to_buy, "entry": price, "highest": price}
            print(f"🟢 MAIN BUY: {shares_to_buy} x {stock} (Conf: {setup['confidence']*100:.1f}%) | Allocated: {(weight*100):.1f}%")

    # --- PHASE 2: The "Spare Change" Sweeper ---
    # We loop through the winners again to see if leftover cash can buy cheap stocks
    if portfolio["cash"] > 0:
        for setup in potential_buys:
            stock = setup['stock']
            price = setup['price']
            
            if portfolio["cash"] >= price:
                extra_shares = int(portfolio["cash"] // price)
                cost = extra_shares * price
                portfolio["cash"] -= cost
                
                # If we already own it from Phase 1, just add to the pile
                if stock in portfolio["positions"]:
                    portfolio["positions"][stock]["shares"] += extra_shares
                else:
                    portfolio["positions"][stock] = {"shares": extra_shares, "entry": price, "highest": price}
                    
                print(f"🧹 SWEEPER: Used leftover cash to buy {extra_shares} extra shares of {stock}.")

# Save Ledger
with open(ledger_file, "w") as f:
    json.dump(portfolio, f, indent=4)

print("-" * 60)
print(f"🏦 FINAL PORTFOLIO NET WORTH: ₹{(portfolio['cash'] + sum(yf.Ticker(s).history(period='1d')['Close'].iloc[-1] * p['shares'] for s,p in portfolio['positions'].items())):,.2f}")
print("="*60)