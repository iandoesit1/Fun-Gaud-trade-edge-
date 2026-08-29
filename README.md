# Gaüd Trade Edge — V1

A local trading journal and strategy-analytics application, built around
**edge discovery** and **risk analysis** rather than just win/loss counting.

Version 1 is **analytics only**. It never places, modifies, or cancels a
real or paper order.

## What it imports

Your platform's paper-trading export isn't one clean CSV — it's up to five
separate files. The parser auto-identifies each one by its header, so you
can upload any subset, in any order:

| File | What it contains | How it's used |
|---|---|---|
| **Balance history** | `Time, Balance before, Balance after, Realized PnL (value), Realized PnL (currency), Action` | **Source of truth for closed trades.** Each "Close long/short position…" row gives the realized P&L, exit price, and the broker's own average entry price — never recomputed or fabricated by this app. |
| **Order history** | `Symbol, Side, Type, Quantity, ..., Fill price, Status, ..., Placing time, Closing time, Order ID, ...` | Every order ever placed (filled, cancelled, rejected). Used to infer holding time by matching each close to its most plausible entry fill. |
| **Positions** | Currently open, unrealized positions | Shown as a live snapshot; not counted as closed trades. |
| **Orders (working/pending)** | Currently working limit/stop/TP orders | Shown as a live snapshot. |
| **Activity log** | Free-text event stream | Cross-check only, not a primary data source. |

### Verified against your data
Parsing the sample export in this project produced **50 closed trades**,
**76% win rate**, **-$9,427.50 net P&L**, **0.82 profit factor**, and
**-$188.55 expectancy/trade** — closely matching the sanity-check figures
this app was built against (49 trades / 75.5% / -$9,627.50 / 0.82 / -$196.48;
the small difference is explained by the export containing 50 vs 49 closed
rows). This is the exact reason this tool exists: **a 76% win rate with a
negative account.**

### What's honestly reported as missing
Holding time is only filled in when a plausible matching entry fill exists
in the order-history file (`holding_minutes_status = inferred_exact_match`
or `inferred_nearest`). When no matching fill can be found — for example,
trades opened before the order-history export window begins — the field is
left `unavailable`. Nothing is guessed. MAE/MFE and R-multiple work the
same way: R-multiple only appears once you type in a planned dollar risk for
that trade in the Trades tab; MAE/MFE stay `null` in the schema until a
future version has tick-level path data to support them honestly.

## Navigation

Gaüd Trade Edge opens on a colorful, welcoming **Dashboard** and gets more
detailed the further you click — simple and exciting at first, powerful when
explored. Nothing from the previous analytics has been removed; it's
reorganized and re-skinned in a bright, premium visual style (soft warm
background, white rounded cards, a violet/purple brand accent, green for
profit and coral-red for loss, orange for streaks/momentum).

1. **🏠 Dashboard** — Opens with a time-of-day greeting and 4 headline cards
   (Total P&L, Win Rate, Current Streak, Weekly Goal), a compact performance
   summary, the equity curve as the centerpiece chart, a "✨ Your Trading
   Snapshot" insight panel (Your Edge / Your Biggest Leak, generated
   entirely by the existing `an.recommendations()` engine — nothing
   invented), a "🎯 Your Trading Journey" section with an optional
   user-set weekly profit goal and progress bar, real milestone badges
   (only shown once actually earned — e.g. "5 Green Days", "10 Journal
   Entries Completed"), and 4 quick-action cards into the other pages.
   With no data imported yet, this becomes a friendly onboarding screen
   ("🚀 Ready to Find Your Edge?") instead of an empty page.
2. **📥 Import Trades** — The same CSV importer as the sidebar, with a
   larger, friendlier presentation for first-time setup. (The sidebar
   keeps a compact version too, so you never have to leave whatever page
   you're on to import new data.)
3. **📓 Trading Journal** — Unchanged functionality: editable Strategy /
   Setup / Notes / Initial risk (free text, R-multiple auto-computes),
   filter and export to CSV. Instructions are tucked into a collapsed
   expander.
4. **📊 Performance** — Gross profit/loss, streaks, equity curve, drawdown
   curve, daily P&L, win/loss distribution.
5. **🔬 Detailed Analytics** — Your "trading lab": Time Analysis (hour,
   weekday, 30-minute buckets, holding time), Instrument Analysis,
   Direction Analysis, and Edge Discovery (the "Find My Edge" scorecard,
   interaction/combination analysis, Best Conditions / Conditions to
   Avoid, and the full recommendations list). Same underlying algorithms
   as before, calmer presentation.
6. **🛡️ Protect My Account** — The Risk Manager, renamed and re-skinned:
   a Risk Snapshot up top, avg/largest winner and streak counts in an
   "Additional risk statistics" expander, Risk Warnings, and Suggested
   Guardrails. Logic is unchanged.
7. **⚙️ Data** — Import log / data-quality report, open-positions and
   working-orders snapshots, and the raw trades/executions tables, each
   in its own collapsed expander.

### What's new under the hood (small, additive only)
- `database.py` gained a single-row `goals` table (`get_weekly_goal()` /
  `set_weekly_goal()`) purely to back the optional weekly-goal progress
  card. No existing table or column was touched.
- `analytics.py` gained one new pure function, `current_streak()`, which
  reports the trailing (most-recent) win/loss streak — distinct from the
  existing `winning_streak` / `losing_streak` in `summary_stats()`, which
  report the best/worst streak ever seen historically. Nothing existing
  was changed.
- `parser.py` and every existing calculation are completely untouched.

### Sidebar
Import and Filters remain two clearly separated sections, unchanged in
mechanics — quick period presets (Today / This Week / This Month / All
Time / Custom) sit on top of the same date-range filtering logic, and a
live "N trades selected" line plus a filter chip under the header always
show what the current filters resolve to.

## Edge scoring — how "confidence" works

Every pattern (single-factor or interaction) gets:

```
confidence   = min(1, trade_count / 30)
edge_score   = expectancy * confidence
```

So 3 trades with a $2,000 average won't outrank 80 trades with a $200
average — the small sample gets its score scaled down instead of removed,
which keeps it visible but honestly ranked below better-supported patterns.
You can raise the "minimum trades to show a pattern" slider in Find My Edge
to hide thin samples entirely.

## Database

SQLite (`trading_journal.sqlite3`, created next to `app.py` on first run):

- `trades` — one row per realized close. Includes `holding_minutes` +
  `holding_minutes_status`, and reserved-but-nullable `initial_risk`,
  `r_multiple`, `mae`, `mfe`, `account` columns for later versions.
- `executions` — every order-history row (filled/cancelled/rejected),
  deduplicated on `(order_id, execution_time, status)`.
- `positions_snapshot` / `working_orders_snapshot` — timestamped snapshots
  each time you import a positions/orders file.
- `imports` — one row per file per import, the basis of the Data-quality view.
- `strategies` / `setups` — reserved for a future tag-autocomplete list.

Trades are deduplicated on a hash of `(file, time, symbol, qty, exit price,
P&L)`, so re-importing the same export (or an overlapping export window)
never double-counts a trade.

## Architecture

Deliberately kept in separate layers so a future backtester/signal engine
never has to touch the UI, and a future execution engine never has to touch
analytics:

```
parser.py     — bytes in, plain Python dicts out. No SQL, no Streamlit.
database.py   — SQLite schema + CRUD. No analytics, no UI.
analytics.py  — pandas in, pandas/dict out. No SQL, no UI, nothing fabricated.
app.py        — Streamlit UI. Wires the three layers together.
```

## Run it

1. Install Python 3.11+.
2. Open a terminal in this folder.
3. Install dependencies:
   ```
   pip install -r requirements.txt
   ```
4. Start the app:
   ```
   streamlit run app.py
   ```
5. Open the local address Streamlit prints (usually `http://localhost:8501`).
6. In the sidebar, upload your export CSV file(s) and click **Import file(s)**.
   A `sample_data/` folder with your original export is included if you want
   to re-test the import.

## Roadmap

- **V1 (this version):** journal + analytics, no execution.
- **V2:** MAE/MFE from tick-level data, exact holding time, volatility
  regime/session detection, statistical confidence intervals, bootstrap
  testing, walk-forward validation, backtesting.
- **V3:** signal engine — turn *validated* patterns into machine-readable
  rules, still not connected to any broker.
- **V4:** controlled automated execution with hard position/loss/drawdown
  limits, a kill switch, duplicate-order protection, and an audit log —
  paper-trading mode first.

Live execution is intentionally excluded from this version, and the
analytics engine (`analytics.py`) has no knowledge of orders, brokers, or
execution — that separation is by design so it stays that way until you
explicitly build V4.
