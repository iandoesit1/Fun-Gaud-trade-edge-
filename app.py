import datetime as dt

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

import database as db
import parser as csvparser
import analytics as an

# ============================================================================
# PAGE CONFIG + DESIGN TOKENS
# ============================================================================
st.set_page_config(page_title="Gaüd Trade Edge", page_icon="📈", layout="wide")

# Colors have a purpose: PROFIT/LOSS are reserved for performance meaning,
# PRIMARY (violet) is the brand/navigation color, ORANGE is streaks &
# momentum, PINK is used sparingly for celebration moments.
BG = "#FAF8F5"
CARD = "#FFFFFF"
BORDER = "#EFEAF9"
TEXT = "#221F33"
TEXT_MUTED = "#6B7280"
PRIMARY = "#7C5CFC"
PRIMARY_SOFT = "rgba(124,92,252,0.10)"
BLUE = "#4C8DFF"
PROFIT = "#1AAE6F"
PROFIT_SOFT = "rgba(26,174,111,0.10)"
LOSS = "#F0475A"
LOSS_SOFT = "rgba(240,71,90,0.10)"
ORANGE = "#FF9F45"
ORANGE_SOFT = "rgba(255,159,69,0.12)"
PINK = "#F45BA0"

st.markdown(f"""
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=IBM+Plex+Mono:wght@500;600;700&display=swap" rel="stylesheet">
<style>
html, body, [class*="css"] {{ font-family: 'Inter', sans-serif; color: {TEXT}; }}
div.block-container {{ padding-top: 1.5rem; padding-bottom: 3rem; max-width: 1180px; }}
[data-testid="stAppViewContainer"] {{ background-color: {BG}; }}
[data-testid="stSidebar"] {{ background-color: {CARD}; border-right: 1px solid {BORDER}; }}

/* ---- numbers get a mono, premium-fintech treatment ---- */
[data-testid="stMetricValue"] {{ font-family: 'IBM Plex Mono', monospace; font-weight: 700; }}
[data-testid="stMetricLabel"] {{ color: {TEXT_MUTED}; font-size: 0.82rem; }}

/* ---- card containers ---- */
div[data-testid="stVerticalBlockBorderWrapper"] {{
    border-radius: 18px !important;
    border: 1px solid {BORDER} !important;
    box-shadow: 0 2px 14px rgba(34,31,51,0.05);
    background-color: {CARD};
}}

/* ---- buttons ---- */
.stButton > button {{
    border-radius: 12px;
    font-weight: 600;
    border: 1px solid {BORDER};
}}
.stButton > button[kind="primary"] {{
    background-color: {PRIMARY};
    border-color: {PRIMARY};
    box-shadow: 0 4px 14px rgba(124,92,252,0.28);
}}
.stButton > button[kind="primary"]:hover {{ background-color: #6A48EE; }}

/* ---- segmented nav ---- */
div[data-testid="stSegmentedControl"] button {{ font-weight: 600; border-radius: 12px !important; }}

/* ---- progress bar: purple -> orange gradient fill ---- */
.stProgress > div > div > div > div {{
    background-image: linear-gradient(90deg, {PRIMARY}, {ORANGE});
    border-radius: 999px;
}}
.stProgress > div > div > div {{ background-color: {PRIMARY_SOFT}; border-radius: 999px; }}

/* ---- headline metric card ---- */
.gaud-headline {{
    background: {CARD}; border: 1px solid {BORDER}; border-radius: 18px;
    padding: 1.1rem 1.3rem; box-shadow: 0 2px 14px rgba(34,31,51,0.05);
    height: 100%;
}}
.gaud-headline .icon {{ font-size: 1.3rem; }}
.gaud-headline .label {{ color: {TEXT_MUTED}; font-size: 0.85rem; font-weight: 600; margin-top: 0.35rem; }}
.gaud-headline .value {{
    font-family: 'IBM Plex Mono', monospace; font-size: 1.9rem; font-weight: 700; line-height: 1.15;
}}

/* ---- pill badges (milestones) ---- */
.gaud-pill {{
    display: inline-flex; align-items: center; gap: 0.4rem;
    padding: 0.4rem 0.9rem; border-radius: 999px; font-size: 0.85rem; font-weight: 600;
    margin: 0.2rem 0.35rem 0.2rem 0; white-space: nowrap;
}}

/* ---- section eyebrow ---- */
.gaud-eyebrow {{ color: {TEXT_MUTED}; font-size: 0.85rem; margin-bottom: -0.3rem; }}

@media (max-width: 640px) {{
    .gaud-headline .value {{ font-size: 1.5rem; }}
    div.block-container {{ padding-left: 0.8rem; padding-right: 0.8rem; }}
}}
</style>
""", unsafe_allow_html=True)

db.init_db()

# ============================================================================
# FORMATTING + CHART HELPERS
# ============================================================================

def money(v) -> str:
    if v is None or pd.isna(v):
        return "n/a"
    sign = "-" if v < 0 else "+" if v > 0 else ""
    return f"{sign}${abs(v):,.2f}"


def pct(v) -> str:
    if v is None or pd.isna(v):
        return "n/a"
    return f"{v:.1%}"


def pf_str(v) -> str:
    return "∞" if v == float("inf") else f"{v:.2f}"


def pnl_color(v) -> str:
    return PROFIT if v >= 0 else LOSS


def style_chart(fig, title=None, height=340):
    fig.update_layout(
        template="plotly_white",
        height=height,
        margin=dict(l=10, r=10, t=45 if title else 10, b=10),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Inter, sans-serif", size=12, color=TEXT),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
    )
    if title:
        fig.update_layout(title=dict(text=title, font=dict(size=15, color=TEXT)))
    return fig


def pnl_bar(data, x, title, hover_data=None):
    fig = px.bar(
        data, x=x, y="pnl", hover_data=hover_data,
        color=data.pnl.gt(0).map({True: "Profit", False: "Loss"}),
        color_discrete_map={"Profit": PROFIT, "Loss": LOSS},
    )
    fig.update_layout(showlegend=False)
    return style_chart(fig, title)


def headline_cards(items):
    """items: list of (icon, label, value, color). The 4 big dashboard cards."""
    cols = st.columns(len(items))
    for c, (icon, label, value, color) in zip(cols, items):
        with c:
            st.markdown(f"""
            <div class="gaud-headline">
                <div class="icon">{icon}</div>
                <div class="label">{label}</div>
                <div class="value" style="color:{color};">{value}</div>
            </div>
            """, unsafe_allow_html=True)


def metric_row(items, cols_per_row=3):
    """items: list of (label, value_str, color_or_None). Compact bordered cards
    reused across Performance / Detailed Analytics / Protect My Account."""
    cols = st.columns(cols_per_row)
    for i, (label, value, color) in enumerate(items):
        with cols[i % cols_per_row]:
            with st.container(border=True):
                st.markdown(f'<div class="gaud-eyebrow">{label}</div>', unsafe_allow_html=True)
                color_style = f"color:{color};" if color else ""
                st.markdown(f'<div style="font-family:\'IBM Plex Mono\',monospace;font-size:1.3rem;'
                            f'font-weight:700;{color_style}">{value}</div>', unsafe_allow_html=True)


def pill(icon, text, bg, fg):
    return (f'<span class="gaud-pill" style="background:{bg};color:{fg};">'
            f'{icon} {text}</span>')


def goto(key: str):
    st.session_state["nav_widget"] = NAV_LABELS[key]
    st.rerun()


# ============================================================================
# NAVIGATION MAP
# ============================================================================
NAV_ORDER = ["Dashboard", "Import", "Journal", "Performance", "Analytics", "Risk", "Data"]
NAV_LABELS = {
    "Dashboard": "🏠 Dashboard",
    "Import": "📥 Import Trades",
    "Journal": "📓 Trading Journal",
    "Performance": "📊 Performance",
    "Analytics": "🔬 Detailed Analytics",
    "Risk": "🛡️ Protect My Account",
    "Data": "⚙️ Data",
}
LABEL_TO_KEY = {v: k for k, v in NAV_LABELS.items()}

# ============================================================================
# HEADER
# ============================================================================
hour = dt.datetime.now().hour
greeting = "Good morning" if hour < 12 else "Good afternoon" if hour < 18 else "Good evening"
st.markdown(f"# 📈 Gaüd Trade Edge")
st.markdown(f'<div style="color:{TEXT_MUTED};margin-top:-0.5rem;">Personal Trading Intelligence</div>',
            unsafe_allow_html=True)

# ============================================================================
# SHARED IMPORT UI (used by both the sidebar and the dedicated Import page,
# so the import logic itself is never duplicated — just the UI shell)
# ============================================================================

def render_importer(compact: bool = True):
    if not compact:
        st.write("Upload any/all of the 5 export files your platform gives you — "
                 "positions, working orders, order history, balance history, activity "
                 "log. Each file is identified automatically by its header, so the "
                 "order you upload them in doesn't matter.")
    uploaded = st.file_uploader("Upload export CSV file(s)", type=["csv"],
                                 accept_multiple_files=True, key=f"uploader_{compact}")
    if uploaded:
        if st.button("📥 Upload My Trades", type="primary", use_container_width=not compact,
                      key=f"import_btn_{compact}"):
            files = [(f.name, f.getvalue()) for f in uploaded]
            parsed = csvparser.parse_uploaded_files(files)
            result = db.save_import(parsed)
            st.success(
                f"🎉 Added {result['added_trades']} new closed trades "
                f"({result['duplicate_trades']} already imported), "
                f"{result['added_executions']} new executions "
                f"({result['duplicate_executions']} already imported)."
            )
            if result["unknown_files"]:
                st.warning(f"{len(result['unknown_files'])} file(s) had an unrecognized format and were skipped.")
            st.rerun()


# ============================================================================
# SIDEBAR — Import + Filters
# ============================================================================
with st.sidebar:
    st.subheader("📥 Upload My Trades")
    render_importer(compact=True)

    st.divider()
    st.subheader("🔎 Filters")

    df_all = db.load_trades()
    has_data = not df_all.empty
    df = df_all.copy()
    symbol = direction = strategy = setup = "All"
    date_range = None

    if has_data:
        min_d, max_d = df.trade_time.min().date(), df.trade_time.max().date()

        with st.expander("Adjust filters", expanded=False):
            preset = st.segmented_control(
                "Period", ["Today", "This Week", "This Month", "All Time", "Custom"],
                default="All Time", key="period_preset"
            )
            today = dt.date.today()
            if preset == "Today":
                date_range = (today, today)
            elif preset == "This Week":
                date_range = (today - dt.timedelta(days=today.weekday()), today)
            elif preset == "This Month":
                date_range = (today.replace(day=1), today)
            elif preset == "Custom":
                date_range = st.date_input("Date range", value=(min_d, max_d),
                                            min_value=min_d, max_value=max_d)
            else:  # All Time
                date_range = (min_d, max_d)

            symbols = ["All"] + sorted(df["symbol"].dropna().unique().tolist())
            symbol = st.selectbox("Instrument", symbols)
            directions = ["All"] + sorted(df["direction"].dropna().str.title().unique().tolist())
            direction = st.selectbox("Direction", directions)
            strategies = ["All"] + sorted([x for x in df["strategy"].dropna().unique() if x])
            strategy = st.selectbox("Strategy", strategies)
            setups = ["All"] + sorted([x for x in df["setup"].dropna().unique() if x])
            setup = st.selectbox("Setup", setups)

        if isinstance(date_range, tuple) and len(date_range) == 2:
            df = df[(df.trade_time.dt.date >= date_range[0]) & (df.trade_time.dt.date <= date_range[1])]
        if symbol != "All":
            df = df[df.symbol == symbol]
        if direction != "All":
            df = df[df.direction.str.title() == direction]
        if strategy != "All":
            df = df[df.strategy == strategy]
        if setup != "All":
            df = df[df.setup == setup]

        st.caption(f"**{len(df):,} trades selected**")
    else:
        st.info("Your trading story starts here — upload your trades above to unlock your dashboard. 🚀")

stats = an.summary_stats(df) if not df.empty else None

if has_data and not df.empty:
    chip_parts = [st.session_state.get("period_preset") or "All Time", f"{stats['trades']} Trades"]
    if symbol != "All":
        chip_parts.append(symbol)
    if direction != "All":
        chip_parts.append(direction)
    if strategy != "All":
        chip_parts.append(strategy)
    if setup != "All":
        chip_parts.append(setup)
    st.markdown(f'<div class="gaud-eyebrow" style="margin-bottom:0.4rem;">{" · ".join(chip_parts)}</div>',
                unsafe_allow_html=True)

# ============================================================================
# TOP NAVIGATION
# ============================================================================
if "nav_widget" not in st.session_state:
    st.session_state["nav_widget"] = NAV_LABELS["Dashboard"]
selected_label = st.segmented_control(
    "Navigate", [NAV_LABELS[k] for k in NAV_ORDER], key="nav_widget", label_visibility="collapsed"
)
page = LABEL_TO_KEY.get(selected_label, "Dashboard")
st.write("")

# ============================================================================
# DASHBOARD
# ============================================================================
if page == "Dashboard":
    st.markdown(f"### 👋 {greeting}, welcome back!")
    st.caption("Let's see what your trading is telling you today.")

    if not has_data:
        # ---------------- Empty-state onboarding ----------------
        st.write("")
        with st.container(border=True):
            st.markdown("## 🚀 Ready to Find Your Edge?")
            st.write("Upload your trading history and Gaüd Trade Edge will turn your "
                     "trades into insights — automatically, and only from what's actually "
                     "in your data.")
            c1, c2, c3 = st.columns(3)
            c1.markdown(f"**1. 📥 Upload your trades**  \n<span style='color:{TEXT_MUTED};font-size:0.9rem;'>"
                        f"Balance history, order history, positions — whatever you have.</span>", unsafe_allow_html=True)
            c2.markdown(f"**2. 🧠 Analyze your performance**  \n<span style='color:{TEXT_MUTED};font-size:0.9rem;'>"
                        f"Win rate, expectancy, drawdown, and more — calculated instantly.</span>", unsafe_allow_html=True)
            c3.markdown(f"**3. 🎯 Discover your edge**  \n<span style='color:{TEXT_MUTED};font-size:0.9rem;'>"
                        f"Find exactly when, where, and how you trade best.</span>", unsafe_allow_html=True)
            st.write("")
            if st.button("📥 Upload My Trades", type="primary", use_container_width=True):
                goto("Import")
    elif df.empty:
        st.warning("No trades match your current filters — try widening them in the sidebar. 🔍")
    else:
        # ---------------- Quick performance cards ----------------
        streak = an.current_streak(df_all)
        weekly_goal = db.get_weekly_goal()
        today = dt.date.today()
        week_start = today - dt.timedelta(days=today.weekday())
        week_pnl = float(df_all[df_all.trade_time.dt.date >= week_start]["pnl"].sum()) if has_data else 0.0
        weekly_progress = 0.0 if weekly_goal <= 0 else max(0.0, min(1.0, week_pnl / weekly_goal))

        streak_type = streak["type"]
        streak_count = streak["count"]
        if streak_type == "none":
            streak_label = "—"
        elif streak_type == "win":
            streak_label = f"{streak_count} Win" + ("s" if streak_count != 1 else "")
        else:
            streak_label = f"{streak_count} Loss" + ("es" if streak_count != 1 else "")
        streak_icon = "🔥" if streak_type == "win" else ("🧊" if streak_type == "loss" else "➖")
        streak_color = PROFIT if streak_type == "win" else (LOSS if streak_type == "loss" else TEXT_MUTED)

        headline_cards([
            ("💰", "TOTAL P&L", money(stats["net_pnl"]), pnl_color(stats["net_pnl"])),
            ("🎯", "WIN RATE", pct(stats["win_rate"]), PRIMARY),
            (streak_icon, "CURRENT STREAK", streak_label, streak_color),
            ("📅", "WEEKLY GOAL", f"{weekly_progress:.0%}" if weekly_goal > 0 else "Not set", ORANGE),
        ])

        st.write("")

        # ---------------- Compact performance summary ----------------
        st.markdown("##### Performance Summary")
        s1, s2, s3 = st.columns(3)
        s1.markdown(f"**Best day**  \n<span style='color:{PROFIT}'>{stats['best_day'][0]} · {money(stats['best_day'][1])}</span>", unsafe_allow_html=True)
        s1.markdown(f"**Worst day**  \n<span style='color:{LOSS}'>{stats['worst_day'][0]} · {money(stats['worst_day'][1])}</span>", unsafe_allow_html=True)
        s2.markdown(f"**Avg P&L / day**  \n{money(stats['avg_pnl_per_day'])}", unsafe_allow_html=True)
        s2.markdown(f"**Avg trades / day**  \n{stats['avg_trades_per_day']:.1f}", unsafe_allow_html=True)
        s3.markdown(f"**Avg winner**  \n<span style='color:{PROFIT}'>{money(stats['avg_win'])}</span>", unsafe_allow_html=True)
        s3.markdown(f"**Avg loser**  \n<span style='color:{LOSS}'>{money(stats['avg_loss'])}</span>", unsafe_allow_html=True)

        st.divider()

        # ---------------- Equity curve, centerpiece ----------------
        ec = an.equity_curve(df)
        fig = go.Figure()
        fig.add_trace(go.Scatter(
            x=ec.trade_time, y=ec.equity, mode="lines", name="Equity",
            line=dict(color=PRIMARY, width=3),
            fill="tozeroy", fillcolor="rgba(124,92,252,0.10)",
            hovertemplate="%{x|%b %d, %Y %H:%M}<br>Equity: $%{y:,.2f}<extra></extra>",
        ))
        fig.update_layout(xaxis_title=None, yaxis_title="Cumulative P&L ($)")
        st.plotly_chart(style_chart(fig, "📈 Equity Curve", height=400), use_container_width=True)

        st.divider()

        # ---------------- Insight area ----------------
        st.markdown("### ✨ Your Trading Snapshot")
        recs = an.recommendations(df)
        if len(recs) <= 1:
            st.info(recs[0] if recs else "Log a few more trades and your insights will unlock here.")
        else:
            leak_kw = ("risk signal", "larger", "leak", "average loser")
            leak = next((r for r in recs if any(k in r.lower() for k in leak_kw)), recs[-1])
            edge = next((r for r in recs if r != leak), recs[0])
            c1, c2 = st.columns(2)
            with c1:
                with st.container(border=True):
                    st.markdown("🟢 **Your Edge**")
                    st.write(edge)
            with c2:
                with st.container(border=True):
                    st.markdown("⚠️ **Your Biggest Leak**")
                    st.write(leak)

        st.divider()

        # ---------------- Trading Journey / gamification ----------------
        st.markdown("### 🎯 Your Trading Journey")

        daily = an.daily_pnl(df_all)
        green_days = int((daily.pnl > 0).sum()) if not daily.empty else 0
        journal_entries = int(df_all["notes"].fillna("").astype(str).str.strip().ne("").sum())
        best_instrument = None
        gsym = an.grouped_stats(df_all, "symbol")
        if not gsym.empty:
            best_instrument = gsym.iloc[0]

        with st.container(border=True):
            gc1, gc2 = st.columns([2, 1])
            with gc1:
                st.markdown("**📅 Weekly Goal Progress**")
                if weekly_goal > 0:
                    st.progress(weekly_progress)
                    st.caption(f"{money(week_pnl)} / {money(weekly_goal)} · "
                               f"you're {weekly_progress:.0%} of the way there.")
                    if weekly_progress >= 1.0:
                        st.success("🎉 Goal reached! Nice work this week.")
                else:
                    st.caption("No weekly goal set yet — add one to track your progress here.")
                with st.expander("🎯 Set your weekly goal"):
                    new_goal = st.number_input("Weekly profit goal ($)", min_value=0.0,
                                                value=float(weekly_goal), step=50.0)
                    if st.button("Save goal"):
                        db.set_weekly_goal(new_goal)
                        st.rerun()
            with gc2:
                st.markdown("**Quick stats**")
                st.caption(f"📅 Green days: **{green_days}**")
                st.caption(f"📓 Journal entries: **{journal_entries}**")
                if best_instrument is not None:
                    st.caption(f"🏆 Best instrument: **{best_instrument['symbol']}**")
                st.caption(f"⭐ Personal best trade: **{money(stats['best_trade'])}**")

        # ---------------- Milestones ----------------
        milestones = []
        if stats["trades"] >= 10:
            milestones.append(("🏁", "First 10 Trades Logged", PRIMARY_SOFT, PRIMARY))
        if journal_entries >= 10:
            milestones.append(("📓", "10 Journal Entries Completed", PRIMARY_SOFT, PRIMARY))
        if green_days >= 5:
            milestones.append(("📅", "5 Green Days", PROFIT_SOFT, PROFIT))
        if streak["type"] == "win" and streak["count"] >= 3:
            milestones.append(("🔥", f"{streak['count']}-Trade Win Streak", ORANGE_SOFT, ORANGE))
        if stats["trades"] >= 1:
            milestones.append(("⭐", f"Personal Best: {money(stats['best_trade'])}", "rgba(244,91,160,0.10)", PINK))

        if milestones:
            st.markdown("**🏆 Milestones**")
            st.markdown("".join(pill(i, t, bg, fg) for i, t, bg, fg in milestones), unsafe_allow_html=True)
        else:
            st.caption("Log a few more trades to start unlocking milestones! 🚀")

        st.write("")
        st.divider()

        # ---------------- Quick actions ----------------
        st.markdown("### 🚀 What do you want to do?")
        a1, a2, a3, a4 = st.columns(4)
        with a1:
            with st.container(border=True):
                st.markdown("**📥 Upload My Trades**")
                st.caption("Import new trading data.")
                if st.button("Go", key="qa_import", use_container_width=True):
                    goto("Import")
        with a2:
            with st.container(border=True):
                st.markdown("**📓 Open My Journal**")
                st.caption("Notes, setups, lessons.")
                if st.button("Go", key="qa_journal", use_container_width=True):
                    goto("Journal")
        with a3:
            with st.container(border=True):
                st.markdown("**🔬 Detailed Analytics**")
                st.caption("Dive into your trading lab.")
                if st.button("Go", key="qa_analytics", use_container_width=True):
                    goto("Analytics")
        with a4:
            with st.container(border=True):
                st.markdown("**🛡️ Protect My Account**")
                st.caption("Risk tools & guardrails.")
                if st.button("Go", key="qa_risk", use_container_width=True):
                    goto("Risk")

# ============================================================================
# IMPORT TRADES
# ============================================================================
elif page == "Import":
    st.markdown("### 📥 Upload My Trades")
    st.write("Upload the CSV export(s) from your trading platform below. Nothing is "
             "fabricated — every number in Gaüd Trade Edge comes directly from your "
             "own exported data.")
    with st.container(border=True):
        render_importer(compact=False)
    if has_data:
        st.caption(f"You currently have **{len(df_all):,} closed trades** stored. "
                   f"Uploading the same file again is safe — duplicates are skipped automatically.")

# ============================================================================
# TRADING JOURNAL
# ============================================================================
elif page == "Journal":
    st.markdown("### 📓 Trading Journal")

    if not has_data or df.empty:
        st.info("Your trading story starts here. Upload your trades to unlock your journal. 📥")
        if st.button("📥 Upload My Trades", type="primary"):
            goto("Import")
    else:
        with st.expander("Journal instructions"):
            st.write("Strategy, Setup, Notes, and Initial risk are editable and free-text — "
                     "tag trades however makes sense to you. Initial risk lets R-multiple be "
                     "computed once you enter it. Edit cells directly in the table, then click "
                     "**Save journal tags**.")

        editable = df[[
            "id", "trade_time", "symbol", "direction", "qty", "entry_price", "exit_price",
            "pnl", "holding_minutes", "holding_minutes_status", "r_multiple",
            "strategy", "setup", "notes", "initial_risk"
        ]].copy()
        edited = st.data_editor(
            editable,
            use_container_width=True,
            hide_index=True,
            column_config={
                "id": st.column_config.NumberColumn(disabled=True),
                "trade_time": st.column_config.DatetimeColumn(disabled=True),
                "symbol": st.column_config.TextColumn(disabled=True),
                "direction": st.column_config.TextColumn(disabled=True),
                "qty": st.column_config.NumberColumn(disabled=True),
                "entry_price": st.column_config.NumberColumn(disabled=True, format="%.2f"),
                "exit_price": st.column_config.NumberColumn(disabled=True, format="%.2f"),
                "pnl": st.column_config.NumberColumn(format="$%.2f", disabled=True),
                "holding_minutes": st.column_config.NumberColumn(format="%.1f min", disabled=True),
                "holding_minutes_status": st.column_config.TextColumn(
                    disabled=True, help="unavailable = no plausible matching fill was found; never guessed"),
                "r_multiple": st.column_config.NumberColumn(format="%.2fR", disabled=True),
                "initial_risk": st.column_config.NumberColumn(
                    help="Enter your planned $ risk on this trade to compute R-multiple", format="$%.2f"),
            }
        )
        c1, c2 = st.columns([1, 3])
        with c1:
            if st.button("💾 Save journal tags", type="primary", use_container_width=True):
                db.update_tags(edited)
                st.success("Saved! 🎉")
                st.rerun()
        with c2:
            st.download_button(
                "⬇️ Export filtered trades as CSV",
                data=edited.to_csv(index=False).encode(),
                file_name="gaud_trade_journal.csv",
                mime="text/csv"
            )

# ============================================================================
# PERFORMANCE
# ============================================================================
elif page == "Performance":
    st.markdown("### 📊 Performance")

    if not has_data or df.empty:
        st.info("Upload your trades to see your performance breakdown here. 📥")
        if st.button("📥 Upload My Trades", type="primary"):
            goto("Import")
    else:
        metric_row([
            ("Gross Profit", money(stats["gross_profit"]), PROFIT),
            ("Gross Loss", money(-abs(stats["gross_loss"])), LOSS),
            ("Winning Trades", f"{stats['winning_trades']}", None),
            ("Losing Trades", f"{stats['losing_trades']}", None),
            ("Winning Streak", f"{stats['winning_streak']}", None),
            ("Losing Streak", f"{stats['losing_streak']}", None),
        ], cols_per_row=3)

        ec = an.equity_curve(df)
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=ec.trade_time, y=ec.equity, mode="lines",
                                  line=dict(color=PRIMARY, width=2.5), name="Equity",
                                  fill="tozeroy", fillcolor="rgba(124,92,252,0.08)"))
        st.plotly_chart(style_chart(fig, "Equity Curve", height=340), use_container_width=True)

        c1, c2 = st.columns(2)
        with c1:
            dd = go.Figure()
            dd.add_trace(go.Scatter(x=ec.trade_time, y=ec.drawdown, fill="tozeroy",
                                     line=dict(color=LOSS)))
            st.plotly_chart(style_chart(dd, "Drawdown Curve", height=300), use_container_width=True)
        with c2:
            dp = an.daily_pnl(df)
            st.plotly_chart(pnl_bar(dp, "trade_date", "Daily P&L"), use_container_width=True)

        st.plotly_chart(
            style_chart(
                px.histogram(df, x="pnl", nbins=30,
                             color=df.pnl.gt(0).map({True: "Profit", False: "Loss"}),
                             color_discrete_map={"Profit": PROFIT, "Loss": LOSS}),
                "Win/Loss Distribution", height=300
            ), use_container_width=True
        )

# ============================================================================
# DETAILED ANALYTICS (Time / Instrument / Direction / Edge Discovery)
# ============================================================================
elif page == "Analytics":
    st.markdown("### 🔬 Detailed Analytics")
    st.caption("Your trading lab — dive as deep as you want.")

    if not has_data or df.empty:
        st.info("Upload your trades to unlock your trading lab. 📥")
        if st.button("📥 Upload My Trades", type="primary"):
            goto("Import")
    else:
        time_tab, instr_tab, dir_tab, edge_tab = st.tabs(
            ["⏰ Time Analysis", "📍 Instrument Analysis", "↕️ Direction Analysis", "🔎 Edge Discovery"]
        )

        with time_tab:
            c1, c2 = st.columns(2)
            with c1:
                hr = an.grouped_stats(df, "hour")
                st.plotly_chart(pnl_bar(hr, "hour", "P&L by Hour"), use_container_width=True)
            with c2:
                day = an.grouped_stats(df, "weekday")
                order = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
                day["sort"] = day["weekday"].map({x: i for i, x in enumerate(order)})
                day = day.sort_values("sort")
                st.plotly_chart(pnl_bar(day, "weekday", "P&L by Day of Week"), use_container_width=True)

            tb = an.time_buckets(df)
            st.plotly_chart(
                pnl_bar(tb, "bucket", "P&L by 30-Minute Window",
                        hover_data=["trades", "win_rate", "expectancy", "avg_win", "avg_loss", "max_loss"]),
                use_container_width=True
            )

            st.markdown("##### Holding-Time Analysis")
            ht = an.holding_time_stats(df)
            if ht.empty:
                st.info("Not enough trades with a known holding time yet.")
            else:
                st.plotly_chart(pnl_bar(ht, "bucket", "P&L by Holding-Time Bucket"), use_container_width=True)
                st.dataframe(ht, use_container_width=True, hide_index=True)

        with instr_tab:
            gs = an.grouped_stats(df, "symbol")
            st.plotly_chart(pnl_bar(gs, "symbol", "P&L by Instrument"), use_container_width=True)
            st.markdown("##### Statistics by instrument")
            st.dataframe(gs, use_container_width=True, hide_index=True)

        with dir_tab:
            gdir = an.grouped_stats(df, "direction")
            c1, c2 = st.columns(2)
            with c1:
                st.plotly_chart(pnl_bar(gdir, "direction", "P&L: Long vs Short"), use_container_width=True)
            with c2:
                metric_row([
                    ("Long P&L", money(stats["long_pnl"]), pnl_color(stats["long_pnl"])),
                    ("Long Win Rate", pct(stats["long_win_rate"]), None),
                    ("Long Trades", f"{stats['long_trades']}", None),
                    ("Short P&L", money(stats["short_pnl"]), pnl_color(stats["short_pnl"])),
                    ("Short Win Rate", pct(stats["short_win_rate"]), None),
                    ("Short Trades", f"{stats['short_trades']}", None),
                ], cols_per_row=3)
            st.dataframe(gdir, use_container_width=True, hide_index=True)

        with edge_tab:
            st.markdown("#### 🔎 Find My Edge")
            st.caption("Discover the conditions where your trading performs best.")
            st.write("Gaüd Trade Edge analyzes your historical trades to identify patterns "
                     "across instrument, direction, time, day, and holding period.")

            min_trades = st.slider("Minimum sample size", 1, 20, 3)
            st.caption("Higher values require more trades before a pattern is considered.")

            best, avoid = an.what_to_trade(df, min_trades=max(min_trades, 5))
            st.markdown("##### 🟢 Best Conditions")
            if best is None:
                st.info("Not enough trades yet for a validated recommendation.")
            else:
                st.success(
                    f"**{best['combination']}** — {best['value']}\n\n"
                    f"Win rate: {best['win_rate']:.0%} · Expectancy: {money(best['expectancy'])} · "
                    f"Sample size: {int(best['trades'])} · Confidence: {best['confidence']:.2f}"
                )

            st.markdown("##### 🔴 Conditions to Avoid")
            if avoid is None:
                st.info("Not enough trades yet for a validated recommendation.")
            else:
                st.error(
                    f"**{avoid['combination']}** — {avoid['value']}\n\n"
                    f"Win rate: {avoid['win_rate']:.0%} · Expectancy: {money(avoid['expectancy'])} · "
                    f"Sample size: {int(avoid['trades'])} · Confidence: {avoid['confidence']:.2f}"
                )
            if best is not None or avoid is not None:
                st.caption("These are historical analytics, not guaranteed future signals.")

            st.markdown("##### 📊 Pattern Analysis")
            score = an.edge_scorecard(df, min_trades=min_trades)
            if score.empty:
                st.warning("Not enough trades for the single-factor scorecard yet.")
            else:
                st.dataframe(score, use_container_width=True, hide_index=True)

            inter = an.interaction_analysis(df, min_trades=min_trades)
            if not inter.empty:
                with st.expander("Combination analysis (instrument × direction × day, etc.)"):
                    st.dataframe(inter, use_container_width=True, hide_index=True)

            st.markdown("##### ⏱ Holding Time")
            ht = an.holding_time_stats(df)
            if ht.empty:
                st.info("Not enough trades with a known holding time yet.")
            else:
                st.dataframe(ht, use_container_width=True, hide_index=True)

            st.markdown("##### All insights")
            for rec in an.recommendations(df):
                st.info(rec)

# ============================================================================
# PROTECT MY ACCOUNT (Risk Manager)
# ============================================================================
elif page == "Risk":
    st.markdown("### 🛡️ Protect My Account")

    if not has_data or df.empty:
        st.info("Upload your trades to unlock your risk snapshot. 📥")
        if st.button("📥 Upload My Trades", type="primary"):
            goto("Import")
    else:
        rm = an.risk_metrics(df)

        st.markdown("##### Risk Snapshot")
        metric_row([
            ("Avg Loss", money(rm["avg_loss"]), LOSS),
            ("Largest Loss", money(rm["largest_loss"]), LOSS),
            ("Max Drawdown", money(rm["max_drawdown"]), LOSS),
            ("Losing Streak", f"{rm['losing_streak']}", None),
            ("Profit Factor", pf_str(rm["profit_factor"]), None),
        ], cols_per_row=3)

        with st.expander("Additional risk statistics"):
            metric_row([
                ("Avg Winner", money(rm["avg_win"]), PROFIT),
                ("Largest Winner", money(rm["largest_win"]), PROFIT),
                ("Winning Streak", f"{rm['winning_streak']}", None),
                ("Win Rate", pct(rm["win_rate"]), None),
            ], cols_per_row=4)

        st.markdown("##### ⚠️ Risk Warnings")
        if rm["observations"]:
            for x in rm["observations"]:
                st.warning(x)
        else:
            st.info("No notable risk flags detected in the current filtered data. 👍")

        st.markdown("##### 🛡️ Suggested Guardrails")
        daily = an.daily_pnl(df)
        worst_day_loss = abs(min(daily.pnl.min(), 0)) if not daily.empty else 0
        suggested_daily_ceiling = round(worst_day_loss * 0.5, -1) if worst_day_loss else 0
        suggested_per_trade = round(abs(rm["avg_loss"]), 2) if rm["avg_loss"] else 0
        st.write(f"""
        These are analytics guardrails derived from *your* historical data, not broker rules,
        and this app does not enforce or change your position sizing:

        - **Maximum planned loss per trade:** consider anchoring near your historical average
          loser of **{money(suggested_per_trade)}**, and treat your largest loser of
          **{money(rm['largest_loss'])}** as the tail risk to actively guard against.
        - **Daily loss ceiling:** your worst historical day lost **{money(worst_day_loss)}**; a
          ceiling around **{money(suggested_daily_ceiling)}** (roughly half of that) would have
          cut that day short.
        - **Losing-streak protection:** your worst historical losing streak was
          **{rm['losing_streak']} trades in a row** — consider a rule to step away or cut size
          after a streak of similar length.
        - Reduce size when volatility or recent drawdown rises; don't increase size purely
          because of a winning streak.
        - Live execution stays disabled in Version 1 — these are read-only recommendations.
        """)

# ============================================================================
# DATA
# ============================================================================
elif page == "Data":
    st.markdown("### ⚙️ Data")

    with st.expander("Import History"):
        imports = db.load_import_log()
        if imports.empty:
            st.info("No import history yet.")
        else:
            st.dataframe(imports, use_container_width=True, hide_index=True)

    with st.expander("Open Positions"):
        pos = db.load_positions()
        if pos.empty:
            st.info("No open-position snapshot imported yet.")
        else:
            st.dataframe(pos, use_container_width=True, hide_index=True)

    with st.expander("Working Orders"):
        wo = db.load_working_orders()
        if wo.empty:
            st.info("No working-orders snapshot imported yet.")
        else:
            st.dataframe(wo, use_container_width=True, hide_index=True)

    with st.expander("Raw Closed Trades"):
        st.write(f"{len(df):,} closed trades match the current filters ({len(df_all):,} total stored).")
        st.dataframe(df, use_container_width=True, hide_index=True)

    with st.expander("Raw Executions"):
        execs = db.load_executions()
        st.dataframe(execs, use_container_width=True, hide_index=True)

st.write("")
st.caption("Roadmap: V1 analytics → V2 edge discovery/backtesting (MAE/MFE, R-multiple, "
           "statistical significance) → V3 broker/webhook signal engine → V4 controlled "
           "automated execution. Live execution is intentionally excluded from this version.")
