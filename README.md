# 2026 Midterms — Senate Arb Scanner + Paper Trader

Midterms Senate (Ohio Special + 9 toss-ups) — Poly vs Kalshi `SENATE*-26`, fee + size aware, paper $10k. Built from the Ohio one-stop discussion.

**Dashboard:** `streamlit run app.py` → http://localhost:8501  
**Bot CLI:** `python bot.py --once` or `--loop` → Telegram when arb
**Tetris demo also in repo:** `open index.html` (single-file, zero deps)

---

## What it does — one-stop shop for Ohio Special 2026

- **Markets (live):** Polymarket `ohio-senate-election-winner` (Dem 51.5¢) vs **Kalshi `SENATEOHS-26`** ([Special Senate election in Ohio](https://kalshi.com/markets/senateohs/special-senate-election-in-ohio/senateohs-26) — Dem 52.5¢ mid / Rep 47.5¢ mid) — thanks to user link, earlier search missed `SENATEOHS` vs `SENATEOH`
  - Parses `outcomePrices` stringified JSON, bid/ask, volume, mid; cross-venue arb `Poly Dem + Kalshi Rep < 1` fee-aware
- **Polling (Option A — `data/polls.csv`):** RealClearPolling-style average computed from `data/polls.csv` (Brown 48.5 — Husted 46.25 avg from 4 polls) + 270toWin rating (Toss-up, scraped lightly). No RCP API — CSV is manual, cached 1h, always renders. RCP direct scrape is Cloudflare JS-challenged, so CSV is the pennies-reliable path.
- **View:** Top KPIs (market avg vs polling avg vs spread), main chart (Poly + Kalshi vs RCP avg line), two columns (market orderbook vs poll table), arb collapsed
- Cached `60s` (markets) / `1h` (polls) — cheap, polite

## Stack & cost — pennies like Tetris

| Layer | Choice | Cost |
|-------|--------|------|
| Frontend | Streamlit (Python, you know it) | free |
| Charts | Plotly | free |
| Data | Polymarket Gamma + Data API, Kalshi elections API | free, public, no keys |
| Hosting | Streamlit Community Cloud **or** Hugging Face Spaces (Streamlit SDK) | **free** — unlimited public apps (Cloud ~1GB RAM, sleeps after 7d) / HF 16GB no sleep |
| LLM (optional) | Ollama local | free |

No backend, no DB, no paid APIs. Push to GitHub → connect to Cloud → deploy. Egress only.

## Run locally

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# Dashboard (paper trader + alerter table)
streamlit run app.py  # http://localhost:8501

# Bot CLI (headless scanner — no browser)
python bot.py --once   # single scan (for cron / GitHub Action)
python bot.py --loop   # loop every 60s, Telegram pings when edge ≥1¢ & size ≥$500
python bot.py --help
```

Set Telegram (optional) for bot alerts:
```bash
export TELEGRAM_BOT_TOKEN="1234:ABC..."  # from @BotFather
export TELEGRAM_CHAT_ID="123456789"      # your chat id
python bot.py --once  # will POST to Telegram if arb, else prints "no arb"
```
On GitHub, add as repo Secrets → `TELEGRAM_BOT_TOKEN` + `TELEGRAM_CHAT_ID` and `.github/workflows/scan.yml` runs `bot.py --once` every minute free.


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
├── app.py                 # Streamlit app — one-stop shop (markets + polling)
├── data/polls.csv         # RCP-style polls — edit to update average (Option A)
├── requirements.txt       # streamlit, pandas, plotly only
├── index.html             # Tetris demo (kept from earlier, also free)
├── .streamlit/config.toml # theme
└── README.md
```

## Findings confirmed via web search

- PolymarketAnalytics Ohio page is Polymarket-only; their `/polymarket-vs-kalshi` is generic. Kalshi+Polymarket arb bots exist as GitHub scripts (`kalshi-poly-arb`, `arb-radar`) but not as a polished Ohio 2026 page. The only politics-specific combined example is a macOS widget (`theonlylovebird/2026-Midterms`).

## Next ideas (still free)

- Polling overlay (538/RCP scrape, cached) + news sentiment via local LLM
- Live orderbook via `wss://ws-subscriptions-clob.polymarket.com`
- Expand from one race to all 2026 Senate toss-ups (same pattern, loop over slugs)

---

MIT — do what you want.
