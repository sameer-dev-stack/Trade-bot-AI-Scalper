import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from datetime import datetime
import time
import MetaTrader5 as mt5
import config
from database import db
from indicators import TechnicalIndicators
from streamlit_autorefresh import st_autorefresh
import pytz
from groq import Groq
from lightweight_charts.widgets import StreamlitChart

# ==========================================
# PAGE CONFIG (MUST BE FIRST)
# ==========================================
st.set_page_config(
    page_title="AI Scalp Master - Live Control",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded"
)

# ==========================================
# REFRESH LOGIC (PAUSABLE)
# ==========================================
if "chat_active" not in st.session_state:
    st.session_state.chat_active = False

# Auto-refresh every 5 seconds, ONLY if not chatting
if not st.session_state.chat_active:
    st_autorefresh(interval=5000, key="datarefresh")

# Custom CSS for Premium Look
st.markdown("""
<style>
    .main { background-color: #0e1117; }
    .stMetric { background-color: #1a1c24; padding: 20px; border-radius: 12px; border: 1px solid #2d2e3a; }
    .status-card { background-color: #1a1c24; padding: 25px; border-radius: 15px; border-left: 5px solid #4CAF50; margin-bottom: 20px; }
    .strategy-card { background-color: #1e2130; padding: 20px; border-radius: 12px; margin-bottom: 10px; border: 1px solid #3b3d4b; }
    .ai-bubble { background: linear-gradient(135deg, #1e3a8a 0%, #1e1b4b 100%); padding: 20px; border-radius: 15px; color: white; border: 1px solid #312e81; box-shadow: 0 4px 15px rgba(0,0,0,0.3); }
    h1, h2, h3 { color: #ffffff !important; font-family: 'Inter', sans-serif; }
    .stButton>button { width: 100%; border-radius: 8px; font-weight: bold; height: 45px; transition: all 0.3s; }
    .stButton>button:hover { transform: translateY(-2px); box-shadow: 0 5px 15px rgba(0,0,0,0.4); }
    .heartbeat { color: #4df04d; font-size: 0.8rem; font-weight: bold; }
    .timer-box { background: #1a1c24; padding: 10px 20px; border-radius: 10px; border: 1px solid #2d2e3a; color: #00ff88; font-family: monospace; font-size: 1.2rem; display: inline-block; }
    .chat-container { height: 400px; overflow-y: auto; padding: 10px; background: #1a1c24; border-radius: 10px; border: 1px solid #2d2e3a; }
</style>
""", unsafe_allow_html=True)

# ==========================================
# HELPER FUNCTIONS
# ==========================================
def to_local_time(utc_dt):
    """Convert UTC datetime to Dhaka timezone"""
    if utc_dt is None: return None
    if isinstance(utc_dt, str):
        utc_dt = datetime.strptime(utc_dt, '%Y-%m-%d %H:%M:%S')
    
    local_tz = pytz.timezone(config.TIMEZONE)
    utc_dt = pytz.utc.localize(utc_dt)
    return utc_dt.astimezone(local_tz)

def get_mt5_status():
    """Get MT5 connection and account status"""
    try:
        if not mt5.initialize():
            return {"connected": False, "error": "MT5 Not Started"}
        
        acc = mt5.account_info()
        if acc is None:
            return {"connected": False, "error": "MT5 Account Not Logged In"}
            
        return {
            "connected": True,
            "login": acc.login,
            "server": acc.server,
            "balance": acc.balance,
            "equity": acc.equity,
            "leverage": f"1:{acc.leverage}",
            "profit": acc.profit
        }
    except Exception as e:
        return {"connected": False, "error": str(e)}

def render_lightweight_chart(symbol, timeframe='M5'):
    """Create a high-fidelity TradingView chart using lightweight-charts-python"""
    try:
        timeframe_map = {
            'M5': mt5.TIMEFRAME_M5,
            'M15': mt5.TIMEFRAME_M15,
            'H1': mt5.TIMEFRAME_H1,
        }
        tf = timeframe_map.get(timeframe, mt5.TIMEFRAME_M5)
        
        rates = mt5.copy_rates_from_pos(symbol, tf, 0, 150)
        if rates is None or len(rates) == 0:
            st.warning("⚠️ No data from MT5. Connecting...")
            return
        
        df = pd.DataFrame(rates)
        df['time'] = pd.to_datetime(df['time'], unit='s')
        
        # Format for lightweight-charts: time | open | high | low | close | volume
        chart_df = df[['time', 'open', 'high', 'low', 'close', 'tick_volume']].copy()
        chart_df.columns = ['time', 'open', 'high', 'low', 'close', 'volume']
        
        # Initialize Chart
        chart = StreamlitChart(width=850, height=550)
        
        # Styling (TradingView Deep Slate Theme)
        chart.layout(background_color=config.TV_CHART_BG, text_color=config.TV_TEXT_COLOR, font_size=12)
        chart.candle_style(
            up_color=config.TV_UP_CANDLE, down_color=config.TV_DOWN_CANDLE,
            wick_up_color=config.TV_UP_CANDLE, wick_down_color=config.TV_DOWN_CANDLE,
            border_up_color=config.TV_UP_CANDLE, border_down_color=config.TV_DOWN_CANDLE
        )
        # Fix: use vert_enabled and horz_enabled, colors are part of layout or defaults
        chart.grid(vert_enabled=True, horz_enabled=True)
        
        # Indicators
        # 1. SMA 20
        sma_vals = TechnicalIndicators.calculate_sma(df['close'], config.SMA_PERIOD)
        sma_df = pd.DataFrame({'time': df['time'], 'SMA 20': sma_vals}).dropna()
        line = chart.create_line(name='SMA 20', color='#2962FF', width=1)
        line.set(sma_df)
        
        # 2. Bollinger Bands
        bb_upper, _, bb_lower = TechnicalIndicators.calculate_bollinger_bands(df['close'], config.BB_PERIOD, config.BB_STD)
        u_df = pd.DataFrame({'time': df['time'], 'BB Upper': bb_upper}).dropna()
        l_df = pd.DataFrame({'time': df['time'], 'BB Lower': bb_lower}).dropna()
        
        chart.create_line(name='BB Upper', color='rgba(173, 216, 230, 0.4)', width=1).set(u_df)
        chart.create_line(name='BB Lower', color='rgba(173, 216, 230, 0.4)', width=1).set(l_df)
        
        # 3. RSI Subchart (Native Pane)
        rsi_vals = TechnicalIndicators.calculate_rsi(df['close'], config.RSI_PERIOD)
        rsi_data = pd.DataFrame({'time': df['time'], 'RSI': rsi_vals}).dropna()
        
        rsi_chart = chart.create_subchart(width=850, height=150, sync=True)
        rsi_line = rsi_chart.create_line(name='RSI', color='#7E57C2', width=1.5)
        rsi_line.set(rsi_data)
        
        # Add RSI Levels (70/30) as horizontal lines
        rsi_chart.horizontal_line(70, color='rgba(239, 83, 80, 0.5)')
        rsi_chart.horizontal_line(30, color='rgba(38, 166, 154, 0.5)')

        # Load and set data
        chart.set(chart_df)
        chart.load() 
        
    except Exception as e:
        st.error(f"Chart Error: {e}")

def render_sidebar():
    """Render a simple, informative sidebar"""
    st.sidebar.image("https://cdn-icons-png.flaticon.com/512/2586/2586057.png", width=80)
    st.sidebar.title("🤖 AI Scalp Pro")
    
    # Heartbeat & Live Status
    stats = db.get_statistics()
    last_seen = stats.get('last_update')
    if last_seen:
        local_seen = to_local_time(last_seen)
        diff = (datetime.now(pytz.timezone(config.TIMEZONE)) - local_seen).total_seconds()
        if diff < 120:
            st.sidebar.markdown(f'<p class="heartbeat">💓 SYSTEM LIVE ({int(diff)}s ago)</p>', unsafe_allow_html=True)
        else:
            st.sidebar.markdown(f'<p style="color:#ff4444; font-size:0.8rem;">💤 SYSTEM ASLEEP ({int(diff/60)}m ago)</p>', unsafe_allow_html=True)

    st.sidebar.markdown("---")
    
    # Connection Status
    status = get_mt5_status()
    if status["connected"]:
        st.sidebar.success(f"🟢 **Account Ready**\n\n**ID:** {status['login']}\n\n**Server:** {status['server']}")
    else:
        st.sidebar.error(f"🔴 **MT5 Offline**\n\n{status['error']}")
    
    st.sidebar.markdown("---")
    
    # Bot Control
    bot_active = db.get_bot_status()
    if bot_active:
        st.sidebar.markdown('<div style="background-color:#1e3a1e; padding:15px; border-radius:10px; text-align:center; color:#4df04d; font-weight:bold;">🚀 AUTOPILOT ON</div>', unsafe_allow_html=True)
        if st.sidebar.button("🛑 STOP"):
            db.set_bot_status(False)
            st.rerun()
    else:
        st.sidebar.markdown('<div style="background-color:#3a1e1e; padding:15px; border-radius:10px; text-align:center; color:#f04d4d; font-weight:bold;">💤 OFF DUTY</div>', unsafe_allow_html=True)
        if st.sidebar.button("🚀 ACTIVATE"):
            db.set_bot_status(True)
            st.rerun()
            
    st.sidebar.markdown("---")
    st.sidebar.subheader("🎯 Scalp Targets")
    st.sidebar.info(f"Target: {config.TAKE_PROFIT_PIPS} pips\n\nStop: {config.STOP_LOSS_PIPS} pips\n\nCycle: {config.LOOP_INTERVAL_MINUTES} mins")

def main():
    render_sidebar()
    
    # Header & Timer
    t1, t2 = st.columns([2, 1])
    with t1:
        st.title("🤖 AI Scalp Master")
    
    with t2:
        # Improved Timer Logic (Using Asia/Dhaka for accurate display)
        last_analysis = db.get_latest_analysis(limit=1)
        if last_analysis:
            last_scan_utc = last_analysis[0]['timestamp']
            if isinstance(last_scan_utc, str):
                last_scan_utc = datetime.strptime(last_scan_utc, '%Y-%m-%d %H:%M:%S')
            
            # Use UTC for robust calculation
            elapsed = (datetime.utcnow() - last_scan_utc).total_seconds()
            wait_time = config.LOOP_INTERVAL_MINUTES * 60
            remaining = max(0, wait_time - elapsed)
            
            mins, secs = divmod(int(remaining), 60)
            st.markdown(f'<div class="timer-box">Next Scan: {mins:02d}:{secs:02d}</div>', unsafe_allow_html=True)
        else:
            st.markdown('<div class="timer-box">Starting Scan...</div>', unsafe_allow_html=True)

    # Top Metrics
    status = get_mt5_status()
    stats = db.get_statistics()
    
    m1, m2, m3, m4 = st.columns(4)
    if status["connected"]:
        m1.metric("Live Balance", f"${status['balance']:,.2f}")
        m2.metric("Today's Profit", f"${status['profit']:,.2f}", delta=f"${stats['total_profit']:.2f}")
    else:
        m1.metric("Live Balance", "$0.00")
        m2.metric("Today's Profit", "$0.00")
        
    m3.metric("Scalp Win Rate", f"{stats['win_rate']:.1f}%")
    m4.metric("Total Scalps", stats['total_trades'])
    
    st.markdown("---")
    
    # Main Tabs
    tab_market, tab_chat = st.tabs(["📊 Market Data", "💬 AI Assistant"])

    with tab_market:
        col_chart, col_ai = st.columns([2, 1])
        
        with col_chart:
            st.subheader("📊 Market View")
            selected_symbol = st.selectbox("Switch Symbol", config.SYMBOLS)
            render_lightweight_chart(selected_symbol, config.TIMEFRAME)

        with col_ai:
            st.subheader("🧠 Latest AI Decision")
            last_analysis = db.get_latest_analysis(limit=1)
            
            if last_analysis:
                last = last_analysis[0]
                action_color = "#00ff88" if last['action'] == "BUY" else "#ff4444" if last['action'] == "SELL" else "#aaaaaa"
                local_time = to_local_time(last['timestamp']).strftime('%I:%M:%S %p')
                # Extra safety: strip meta-commentary at display level
                display_reason = last['reason']
                if "THE USER WANTS" in display_reason.upper():
                    display_reason = display_reason.split('.')[-1].strip() if '.' in display_reason else display_reason
                
                st.markdown(f"""
                <div class="ai-bubble">
                    <h3 style="color:{action_color}; margin-top:0;">{last['action']} Decision</h3>
                    <p><b>Symbol:</b> {last['symbol']}</p>
                    <p><b>Time (Dhaka):</b> {local_time}</p>
                    <p><b>Price Checked:</b> {last['price']:.5f}</p>
                    <hr style="border:0.5px solid #2d2e3a">
                    <p><b>AI Reasoning:</b><br>{display_reason}</p>
                </div>
                """, unsafe_allow_html=True)
            else:
                st.info("🤖 AI is currently watching the market for the best setup...")

            st.markdown("\n")
            st.subheader("📜 Recent Scalps")
            history = db.get_all_trades(limit=5)
            if history:
                for h in history:
                    color = "#00ff88" if h['profit'] > 0 else "#ff4444" if h['profit'] < 0 else "#aaaaaa"
                    local_h_time = to_local_time(h['timestamp']).strftime('%I:%M %p')
                    with st.expander(f"{local_h_time} | {h['symbol']} | {h['action']} | ${h['profit']:.2f}"):
                        st.write(f"**Entry:** {h['entry_price']:.5f}")
                        st.write(f"**AI Reason:** {h['reason']}")
            else:
                st.write("No trades yet. Autopilot is ready to hunt!")

    with tab_chat:
        st.subheader("💬 Chat with AI Assistant")
        col_chat_header, col_chat_reset = st.columns([4, 1])
        with col_chat_header:
            st.info("Ask me anything about the market. (Live stats paused while chatting)")
        with col_chat_reset:
            if st.button("🔄 New Chat"):
                st.session_state.messages = []
                st.session_state.chat_active = False
                st.rerun()

        # Groq Client for Chat
        groq_client = Groq(api_key=config.GROQ_API_KEY)
        
        if "messages" not in st.session_state:
            st.session_state.messages = []

        # Display history
        for message in st.session_state.messages:
            with st.chat_message(message["role"]):
                st.markdown(message["content"])

        # React to user input
        if prompt := st.chat_input("How is my account performing?"):
            # Mark chat as active to PAUSE REFRESH
            st.session_state.chat_active = True
            st.session_state.messages.append({"role": "user", "content": prompt})
            st.rerun()

        # If we have a user message but no assistant response yet
        if st.session_state.messages and st.session_state.messages[-1]["role"] == "user":
            with st.chat_message("assistant"):
                with st.status("🤖 Bot is analyzing your request...", expanded=True) as status_box:
                    try:
                        # Prepare Context
                        latest_a = db.get_latest_analysis(limit=1)
                        latest_t = db.get_all_trades(limit=3)
                        acc = get_mt5_status()
                        
                        system_context = f"""
                        You are 'AI Scalp Pro Assistant'. Help user monitor their bot.
                        - Balance: ${acc['balance'] if acc['connected'] else 0:,.2f}
                        - Win Rate: {stats['win_rate']:.1f}%
                        - Latest Trade: {latest_t[0]['symbol'] if latest_t else 'None'}
                        """

                        response = groq_client.chat.completions.create(
                            model=config.GROQ_MODEL,
                            messages=[
                                {"role": "system", "content": system_context},
                                *st.session_state.messages
                            ],
                            temperature=0.7,
                        )
                        full_response = response.choices[0].message.content
                        
                        # Clean response
                        import re
                        full_response = re.sub(r'<[^>]+>.*?</[^>]+>', '', full_response, flags=re.DOTALL)
                        full_response = re.sub(r'<[^>]+>', '', full_response).strip()

                        st.markdown(full_response)
                        st.session_state.messages.append({"role": "assistant", "content": full_response})
                        status_box.update(label="✅ Ready", state="complete")
                    except Exception as e:
                        st.error(f"Chat error: {e}")
                        status_box.update(label="❌ Failed", state="error")

        # Option to resume refresh
        if st.session_state.chat_active:
            if st.button("📊 Resume Live Stats Refresh"):
                st.session_state.chat_active = False
                st.rerun()


if __name__ == "__main__":
    main()
