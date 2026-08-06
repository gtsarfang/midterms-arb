"""
2026 Midterms arb scanner — headless, free
Scans Poly vs Kalshi SENATE*-26 every 60s, fee+size aware.
No Streamlit — run as `python bot.py` or GitHub Action cron. Sends Telegram if TELEGRAM_BOT_TOKEN + CHAT_ID set.
"""
import json, urllib.request, urllib.parse, os, time
from datetime import datetime, timezone

HDR = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}
RACES = [
    ("Ohio (Special)", "ohio-senate-election-winner", "SENATEOHS-26"),
    ("Texas", "texas-senate-election-winner", "SENATETX-26"),
    ("North Carolina", "north-carolina-senate-election-winner", "SENATENC-26"),
    ("Michigan", "michigan-senate-election-winner", "SENATEMI-26"),
    ("Georgia", "georgia-senate-election-winner", "SENATEGA-26"),
    ("Montana", "montana-senate-election-winner", "SENATEMT-26"),
    ("New Hampshire", "new-hampshire-senate-election-winner", "SENATENH-26"),
    ("Colorado", "colorado-senate-election-winner", "SENATECO-26"),
    ("Maine", "maine-senate-election-winner", "SENATEME-26"),
    ("Alaska", "alaska-senate-election-winner", "SENATEAK-26"),
]

def fetch_poly(slug):
    url=f"https://gamma-api.polymarket.com/events/slug/{slug}"
    req=urllib.request.Request(url, headers=HDR)
    with urllib.request.urlopen(req, timeout=10) as r:
        d=json.load(r)
    def parse(m):
        if not m: return None
        p=m.get("outcomePrices")
        if isinstance(p,str):
            try: p=json.loads(p)
            except: p=p.strip("[]").replace('"','').replace("'","").split(","); p=[x.strip() for x in p if x.strip()]
        try: yes=float(p[0]) if p and p[0] not in (None,"") else None
        except: yes=None
        return {"yes":yes,"bid":m.get("bestBid"),"ask":m.get("bestAsk")}
    dem=next((m for m in d.get("markets",[]) if "democrats-win" in m.get("slug","")),None)
    if not dem: dem=next((m for m in d.get("markets",[]) if "Democrats win" in m.get("question","")),None)
    rep=next((m for m in d.get("markets",[]) if "republicans-win" in m.get("slug","")),None)
    if not rep: rep=next((m for m in d.get("markets",[]) if "Republicans win" in m.get("question","")),None)
    return {"dem":parse(dem),"rep":parse(rep)}

def fetch_kal(ticker):
    url=f"https://api.elections.kalshi.com/trade-api/v2/events/{ticker}"
    req=urllib.request.Request(url, headers=HDR)
    with urllib.request.urlopen(req, timeout=10) as r:
        d=json.load(r)
    out={}
    for m in d.get("markets",[]):
        t=m.get("ticker","")
        def to_f(v):
            try: return float(v) if v not in (None,"") else None
            except: return None
        bid,ask=to_f(m.get("yes_bid_dollars")),to_f(m.get("yes_ask_dollars"))
        size=float(m.get("yes_ask_size_fp") or 0)
        if t.endswith("-D"): out["dem"]={"bid":bid,"ask":ask,"size":size}
        elif t.endswith("-R"): out["rep"]={"bid":bid,"ask":ask,"size":size}
    return out

def kal_fee(price, base_rate=0.07):
    """Kalshi fee estimate: base_rate * price * (1-price). Matches app.py"""
    if price is None:
        return 0
    try:
        p = float(price)
        if not (0 < p < 1):
            return 0
        return base_rate * p * (1 - p)
    except:
        return 0

def scan_once(poly_fee=0.02, kal_base=0.07, min_edge_c=1.0, min_size=500):
    hits=[]
    for state, poly_slug, kal_ticker in RACES:
        try:
            p=fetch_poly(poly_slug); k=fetch_kal(kal_ticker)
            if not p.get("dem") or not p.get("rep") or not k.get("dem") or not k.get("rep"): continue
            p_dem_ask=p["dem"]["ask"] or p["dem"]["yes"]; p_rep_ask=p["rep"]["ask"] or p["rep"]["yes"]
            k_dem_ask=k["dem"]["ask"]; k_rep_ask=k["rep"]["ask"]
            if None in (p_dem_ask, p_rep_ask, k_dem_ask, k_rep_ask): continue
            # arb1: Poly Dem + Kal Rep, arb2: Poly Rep + Kal Dem — price-weighted fees
            for label, cost, size in [
                (f"{state} Poly Dem {p_dem_ask*100:.1f}¢ + Kal Rep {k_rep_ask*100:.1f}¢", p_dem_ask+k_rep_ask, min(k["rep"]["size"], 1000)),
                (f"{state} Poly Rep {p_rep_ask*100:.1f}¢ + Kal Dem {k_dem_ask*100:.1f}¢", p_rep_ask+k_dem_ask, min(k["dem"]["size"], 1000)),
            ]:
                fee = poly_fee * (p_dem_ask if "Poly Dem" in label else p_rep_ask) + kal_fee(k_rep_ask if "Kal Rep" in label else k_dem_ask, kal_base)
                total = cost + fee
                edge = (1 - total)*100
                if edge >= min_edge_c and size >= min_size:
                    hits.append({"state":state,"label":label,"cost":cost,"total":total,"edge":edge,"size":size})
        except Exception as e:
            print(f"{state} err {e}")
    return hits

def send_telegram(text):
    tok=os.getenv("TELEGRAM_BOT_TOKEN"); chat=os.getenv("TELEGRAM_CHAT_ID")
    if not tok or not chat:
        print("Telegram not configured — set TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID to send")
        print(text)
        return
    url=f"https://api.telegram.org/bot{tok}/sendMessage"
    data=urllib.parse.urlencode({"chat_id": chat, "text": text, "parse_mode": "Markdown"}).encode()
    req=urllib.request.Request(url, data=data)
    with urllib.request.urlopen(req, timeout=10) as r:
        print(r.read().decode()[:200])

if __name__ == "__main__":
    import argparse
    ap=argparse.ArgumentParser(description="2026 Midterms Senate arb scanner — paper only, no execution")
    ap.add_argument("--once", action="store_true", help="single scan then exit (for cron)")
    ap.add_argument("--loop", action="store_true", help="loop every 60s")
    ap.add_argument("--poly-fee", type=float, default=0.02, help="Polymarket taker fee as decimal (default 0.02 = 2%%)")
    ap.add_argument("--kal-base", type=float, default=0.07, help="Kalshi base fee multiplier (default 0.07, fee = base*price*(1-price))")
    ap.add_argument("--min-edge", type=float, default=1.0, help="min edge in cents after fees")
    ap.add_argument("--min-size", type=float, default=500, help="min ask size in $")
    args=ap.parse_args()
    if args.once or not args.loop:
        hits=scan_once(poly_fee=args.poly_fee, kal_base=args.kal_base, min_edge_c=args.min_edge, min_size=args.min_size)
        ts=datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
        if hits:
            msg=f"🟢 2026 Senate arb {ts}\n" + "\n".join([f"{h['state']}: {h['label']} → {h['total']*100:.1f}¢ (edge +{h['edge']:.1f}¢, size ${h['size']:.0f})" for h in hits])
            print(msg); send_telegram(msg)
        else:
            print(f"{ts} — no arb (fee+size aware)")
    else:
        while True:
            hits=scan_once(poly_fee=args.poly_fee, kal_base=args.kal_base, min_edge_c=args.min_edge, min_size=args.min_size)
            ts=datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
            if hits:
                msg=f"🟢 2026 Senate arb {ts}\n" + "\n".join([f"{h['state']}: {h['label']} → {h['total']*100:.1f}¢" for h in hits])
                print(msg); send_telegram(msg)
            else:
                print(f"{ts} — no arb")
            time.sleep(60)
