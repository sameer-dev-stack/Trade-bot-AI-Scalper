"""
Database Operations for AI Forex Trading Bot
Handles SQLite database creation, trade logging, and queries
"""

import sqlite3
from datetime import datetime
from typing import List, Dict, Optional
import config

class TradingDatabase:
    """Manages all database operations for the trading bot"""
    
    def __init__(self, db_path: str = config.DATABASE_PATH):
        """Initialize database connection"""
        self.db_path = db_path
        self.create_tables()
    
    def get_connection(self):
        """Create and return a database connection"""
        return sqlite3.connect(self.db_path)
    
    def create_tables(self):
        """Create necessary database tables if they don't exist"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        # Trades table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS trades (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                symbol TEXT NOT NULL,
                action TEXT NOT NULL,
                lot_size REAL NOT NULL,
                entry_price REAL NOT NULL,
                stop_loss REAL,
                take_profit REAL,
                exit_price REAL,
                profit REAL DEFAULT 0,
                status TEXT DEFAULT 'OPEN',
                reason TEXT,
                ticket_number INTEGER
            )
        ''')
        
        # Bot status table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS bot_status (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                is_running BOOLEAN DEFAULT 0,
                last_update DATETIME DEFAULT CURRENT_TIMESTAMP,
                total_trades INTEGER DEFAULT 0,
                winning_trades INTEGER DEFAULT 0,
                losing_trades INTEGER DEFAULT 0,
                total_profit REAL DEFAULT 0
            )
        ''')

        # Analysis log table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS analysis_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                symbol TEXT NOT NULL,
                action TEXT NOT NULL,
                price REAL,
                reason TEXT
            )
        ''')
        
        # Initialize bot status if not exists
        cursor.execute('INSERT OR IGNORE INTO bot_status (id) VALUES (1)')
        
        conn.commit()
        conn.close()
    
    def log_trade(self, symbol: str, action: str, lot_size: float, 
                  entry_price: float, stop_loss: float, take_profit: float,
                  reason: str = "", ticket_number: int = None) -> int:
        """Log a new trade to the database"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT INTO trades (symbol, action, lot_size, entry_price, 
                              stop_loss, take_profit, reason, ticket_number)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ''', (symbol, action, lot_size, entry_price, stop_loss, take_profit, reason, ticket_number))
        
        trade_id = cursor.lastrowid
        
        # Update bot status
        cursor.execute('''
            UPDATE bot_status 
            SET total_trades = total_trades + 1,
                last_update = CURRENT_TIMESTAMP
            WHERE id = 1
        ''')
        
        conn.commit()
        conn.close()
        
        return trade_id
    
    def log_analysis(self, symbol: str, action: str, price: float, reason: str):
        """Log an AI analysis check to the database"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT INTO analysis_log (symbol, action, price, reason)
            VALUES (?, ?, ?, ?)
        ''', (symbol, action, price, reason))
        
        conn.commit()
        conn.close()

    def get_latest_analysis(self, limit: int = 1) -> List[Dict]:
        """Get the latest analysis checks"""
        conn = self.get_connection()
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT * FROM analysis_log 
            ORDER BY timestamp DESC 
            LIMIT ?
        ''', (limit,))
        
        rows = [dict(row) for row in cursor.fetchall()]
        conn.close()
        
        return rows
    
    def close_trade(self, trade_id: int, exit_price: float, profit: float):
        """Update a trade when it's closed"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            UPDATE trades 
            SET exit_price = ?, profit = ?, status = 'CLOSED'
            WHERE id = ?
        ''', (exit_price, profit, trade_id))
        
        # Update bot statistics
        if profit > 0:
            cursor.execute('''
                UPDATE bot_status 
                SET winning_trades = winning_trades + 1,
                    total_profit = total_profit + ?,
                    last_update = CURRENT_TIMESTAMP
                WHERE id = 1
            ''', (profit,))
        else:
            cursor.execute('''
                UPDATE bot_status 
                SET losing_trades = losing_trades + 1,
                    total_profit = total_profit + ?,
                    last_update = CURRENT_TIMESTAMP
                WHERE id = 1
            ''', (profit,))
        
        conn.commit()
        conn.close()
    
    def get_all_trades(self, limit: int = 100) -> List[Dict]:
        """Retrieve all trades from the database"""
        conn = self.get_connection()
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT * FROM trades 
            ORDER BY timestamp DESC 
            LIMIT ?
        ''', (limit,))
        
        trades = [dict(row) for row in cursor.fetchall()]
        conn.close()
        
        return trades
    
    def get_open_trades(self) -> List[Dict]:
        """Get all currently open trades"""
        conn = self.get_connection()
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT * FROM trades 
            WHERE status = 'OPEN'
            ORDER BY timestamp DESC
        ''')
        
        trades = [dict(row) for row in cursor.fetchall()]
        conn.close()
        
        return trades
    
    def get_statistics(self) -> Dict:
        """Get trading statistics"""
        conn = self.get_connection()
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        cursor.execute('SELECT * FROM bot_status WHERE id = 1')
        stats = dict(cursor.fetchone())
        
        # Calculate win rate
        if stats['total_trades'] > 0:
            stats['win_rate'] = (stats['winning_trades'] / stats['total_trades']) * 100
        else:
            stats['win_rate'] = 0
        
        conn.close()
        
        return stats
    
    def get_trade_by_ticket(self, ticket_number: int) -> Optional[Dict]:
        """Find a trade by MT5 ticket number"""
        conn = self.get_connection()
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        cursor.execute('SELECT * FROM trades WHERE ticket_number = ?', (ticket_number,))
        row = cursor.fetchone()
        
        conn.close()
        
        return dict(row) if row else None
    
    def set_bot_status(self, is_running: bool):
        """Update bot running status"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            UPDATE bot_status 
            SET is_running = ?,
                last_update = CURRENT_TIMESTAMP
            WHERE id = 1
        ''', (1 if is_running else 0,))
        
        conn.commit()
        conn.close()

    def heartbeat(self):
        """Update the last_update timestamp to show the bot is alive"""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute('UPDATE bot_status SET last_update = CURRENT_TIMESTAMP WHERE id = 1')
        conn.commit()
        conn.close()
    
    def get_bot_status(self) -> bool:
        """Check if bot is running"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        cursor.execute('SELECT is_running FROM bot_status WHERE id = 1')
        result = cursor.fetchone()
        
        conn.close()
        
        return bool(result[0]) if result else False

# Create global database instance
db = TradingDatabase()
