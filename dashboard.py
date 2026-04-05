"""
dashboard.py
Streamlit dashboard — run with: streamlit run dashboard.py
Shows live balance, equity curve, trade history, win rate, open positions.
"""

import json
import os
import streamlit as st
import pandas as pd
import signal_logger
import plotly.graph_objects as go
from datetime import datetime
import paper_trading
import institutional_signals
from config import PAPER_TRADING, STARTING_BALANCE

st.set_page_config(
    page_title="AI Trading Bot",
    page_icon="🤖",
    layout="wide",
)

# Auto-refresh every 60 seconds
st.markdown(
    '<meta http-equiv="refresh" content="60">',
    unsafe_allow_html=True,
)


def load_data():
    state  = paper_trading.load_state()
    port   = paper_trading.get_portfolio(state)
    trades = paper_trading.load_trades()
    return state, port, trades


state, portfolio, trades = load_data()
mode  = "📄 PAPER" if PAPER_TRADING else "💰 LIVE"
total = state.get("total_trades", 0)
wins  = state.get("winning_trades", 0)
wr    = (wins / total * 100) if total > 0 else 0

# ── Header ────────────────────────────────────────────────
st.title(f"🤖 AI Trading Bot Dashboard — {mode}")
st.caption(f"Last refreshed: {datetime.now().strftime('%H:%M:%S')}  |  Auto-refresh every 60s")

# ── KPI Cards ─────────────────────────────────────────────
c1, c2, c3, c4, c5 = st.columns(5)

c1.metric(
    "Balance",
    f"₹{portfolio['balance']:.2f}",
    f"₹{portfolio['total_pnl']:+.2f}",
)
c2.metric(
    "Total Return",
    f"{portfolio['total_pnl_pct']:+.1f}%",
    delta_color="normal",
)
c3.metric(
    "Today's P&L",
    f"₹{portfolio['daily_pnl']:+.2f}",
    f"{portfolio['daily_pnl_pct']:+.1f}%",
)
c4.metric(
    "Win Rate",
    f"{wr:.0f}%",
    f"{wins}/{total} trades",
)
c5.metric(
    "Open Positions",
    portfolio["open_positions"],
)

st.divider()

# ── Equity Curve ──────────────────────────────────────────
if trades:
    df = pd.DataFrame(trades)
    df["closed_at"] = pd.to_datetime(df["closed_at"])
    df = df.sort_values("closed_at")
    df["cumulative_pnl"] = df["pnl_inr"].cumsum()
    df["equity"] = STARTING_BALANCE + df["cumulative_pnl"]

    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x    = df["closed_at"],
        y    = df["equity"],
        mode = "lines+markers",
        name = "Portfolio Value",
        line = dict(color="#00ff88", width=2),
        fill = "tozeroy",
        fillcolor = "rgba(0,255,136,0.08)",
    ))
    fig.add_hline(
        y          = STARTING_BALANCE,
        line_dash  = "dash",
        line_color = "gray",
        annotation_text = f"Start ₹{STARTING_BALANCE}",
    )
    fig.update_layout(
        title      = "Equity Curve",
        xaxis_title= "Date",
        yaxis_title= "Portfolio Value (₹)",
        template   = "plotly_dark",
        height     = 350,
    )
    st.plotly_chart(fig, use_container_width=True)
else:
    st.info("No closed trades yet — equity curve will appear after first trade closes.")

# ── Open Positions ────────────────────────────────────────
st.subheader("Open Positions")
if state["open_positions"]:
    rows = []
    for sym, pos in state["open_positions"].items():
        rows.append({
            "Symbol":      pos["symbol"],
            "Action":      pos["action"],
            "Entry":       pos["entry_price"],
            "Size (₹)":    pos["size_inr"],
            "Stop Loss":   pos["stop_loss"],
            "Take Profit": pos["take_profit"],
            "Confidence":  f"{pos['confidence']}%",
            "Opened":      pos["opened_at"][:16],
            "Reason":      pos["reason"],
        })
    st.dataframe(pd.DataFrame(rows), use_container_width=True)
else:
    st.caption("No open positions right now.")

# ── Trade History ─────────────────────────────────────────
st.subheader("Trade History")
if trades:
    df_show = pd.DataFrame(trades)[[
        "symbol", "action", "entry_price", "exit_price",
        "pnl_inr", "pnl_pct", "close_reason", "closed_at",
    ]].copy()
    df_show.columns = [
        "Symbol", "Action", "Entry", "Exit",
        "P&L (₹)", "P&L %", "Close Reason", "Closed At",
    ]
    df_show["Closed At"] = pd.to_datetime(df_show["Closed At"]).dt.strftime("%d %b %H:%M")

    def colour_pnl(val):
        color = "green" if val > 0 else "red"
        return f"color: {color}"

    st.dataframe(
        df_show.style.applymap(colour_pnl, subset=["P&L (₹)", "P&L %"]),
        use_container_width=True,
        height=400,
    )
else:
    st.caption("No closed trades yet.")

# ── Win/Loss Chart ────────────────────────────────────────
if trades:
    wins_count   = sum(1 for t in trades if t["pnl_inr"] > 0)
    losses_count = len(trades) - wins_count

    fig2 = go.Figure(go.Pie(
        labels = ["Wins", "Losses"],
        values = [wins_count, losses_count],
        hole   = 0.4,
        marker = dict(colors=["#00ff88", "#ff4444"]),
    ))
    fig2.update_layout(
        title    = "Win / Loss Ratio",
        template = "plotly_dark",
        height   = 300,
    )

    col1, col2 = st.columns([1, 2])
    with col1:
        st.plotly_chart(fig2, use_container_width=True)
    with col2:
        if trades:
            winning = [t["pnl_inr"] for t in trades if t["pnl_inr"] > 0]
            losing  = [t["pnl_inr"] for t in trades if t["pnl_inr"] <= 0]
            avg_win  = sum(winning) / len(winning) if winning else 0
            avg_loss = abs(sum(losing) / len(losing)) if losing else 0
            pf       = (avg_win * wins_count) / (avg_loss * losses_count) if losses_count > 0 and avg_loss > 0 else 0

            st.markdown("### Performance Metrics")
            st.markdown(f"- **Profit Factor:** `{pf:.2f}` *(need > 1.3 for live trading)*")
            st.markdown(f"- **Avg Win:** `₹{avg_win:.2f}`")
            st.markdown(f"- **Avg Loss:** `₹{avg_loss:.2f}`")
            st.markdown(f"- **Win Rate:** `{wr:.1f}%` *(need > 52% for live trading)*")

            if pf > 1.3 and wr > 52 and total >= 20:
                st.success("✅ System meets minimum criteria for live trading deployment!")
            elif total < 20:
                st.info(f"📊 Need {20 - total} more trades to evaluate system (have {total}/20)")
            else:
                st.warning("⚠️ System not yet ready for live trading. Keep paper trading.")

st.divider()

# ── Institutional Signals Panel ───────────────────────────
st.subheader("🏦 Institutional Signal Layer — Live Composite Score")

with st.spinner("Fetching live institutional signals..."):
    try:
        inst = institutional_signals.get_composite_score("BTCUSDT")
        comp_score = inst["composite_score"]
        verdict    = inst["verdict"]
        sigs       = inst["signals"]

        # Score gauge using a horizontal progress bar + color
        score_pct = comp_score / 10
        if comp_score >= 8:
            bar_color = "green"
        elif comp_score >= 6:
            bar_color = "orange"
        else:
            bar_color = "red"

        st.markdown(
            f"<h2 style='text-align:center; color:{bar_color};'>"
            f"Composite Score: {comp_score}/10 &nbsp;|&nbsp; {verdict}"
            f"</h2>",
            unsafe_allow_html=True,
        )
        st.progress(score_pct)

        # Five signal cards
        ic1, ic2, ic3, ic4, ic5 = st.columns(5)

        def sig_color(signal_str):
            s = signal_str.upper()
            if any(x in s for x in ["BULL", "BUY", "NEUTRAL", "ETH_ROTATION", "ALT_SEASON"]):
                return "normal"
            return "inverse"

        ic1.metric(
            "Funding Rate",
            sigs["funding"]["signal"],
            f"{sigs['funding']['funding_rate']:+.4f}%/8h",
            delta_color=sig_color(sigs["funding"]["signal"]),
        )
        ic2.metric(
            "Fear & Greed",
            f"{sigs['fear_greed']['score_value']}/100",
            sigs["fear_greed"]["signal"],
            delta_color=sig_color(sigs["fear_greed"]["signal"]),
        )
        ic3.metric(
            "BTC Dominance",
            f"{sigs['dominance']['btc_dominance']}%",
            sigs["dominance"]["phase"],
        )
        ic4.metric(
            "Macro (DXY/VIX)",
            sigs["macro"]["signal"],
            f"VIX {sigs['macro']['vix']} | DXY RSI {sigs['macro']['dxy_rsi']}",
            delta_color=sig_color(sigs["macro"]["signal"]),
        )
        ic5.metric(
            "Options Max Pain",
            sigs["options"]["signal"],
            f"{sigs['options'].get('distance_pct', 0):+.1f}% from max pain",
            delta_color=sig_color(sigs["options"]["signal"]),
        )

        # Score breakdown bar chart
        breakdown_labels = ["Funding", "Fear&Greed", "BTC.D", "Macro", "Options"]
        breakdown_scores = [
            sigs["funding"]["score"],
            sigs["fear_greed"]["score"],
            sigs["dominance"]["score"],
            sigs["macro"]["score"],
            sigs["options"]["score"],
        ]
        colors = ["#00ff88" if s == 2 else "#ffaa00" if s == 1 else "#ff4444" for s in breakdown_scores]

        fig_inst = go.Figure(go.Bar(
            x=breakdown_labels,
            y=breakdown_scores,
            marker_color=colors,
            text=[f"{s}/2" for s in breakdown_scores],
            textposition="outside",
        ))
        fig_inst.update_layout(
            title="Signal Breakdown (each max 2 points)",
            yaxis=dict(range=[0, 2.5], dtick=1),
            template="plotly_dark",
            height=280,
        )
        st.plotly_chart(fig_inst, use_container_width=True)

        if comp_score >= 6:
            st.success(f"✅ Institutional gate OPEN — bot will consider trades this cycle")
        else:
            st.error(f"🚫 Institutional gate CLOSED — bot will skip all trades this cycle (score {comp_score}/10 < 6)")

    except Exception as e:
        st.warning(f"Could not fetch institutional signals: {e}")

st.divider()

# ── Failure Analysis (CARL-style learning panel) ──────────
st.subheader("🧠 Failure Analysis — What the Bot is Learning")

sig_count  = signal_logger.get_signal_count()
fail_count = signal_logger.get_failure_count()

col_a, col_b = st.columns(2)
col_a.metric("Signals Logged", sig_count, help="Every cycle logged for pattern analysis")
col_b.metric("Stop-Loss Hits", fail_count, help="Trades that failed — mined for patterns")

if fail_count > 0:
    analysis = signal_logger.analyse_failures()
    st.error(f"**Pattern Insight:** {analysis['insight']}")

    fc1, fc2, fc3, fc4 = st.columns(4)
    fc1.metric("Avg RSI at Failure",        analysis["avg_rsi_at_failure"])
    fc2.metric("Avg Volume at Failure",     f"{analysis['avg_volume_at_failure']}x")
    fc3.metric("Avg Confidence at Failure", f"{analysis['avg_confidence_at_failure']}%")
    fc4.metric("Failures in Downtrend",     analysis["failures_in_downtrend"])

    if analysis.get("failure_reasons"):
        st.markdown("**Last 5 failure reasons:**")
        for r in analysis["failure_reasons"]:
            st.markdown(f"- {r}")
elif sig_count > 0:
    st.success(f"✅ {sig_count} signals logged, 0 stop-loss hits so far. System learning...")
else:
    st.info("Bot hasn't run a cycle yet. Start bot.py to begin data collection.")
