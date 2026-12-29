import os, time, datetime, pytz, requests

TG_TOKEN = str(os.getenv("TELEGRAM_BOT_TOKEN", "")).strip()
CHAT_ID = str(os.getenv("TELEGRAM_CHAT_ID", "5869558078")).strip()
TG_BASE = "".join(map(chr, [104,116,116,112,115,58,47,47,97,112,105,46,116,101,108,101,103,114,97,109,46,111,114,103,47,98,111,116])) + TG_TOKEN
YF_HOST = "".join(map(chr, [104,116,116,112,115,58,47,47,113,117,101,114,121,49,46,102,105,110,97,110,99,101,46,121,97,104,111,111,46,99,111,109,47,118,56,47,102,105,110,97,110,99,101,47,99,104,97,114,116,47]))
IST = pytz.timezone('Asia/Kolkata')
LAST_ID = 0

E1 = {"act": False, "det": "NONE", "pe": 0, "ce": 0, "g": 6396.0, "c": 385.0, "adj": 0, "al": False}
E2 = {"act": False, "det": "NONE", "g": 533.0, "c": 200.0, "cnt": 0}
E3 = {"act": True, "det": "BUY 1x 25250 | SELL 2x 25400 | BUY 1x 25550", "g": 0.0, "c": 50.0}
ST = {"0930": False, "1450": False, "1510": False, "1519": False, "m5": -1}

def tg(msg):
    if TG_TOKEN:
        try: requests.post(f"{TG_BASE}/sendMessage", json={"chat_id": CHAT_ID, "text": f"[AI 6-FACTOR BRAIN 4.1]\n{msg}"}, timeout=10)
        except Exception: pass

def market():
    cls, spot, vix = [], 25184.95, 13.16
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

def pnl_text(title="3-ENGINE P&L"):
    s, v, _ = market()
    n1, n2, n3 = E1["g"]-E1["c"], E2["g"]-E2["c"], E3["g"]-E3["c"]
    return (
        f"{title} | NIFTY {s} | VIX {v}\n"
        f"1) E1: {E1['det']} | Net: Rs.{n1:+.0f}\n"
        f"2) E2: {E2['det']} | Net: Rs.{n2:+.0f}\n"
        f"3) E3 (S-Tier): {E3['det']} | Net: Rs.{n3:+.0f}\n"
        f"Total Net: Rs.{n1+n2+n3:+.0f}"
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
    p = txt.split()
    c = p[0]
    if c == "/SCAN":
        s, v, cls = market()
        sc, dr, ema = analyze(s, v, cls)
        tg(f"6-FACTOR SCAN: NIFTY {s} | VIX {v} | EMA20 {ema}\nScore: {sc}% ({dr}) -> {'TRADE READY' if sc >= 70 else 'NO TRADE'}")
    elif c in ["/PNL", "/STATUS", "/START"]:
        tg(pnl_text("3-ENGINE LIVE P&L"))
    elif c == "/IC" and len(p) == 5:
        if abs(num(p[2])-num(p[1])) != 300 or abs(num(p[3])-num(p[4])) != 300: tg("REJECTED: E1 ma 300-Pt Wing farjiyat che!"); return
        E1.update({"act": True, "pe": num(p[2]), "ce": num(p[3]), "det": f"BUY {p[1]} | SELL {p[2]} | SELL {p[3]} | BUY {p[4]}", "c": E1["c"]+70})
        tg(f"E1 Iron Condor Safal: {E1['det']}")
    elif c == "/STIER" and len(p) == 4:
        E3.update({"act": True, "det": f"BUY 1x {p[1]} | SELL 2x {p[2]} | BUY 1x {p[3]}", "c": E3["c"]+50})
        tg(f"E3 (S-Tier 1:2) Safal: {E3['det']}")
    elif c == "/SPREAD" and len(p) == 3:
        if abs(num(p[1])-num(p[2])) != 100: tg("REJECTED: E2 ma 100-Pt Wing farjiyat che!"); return
        E2.update({"act": True, "det": f"SELL {p[1]} / BUY {p[2]}", "c": E2["c"]+38})
        tg(f"E2 Spread Safal: {E2['det']}")
    elif c == "/EXIT_E1" and E1["act"]: E1["act"], E1["det"] = False, "CLOSED"; tg("MANDATORY EXIT: E1 Closed!")
    elif c == "/EXIT" and E2["act"]: E2["act"], E2["det"] = False, "CLOSED"; tg("MANDATORY EXIT: E2 Closed!")
    elif c == "/EXIT_S" and E3["act"]: E3["act"], E3["det"] = False, "CLOSED"; tg("MANDATORY EXIT: E3 Closed!")
    else: tg("Commands: /scan, /pnl, /ic, /stier, /spread, /exit_e1, /exit, /exit_s")

def tick(now):
    t = now.time()
    if now.minute % 5 == 0 and now.minute != ST["m5"]:
        ST["m5"] = now.minute
        s, v, cls = market()
        sc, dr, ema = analyze(s, v, cls)
        if E1["act"] and E1["adj"] < 1 and not E1["al"] and ((E1["pe"] > 0 and s <= E1["pe"]+35) or (E1["ce"] > 0 and s >= E1["ce"]-35)):
            tg(f"E1 ADJUSTMENT ALERT: NIFTY {s} short strike najik che!"); E1["al"] = True
        win = (datetime.time(9,45) <= t <= datetime.time(11,0)) or (datetime.time(12,0) <= t <= datetime.time(13,30))
        if win and not E2["act"] and E2["cnt"] < 1 and sc >= 70:
            atm = round(s/50)*50
            sl, bl = (f"{atm+200}CE", f"{atm+300}CE") if dr == "BEARISH" else (f"{atm-200}PE", f"{atm-300}PE")
            E2.update({"act": True, "det": f"AUTO SELL {sl} / BUY {bl}", "cnt": 1, "c": E2["c"]+38})
            tg(f"AUTO-ENTRY E2 (Score {sc}%): BUY {bl} / SELL {sl} | NIFTY {s}")
    if datetime.time(9,30) <= t < datetime.time(9,35) and not ST["0930"]:
        s, v, cls = market(); sc, dr, ema = analyze(s, v, cls)
        tg(f"09:30 AM CHECK-IN: NIFTY {s} | VIX {v} | Score {sc}% ({dr})"); ST["0930"] = True
    if datetime.time(14,50) <= t < datetime.time(14,55) and not ST["1450"]:
        s, v, _ = market()
        tg(f"02:50 PM CHECK-IN: NIFTY {s} | VIX {v} | Jan Expiry mate E1 (/ic) & E3 (/stier) check karva Sahi chart moklo."); ST["1450"] = True
    if datetime.time(15,10) <= t < datetime.time(15,15) and not ST["1510"]:
        if E2["act"]: E2["act"], E2["det"] = False, "AUTO-CLOSED 3:10PM"; tg("03:10 PM MANDATORY AUTO-EXIT: E2 Closed!")
        else: tg("03:10 PM: E2 ma koi position nathi.")
        ST["1510"] = True
    if datetime.time(15,19) <= t < datetime.time(15,20) and not ST["1519"]:
        tg(pnl_text("03:19 PM AUTO-EOD REPORT"))
        ST["1519"] = True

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
