# 2026 Midterms — Senate Arb Scanner + Paper Trader

Midterms Senate (Ohio Special + 9 toss-ups) — Poly vs Kalshi `SENATE*-26`, fee + size aware, **paper $10k — read-only, no execution**.

> **Paper only, not a live trading bot.** This is a spread scanner + paper ledger for education. It alerts when `ask_poly + ask_kalshi + fees < $1.00`, but does not place orders, hedge, or manage fills. See Disclaimer.

**Dashboard (primary):** `streamlit run app.py` → http://localhost:8501 — live odds comparison like OddsJam, fee+size aware. This is the product.


---

## What it does — Ohio Special + Senate toss-ups

- **Markets (live):** Polymarket `ohio-senate-election-winner` (Dem 51.5¢) vs **Kalshi `SENATEOHS-26`** ([Special Senate election in Ohio](https://kalshi.com/markets/senateohs/special-senate-election-in-ohio/senateohs-26) — Dem 52.5¢ mid / Rep 47.5¢ mid)
  - Parses `outcomePrices` stringified JSON, bid/ask, volume, mid; cross-venue arb `Poly Dem + Kalshi Rep < 1` fee-aware
- **Fees (unified):** Poly taker = flat % of price (slider, default 2.0%). Kalshi = `base × price × (1-price)` (slider base 7%, ≈0.7¢ at 50¢, ≈0.4¢ at 20¢) — matches `bot.py` and Kalshi schedule.
- **Size:** Prefers executable `yes_ask_size` from Kalshi when published; falls back to volume proxy if omitted. Configurable `Min ask size $`.
- **Polling (Option A — `data/polls.csv`):** RealClearPolling-style average from `data/polls.csv` (Brown 48.5 — Husted 46.25 avg from 4 polls). No RCP API — CSV is manual, cached 1h, always renders. RCP direct scrape is Cloudflare JS-challenged.
- **View:** Top KPIs (markets scanned, arb after fees, avg spread, paper P&L), arb table, spread bar chart, paper trader, polls vs market.
- Cached `60s` (markets) / `1h` (polls) — cheap, polite.

## Stack & cost

| Layer | Choice | Cost |
|-------|--------|------|
| Frontend | Streamlit (Python) | free |
| Charts | Plotly | free |
| Data | Polymarket Gamma + Kalshi elections API (`api.elections.kalshi.com`) | free, public, no keys |
| Hosting | Streamlit Community Cloud **or** Hugging Face Spaces (Streamlit SDK) | **free** — unlimited public apps (Cloud ~1GB RAM, sleeps after 7d) / HF 16GB no sleep |

No backend, no DB, no paid APIs. Push to GitHub → connect to Cloud → deploy. Egress only.

## Run locally — dashboard only (recommended)

Your `.venv` is not committed (it's in `.gitignore`) — recreate it fresh:

```bash
cd midterms-arb
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py  # → http://localhost:8501
```

That's it — the dashboard polls live (cached 60s) and shows the OddsJam-style book comparison. No cron, no keys.

<details>
<summary>Optional: CLI / Telegram alerts (coming soon — not needed for dashboard)</summary>

Headless scanner — same arb math, for cron or alerts later:

```bash
python bot.py --once   # single scan
python bot.py --loop   # loop every 60s, pings Telegram when edge ≥1¢ & size ≥$500
python bot.py --help
# tune fees without editing code:
python bot.py --once --poly-fee 0.02 --kal-base 0.07 --min-edge 1.0 --min-size 500
```

Telegram (optional):
```bash
export TELEGRAM_BOT_TOKEN="1234:ABC..."  # from @BotFather
export TELEGRAM_CHAT_ID="123456789"
# or copy .env.example to .env (ignored by git)
python bot.py --once  # POSTs to Telegram if arb, else "no arb"
```

GitHub Action in `.github/workflows/scan.yml` is **manual only** (`workflow_dispatch`) for now. To enable auto-runs later, uncomment the `schedule` cron and add repo Secrets `TELEGRAM_BOT_TOKEN` + `TELEGRAM_CHAT_ID`.
</details>

## How polling updates (Option A)

`data/polls.csv` is the source of truth — RCP has no free API and is Cloudflare-blocked for simple scrape.

```csv
date,pollster,sample,brown,husted,moe
2026-05-01,Emerson,1000 RV,49,46,±3.0
2026-04-22,Bowling Green State,600 LV,47,48,±4.0
```

- Add a row when RCP posts a new Ohio poll, `git add data/polls.csv && git commit -m "poll: Emerson 5/12" && git push`
- Streamlit Cloud auto-redeploys (~1 min), RCP avg recomputes as `mean(brown)` vs `mean(husted)`, chart + table update. Polls cached `1h` otherwise.
- No paid API, no scraper breakage. For auto-scrape later, swap `fetch_polling()` to parse `__NEXT_DATA__` if Cloudflare bypass is added.

## Deploy free

**Streamlit Community Cloud (easiest):**
1. Push this repo to GitHub (public)
2. Go to https://share.streamlit.io → New app → pick repo → `app.py` → Deploy
3. App gets a `*.streamlit.app` URL, auto-updates on `git push`

**Hugging Face Spaces (no sleep):**
1. Create Space → SDK: Streamlit
2. `git push` same files — HF detects `app.py`

## Project structure

```
.
├── app.py                 # Dashboard — OddsJam-style book comparison (primary)
├── bot.py                 # CLI scanner — optional, for later Telegram/cron work
├── data/polls.csv         # RCP-style polls — edit to update average (Option A)
├── requirements.txt       # streamlit, pandas, plotly
├── .streamlit/config.toml # theme
├── .github/workflows/scan.yml # manual only for now (uncomment schedule to enable)
└── README.md
```

## Findings confirmed via web search

- PolymarketAnalytics Ohio page is Polymarket-only; their `/polymarket-vs-kalshi` is generic. Kalshi+Polymarket arb bots exist as GitHub scripts (`kalshi-poly-arb`, `arb-radar`) but not as a polished Ohio 2026 page. The only politics-specific combined example is a macOS widget (`theonlylovebird/2026-Midterms`).

## Next ideas (still free)

- Polling overlay (538/RCP scrape, cached) + news sentiment via local LLM
- Live orderbook via `wss://ws-subscriptions-clob.polymarket.com`
- Expand from one race to all 2026 Senate toss-ups (same pattern, loop over slugs)

---

## Disclaimer — read before trading

**Paper trading only — no keys, no execution. Read-only scanner for educational purposes. Not financial advice.**

Arb math uses public `ask`/`mid` + fee estimates (Poly taker ~2% of price, Kalshi ~`7% × price × (1-price)`). Actual fees, slippage, size, and settlement may differ. Always verify prices directly on [Polymarket](https://polymarket.com) and [Kalshi](https://kalshi.com) before trading. Political event contracts are regulated (CFTC) and may be restricted by jurisdiction. You are responsible for compliance, risk, and tax.

---

MIT — see [LICENSE](LICENSE).
