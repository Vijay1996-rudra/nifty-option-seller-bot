import os, time, datetime, math, pytz, requests

TG_TOKEN = str(os.getenv("TELEGRAM_BOT_TOKEN", "")).strip()
CHAT_ID = str(os.getenv("TELEGRAM_CHAT_ID", "5869558078")).strip()
TG_BASE = "".join(map(chr, [104,116,116,112,115,58,47,47,97,112,105,46,116,101,108,101,103,114,97,109,46,111,114,103,47,98,111,116])) + TG_TOKEN
YF_HOST = "".join(map(chr, [104,116,116,112,115,58,47,47,113,117,101,114,121,49,46,102,105,110,97,110,99,101,46,121,97,104,111,111,46,99,111,109,47,118,56,47,102,105,110,97,110,99,101,47,99,104,97,114,116,47]))
IST = pytz.timezone('Asia/Kolkata')
LAST_ID = 0
LOT = 65

E1 = {"act": True, "legs": [(1,24800,"PE"),(-1,25100,"PE"),(-1,25700,"CE"),(1,26000,"CE")], "det": "BUY 24800PE | SELL 25100PE | SELL 25700CE | BUY 26000CE", "ent": 0.0, "g": 6396.0, "c": 455.0, "adj": 0, "al": False}
E2 = {"act": False, "legs": [], "det": "CLOSED (No Active Trade)", "ent": 0.0, "g": 348.0, "c": 238.0, "cnt": 1}
E3 = {"act": True, "legs": [(1,25250,"CE"),(-2,25400,"CE"),(1,25550,"CE")], "det": "BUY 1x 25250CE | SELL 2x 25400CE | BUY 1x 25550CE", "ent": 0.0, "g": 0.0, "c": 50.0}
ST = {"0930": False, "1450": False, "1510": False, "1519": False, "m5": -1}

def tg(msg):
    if TG_TOKEN:
        try: requests.post(f"{TG_BASE}/sendMessage", json={"chat_id": CHAT_ID, "text": f"[AI 6-FACTOR BRAIN 4.1]\n{msg}"}, timeout=10)
        except Exception: pass

def market():
    cls, spot, vix = [], 25178.0, 13.04
    h = {"User-Agent": "Mozilla/5.0"}
    try:
        r = requests.get(f"{YF_HOST}%5ENSEI?interval=5m&range=1d", headers=h, timeout=6).json()["chart"]["result"][0]
        spot = round(float(r["meta"].get("regularMarketPrice", spot)), 2)
        cls = [round(float(c), 2) for c in r["indicators"]["quote"][0].get("close", []) if c is not None]
    except Exception: pass
    try:
        v = requests.get(f"{YF_HOST}%5EINDIAVIX?interval=1m&range=1d", headers=h, timeout=5).json()["chart"]["result"][0]["meta"].get("regularMarketPrice")
        if v: vix = round(float(v), 2)
    except Exception: pass
    return spot, vix, cls

def opt_val(spot, strike, typ, vix, days=4.0):
    intr = max(0.0, spot - strike) if typ == "CE" else max(0.0, strike - spot)
    dist = abs(spot - strike)
    tv = (spot * (vix / 100.0) * math.sqrt(max(days, 0.2) / 365.0) * 0.4) * math.exp(-dist / 260.0)
    return round(intr + tv, 2)

def leg_val(spot, vix, legs, days):
    return round(sum(q * opt_val(spot, k, tp, vix, days) * LOT for q, k, tp in legs), 0)

def init_entries():
    if E1["act"] and E1["ent"] == 0.0: E1["ent"] = leg_val(25440.0, 12.58, E1["legs"], 5.0)
    if E3["act"] and E3["ent"] == 0.0: E3["ent"] = leg_val(25187.0, 13.05, E3["legs"], 6.0)

def run_mtm(eng, spot, vix, days):
    if not eng["act"] or not eng["legs"]: return 0.0
    return round(leg_val(spot, vix, eng["legs"], days) - eng["ent"], 0)

def pnl_text(title="3-ENGINE LIVE REPORT"):
    s, v, _ = market()
    r1, r2, r3 = run_mtm(E1, s, v, 4.0), run_mtm(E2, s, v, 0.5), run_mtm(E3, s, v, 4.0)
    b1, b2, b3 = round(E1["g"]-E1["c"], 0), round(E2["g"]-E2["c"], 0), round(E3["g"]-E3["c"], 0)
    tr, tb = r1 + r2 + r3, b1 + b2 + b3
    return (
        f"📊 {title} | NIFTY {s} | VIX {v}\n\n"
        f"1️⃣ E1 (Positional Iron Condor):\n• Trade: {E1['det']}\n• Running MTM: Rs.{r1:+.0f}\n• Booked Net: Rs.{b1:+.0f}\n\n"
        f"2️⃣ E2 (Intraday Spread):\n• Trade: {E2['det']}\n• Running MTM: Rs.{r2:+.0f}\n• Booked Net: Rs.{b2:+.0f}\n\n"
        f"3️⃣ E3 (S-Tier 1:2 Ratio):\n• Trade: {E3['det']}\n• Running MTM: Rs.{r3:+.0f}\n• Booked Net: Rs.{b3:+.0f}\n\n"
        f"=============================\n"
        f"💰 TOTAL RUNNING MTM: Rs.{tr:+.0f}\n"
        f"✅ TOTAL BOOKED NET: Rs.{tb:+.0f}\n"
        f"🏆 GRAND TOTAL NET: Rs.{tr+tb:+.0f}"
    )

def analyze(spot, vix, cls):
    ema = round(sum(cls[-20:]) / len(cls[-20:]), 2) if cls else spot
    mv = round(cls[-1] - cls[-2], 2) if len(cls) >= 2 else 0.0
    sc, dr = 0, "NEUTRAL"
    if spot > 25375: sc += 30; dr = "BULLISH"
    elif spot < 25190: sc += 30; dr = "BEARISH"
    if (dr == "BULLISH" and spot > ema) or (dr == "BEARISH" and spot < ema): sc += 25
    if (dr == "BULLISH" and mv >= 20) or (dr == "BEARISH" and mv <= -20): sc += 25
    if vix <= 17.5: sc += 20
    return sc, dr, ema

def num(s):
    d = ''.join(filter(str.isdigit, s))
    return int(d) if d else 0

def cmd_run(txt):
    p = txt.split(); c = p[0]; s, v, cls = market()
    if c == "/SCAN":
        sc, dr, ema = analyze(s, v, cls)
        tg(f"6-FACTOR SCAN: NIFTY {s} | VIX {v} | EMA20 {ema}\nScore: {sc}% ({dr}) -> {'TRADE READY' if sc >= 70 else 'NO TRADE'}")
    elif c in ["/PNL", "/STATUS", "/START"]:
        tg(pnl_text("3-ENGINE LIVE REPORT"))
    elif c == "/IC" and len(p) == 5:
        if abs(num(p[2])-num(p[1])) != 300 or abs(num(p[3])-num(p[4])) != 300: tg("REJECTED: E1 ma 300-Pt Wing farjiyat che!"); return
        legs = [(1,num(p[1]),"PE"),(-1,num(p[2]),"PE"),(-1,num(p[3]),"CE"),(1,num(p[4]),"CE")]
        E1.update({"act": True, "legs": legs, "det": f"BUY {p[1]}PE | SELL {p[2]}PE | SELL {p[3]}CE | BUY {p[4]}CE", "ent": leg_val(s, v, legs, 5.0), "c": E1["c"]+70})
        tg(f"✅ E1 Iron Condor Safal:\n{E1['det']}")
    elif c == "/STIER" and len(p) == 4:
        legs = [(1,num(p[1]),"CE"),(-2,num(p[2]),"CE"),(1,num(p[3]),"CE")]
        E3.update({"act": True, "legs": legs, "det": f"BUY 1x {p[1]}CE | SELL 2x {p[2]}CE | BUY 1x {p[3]}CE", "ent": leg_val(s, v, legs, 5.0), "c": E3["c"]+50})
        tg(f"✅ E3 (S-Tier 1:2) Safal:\n{E3['det']}")
    elif c == "/SPREAD" and len(p) == 3:
        if abs(num(p[1])-num(p[2])) != 100: tg("REJECTED: E2 ma 100-Pt Wing farjiyat che!"); return
        tp = "CE" if "CE" in p[1] else "PE"
        legs = [(-1,num(p[1]),tp),(1,num(p[2]),tp)]
        E2.update({"act": True, "legs": legs, "det": f"SELL {p[1]} / BUY {p[2]}", "ent": leg_val(s, v, legs, 0.5), "c": E2["c"]+38})
        tg(f"✅ E2 Spread Safal:\n{E2['det']}")
    elif c == "/EXIT_E1" and E1["act"]:
        m = run_mtm(E1, s, v, 4.0); E1["g"] += m; E1.update({"act": False, "legs": [], "det": "CLOSED (No Active Trade)"})
        tg(f"🛑 E1 Closed! Booked MTM: Rs.{m:+.0f}")
    elif c == "/EXIT" and E2["act"]:
        m = run_mtm(E2, s, v, 0.5); E2["g"] += m; E2.update({"act": False, "legs": [], "det": "CLOSED (No Active Trade)"})
        tg(f"🛑 E2 Closed! Booked MTM: Rs.{m:+.0f}")
    elif c == "/EXIT_S" and E3["act"]:
        m = run_mtm(E3, s, v, 4.0); E3["g"] += m; E3.update({"act": False, "legs": [], "det": "CLOSED (No Active Trade)"})
        tg(f"🛑 E3 Closed! Booked MTM: Rs.{m:+.0f}")
    else: tg("Commands: /scan, /pnl, /ic, /stier, /spread, /exit_e1, /exit, /exit_s")

def tick(now):
    t = now.time()
    if now.minute % 5 == 0 and now.minute != ST["m5"]:
        ST["m5"] = now.minute
        s, v, cls = market()
        sc, dr, ema = analyze(s, v, cls)
        if E1["act"] and E1["adj"] < 1 and not E1["al"] and ((s <= 25135) or (s >= 25665)):
            tg(f"⚠️ E1 ADJUSTMENT ALERT: NIFTY {s} short strike najik che!"); E1["al"] = True
        win = (datetime.time(9,45) <= t <= datetime.time(11,0)) or (datetime.time(12,0) <= t <= datetime.time(13,30))
        if win and not E2["act"] and E2["cnt"] < 1 and sc >= 70:
            atm = round(s/50)*50
            sl, bl = (f"{atm+200}CE", f"{atm+300}CE") if dr == "BEARISH" else (f"{atm-200}PE", f"{atm-300}PE")
            tp = "CE" if dr == "BEARISH" else "PE"
            legs = [(-1, num(sl), tp), (1, num(bl), tp)]
            E2.update({"act": True, "legs": legs, "det": f"AUTO SELL {sl} / BUY {bl}", "ent": leg_val(s, v, legs, 0.5), "cnt": 1, "c": E2["c"]+38})
            tg(f"🚀 AUTO-ENTRY E2 (Score {sc}%):\nBUY {bl} / SELL {sl} | NIFTY {s}")
    if datetime.time(9,30) <= t < datetime.time(9,35) and not ST["0930"]:
        s, v, cls = market(); sc, dr, ema = analyze(s, v, cls)
        tg(f"🌅 09:30 AM CHECK-IN: NIFTY {s} | VIX {v} | Score {sc}% ({dr})"); ST["0930"] = True
    if datetime.time(14,50) <= t < datetime.time(14,55) and not ST["1450"]:
        s, v, _ = market()
        tg(f"⏰ 02:50 PM CHECK-IN: NIFTY {s} | VIX {v} | Sahi chart moklo."); ST["1450"] = True
    if datetime.time(15,10) <= t < datetime.time(15,15) and not ST["1510"]:
        if E2["act"]:
            s, v, _ = market(); m = run_mtm(E2, s, v, 0.2); E2["g"] += m
            E2.update({"act": False, "legs": [], "det": "AUTO-CLOSED 3:10PM"})
            tg(f"🛑 03:10 PM AUTO-EXIT E2! Booked: Rs.{m:+.0f}")
        ST["1510"] = True
    if datetime.time(15,19) <= t < datetime.time(15,20) and not ST["1519"]:
        tg(pnl_text("03:19 PM AUTO-EOD REPORT")); ST["1519"] = True

init_entries()
s0, v0, _ = market()
tg(f"AI 6-Factor 3-Engine Brain Sharu! NIFTY {s0} | VIX {v0}")
while True:
    now = datetime.datetime.now(IST)
    if now.time() >= datetime.time(15, 20): tg("03:20 PM: Market Bandh. Bot Auto-Stop."); break
    tick(now)
    try:
        res = requests.get(f"{TG_BASE}/getUpdates?offset={LAST_ID+1}&timeout=2", timeout=5).json()
        for u in res.get("result", []):
            LAST_ID = u["update_id"]
            m = u.get("message", {})
            if str(m.get("chat", {}).get("id", "")).strip() == CHAT_ID:
                tx = m.get("text", "").strip().upper()
                if tx.startswith("/"): cmd_run(tx)
    except Exception: pass
    time.sleep(3)
