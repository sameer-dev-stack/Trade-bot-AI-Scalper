"""
AI Forex Trading Bot - Main Script
Connects to MT5, analyzes markets with Groq AI, executes trades
"""

import MetaTrader5 as mt5
import pandas as pd
import time
import signal
import sys
from datetime import datetime
from groq import Groq
import config
from database import db
from indicators import TechnicalIndicators
import re

class ForexTradingBot:
    """Main trading bot class"""
    
    def __init__(self):
        """Initialize the trading bot"""
        self.running = False
        self.mt5_connected = False
        self.ai_client = None
        
        # Setup signal handlers for graceful shutdown
        signal.signal(signal.SIGINT, self.signal_handler)
        signal.signal(signal.SIGTERM, self.signal_handler)
        
        print("=" * 60)
        print("AI FOREX TRADING BOT (GROQ EDITION)")
        print("=" * 60)
    
    def signal_handler(self, signum, frame):
        """Handle shutdown signals gracefully"""
        print("\n\nShutdown signal received. Closing bot gracefully...")
        self.stop()
        sys.exit(0)
    
    def connect_mt5(self) -> bool:
        """Connect to MetaTrader 5"""
        print("\n[MT5 CONNECTION]")
        
        # Initialize MT5
        if not mt5.initialize():
            print(f"❌ MT5 initialization failed: {mt5.last_error()}")
            return False
        
        # Get credentials
        login = config.MT5_LOGIN
        password = config.MT5_PASSWORD
        server = config.MT5_SERVER
        
        # Convert login to int if it's from env (string)
        try:
            if login:
                login = int(login)
        except ValueError:
            print("❌ Invalid MT5 Login in config - must be a number")
            login = None

        # Authorize
        if login and password and server:
            authorized = mt5.login(login, password=password, server=server)
            if not authorized:
                print(f"❌ MT5 login failed: {mt5.last_error()}")
                return False
        
        # Get account info
        account_info = mt5.account_info()
        if account_info is None:
            print("❌ Failed to get account info")
            return False
        
        print(f"✅ Connected to MT5")
        print(f"   Login: {account_info.login}")
        print(f"   Balance: ${account_info.balance:.2f}")
        
        self.mt5_connected = True
        return True
    
    def setup_ai(self) -> bool:
        """Initialize Groq AI"""
        print("\n[GROQ AI SETUP]")
        
        if not config.GROQ_API_KEY:
            print("❌ Groq API key not found in config")
            return False
        
        try:
            self.ai_client = Groq(api_key=config.GROQ_API_KEY)
            print(f"✅ Groq AI initialized (Model: {config.GROQ_MODEL})")
            return True
        except Exception as e:
            print(f"❌ Groq setup failed: {e}")
            return False
    
    def get_market_data(self, symbol: str, timeframe: str = 'M5', bars: int = 100) -> pd.DataFrame:
        """Fetch historical market data from MT5"""
        # Map timeframe string to MT5 constant
        timeframe_map = {
            'M1': mt5.TIMEFRAME_M1,
            'M5': mt5.TIMEFRAME_M5,
            'M15': mt5.TIMEFRAME_M15,
            'H1': mt5.TIMEFRAME_H1,
            'H4': mt5.TIMEFRAME_H4,
            'D1': mt5.TIMEFRAME_D1,
        }
        
        tf = timeframe_map.get(timeframe, mt5.TIMEFRAME_M5)
        
        # Get rates
        rates = mt5.copy_rates_from_pos(symbol, tf, 0, bars)
        
        if rates is None or len(rates) == 0:
            return None
        
        # Convert to DataFrame
        df = pd.DataFrame(rates)
        df['time'] = pd.to_datetime(df['time'], unit='s')
        
        return df
    
    def get_ai_signal(self, symbol: str, indicators: dict) -> tuple:
        """Get trading signal from Groq AI"""
        try:
            # Format prompt with current market data
            prompt = config.DEFAULT_AI_PROMPT.format(
                symbol=symbol,
                price=indicators['price'],
                rsi=indicators['rsi'],
                sma=indicators['sma'],
                bb_upper=indicators['bb_upper'],
                bb_middle=indicators['bb_middle'],
                bb_lower=indicators['bb_lower']
            )
            
            completion = self.ai_client.chat.completions.create(
                model=config.GROQ_MODEL,
                messages=[
                    {"role": "system", "content": "You are a professional forex scalping assistant. Reply in structured format: ACTION: [BUY/SELL/HOLD], REASON: [Logic]."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.2,
                max_tokens=150
            )
            
            response_text = completion.choices[0].message.content
            print(f"🤖 Raw AI Response: {response_text}")
            
            # 1. Clean up ALL tags including <think> blocks
            clean_text = re.sub(r'<[^>]+>.*?</[^>]+>', '', response_text, flags=re.DOTALL)
            clean_text = re.sub(r'<[^>]+>', '', clean_text).strip()
            
            # 2. Strict Line-by-Line Extraction
            action = 'HOLD'
            reason = 'Analyzing market structure...'
            
            # We iterate through the lines and extract EXACT matches for labels
            for line in clean_text.split('\n'):
                line_strip = line.strip()
                if not line_strip: continue
                
                # Check for ACTION line
                if line_strip.upper().startswith('ACTION:'):
                    act_val = line_strip[7:].strip().upper()
                    if 'BUY' in act_val: action = 'BUY'
                    elif 'SELL' in act_val: action = 'SELL'
                    else: action = 'HOLD'
                    continue
                
                # Check for REASON line
                if line_strip.upper().startswith('REASON:'):
                    reason = line_strip[7:].strip()
                    # Strip brackets if any
                    reason = reason.strip('[]').strip()
                    continue

            # 3. Last Resort: If reason is still generic, it means the model didn't use the tag
            # Find the FIRST line that doesn't look like a command or data
            if reason == 'Analyzing market structure...':
                for line in clean_text.split('\n'):
                    l = line.strip()
                    if l and not any(x in l.upper() for x in ['ACTION:', 'SYMBOL:', 'PRICE:', 'RSI:', 'SMA:', 'BB:', 'GOAL:']):
                        reason = l
                        break

            # 4. Final Polish: remove only the most annoying meta-commentary
            # We want to keep the "fun" parts while removing the AI-speak
            reason = re.sub(r'^(As an AI|I will analyze|The user provided).*?[:\.]\s*', '', reason, flags=re.IGNORECASE).strip()
            
            # Remove leading "Okay," or "Based on data," but keep sentences starting with "Price" or "RSI"
            reason = re.sub(r'^(Okay|Based on the data),?\s*', '', reason, flags=re.IGNORECASE).strip()

            return action, reason[:150]
            
        except Exception as e:
            print(f"❌ Groq API error: {e}")
            return 'HOLD', f'Error: {str(e)}'

    def get_trend_h1(self, symbol: str) -> str:
        """Analyze H1 timeframe to determine the major trend"""
        df_h1 = self.get_market_data(symbol, timeframe='H1', bars=50)
        if df_h1 is None: return 'NEUTRAL'
        
        # Simple trend logic: Price vs SMA 20 on H1
        sma_h1 = TechnicalIndicators.calculate_sma(df_h1['close'], 20).iloc[-1]
        current_price = df_h1['close'].iloc[-1]
        
        if current_price > sma_h1: return 'BULLISH'
        elif current_price < sma_h1: return 'BEARISH'
        return 'NEUTRAL'

    def calculate_lots(self, symbol: str, risk_percent: float, sl_pips: float) -> float:
        """Calculate professional position size based on risk and SL distance"""
        try:
            account = mt5.account_info()
            if account is None: return 0.01
            
            balance = account.balance
            risk_amount = balance * (risk_percent / 100)
            
            # Simplified lot calculation for major pairs/Gold
            # Standard: Risk / (SL_Pips * Pip_Value)
            pip_value = 10.0 # Common for 1 lot on USD account
            lots = risk_amount / (sl_pips * pip_value * 10) 
            
            # Constraints
            lots = round(max(0.01, min(lots, 2.0)), 2)
            return lots
        except:
            return 0.01
    
    def apply_trailing_stop(self, symbol: str):
        """Institutional trailing stop: Move SL to lock in profit"""
        positions = mt5.positions_get(symbol=symbol)
        if not positions: return
        
        for pos in positions:
            ticket = pos.ticket
            entry = pos.price_open
            current_price = pos.price_current
            sl = pos.sl
            tp = pos.tp
            pips_profit = abs(current_price - entry) / (mt5.symbol_info(symbol).point * 10)
            
            # Rule: If profit > 5 pips, move SL to Entry + 1 pip (Break-even)
            if pips_profit >= 5.0:
                new_sl = entry + (mt5.symbol_info(symbol).point * 10) if pos.type == mt5.ORDER_TYPE_BUY else entry - (mt5.symbol_info(symbol).point * 10)
                
                # Only move SL if it improves our position
                if pos.type == mt5.ORDER_TYPE_BUY and (sl < new_sl or sl == 0):
                    request = {
                        "action": mt5.TRADE_ACTION_SLTP,
                        "symbol": symbol,
                        "sl": new_sl,
                        "tp": tp,
                        "position": ticket
                    }
                    mt5.order_send(request)
                    print(f"🛡️ Trailing SL activated for #{ticket} | Secured Break-even")
                elif pos.type == mt5.ORDER_TYPE_SELL and (sl > new_sl or sl == 0):
                    request = {
                        "action": mt5.TRADE_ACTION_SLTP,
                        "symbol": symbol,
                        "sl": new_sl,
                        "tp": tp,
                        "position": ticket
                    }
                    mt5.order_send(request)
                    print(f"🛡️ Trailing SL activated for #{ticket} | Secured Break-even")

    def execute_trade(self, symbol: str, action: str, reason: str) -> bool:
        """Execute a trade on MT5 with institutional logic"""
        # Check if we already have open trades
        open_trades = db.get_all_trades(limit=10)
        active_trades = [t for t in open_trades if t['exit_price'] is None]
        
        if len(active_trades) >= config.MAX_OPEN_TRADES:
            print(f"⚠️  Max open trades reached. Skipping.")
            return False
        
        # DYNAMIC LOT CALCULATION
        lots = self.calculate_lots(symbol, config.RISK_PER_TRADE_PERCENT, config.STOP_LOSS_PIPS)
        
        # Get current price
        tick = mt5.symbol_info_tick(symbol)
        if tick is None: return False
        
        price = tick.ask if action == 'BUY' else tick.bid
        order_type = mt5.ORDER_TYPE_BUY if action == 'BUY' else mt5.ORDER_TYPE_SELL
        
        # Calculate SL and TP
        symbol_info = mt5.symbol_info(symbol)
        point = symbol_info.point
        sl = price - (config.STOP_LOSS_PIPS * point * 10) if action == 'BUY' else price + (config.STOP_LOSS_PIPS * point * 10)
        tp = price + (config.TAKE_PROFIT_PIPS * point * 10) if action == 'BUY' else price - (config.TAKE_PROFIT_PIPS * point * 10)
        
        request = {
            "action": mt5.TRADE_ACTION_DEAL,
            "symbol": symbol,
            "volume": lots,
            "type": order_type,
            "price": price,
            "sl": sl,
            "tp": tp,
            "deviation": 20,
            "magic": 234000,
            "comment": "AI Enterprise Scalp",
            "type_time": mt5.ORDER_TIME_GTC,
            "type_filling": mt5.ORDER_FILLING_IOC,
        }
        
        result = mt5.order_send(request)
        if result and result.retcode == mt5.TRADE_RETCODE_DONE:
            db.log_trade(symbol, action, lots, price, sl, tp, reason, result.order)
            print(f"✅ {action} {lots} Lots Executed | Ticket: {result.order}")
            return True
        else:
            print(f"❌ Execution failed: {result.comment if result else 'Unknown error'}")
            return False
    
    def check_closed_positions(self):
        """Check for closed positions and update database"""
        # Get all open trades from database
        open_db_trades = db.get_open_trades()
        
        for trade in open_db_trades:
            ticket = trade['ticket_number']
            if ticket is None:
                continue
            
            # Check if position still exists in MT5
            position = mt5.positions_get(ticket=ticket)
            
            if position is None or len(position) == 0:
                # Position closed, check history
                from_date = datetime.fromtimestamp(trade['timestamp'].timestamp() if isinstance(trade['timestamp'], datetime) else 0)
                deals = mt5.history_deals_get(from_date, datetime.now(), position=ticket)
                
                if deals and len(deals) > 0:
                    # Get the exit deal
                    exit_deal = deals[-1]
                    exit_price = exit_deal.price
                    profit = exit_deal.profit
                    
                    # Update database
                    db.close_trade(trade['id'], exit_price, profit)
                    print(f"📊 Trade #{ticket} closed - Profit: ${profit:.2f}")
    
    def trading_loop(self):
        """Main trading loop"""
        print("\n" + "=" * 60)
        print(f"TRADING LOOP ACTIVE | Cycle: {config.LOOP_INTERVAL_MINUTES} mins")
        print("=" * 60)
        
        while self.running:
            try:
                # Sync closed trades
                open_db_trades = db.get_open_trades()
                for trade in open_db_trades:
                    pos = mt5.positions_get(ticket=trade['ticket_number'])
                    if not pos:
                        deals = mt5.history_deals_get(from_date=datetime.now(), position=trade['ticket_number'])
                        if deals:
                            db.close_trade(trade['id'], deals[-1].price, deals[-1].profit)

                # Scan symbols
                for symbol in config.SYMBOLS:
                    # Trailing Stop Check
                    self.apply_trailing_stop(symbol)
                    
                    df = self.get_market_data(symbol)
                    if df is not None:
                        indicators = TechnicalIndicators.calculate_indicators(df)
                        print(f"\n🔍 Analyzing {symbol} at {datetime.now().strftime('%I:%M:%S %p')}")
                        
                        # TREND FILTER (H1)
                        h1_trend = self.get_trend_h1(symbol)
                        print(f"📊 Price: {indicators['price']:.5f} | RSI: {indicators['rsi']:.1f} | Trend (H1): {h1_trend}")
                        
                        action, reason = self.get_ai_signal(symbol, indicators)
                        db.log_analysis(symbol, action, indicators['price'], reason)
                        
                        print(f"🤖 AI Decision: {action}")
                        print(f"📝 Reason: {reason}")
                        
                        # EXECUTION RULES WITH TREND FILTER
                        if action == 'BUY' and h1_trend != 'BEARISH':
                            self.execute_trade(symbol, 'BUY', reason)
                        elif action == 'SELL' and h1_trend != 'BULLISH':
                            self.execute_trade(symbol, 'SELL', reason)
                        elif action in ['BUY', 'SELL']:
                            print(f"⚠️ Signal BLOCKED by H1 Trend Filter ({h1_trend})")
                
                # Sleep & Heartbeat
                for _ in range(config.LOOP_INTERVAL_MINUTES):
                    db.heartbeat()
                    if not self.running: break
                    time.sleep(60)
                    
            except Exception as e:
                print(f"❌ Loop Error: {e}")
                time.sleep(60)
    
    def start(self):
        """Start the bot"""
        if not self.connect_mt5() or not self.setup_ai(): return
        db.set_bot_status(True)
        self.running = True
        try:
            self.trading_loop()
        except KeyboardInterrupt:
            self.stop()
    
    def stop(self):
        self.running = False
        db.set_bot_status(False)
        mt5.shutdown()
        print("✅ Bot stopped.")

if __name__ == "__main__":
    ForexTradingBot().start()
