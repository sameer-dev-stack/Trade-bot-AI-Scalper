# 🚨 IMPORTANT: MetaTrader5 Setup Instructions

## Issue: MetaTrader5 Python package not available

The MetaTrader5 Python package is **only compatible with Python 3.8-3.11**. You appear to be using Python 3.14, which is not yet supported.

## Solution Options:

### Option 1: Install Python 3.11 (Recommended)

1. **Download Python 3.11**:
   - Visit: https://www.python.org/downloads/release/python-3110/
   - Download "Windows installer (64-bit)"

2. **Install Python 3.11**:
   - Run installer
   - ✅ Check "Add Python 3.11 to PATH"
   - Click "Install Now"

3. **Create Virtual Environment with Python 3.11**:
   ```powershell
   # Navigate to project folder
   cd C:\Users\Sameer\Desktop\Trading_bot
   
   # Create venv with Python 3.11
   py -3.11 -m venv venv311
   
   # Activate it
   .\venv311\Scripts\activate
   
   # Install requirements
   pip install -r requirements.txt
   pip install MetaTrader5
   ```

4. **Run the bot**:
   ```powershell
   # Make sure venv311 is activated
   python bot.py
   ```

### Option 2: Use Windows Subsystem for Linux (WSL) - Advanced

MetaTrader5 is Windows-only, so this won't work unless you're running MT5 in Windows.

---

## After Installing Python 3.11:

### Install MetaTrader 5 Terminal

1. **Download MT5**:
   - Visit: https://www.metatrader5.com/en/download
   - Install the desktop application

2. **Create Demo Account**:
   - Open MT5
   - File → Open an Account
   - Search for "XM"
   - Select "XMGlobal-Demo"
   - Fill details, save credentials

3. **Enable Algo Trading**:
   - Tools → Options → Expert Advisors
   - ✅ Allow automated trading
   - ✅ Allow DLL imports

---

## Then Install Python Package:

```powershell
# With Python 3.11 venv activated
pip install MetaTrader5
```

---

## Current Workaround (Without MT5):

The dashboard (`app.py`) will still work without MT5, but won't show live data.
The bot (`bot.py`) requires MT5 to function.

---

## Quick Test if MT5 is Working:

```python
import MetaTrader5 as mt5

if mt5.initialize():
    print("✅ MT5 Python package working!")
    print(f"MT5 version: {mt5.version()}")
    mt5.shutdown()
else:
    print("❌ MT5 not working")
```

---

## Questions?

If you encounter issues:
1. Confirm Python version: `python --version`
2. Confirm MT5 terminal is installed
3. Try creating fresh virtual environment with Python 3.11

---

**All other packages (Streamlit, Gemini AI, etc.) are already installed successfully!**
