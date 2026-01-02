"""
Technical Indicators Module
Calculates RSI, SMA, and Bollinger Bands using pandas and numpy
"""

import pandas as pd
import numpy as np
from typing import Dict, Optional
import config

class TechnicalIndicators:
    """Calculate technical indicators for trading analysis"""
    
    @staticmethod
    def calculate_rsi(series: pd.Series, period: int = 14) -> pd.Series:
        """
        Calculate RSI (Relative Strength Index)
        """
        delta = series.diff()
        gain = (delta.where(delta > 0, 0)).rolling(window=period).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=period).mean()
        rs = gain / loss
        rsi = 100 - (100 / (1 + rs))
        return rsi
    
    @staticmethod
    def calculate_sma(series: pd.Series, period: int = 20) -> pd.Series:
        """
        Calculate SMA (Simple Moving Average)
        """
        return series.rolling(window=period).mean()
    
    @staticmethod
    def calculate_bollinger_bands(series: pd.Series, period: int = 20, std_dev: int = 2):
        """
        Calculate Bollinger Bands
        Returns: upper, middle, lower bands
        """
        middle = series.rolling(window=period).mean()
        std = series.rolling(window=period).std()
        upper = middle + (std * std_dev)
        lower = middle - (std * std_dev)
        return upper, middle, lower
    
    @staticmethod
    def calculate_indicators(df: pd.DataFrame) -> Dict[str, float]:
        """
        Calculate all technical indicators from OHLCV data
        
        Args:
            df: DataFrame with columns ['time', 'open', 'high', 'low', 'close', 'volume']
        
        Returns:
            Dictionary with indicator values
        """
        try:
            if df is None or len(df) < max(config.RSI_PERIOD, config.SMA_PERIOD, config.BB_PERIOD):
                return None
            
            # Ensure we have the close price column
            if 'close' not in df.columns:
                return None
            
            # Calculate RSI
            rsi = TechnicalIndicators.calculate_rsi(df['close'], config.RSI_PERIOD)
            current_rsi = rsi.iloc[-1] if not rsi.empty else None
            
            # Calculate SMA
            sma = TechnicalIndicators.calculate_sma(df['close'], config.SMA_PERIOD)
            current_sma = sma.iloc[-1] if not sma.empty else None
            
            # Calculate Bollinger Bands
            bb_upper, bb_middle, bb_lower = TechnicalIndicators.calculate_bollinger_bands(
                df['close'], config.BB_PERIOD, config.BB_STD
            )
            
            bb_upper_val = bb_upper.iloc[-1] if not bb_upper.empty else None
            bb_middle_val = bb_middle.iloc[-1] if not bb_middle.empty else None
            bb_lower_val = bb_lower.iloc[-1] if not bb_lower.empty else None
            
            # Get current price
            current_price = df['close'].iloc[-1]
            
            indicators = {
                'price': float(current_price) if current_price is not None else None,
                'rsi': float(current_rsi) if current_rsi is not None and not np.isnan(current_rsi) else None,
                'sma': float(current_sma) if current_sma is not None and not np.isnan(current_sma) else None,
                'bb_upper': float(bb_upper_val) if bb_upper_val is not None and not np.isnan(bb_upper_val) else None,
                'bb_middle': float(bb_middle_val) if bb_middle_val is not None and not np.isnan(bb_middle_val) else None,
                'bb_lower': float(bb_lower_val) if bb_lower_val is not None and not np.isnan(bb_lower_val) else None,
            }
            
            # Validate all indicators are present
            if any(v is None for v in indicators.values()):
                return None
            
            return indicators
            
        except Exception as e:
            print(f"Error calculating indicators: {e}")
            return None
    
    @staticmethod
    def get_signal_strength(indicators: Dict[str, float]) -> str:
        """
        Determine signal strength based on technical indicators
        
        Returns:
            'STRONG', 'MODERATE', or 'WEAK'
        """
        if not indicators:
            return 'WEAK'
        
        strength_score = 0
        
        # RSI signals
        rsi = indicators['rsi']
        if rsi < 30:  # Oversold
            strength_score += 2
        elif rsi > 70:  # Overbought
            strength_score += 2
        elif 30 <= rsi <= 40 or 60 <= rsi <= 70:
            strength_score += 1
        
        # Price vs SMA
        price = indicators['price']
        sma = indicators['sma']
        price_sma_diff = abs((price - sma) / sma) * 100
        
        if price_sma_diff > 1.0:  # More than 1% difference
            strength_score += 2
        elif price_sma_diff > 0.5:
            strength_score += 1
        
        # Bollinger Bands
        bb_upper = indicators['bb_upper']
        bb_lower = indicators['bb_lower']
        bb_middle = indicators['bb_middle']
        
        # Price near bands
        bb_range = bb_upper - bb_lower
        if bb_range > 0:
            upper_distance = abs(price - bb_upper) / bb_range
            lower_distance = abs(price - bb_lower) / bb_range
            
            if upper_distance < 0.1 or lower_distance < 0.1:  # Within 10% of band
                strength_score += 2
            elif upper_distance < 0.2 or lower_distance < 0.2:
                strength_score += 1
        
        # Determine strength
        if strength_score >= 4:
            return 'STRONG'
        elif strength_score >= 2:
            return 'MODERATE'
        else:
            return 'WEAK'
    
    @staticmethod
    def format_for_display(indicators: Dict[str, float]) -> str:
        """Format indicators for console display"""
        if not indicators:
            return "No indicators available"
        
        return f"""
        Price: {indicators['price']:.5f}
        RSI(14): {indicators['rsi']:.2f}
        SMA(20): {indicators['sma']:.5f}
        BB Upper: {indicators['bb_upper']:.5f}
        BB Middle: {indicators['bb_middle']:.5f}
        BB Lower: {indicators['bb_lower']:.5f}
        """
