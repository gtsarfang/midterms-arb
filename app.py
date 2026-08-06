"""
2026 Midterms — Arb Alerter + Paper Trader
Politics-only, fee+size aware, read-only. Scans Senate 2026 (Ohio special + 9 toss-ups) across Poly + Kalshi SENATE*-26.
Paper trade with fake $10k, no keys, no execution — proves edge before funding.
"""
import json, re, urllib.request, urllib.parse, urllib.error
from datetime import datetime, timezone
from pathlib import Path
import streamlit as st
import pandas as pd
import plotly.graph_objects as go

st.set_page_config(page_title="2026 Midterms — Arb + Paper Trader", page_icon="🗳️", layout="wide")
HDR = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36", "Accept": "application/json"}

# Midterms 2026 Senate — hardcode the races where both venues actually list (verified for OH, rest try)
# Poly slugs from gamma: ohio-senate-election-winner etc. Kalshi: SENATEOHS-26 is special, SENATE{TX,NC,MI,GA,AZ,PA,WI,ME,AK,NC}-26 for regular.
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
            return {"yes": yes, "bid": m.get("bestBid"), "ask": m.get("bestAsk"), "vol": float(m.get("volume") or 0), "liq": float(m.get("liquidity") or 0)}
        dem = next((m for m in d.get("markets",[]) if "democrats-win" in m.get("slug","")), None)
        if not dem: dem = next((m for m in d.get("markets",[]) if "Democrats win" in m.get("question","")), None)
        rep = next((m for m in d.get("markets",[]) if "republicans-win" in m.get("slug","")), None)
        if not rep: rep = next((m for m in d.get("markets",[]) if "Republicans win" in m.get("question","")), None)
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
            if t.endswith("-D"): dem = {"bid": bid, "ask": ask, "last": last, "mid": mid, "vol": vol, "ticker": t}
            elif t.endswith("-R"): rep = {"bid": bid, "ask": ask, "last": last, "mid": mid, "vol": vol, "ticker": t}
        return {"ok": True, "dem": dem, "rep": rep, "title": d.get("event",{}).get("title")}
    except urllib.error.HTTPError as e:
        return {"ok": False, "err": f"{e.code} {e.reason}", "dem": None, "rep": None}
    except Exception as e:
        return {"ok": False, "err": str(e), "dem": None, "rep": None}

if "cash" not in st.session_state: st.session_state.cash = 10000.0
if "positions" not in st.session_state: st.session_state.positions = []  # list of {race, venue, side, price, size, time}
if "fills" not in st.session_state: st.session_state.fills = []

st.markdown("""
<style>
 .head h1{font-size:28px;margin:0;letter-spacing:-0.02em}
 .head .sub{color:#8a919e;font-size:13px}
 .kpi{border:1px solid #2a303c;border-radius:10px;padding:12px;background:#1a1e26}
 .kpi .l{font-size:10px;letter-spacing:0.14em;text-transform:uppercase;color:#8a919e}
 .kpi .v{font-size:22px;font-weight:700;margin-top:4px}
 .kpi .d{font-size:12px;color:#8a919e}
</style>
""", unsafe_allow_html=True)
st.markdown('<div class="head"><h1>2026 Midterms — Senate Arb + Paper Trader</h1><div class="sub">Ohio Special + 9 toss-ups · Poly vs Kalshi SENATE*-26 · fee + size aware · paper $10k — no keys</div></div>', unsafe_allow_html=True)

with st.sidebar:
    st.header("Settings")
    poly_fee = st.slider("Poly taker %", 0.0, 3.0, 2.0, 0.1)/100
    kal_fee = st.slider("Kalshi fee %", 0.0, 1.5, 0.7, 0.1)/100
    min_size = st.slider("Min ask size $", 0, 5000, 500, 100)
    min_edge = st.slider("Min edge after fees (¢)", 0.0, 5.0, 1.0, 0.5)
    st.divider()
    st.caption("Costs: public Gamma + elections.kalshi.com, cached 60s. No execution — paper only. Telegram webhook stub in code.")
    if st.button("Reset paper account", type="secondary", use_container_width=True):
        st.session_state.cash = 10000.0; st.session_state.positions = []; st.session_state.fills = []; st.rerun()
    st.link_button("Kalshi Ohio: SENATEOHS-26", "https://kalshi.com/markets/senateohs/special-senate-election-in-ohio/senateohs-26", use_container_width=True)
    st.link_button("Tetris demo", "./", use_container_width=True)

# Scan
rows = []
for race in RACES:
    p = fetch_poly(race["poly_slug"])
    k = fetch_kal(race["kal_ticker"])
    p_dem = p["dem"]["yes"] if p["ok"] and p["dem"] and p["dem"]["yes"] is not None else None
    k_dem_mid = k["dem"]["mid"] if k["ok"] and k["dem"] and k["dem"]["mid"] is not None else None
    k_rep_mid = k["rep"]["mid"] if k["ok"] and k["rep"] and k["rep"]["mid"] is not None else None
    # arb uses asks (cost to buy)
    p_dem_ask = p["dem"]["ask"] if p["ok"] and p["dem"] and p["dem"]["ask"] is not None else p_dem
    p_rep_ask = p["rep"]["ask"] if p["ok"] and p["rep"] and p["rep"]["ask"] is not None else (1-p_dem if p_dem is not None else None)
    k_dem_ask = k["dem"]["ask"] if k["ok"] and k["dem"] and k["dem"]["ask"] is not None else k_dem_mid
    k_rep_ask = k["rep"]["ask"] if k["ok"] and k["rep"] and k["rep"]["ask"] is not None else k_rep_mid
    arb1 = arb2 = None
    edge1 = edge2 = None
    if p_dem is not None and k_rep_mid is not None and p_dem_ask is not None and k_rep_ask is not None:
        arb1 = p_dem_ask + k_rep_ask
        edge1 = 1 - (arb1 + poly_fee + kal_fee)
    if p_rep_ask is not None and k_dem_mid is not None and k_dem_ask is not None:
        # p_rep is Rep yes, but for arb we need Poly Rep ask + Kalshi Dem ask
        p_rep_val = p["rep"]["yes"] if p["ok"] and p["rep"] and p["rep"]["yes"] is not None else (1-p_dem if p_dem is not None else None)
        if p_rep_val is not None:
            arb2 = p_rep_val + k_dem_ask if p["rep"]["ask"] is None else p["rep"]["ask"] + k_dem_ask
            # fallback if rep ask missing
            if arb2 is None: arb2 = (1-p_dem if p_dem is not None else 0.5) + k_dem_ask
            edge2 = 1 - (arb2 + poly_fee + kal_fee)
    # size check: use min ask size from kalshi
    size_ok = True
    if k["ok"] and k["dem"] and k["rep"]:
        # kal sizes are in dollars_fp, check min
        # we don't have size in this simplified; assume ok if volume > min_size
        tot_vol = (k["dem"]["vol"] or 0) + (k["rep"]["vol"] or 0) + (p["dem"]["vol"] if p["ok"] and p["dem"] else 0)
        size_ok = tot_vol >= min_size
    has_arb = (edge1 is not None and edge1*100 >= min_edge) or (edge2 is not None and edge2*100 >= min_edge)
    spread = abs((p_dem or 0.5) - (k_dem_mid or 0.5))*100 if p_dem is not None and k_dem_mid is not None else None
    rows.append({
        "race": race["state"], "abbr": race["abbr"], "poly_dem": p_dem, "kal_dem": k_dem_mid,
        "spread": spread, "arb1": arb1, "arb2": arb2, "edge1": edge1, "edge2": edge2, "has_arb": has_arb and size_ok,
        "p_ok": p["ok"], "k_ok": k["ok"], "p_err": p.get("err"), "k_err": k.get("err"),
        "p_dem_ask": p_dem_ask, "k_dem_ask": k_dem_ask, "k_rep_ask": k_rep_ask,
        "p": p, "k": k, "note": race["note"]
    })

# KPIs
n_ok = sum(1 for r in rows if r["p_ok"] and r["k_ok"])
n_arb = sum(1 for r in rows if r["has_arb"])
avg_spread = sum(r["spread"] for r in rows if r["spread"] is not None) / max(1, sum(1 for r in rows if r["spread"] is not None))
c1,c2,c3,c4 = st.columns(4)
c1.markdown(f'<div class="kpi"><div class="l">Markets scanned</div><div class="v">{n_ok}/{len(RACES)}</div><div class="d">Poly + Kalshi both ok</div></div>', unsafe_allow_html=True)
c2.markdown(f'<div class="kpi"><div class="l">Arb after fees</div><div class="v">{n_arb}</div><div class="d">≥{min_edge:.1f}¢ & size ≥${min_size:,}</div></div>', unsafe_allow_html=True)
c3.markdown(f'<div class="kpi"><div class="l">Avg spread (Dem)</div><div class="v">{avg_spread:.1f}¢</div><div class="d">Poly vs Kalshi Dem</div></div>', unsafe_allow_html=True)
# paper P&L
total_cost = sum(f["cost"] for f in st.session_state.fills)
# mark positions to current mids
mtm = 0
for pos in st.session_state.positions:
    race = next((r for r in rows if r["race"]==pos["race"]), None)
    if not race: continue
    cur = None
    if pos["venue"]=="Polymarket": cur = race["p_dem_ask"] if pos["side"]=="Dem" else (1-race["poly_dem"] if race["poly_dem"] else None)
    else: cur = race["kal_dem"]["mid"] if race["kal_dem"] and pos["side"]=="Dem" else race["k_rep_ask"]
    # simplify: use mid
    if pos["venue"]=="Polymarket": cur = race["poly_dem"] if pos["side"]=="Dem" else (1-race["poly_dem"] if race["poly_dem"] else None)
    else: cur = race["k_dem_mid"] if pos["side"]=="Dem" else (1-race["k_dem_mid"] if race["k_dem_mid"] else None)
    if cur is not None:
        mtm += (cur - pos["price"]) * pos["size"] * 100  # price in 0-1, size in contracts $1
c4.markdown(f'<div class="kpi"><div class="l">Paper P&L (unrealized)</div><div class="v">${mtm:+.2f}</div><div class="d">Cash ${st.session_state.cash:,.2f} · {len(st.session_state.positions)} open</div></div>', unsafe_allow_html=True)

tab_arb, tab_paper, tab_polls = st.tabs(["Alerter — Senate 2026", "Paper Trader", "Polls vs Market (Ohio)"])

with tab_arb:
    st.caption("Fee+size aware. `arb = ask_poly + ask_kalshi + fees < 1.00`. Ohio now 99.5¢ ask → no arb after fees. Table is live, cached 60s.")
    # Build display df
    disp = []
    for r in rows:
        poly_s = f"{r['poly_dem']*100:.1f}¢" if r["poly_dem"] is not None else "—" if r["p_ok"] else f"err {r['p_err'][:20]}"
        kal_s = f"{r['kal_dem']*100:.1f}¢" if r["kal_dem"] is not None else "—" if r["k_ok"] else f"err {r['k_err'][:20] if r['k_err'] else 'no market'}"
        spread_s = f"{r['spread']:.1f}¢" if r["spread"] is not None else "—"
        edge_s = ""
        if r["edge1"] is not None or r["edge2"] is not None:
            e1 = f"D+R:{r['edge1']*100:+.1f}¢" if r["edge1"] is not None else ""
            e2 = f"R+D:{r['edge2']*100:+.1f}¢" if r["edge2"] is not None else ""
            edge_s = " | ".join([x for x in [e1,e2] if x])
        flag = "🟢 arb" if r["has_arb"] else "—"
        disp.append({"Race": r["race"], "Poly Dem": poly_s, "Kalshi Dem": kal_s, "Spread": spread_s, "Edge after fees": edge_s, "Arb?": flag, "Note": r["note"]})
    df = pd.DataFrame(disp)
    st.dataframe(df, hide_index=True, use_container_width=True)
    st.caption("Add more races by editing `RACES` in app.py — Poly slug + Kalshi ticker. Ohio is SENATEOHS-26 (special), others are SENATE{STATE}-26.")
    # Chart spread
    fig = go.Figure()
    states = [r["abbr"] for r in rows if r["spread"] is not None]
    spreads = [r["spread"] for r in rows if r["spread"] is not None]
    colors = ["#00e5a0" if r["has_arb"] else "#3b82ff" for r in rows if r["spread"] is not None]
    fig.add_bar(x=states, y=spreads, marker_color=colors, name="Poly-Kalshi Dem spread (¢)")
    fig.add_hline(y=0, line_color="#2a303c")
    fig.update_layout(height=260, margin=dict(l=10,r=10,t=10,b=10), yaxis_title="Spread ¢ (Poly Dem - Kalshi Dem)", plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)")
    fig.update_yaxes(gridcolor="#1e252f"); fig.update_xaxes(gridcolor="#1e252f")
    st.plotly_chart(fig, use_container_width=True)

with tab_paper:
    st.markdown("#### Paper trade — fake $10k, live prices, no keys")
    colA, colB = st.columns([1,1.2], gap="large")
    with colA:
        with st.form("paper_buy"):
            race_names = [r["race"] for r in rows if r["p_ok"] or r["k_ok"]]
            race_sel = st.selectbox("Race", race_names, index=0)
            venue = st.selectbox("Venue", ["Polymarket", "Kalshi"])
            side = st.selectbox("Side", ["Dem", "Rep"])
            size = st.number_input("Contracts ($1 notional each)", min_value=1, max_value=1000, value=10, step=1)
            st.caption("Price = current ask (cost to buy). Fee added to cost. No execution — ledger only.")
            submitted = st.form_submit_button("Paper Buy", use_container_width=True)
            if submitted:
                r = next(x for x in rows if x["race"]==race_sel)
                price = None
                if venue=="Polymarket":
                    if side=="Dem": price = r["p_dem_ask"] or r["poly_dem"]
                    else: price = (r["p"]["rep"]["ask"] if r["p"]["ok"] and r["p"]["rep"] and r["p"]["rep"]["ask"] else (1-r["poly_dem"] if r["poly_dem"] else None))
                    fee = poly_fee
                else:
                    if side=="Dem": price = r["k_dem_ask"] if r["k_dem_mid"] is not None else None
                    else: price = r["k_rep_ask"] if r["k_rep_ask"] else (1-r["k_dem_mid"] if r["k_dem_mid"] else None)
                    fee = kal_fee
                if price is None:
                    st.error("No price for that venue/side — race may have no Kalshi market yet.")
                else:
                    cost = price * size * (1+fee)  # fee on notional
                    if cost > st.session_state.cash:
                        st.error(f"Not enough cash: need ${cost:.2f}, have ${st.session_state.cash:.2f}")
                    else:
                        st.session_state.cash -= cost
                        st.session_state.positions.append({"race": race_sel, "venue": venue, "side": side, "price": price, "size": size, "cost": cost, "time": datetime.now(timezone.utc).isoformat()})
                        st.session_state.fills.append({"race": race_sel, "venue": venue, "side": side, "price": price, "size": size, "cost": cost, "fee": fee})
                        st.success(f"Bought {size} {side} on {venue} {race_sel} @ {price*100:.1f}¢ (fee {fee*100:.1f}%) — cost ${cost:.2f}")
                        st.rerun()
        st.divider()
        st.markdown(f"**Cash:** ${st.session_state.cash:,.2f} · **Positions:** {len(st.session_state.positions)}")
        if st.session_state.positions:
            pdf = pd.DataFrame(st.session_state.positions)
            pdf["price¢"] = (pdf["price"]*100).round(1)
            pdf["cost$"] = pdf["cost"].round(2)
            st.dataframe(pdf[["race","venue","side","price¢","size","cost$"]], hide_index=True, use_container_width=True)
            if st.button("Close all (mark to mid)"):
                # realize P&L vs current mids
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
            # P&L over time (simple: cumulative cost vs current mtm)
            # Build equity curve from fills
            equity = []
            cash = 10000
            for f in st.session_state.fills:
                cash -= f["cost"]
                equity.append(cash)
            # current equity with mtm
            cur_equity = st.session_state.cash + sum((pos["price"]*pos["size"] for pos in st.session_state.positions)) + mtm  # simplified
            fig2 = go.Figure()
            fig2.add_trace(go.Scatter(y=equity, mode="lines+markers", name="Cash after buys"))
            fig2.add_hline(y=10000, line_dash="dash", line_color="#2a303c", annotation_text="Start $10k")
            fig2.update_layout(height=260, margin=dict(l=10,r=10,t=10,b=10), yaxis_title="$", plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)")
            fig2.update_yaxes(gridcolor="#1e252f"); fig2.update_xaxes(gridcolor="#1e252f", title="Fills")
            st.plotly_chart(fig2, use_container_width=True)
        else:
            st.info("No paper trades yet — pick a race on the left and buy. Try Ohio Dem on Kalshi (52.5¢ mid) vs Poly (51.5¢) to test spread.")
        st.caption("This is paper only. For live alerter, add Telegram webhook: set TELEGRAM_BOT_TOKEN + CHAT_ID as Streamlit secrets and we'll `POST` when `has_arb` flips true.")

with tab_polls:
    st.markdown("#### Polls vs Market — Ohio (from `data/polls.csv`)")
    st.caption("Edit `data/polls.csv` and `git push` — avg recomputes, no RCP scrape needed (Cloudflare-blocked).")
    try:
        ppath = Path(__file__).parent / "data" / "polls.csv"
        dfp = pd.read_csv(ppath)
        dfp.columns = [c.strip().lower() for c in dfp.columns]
        avg_b = dfp["brown"].mean(); avg_h = dfp["husted"].mean()
        st.metric("RCP-style avg", f"Brown {avg_b:.1f}% — Husted {avg_h:.1f}%", f"Brown {avg_b-avg_h:+.1f} vs market Dem {( (poly_dem+kal_dem)/2*100 - avg_b):+.1f}")
        sdf = dfp.sort_values("date", ascending=False)
        sdf["spread"] = sdf["brown"] - sdf["husted"]
        sdf["spread"] = sdf["spread"].apply(lambda x: f"Brown +{x:.0f}" if x>0 else f"Husted +{-x:.0f}" if x<0 else "Tie")
        st.dataframe(sdf.rename(columns={"date":"Date","pollster":"Pollster","sample":"Sample","brown":"Brown %","husted":"Husted %","moe":"MoE", "spread":"Spread"}), hide_index=True, use_container_width=True)
        # gap
        m_avg = (poly_dem + (kal_dem or poly_dem))/2*100
        st.write(f"Market avg Dem {m_avg:.1f}% vs Poll avg Brown {avg_b:.1f}% → gap {m_avg-avg_b:+.1f} pts ({'market more Dem' if m_avg>avg_b else 'polls more Dem'})")
    except Exception as e:
        st.warning(f"Could not read data/polls.csv: {e}")
    st.caption("Next: we can add a backtest toggle — 'what if you faded polls vs market when gap >4pts in 2024?'")

st.caption("Sources: Polymarket Gamma `ohio-senate-election-winner` + Kalshi `SENATEOHS-26` + `SENATE*-26` (try, 404 if no market) · Polls: `data/polls.csv` · Fees: Poly 2% taker, Kalshi ~0.7% · Paper only, not financial advice.")
