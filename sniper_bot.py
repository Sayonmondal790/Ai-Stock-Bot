import yfinance as yf
import pandas as pd
import ta
import json
import time
import os
from datetime import datetime

# ==========================================
# ⚙️ 1. CONFIGURATION & PAPER LEDGER
# ==========================================
LEDGER_FILE = "paper_intraday_ledger.json"
# Intraday requires high liquidity. We use Nifty 50 heavyweights.
intraday_list = ["RELIANCE.NS", "HDFCBANK.NS", "INFY.NS", "TCS.NS", "ICICIBANK.NS"]

# Initialize Paper Ledger if it doesn't exist
if not os.path.exists(LEDGER_FILE):
    with open(LEDGER_FILE, "w") as f:
        json.dump({"cash": 25000.0, "positions": {}}, f, indent=4)
    print("📁 Created new Paper Trading Ledger with ₹25,000 simulated margin.")

# ==========================================
# 🧠 2. THE 5-MINUTE SCALPING STRATEGY
# ==========================================
def scan_intraday_momentum(ticker):
    try:
        # Fetching 5-minute candles for the last 2 days
        data = yf.download(ticker, period="2d", interval="5m", progress=False)
        if data.empty or len(data) < 20:
            return None
        
        if isinstance(data.columns, pd.MultiIndex): 
            data.columns = data.columns.get_level_values(0)

        close = data['Close']
        
        # Fast Intraday Indicators
        rsi = ta.momentum.RSIIndicator(close=close, window=7).rsi().iloc[-1]
        vwap = ta.volume.VolumeWeightedAveragePrice(
            high=data['High'], low=data['Low'], close=data['Close'], volume=data['Volume']
        ).volume_weighted_average_price().iloc[-1]
        
        live_price = close.iloc[-1]

        # THE TRIGGER: Price surges above VWAP with strong momentum (RSI > 60)
        if live_price > vwap and rsi > 60:
            return {"signal": "BUY", "price": live_price}
        return None
    except Exception:
        return None

# ==========================================
# ⏱️ 3. THE INFINITE MARKET LOOP
# ==========================================
print("\n" + "="*40)
print("🎯 SNIPER BOT ONLINE: PAPER TRADING MODE")
print("="*40)

while True:
    now = datetime.now()
    current_time = now.strftime("%H:%M:%S")
    
    # Check if market is open (9:15 AM to 3:30 PM IST)
    # Using military time for logic (09:15 to 15:30)
    if (now.hour == 9 and now.minute >= 15) or (9 < now.hour < 15) or (now.hour == 15 and now.minute <= 30):
        
        with open(LEDGER_FILE, "r") as f:
            portfolio = json.load(f)

        # 🛑 THE KILL SWITCH: 3:15 PM Liquidate Everything
        if now.hour == 15 and now.minute >= 15:
            print(f"\n[{current_time}] 🚨 3:15 PM KILL SWITCH ACTIVATED!")
            for stock, details in list(portfolio["positions"].items()):
                live_price = yf.download(stock, period="1d", interval="1m", progress=False)['Close'].iloc[-1]
                gross_value = details['shares'] * float(live_price)
                portfolio["cash"] += gross_value
                print(f"   💥 SOLD {details['shares']} of {stock} at ₹{live_price:.2f}. Position Closed.")
                del portfolio["positions"][stock]
            
            with open(LEDGER_FILE, "w") as f:
                json.dump(portfolio, f, indent=4)
            print("💤 Intraday desk is flat. Going to sleep until tomorrow.")
            time.sleep(60000) # Sleep for the rest of the day
            continue

        # 🔍 THE HUNTER: Scan for setups if cash is available
        print(f"[{current_time}] Scanning 5m charts...")
        for stock in intraday_list:
            if stock not in portfolio["positions"] and portfolio["cash"] > 5000:
                setup = scan_intraday_momentum(stock)
                
                if setup and setup["signal"] == "BUY":
                    # Allocate ₹5,000 chunk per trade
                    buy_price = float(setup["price"])
                    shares = int(5000 // buy_price)
                    
                    if shares > 0:
                        cost = shares * buy_price
                        portfolio["cash"] -= cost
                        portfolio["positions"][stock] = {
                            "shares": shares,
                            "entry": buy_price
                        }
                        print(f"   🟢 PAPER BUY: {shares} shares of {stock} at ₹{buy_price:.2f}")

        # Save updates and wait 5 minutes before the next scan
        with open(LEDGER_FILE, "w") as f:
            json.dump(portfolio, f, indent=4)
            
        time.sleep(300) # Pause for 300 seconds (5 minutes)

    else:
        print(f"[{current_time}] Market Closed. Sniper Bot standing by...")
        time.sleep(60) # Check time every minute if market is closed