"""
2026 Midterms — Odds Screen + Paper Trader
OddsJam-style book comparison: Poly vs Kalshi SENATE*-26, fee + size aware, read-only.
"""
import json, urllib.request, urllib.error
from datetime import datetime, timezone
from pathlib import Path
import streamlit as st
import pandas as pd
import plotly.graph_objects as go

st.set_page_config(page_title="2026 Midterms — Odds Screen", page_icon="🗳️", layout="wide")
HDR = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36", "Accept": "application/json"}

RACES = [
    {"state": "Ohio (Special)", "abbr": "OH", "poly_slug": "ohio-senate-election-winner", "kal_ticker": "SENATEOHS-26", "note": "Husted (R) vs Brown (D)"},
    {"state": "Texas", "abbr": "TX", "poly_slug": "texas-senate-election-winner", "kal_ticker": "SENATETX-26", "note": ""},
    {"state": "North Carolina", "abbr": "NC", "poly_slug": "north-carolina-senate-election-winner", "kal_ticker": "SENATENC-26", "note": ""},
    {"state": "Michigan", "abbr": "MI", "poly_slug": "michigan-senate-election-winner", "kal_ticker": "SENATEMI-26", "note": ""},
    {"state": "Georgia", "abbr": "GA", "poly_slug": "georgia-senate-election-winner", "kal_ticker": "SENATEGA-26", "note": ""},
    {"state": "Montana", "abbr": "MT", "poly_slug": "montana-senate-election-winner", "kal_ticker": "SENATEMT-26", "note": ""},
    {"state": "New Hampshire", "abbr": "NH", "poly_slug": "new-hampshire-senate-election-winner", "kal_ticker": "SENATENH-26", "note": ""},
    {"state": "Colorado", "abbr": "CO", "poly_slug": "colorado-senate-election-winner", "kal_ticker": "SENATECO-26", "note": ""},
    {"state": "Maine", "abbr": "ME", "poly_slug": "maine-senate-election-winner", "kal_ticker": "SENATEME-26", "note": ""},
    {"state": "Alaska", "abbr": "AK", "poly_slug": "alaska-senate-election-winner", "kal_ticker": "SENATEAK-26", "note": ""},
]

def kal_fee_dollars(price, base_rate=0.07):
    if price is None:
        return 0
    try:
        p = float(price)
        if not (0 < p < 1):
            return 0
        return base_rate * p * (1 - p)
    except:
        return 0

@st.cache_data(ttl=60)
def fetch_poly(slug):
    try:
        url = f"https://gamma-api.polymarket.com/events/slug/{slug}"
        req = urllib.request.Request(url, headers=HDR)
        with urllib.request.urlopen(req, timeout=10) as r:
            d = json.load(r)
        def parse(m):
            if not m: return None
            prices = m.get("outcomePrices")
            if isinstance(prices, str):
                try: prices = json.loads(prices)
                except: prices = prices.strip("[]").replace('"','').replace("'","").split(","); prices=[p.strip() for p in prices if p.strip()]
            try: yes = float(prices[0]) if prices and prices[0] not in (None,"") else None
            except: yes=None
            size = float(m.get("size") or m.get("bestAskSize") or m.get("liquidity") or 0)
            return {"yes": yes, "bid": m.get("bestBid"), "ask": m.get("bestAsk"), "vol": float(m.get("volume") or 0), "liq": float(m.get("liquidity") or 0), "size": size}
        dem = next((m for m in d.get("markets",[]) if "democrats-win" in m.get("slug","")), None)
        if not dem: dem = next((m for m in d.get("markets",[]) if "Democrats win" in m.get("question","")), None)
        rep = next((m for m in d.get("markets",[]) if "republicans-win" in m.get("slug","")), None)
        if not rep: rep = next((m for m in d.get("markets",[]) if "Republicans win" in m.get("question","")), None)
        # Alaska is person-based, not party: map Peltola (D) / Sullivan (R)
        if not dem and slug == "alaska-senate-election-winner":
            dem = next((m for m in d.get("markets",[]) if "mary-peltola" in m.get("slug","")), None)
        if not rep and slug == "alaska-senate-election-winner":
            rep = next((m for m in d.get("markets",[]) if "dan-sullivan" in m.get("slug","")), None)
        return {"ok": True, "dem": parse(dem), "rep": parse(rep), "title": d.get("title")}
    except urllib.error.HTTPError as e:
        return {"ok": False, "err": f"{e.code} {e.reason}", "dem": None, "rep": None}
    except Exception as e:
        return {"ok": False, "err": str(e), "dem": None, "rep": None}

@st.cache_data(ttl=60)
def fetch_kal(ticker):
    try:
        url = f"https://api.elections.kalshi.com/trade-api/v2/events/{ticker}"
        req = urllib.request.Request(url, headers=HDR)
        with urllib.request.urlopen(req, timeout=10) as r:
            d = json.load(r)
        mkts = d.get("markets", [])
        def to_f(v):
            try: return float(v) if v not in (None,"") else None
            except: return None
        dem = rep = None
        for m in mkts:
            t = m.get("ticker","")
            bid, ask, last = to_f(m.get("yes_bid_dollars")), to_f(m.get("yes_ask_dollars")), to_f(m.get("last_price_dollars"))
            mid = (bid+ask)/2 if bid is not None and ask is not None else (last or bid or ask)
            vol = float(m.get("volume_fp") or 0)
            ask_size = float(m.get("yes_ask_size_fp") or m.get("yes_ask_size") or 0)
            bid_size = float(m.get("yes_bid_size_fp") or m.get("yes_bid_size") or 0)
            if t.endswith("-D"): dem = {"bid": bid, "ask": ask, "last": last, "mid": mid, "vol": vol, "size": ask_size, "bid_size": bid_size, "ticker": t}
            elif t.endswith("-R"): rep = {"bid": bid, "ask": ask, "last": last, "mid": mid, "vol": vol, "size": ask_size, "bid_size": bid_size, "ticker": t}
        return {"ok": True, "dem": dem, "rep": rep, "title": d.get("event",{}).get("title")}
    except urllib.error.HTTPError as e:
        return {"ok": False, "err": f"{e.code} {e.reason}", "dem": None, "rep": None}
    except Exception as e:
        return {"ok": False, "err": str(e), "dem": None, "rep": None}

if "cash" not in st.session_state: st.session_state.cash = 10000.0
if "positions" not in st.session_state: st.session_state.positions = []
if "fills" not in st.session_state: st.session_state.fills = []

@st.cache_data(ttl=3600)
def load_forecasts():
    """Polling aggregates + 270toWin ratings per state. Edit data/forecasts.csv to update."""
    try:
        p = Path(__file__).parent / "data" / "forecasts.csv"
        if not p.exists():
            return {}
        df = pd.read_csv(p, dtype=str).fillna("")
        out = {}
        for _, r in df.iterrows():
            abbr = str(r.get("abbr","")).strip().upper()
            if not abbr: continue
            def pf(v):
                try: return float(str(v).strip()) if str(v).strip() not in ("", "—", "-") else None
                except: return None
            out[abbr] = {
                "poll_dem": pf(r.get("poll_dem")),
                "poll_rep": pf(r.get("poll_rep")),
                "rating": str(r.get("rating","")).strip(),
                "source": str(r.get("source","")).strip(),
                "state": str(r.get("state","")).strip(),
            }
        return out
    except Exception:
        return {}

FORECASTS = load_forecasts()

# --- OddsJam-inspired styling ---
st.markdown("""
<style>
 .head h1{font-size:28px;margin:0;letter-spacing:-0.02em}
 .head .sub{color:#8a919e;font-size:13px}
 .kpi{border:1px solid #2a303c;border-radius:10px;padding:12px;background:#1a1e26}
 .kpi .l{font-size:10px;letter-spacing:0.14em;text-transform:uppercase;color:#8a919e}
 .kpi .v{font-size:22px;font-weight:700;margin-top:4px}
 .kpi .d{font-size:12px;color:#8a919e}
 .bar-pill{display:inline-block;font-size:10px;font-weight:800;letter-spacing:0.06em;padding:3px 8px;border-radius:10px;margin-right:6px}
 .pill-poly{background:#2563eb;color:white}
 .pill-kal{background:#059669;color:white}
 .odds-wrap{border:1px solid #2a303c;border-radius:12px;overflow:hidden;background:#0f1115}
 .odds-head{display:flex;justify-content:space-between;align-items:center;padding:10px 14px;background:#1a1e26;border-bottom:1px solid #2a303c}
 .odds-head .t{font-weight:700;font-size:13px}
 .odds-head .s{color:#8a919e;font-size:11px}
 .oj-table{width:100%;border-collapse:collapse;font-size:13px}
 .oj-table th{background:#0f1115;color:#8a919e;font-size:10px;letter-spacing:0.1em;text-transform:uppercase;padding:10px 8px;text-align:center;border-bottom:1px solid #2a303c;white-space:nowrap}
 .oj-table th:first-child{text-align:left;padding-left:14px}
 .oj-table td{padding:9px 8px;text-align:center;border-bottom:1px solid #1e252f;white-space:nowrap}
 .oj-table td:first-child{text-align:left;padding-left:14px}
 .oj-table tr:hover td{background:#151922}
 .price{font-weight:600;font-variant-numeric:tabular-nums}
 .price.best{background:rgba(0,229,160,0.14);border:1px solid rgba(0,229,160,0.35);border-radius:8px;padding:4px 8px;color:#e6fff7}
 .price.mid{color:#8a919e}
 .edge-pos{color:#00e5a0;font-weight:800}
 .edge-neg{color:#8a919e}
 .badge-arb{background:#00e5a0;color:#07120f;font-weight:800;font-size:11px;padding:4px 10px;border-radius:10px}
 .badge-no{color:#8a919e;font-size:11px;border:1px solid #2a303c;padding:3px 8px;border-radius:10px}
 .book-lbl{font-size:9px;letter-spacing:0.08em;color:#8a919e;margin-top:2px}
 .race-name{font-weight:700}
 .race-note{color:#8a919e;font-size:11px}
 .dim{color:#5a6375}
</style>
""", unsafe_allow_html=True)

st.markdown('<div class="head"><h1>2026 Midterms — Odds Screen</h1><div class="sub"><span class="bar-pill pill-poly">POLY</span> <span class="bar-pill pill-kal">KALSHI</span> Ohio Special + 9 toss-ups · live book comparison · fee + size aware · paper $10k</div></div>', unsafe_allow_html=True)

with st.sidebar:
    st.header("Filters")
    poly_fee = st.slider("Poly taker %", 0.0, 3.0, 2.0, 0.1)/100
    kal_base = st.slider("Kalshi base fee % (× price×(1-price))", 0.0, 15.0, 7.0, 0.5)/100
    min_size = st.slider("Min ask size $", 0, 5000, 500, 100)
    min_edge = st.slider("Min edge after fees (¢)", 0.0, 5.0, 1.0, 0.5)
    st.divider()
    st.caption("Fees: Poly = % of ask. Kalshi = base×price×(1-price) (≈0.7¢ at 50¢). Size prefers executable ask size, falls back to volume. Paper only.")
    if st.button("Reset paper account", type="secondary", use_container_width=True):
        st.session_state.cash = 10000.0; st.session_state.positions = []; st.session_state.fills = []; st.rerun()
    st.link_button("Kalshi Ohio: SENATEOHS-26", "https://kalshi.com/markets/senateohs/special-senate-election-in-ohio/senateohs-26", use_container_width=True)

# Scan
rows = []
for race in RACES:
    p = fetch_poly(race["poly_slug"])
    k = fetch_kal(race["kal_ticker"])
    p_dem = p["dem"]["yes"] if p["ok"] and p["dem"] and p["dem"]["yes"] is not None else None
    k_dem_mid = k["dem"]["mid"] if k["ok"] and k["dem"] and k["dem"]["mid"] is not None else None
    k_rep_mid = k["rep"]["mid"] if k["ok"] and k["rep"] and k["rep"]["mid"] is not None else None
    p_dem_ask = p["dem"]["ask"] if p["ok"] and p["dem"] and p["dem"]["ask"] is not None else p_dem
    p_rep_ask = p["rep"]["ask"] if p["ok"] and p["rep"] and p["rep"]["ask"] is not None else (1-p_dem if p_dem is not None else None)
    k_dem_ask = k["dem"]["ask"] if k["ok"] and k["dem"] and k["dem"]["ask"] is not None else k_dem_mid
    k_rep_ask = k["rep"]["ask"] if k["ok"] and k["rep"] and k["rep"]["ask"] is not None else k_rep_mid
    p_dem_bid = p["dem"]["bid"] if p["ok"] and p["dem"] and p["dem"]["bid"] is not None else None
    p_rep_bid = p["rep"]["bid"] if p["ok"] and p["rep"] and p["rep"]["bid"] is not None else None
    k_dem_bid = k["dem"]["bid"] if k["ok"] and k["dem"] else None
    k_rep_bid = k["rep"]["bid"] if k["ok"] and k["rep"] else None
    arb1 = arb2 = None
    edge1 = edge2 = None
    if p_dem is not None and k_rep_mid is not None and p_dem_ask is not None and k_rep_ask is not None:
        arb1 = p_dem_ask + k_rep_ask
        fee1 = poly_fee * p_dem_ask + kal_fee_dollars(k_rep_ask, kal_base)
        edge1 = 1 - (arb1 + fee1)
    if p_rep_ask is not None and k_dem_mid is not None and k_dem_ask is not None:
        p_rep_val = p["rep"]["yes"] if p["ok"] and p["rep"] and p["rep"]["yes"] is not None else (1-p_dem if p_dem is not None else None)
        if p_rep_val is not None:
            poly_rep_cost = p["rep"]["ask"] if p["rep"]["ask"] is not None else None
            if poly_rep_cost is None:
                arb2 = None
            else:
                arb2 = poly_rep_cost + k_dem_ask
                fee2 = poly_fee * poly_rep_cost + kal_fee_dollars(k_dem_ask, kal_base)
                edge2 = 1 - (arb2 + fee2)
    size_ok = True
    if k["ok"] and k["dem"] and k["rep"]:
        kal_dem_size = k["dem"].get("size") or 0
        kal_rep_size = k["rep"].get("size") or 0
        if kal_dem_size > 0 or kal_rep_size > 0:
            size_ok = max(kal_dem_size, kal_rep_size) >= min_size
            if max(kal_dem_size, kal_rep_size) == 0:
                tot_vol = (k["dem"]["vol"] or 0) + (k["rep"]["vol"] or 0) + (p["dem"]["vol"] if p["ok"] and p["dem"] else 0)
                size_ok = tot_vol >= min_size
        else:
            tot_vol = (k["dem"]["vol"] or 0) + (k["rep"]["vol"] or 0) + (p["dem"]["vol"] if p["ok"] and p["dem"] else 0)
            size_ok = tot_vol >= min_size
    has_arb = (edge1 is not None and edge1*100 >= min_edge) or (edge2 is not None and edge2*100 >= min_edge)
    spread = abs((p_dem or 0.5) - (k_dem_mid or 0.5))*100 if p_dem is not None and k_dem_mid is not None else None
    # best single-book prices for OddsJam highlight
    best_dem_ask = None
    best_dem_venue = None
    if p_dem_ask is not None and k_dem_ask is not None:
        if p_dem_ask <= k_dem_ask: best_dem_ask, best_dem_venue = p_dem_ask, "POLY"
        else: best_dem_ask, best_dem_venue = k_dem_ask, "KAL"
    elif p_dem_ask is not None: best_dem_ask, best_dem_venue = p_dem_ask, "POLY"
    elif k_dem_ask is not None: best_dem_ask, best_dem_venue = k_dem_ask, "KAL"
    best_rep_ask = None
    best_rep_venue = None
    if p_rep_ask is not None and k_rep_ask is not None:
        if p_rep_ask <= k_rep_ask: best_rep_ask, best_rep_venue = p_rep_ask, "POLY"
        else: best_rep_ask, best_rep_venue = k_rep_ask, "KAL"
    elif p_rep_ask is not None: best_rep_ask, best_rep_venue = p_rep_ask, "POLY"
    elif k_rep_ask is not None: best_rep_ask, best_rep_venue = k_rep_ask, "KAL"
    # hold if you took best of each outcome (not cross-venue arb, just best price per side)
    hold = (best_dem_ask + best_rep_ask) if best_dem_ask is not None and best_rep_ask is not None else None
    best_edge = None
    best_label = None
    if edge1 is not None and edge2 is not None:
        if edge1 >= edge2: best_edge, best_label = edge1, f"POLY D {p_dem_ask*100:.1f}¢ + KAL R {k_rep_ask*100:.1f}¢"
        else: best_edge, best_label = edge2, f"KAL D {k_dem_ask*100:.1f}¢ + POLY R {p_rep_ask*100:.1f}¢"
    elif edge1 is not None: best_edge, best_label = edge1, f"POLY D + KAL R"
    elif edge2 is not None: best_edge, best_label = edge2, f"KAL D + POLY R"
    # polling Gap: market avg vs poll avg per state (from data/forecasts.csv + Ohio detail)
    fc = FORECASTS.get(race["abbr"], {})
    poll_dem = fc.get("poll_dem")
    # fallback: for Ohio compute from raw polls.csv if forecasts.csv empty for OH
    if poll_dem is None and race["abbr"] == "OH":
        try:
            # quick inline avg from polls.csv already cached via load? reuse simple
            import pandas as _pd
            _pp = Path(__file__).parent / "data" / "polls.csv"
            if _pp.exists():
                _dfp = _pd.read_csv(_pp)
                _dfp.columns = [c.strip().lower() for c in _dfp.columns]
                if "brown" in _dfp.columns:
                    poll_dem = float(_dfp["brown"].mean())
        except: pass
    market_avg = None
    if p_dem is not None and k_dem_mid is not None: market_avg = (p_dem + k_dem_mid)/2*100
    elif p_dem is not None: market_avg = p_dem*100
    elif k_dem_mid is not None: market_avg = k_dem_mid*100
    gap = (market_avg - poll_dem) if market_avg is not None and poll_dem is not None else None
    rows.append({
        "race": race["state"], "abbr": race["abbr"], "poly_dem": p_dem, "kal_dem": k_dem_mid,
        "p_dem_ask": p_dem_ask, "p_rep_ask": p_rep_ask, "k_dem_ask": k_dem_ask, "k_rep_ask": k_rep_ask,
        "p_dem_bid": p_dem_bid, "p_rep_bid": p_rep_bid, "k_dem_bid": k_dem_bid, "k_rep_bid": k_rep_bid,
        "spread": spread, "arb1": arb1, "arb2": arb2, "edge1": edge1, "edge2": edge2,
        "best_edge": best_edge, "best_label": best_label, "has_arb": has_arb and size_ok,
        "best_dem_ask": best_dem_ask, "best_dem_venue": best_dem_venue, "best_rep_ask": best_rep_ask, "best_rep_venue": best_rep_venue,
        "hold": hold, "p_ok": p["ok"], "k_ok": k["ok"], "p_err": p.get("err"), "k_err": k.get("err"),
        "poll_dem": poll_dem, "poll_rep": fc.get("poll_rep"), "rating": fc.get("rating"), "gap": gap, "market_avg": market_avg,
        "p": p, "k": k, "note": race["note"]
    })

# KPIs — OddsJam-style top bar
n_ok = sum(1 for r in rows if r["p_ok"] and r["k_ok"])
n_arb = sum(1 for r in rows if r["has_arb"])
avg_spread = sum(r["spread"] for r in rows if r["spread"] is not None) / max(1, sum(1 for r in rows if r["spread"] is not None))
avg_hold = sum(r["hold"] for r in rows if r["hold"] is not None) / max(1, sum(1 for r in rows if r["hold"] is not None))
# paper P&L
total_cost = sum(f["cost"] for f in st.session_state.fills)
mtm = 0
for pos in st.session_state.positions:
    race = next((r for r in rows if r["race"]==pos["race"]), None)
    if not race: continue
    cur = None
    if pos["venue"] == "Polymarket":
        cur = race["poly_dem"] if pos["side"] == "Dem" else (1 - race["poly_dem"] if race["poly_dem"] is not None else None)
    else:
        if pos["side"] == "Dem": cur = race["kal_dem"]
        else: cur = (1 - race["kal_dem"]) if race["kal_dem"] is not None else race["k_rep_ask"]
    if cur is not None:
        mtm += (cur - pos["price"]) * pos["size"]
c1,c2,c3,c4 = st.columns(4)
c1.markdown(f'<div class="kpi"><div class="l">Books live</div><div class="v">{n_ok}/{len(RACES)}</div><div class="d">Poly + Kalshi both ok</div></div>', unsafe_allow_html=True)
c2.markdown(f'<div class="kpi"><div class="l">Arbs found</div><div class="v">{n_arb}</div><div class="d">≥{min_edge:.1f}¢ & size ≥${min_size:,}</div></div>', unsafe_allow_html=True)
c3.markdown(f'<div class="kpi"><div class="l">Avg spread · hold</div><div class="v">{avg_spread:.1f}¢ · {avg_hold*100:.1f}¢</div><div class="d">Spread Poly–Kal Dem · hold best D+R</div></div>', unsafe_allow_html=True)
c4.markdown(f'<div class="kpi"><div class="l">Paper P&L (unreal)</div><div class="v">${mtm:+.2f}</div><div class="d">Cash ${st.session_state.cash:,.2f} · {len(st.session_state.positions)} open</div></div>', unsafe_allow_html=True)

tab_odds, tab_paper, tab_polls = st.tabs(["Odds Screen — Poly vs Kalshi", "Paper Trader", "Polls vs Market"])

with tab_odds:
    # filter bar like OddsJam — now with Gap sort and poll delta
    avg_gap = sum(r["gap"] for r in rows if r["gap"] is not None) / max(1, sum(1 for r in rows if r["gap"] is not None))
    n_with_poll = sum(1 for r in rows if r["poll_dem"] is not None)
    c_gap, c_info = st.columns([1,2])
    with c_gap:
        st.caption(f"Poll vs Market: {n_with_poll}/{len(RACES)} races have poll avg (edit data/forecasts.csv). Avg gap market−poll: {avg_gap:+.1f} pts" if n_with_poll else "Add poll avg to data/forecasts.csv to see Gap (market−poll) per race — currently only Ohio has poll avg.")
    with c_info:
        st.caption("Gap = (Poly+Kal)/2 − poll Dem %. Same delta? Sort by Gap to see if all books are +3 pts Dem vs polls or pricing differs.")
    f1, f2, f3, f4 = st.columns([1,1,1,1])
    with f1:
        arb_only = st.checkbox("Show arb only", value=False, help="Only rows where best cross-book edge ≥ min edge and size ≥ threshold")
    with f2:
        sort_by = st.selectbox("Sort", ["Best edge ↓", "Gap ↓ (market more Dem)", "Gap ↑ (poll more Dem)", "Spread ↓", "Race A–Z"], index=0)
    with f3:
        show_poll = st.checkbox("Show Poll & Gap", value=True)
    with f4:
        st.caption("Best price highlighted green. Edge = 1 − (ask₁+ask₂+fees).")
    # filter + sort
    view = rows
    if arb_only:
        view = [r for r in view if r["has_arb"]]
    if sort_by == "Best edge ↓":
        view = sorted(view, key=lambda r: (r["best_edge"] if r["best_edge"] is not None else -999), reverse=True)
    elif sort_by == "Gap ↓ (market more Dem)":
        view = sorted(view, key=lambda r: (r["gap"] if r["gap"] is not None else -999), reverse=True)
    elif sort_by == "Gap ↑ (poll more Dem)":
        view = sorted(view, key=lambda r: (r["gap"] if r["gap"] is not None else 999))
    elif sort_by == "Spread ↓":
        view = sorted(view, key=lambda r: (r["spread"] if r["spread"] is not None else -1), reverse=True)
    else:
        view = sorted(view, key=lambda r: r["race"])
    if not view:
        st.info("No races match filter. Try lowering Min edge or unchecking 'Show arb only'.")
    else:
        # build OddsJam-like HTML table — with Poll & Gap when enabled
        if show_poll:
            head = """<div class="odds-wrap"><div class="odds-head"><div class="t">Senate 2026 — book comparison</div><div class="s">Ask to buy · best ask highlighted · Gap = market avg − poll Dem % · cached 60s</div></div>
            <table class="oj-table"><thead><tr>
            <th>Race</th><th>Poly Dem</th><th>Kal Dem</th><th>Poly Rep</th><th>Kal Rep</th><th>Poll Dem</th><th>Gap</th><th>Best combo (edge)</th><th>Edge</th><th>Status</th>
            </tr></thead><tbody>"""
        else:
            head = """<div class="odds-wrap"><div class="odds-head"><div class="t">Senate 2026 — book comparison</div><div class="s">Ask to buy · best ask highlighted · fee-aware · cached 60s</div></div>
            <table class="oj-table"><thead><tr>
            <th>Race</th><th>Poly Dem</th><th>Kal Dem</th><th>Poly Rep</th><th>Kal Rep</th><th>Best combo (edge)</th><th>Edge</th><th>Size ok</th><th>Status</th>
            </tr></thead><tbody>"""
        body = ""
        def fmt(v):
            return f"{v*100:.1f}¢" if v is not None else '<span class="dim">—</span>'
        def cell(price, is_best, bid=None):
            if price is None:
                return '<span class="dim">—</span>'
            cls = "price best" if is_best and price is not None else "price"
            s = f'<span class="{cls}">{price*100:.1f}¢</span>'
            if bid is not None:
                s += f'<div class="book-lbl">{bid*100:.1f}¢ bid</div>'
            return s
        for r in view:
            # best flags
            is_best_poly_dem = r["best_dem_venue"]=="POLY" and r["p_dem_ask"] is not None and r["k_dem_ask"] is not None
            is_best_kal_dem = r["best_dem_venue"]=="KAL" and r["p_dem_ask"] is not None and r["k_dem_ask"] is not None
            # if only one venue has price, that one is best by default
            if r["best_dem_venue"]=="POLY" and r["k_dem_ask"] is None and r["p_dem_ask"] is not None: is_best_poly_dem = True
            if r["best_dem_venue"]=="KAL" and r["p_dem_ask"] is None and r["k_dem_ask"] is not None: is_best_kal_dem = True
            is_best_poly_rep = r["best_rep_venue"]=="POLY" and r["p_rep_ask"] is not None and r["k_rep_ask"] is not None
            is_best_kal_rep = r["best_rep_venue"]=="KAL" and r["p_rep_ask"] is not None and r["k_rep_ask"] is not None
            if r["best_rep_venue"]=="POLY" and r["k_rep_ask"] is None and r["p_rep_ask"] is not None: is_best_poly_rep = True
            if r["best_rep_venue"]=="KAL" and r["p_rep_ask"] is None and r["k_rep_ask"] is not None: is_best_kal_rep = True
            # edge display
            if r["best_edge"] is not None:
                edge_c = r["best_edge"]*100
                edge_html = f'<span class="{"edge-pos" if edge_c>=min_edge else "edge-neg"}">{edge_c:+.1f}¢</span>'
                if r["best_label"]:
                    edge_html += f'<div class="book-lbl">{r["best_label"]}</div>'
            else:
                edge_html = '<span class="dim">—</span>'
            status = '<span class="badge-arb">ARB</span>' if r["has_arb"] else '<span class="badge-no">—</span>'
            if not r["p_ok"] or not r["k_ok"]:
                err = r["p_err"] or r["k_err"] or "no market"
                status = f'<span class="dim" title="{err}">err</span>'
            size_lab = "✓" if r["has_arb"] else ("—" if r["p_ok"] and r["k_ok"] else "—")
            # poll & gap cells
            if show_poll:
                poll_s = f"{r['poll_dem']:.1f}%" if r["poll_dem"] is not None else '<span class="dim">—</span>'
                if r["poll_dem"] is not None:
                    poll_s += f'<div class="book-lbl">{r["rating"]}</div>' if r["rating"] else ""
                else:
                    poll_s += f'<div class="book-lbl">{r["rating"] or "add to forecasts.csv"}</div>'
                if r["gap"] is not None:
                    gap_c = r["gap"]
                    gap_cls = "edge-pos" if gap_c > 1 else ("edge-neg" if gap_c < -1 else "dim")
                    gap_s = f'<span class="{gap_cls}">{gap_c:+.1f}</span>'
                    gap_s += f'<div class="book-lbl">mkt {r["market_avg"]:.1f}%</div>'
                else:
                    gap_s = '<span class="dim">—</span>'
            if show_poll:
                body += f"""<tr>
                <td><div class="race-name">{r["abbr"]} <span style="font-weight:400;color:#8a919e">{r["race"].replace(r["abbr"],"").replace("(","").replace(")","").strip()}</span></div><div class="race-note">{r["note"]}</div><div class="book-lbl">{r["rating"]}</div></td>
                <td>{cell(r["p_dem_ask"], is_best_poly_dem, r["p_dem_bid"])}</td>
                <td>{cell(r["k_dem_ask"], is_best_kal_dem, r["k_dem_bid"])}</td>
                <td>{cell(r["p_rep_ask"], is_best_poly_rep, r["p_rep_bid"])}</td>
                <td>{cell(r["k_rep_ask"], is_best_kal_rep, r["k_rep_bid"])}</td>
                <td style="text-align:center">{poll_s}</td>
                <td style="text-align:center">{gap_s}</td>
                <td style="max-width:170px;white-space:normal;font-size:11px;color:#8a919e">{r["best_label"] or '<span class="dim">—</span>'}</td>
                <td>{edge_html}</td>
                <td>{status}</td>
                </tr>"""
            else:
                body += f"""<tr>
                <td><div class="race-name">{r["abbr"]} <span style="font-weight:400;color:#8a919e">{r["race"].replace(r["abbr"],"").replace("(","").replace(")","").strip()}</span></div><div class="race-note">{r["note"]}</div></td>
                <td>{cell(r["p_dem_ask"], is_best_poly_dem, r["p_dem_bid"])}</td>
                <td>{cell(r["k_dem_ask"], is_best_kal_dem, r["k_dem_bid"])}</td>
                <td>{cell(r["p_rep_ask"], is_best_poly_rep, r["p_rep_bid"])}</td>
                <td>{cell(r["k_rep_ask"], is_best_kal_rep, r["k_rep_bid"])}</td>
                <td style="max-width:190px;white-space:normal;font-size:11px;color:#8a919e">{r["best_label"] or '<span class="dim">—</span>'}</td>
                <td>{edge_html}</td>
                <td>{size_lab}</td>
                <td>{status}</td>
                </tr>"""
        foot = "</tbody></table></div>"
        st.markdown(head+body+foot, unsafe_allow_html=True)
        st.caption("Green = best ask for that outcome. Edge uses asks + fees: Poly taker % + Kalshi base×price×(1-price). Size = Kalshi ask size or volume proxy. Ohio example now ~99.5¢ total → no arb after fees.")
    # spread chart — OddsJam-style bar
    if any(r["spread"] is not None for r in rows):
        fig = go.Figure()
        states = [r["abbr"] for r in rows if r["spread"] is not None]
        spreads = [r["spread"] for r in rows if r["spread"] is not None]
        colors = ["#00e5a0" if r["has_arb"] else "#3b82ff" for r in rows if r["spread"] is not None]
        fig.add_bar(x=states, y=spreads, marker_color=colors, name="Poly−Kal Dem spread")
        fig.add_hline(y=0, line_color="#2a303c")
        fig.update_layout(height=220, margin=dict(l=10,r=10,t=10,b=10), yaxis_title="Spread ¢", plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)")
        fig.update_yaxes(gridcolor="#1e252f"); fig.update_xaxes(gridcolor="#1e252f")
        st.plotly_chart(fig, use_container_width=True)

with tab_paper:
    st.markdown("#### Paper trade — fake $10k, live best asks, no keys")
    colA, colB = st.columns([1,1.2], gap="large")
    with colA:
        with st.form("paper_buy"):
            race_names = [r["race"] for r in rows if r["p_ok"] or r["k_ok"]]
            if not race_names:
                st.warning("No markets loaded — check APIs.")
                race_names = [r["state"] for r in RACES]
            race_sel = st.selectbox("Race", race_names, index=0)
            venue = st.selectbox("Venue", ["Polymarket", "Kalshi"])
            side = st.selectbox("Side", ["Dem", "Rep"])
            size = st.number_input("Contracts ($1 notional each)", min_value=1, max_value=1000, value=10, step=1)
            st.caption("Price = current ask. Fee added to cost. Ledger only — no execution.")
            submitted = st.form_submit_button("Paper Buy", use_container_width=True)
            if submitted:
                r = next((x for x in rows if x["race"]==race_sel), None)
                if not r:
                    st.error("Race not found in live scan.")
                else:
                    price = None
                    if venue=="Polymarket":
                        if side=="Dem": price = r["p_dem_ask"] or r["poly_dem"]
                        else: price = (r["p"]["rep"]["ask"] if r["p"]["ok"] and r["p"]["rep"] and r["p"]["rep"]["ask"] else (1-r["poly_dem"] if r["poly_dem"] else None))
                        fee = poly_fee * (price or 0)
                    else:
                        if side=="Dem": price = r["k_dem_ask"] if r["k_dem_ask"] is not None else r["kal_dem"]
                        else: price = r["k_rep_ask"] if r["k_rep_ask"] is not None else (1-r["kal_dem"] if r["kal_dem"] is not None else None)
                        fee = kal_fee_dollars(price, kal_base) if price is not None else 0
                    if price is None:
                        st.error("No price for that venue/side — race may have no Kalshi market yet.")
                    else:
                        fee_dollars = fee * size
                        cost = price * size + fee_dollars
                        if cost > st.session_state.cash:
                            st.error(f"Not enough cash: need ${cost:.2f}, have ${st.session_state.cash:.2f}")
                        else:
                            st.session_state.cash -= cost
                            st.session_state.positions.append({"race": race_sel, "venue": venue, "side": side, "price": price, "size": size, "cost": cost, "fee": fee, "time": datetime.now(timezone.utc).isoformat()})
                            st.session_state.fills.append({"race": race_sel, "venue": venue, "side": side, "price": price, "size": size, "cost": cost, "fee": fee})
                            st.success(f"Bought {size} {side} on {venue} {race_sel} @ {price*100:.1f}¢ (fee {fee*100:.1f}¢) — cost ${cost:.2f}")
                            st.rerun()
        st.divider()
        st.markdown(f"**Cash:** ${st.session_state.cash:,.2f} · **Positions:** {len(st.session_state.positions)}")
        if st.session_state.positions:
            pdf = pd.DataFrame(st.session_state.positions)
            pdf["price¢"] = (pdf["price"]*100).round(1)
            pdf["cost$"] = pdf["cost"].round(2)
            st.dataframe(pdf[["race","venue","side","price¢","size","cost$"]], hide_index=True, use_container_width=True)
            if st.button("Close all (mark to mid)"):
                for pos in list(st.session_state.positions):
                    r = next((x for x in rows if x["race"]==pos["race"]), None)
                    if not r: continue
                    cur = None
                    if pos["venue"]=="Polymarket": cur = r["poly_dem"] if pos["side"]=="Dem" else (1-r["poly_dem"] if r["poly_dem"] else None)
                    else: cur = r["kal_dem"] if pos["side"]=="Dem" else (1-r["kal_dem"] if r["kal_dem"] else None)
                    if cur is not None:
                        proceeds = cur * pos["size"]
                        st.session_state.cash += proceeds
                st.session_state.positions = []
                st.rerun()
    with colB:
        if st.session_state.fills:
            equity = []
            cash = 10000
            for f in st.session_state.fills:
                cash -= f["cost"]
                equity.append(cash)
            fig2 = go.Figure()
            fig2.add_trace(go.Scatter(y=equity, mode="lines+markers", name="Cash after buys"))
            fig2.add_hline(y=10000, line_dash="dash", line_color="#2a303c", annotation_text="Start $10k")
            fig2.update_layout(height=260, margin=dict(l=10,r=10,t=10,b=10), yaxis_title="$", plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)")
            fig2.update_yaxes(gridcolor="#1e252f"); fig2.update_xaxes(gridcolor="#1e252f", title="Fills")
            st.plotly_chart(fig2, use_container_width=True)
        else:
            st.info("No paper trades yet — pick a race on the left and buy. Ohio Dem on Kalshi 53¢ ask vs Poly 52¢ ask to test spread.")
        st.caption("Paper only. Best price green in Odds Screen tells you where to buy cheapest.")

with tab_polls:
    st.markdown("#### Polls vs Market — all races (from `data/forecasts.csv` + Ohio detail)")
    st.caption("Edit `data/forecasts.csv` (poll_dem per state, 270toWin rating) and `data/polls.csv` for Ohio detail — cached 1h. Gap = market avg − poll Dem %." )
    # summary table for all races
    try:
        summ = []
        for r in rows:
            poll_s = f"{r['poll_dem']:.1f}%" if r["poll_dem"] is not None else "—"
            m_s = f"{r['market_avg']:.1f}%" if r["market_avg"] is not None else "—"
            gap_s = f"{r['gap']:+.1f}" if r["gap"] is not None else "—"
            same = "market more Dem" if r["gap"] is not None and r["gap"]>0 else "poll more Dem" if r["gap"] is not None and r["gap"]<0 else ""
            summ.append({"Race": r["race"], "Rating": r["rating"] or "—", "Poll Dem": poll_s, "Market avg": m_s, "Gap": gap_s, "Delta": same})
        st.dataframe(pd.DataFrame(summ), hide_index=True, use_container_width=True)
        st.caption("Are all prices same delta? If every Gap is +3pts, books are uniform. If Maine Gap +8 and Ohio +3.5, markets pricing Maine more Dem than polls vs Ohio.")
    except Exception as e:
        st.warning(f"Could not build gap summary: {e}")
    st.divider()
    st.markdown("#### Ohio detail — raw polls")
    st.caption("From `data/polls.csv` (4 polls).")
    try:
        ppath = Path(__file__).parent / "data" / "polls.csv"
        dfp = pd.read_csv(ppath)
        dfp.columns = [c.strip().lower() for c in dfp.columns]
        avg_b = dfp["brown"].mean(); avg_h = dfp["husted"].mean()
        ohio = next((r for r in rows if r["abbr"] == "OH"), None)
        if ohio and ohio["poly_dem"] is not None and ohio["kal_dem"] is not None:
            m_avg = (ohio["poly_dem"] + ohio["kal_dem"]) / 2 * 100
            gap = m_avg - avg_b
            st.metric("RCP-style avg", f"Brown {avg_b:.1f}% — Husted {avg_h:.1f}%", f"Brown {avg_b-avg_h:+.1f} vs market Dem {gap:+.1f}")
        elif ohio and (ohio["poly_dem"] is not None or ohio["kal_dem"] is not None):
            m_single = ohio["poly_dem"] if ohio["poly_dem"] is not None else ohio["kal_dem"]
            m_avg = m_single * 100
            gap = m_avg - avg_b
            st.metric("RCP-style avg", f"Brown {avg_b:.1f}% — Husted {avg_h:.1f}%", f"Brown {avg_b-avg_h:+.1f} vs market Dem {gap:+.1f} (one venue only)")
        else:
            m_avg = None
            st.metric("RCP-style avg", f"Brown {avg_b:.1f}% — Husted {avg_h:.1f}%", f"Brown {avg_b-avg_h:+.1f} vs market Dem — (no live price)")
        sdf = dfp.sort_values("date", ascending=False)
        sdf["spread"] = sdf["brown"] - sdf["husted"]
        sdf["spread"] = sdf["spread"].apply(lambda x: f"Brown +{x:.0f}" if x>0 else f"Husted +{-x:.0f}" if x<0 else "Tie")
        st.dataframe(sdf.rename(columns={"date":"Date","pollster":"Pollster","sample":"Sample","brown":"Brown %","husted":"Husted %","moe":"MoE", "spread":"Spread"}), hide_index=True, use_container_width=True)
        if m_avg is not None:
            st.write(f"Market avg Dem {m_avg:.1f}% vs Poll avg Brown {avg_b:.1f}% → gap {m_avg-avg_b:+.1f} pts ({'market more Dem' if m_avg>avg_b else 'polls more Dem'})")
        else:
            st.write(f"Poll avg Brown {avg_b:.1f}% — no live market avg available (check Poly/Kalshi API).")
    except Exception as e:
        st.warning(f"Could not read data/polls.csv: {e}")
    st.caption("Next: we can add a backtest toggle — 'what if you faded polls vs market when gap >4pts in 2024?'")

st.caption("Sources: Polymarket Gamma `ohio-senate-election-winner` + Kalshi `SENATEOHS-26` + `SENATE*-26` (404 if no market yet) · Polls: `data/polls.csv` · Fees: Poly taker ~2% of price, Kalshi 7%×price×(1-price) · Paper only, not financial advice.")
st.markdown("""
<div style="font-size:11px;color:#8a919e;border-top:1px solid #2a303c;padding-top:8px;margin-top:12px">
<strong>Disclaimer:</strong> Paper trading only — no keys, no execution. Read-only scanner for educational purposes.
Not financial advice. Arb math uses public asks/mids + fee estimates (Poly 2% taker, Kalshi 7%·price·(1-price)); actual fees, slippage, and size may differ. Verify prices on Polymarket and Kalshi before trading. Political event contracts are regulated (CFTC) and may be restricted by jurisdiction.
</div>
""", unsafe_allow_html=True)
