# AI Stock Prediction & Portfolio Manager

An automated, machine-learning-powered quantitative trading system built in Python. This project includes a backtesting engine for model validation and an execution bot for dynamic portfolio management.

## System Architecture

**1. Validation Engine (`main.py`)**
* Trains an XGBoost classifier on historical market data using technical indicators (RSI, MACD, Bollinger Bands).
* Simulates real-world trading mechanics, including dynamic ATR-based trailing stops and fee structures.
* Generates interactive HTML performance dashboards using Plotly.

**2. Execution Broker (`master_bot.py`)**
* Manages a live portfolio using confidence-weighted capital allocation based on AI predictions.
* Implements automated profit-locking (sells 50% at a 5% gain).
* Maximizes capital efficiency by sweeping leftover funds into low-priced, high-potential assets.

## Tech Stack
* **Core:** Python 3.x
* **Machine Learning:** XGBoost, Scikit-learn
* **Data & Analysis:** Pandas, NumPy, yfinance, TA (Technical Analysis)
* **Visualization:** Plotly

## Installation

```bash
git clone [https://github.com/Sayonmondal790/ai-stock-bot.git](https://github.com/Sayonmondal790/ai-stock-bot.git)
cd ai-stock-bot
python -m venv venv
source venv/Scripts/activate  # Windows: venv\Scripts\activate
pip install pandas numpy yfinance xgboost scikit-learn ta plotly python-dotenv