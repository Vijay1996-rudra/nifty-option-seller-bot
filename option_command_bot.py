import os, time, datetime, math, pytz, requests

TG_TOKEN = str(os.getenv("TELEGRAM_BOT_TOKEN", "")).strip()
CHAT_ID = str(os.getenv("TELEGRAM_CHAT_ID", "5869558078")).strip()
TG_BASE = "".join(map(chr, [104,116,116,112,115,58,47,47,97,112,105,46,116,101,108,101,103,114,97,109,46,111,114,103,47,98,111,116])) + TG_TOKEN
YF_HOST = "".join(map(chr, [104,116,116,112,115,58,47,47,113,117,101,114,121,49,46,102,105,110,97,110,99,101,46,121,97,104,111,111,46,99,111,109,47,118,56,47,102,105,110,97,110,99,101,47,99,104,97,114,116,47]))
IST = pytz.timezone('Asia/Kolkata')
LAST_ID = 0
LOT = 65

E1 = {"act": False, "legs": [], "det": "CLOSED (No Active Trade)", "ent": 0.0, "g": 3996.0, "c": 525.0, "adj": 0, "al": False}
E2 = {"act": False, "legs": [], "det": "CLOSED (No Active Trade)", "ent": 0.0, "g": 463.0, "c": 276.0, "cnt": 0}
E3 = {"act": False, "legs": [], "det": "CLOSED (No Active Trade)", "ent": 0.0, "g": -1450.0, "c": 50.0}
ST = {"0930": False, "1450": False, "1510": False, "1519": False, "m5": -1}

def tg(msg):
    if TG_TOKEN:
        try: requests.post(f"{TG_BASE}/sendMessage", json={"chat_id": CHAT_ID, "text": f"[AI 6-FACTOR BRAIN 4.3]\n{msg}"}, timeout=10)
        except Exception: pass

def market():
    data = {"spot": 25050.0, "vix": 13.10, "op": 25050.0, "hi": 25050.0, "lo": 25050.0, "c": [], "h": [], "l": [], "v": []}
    hdr = {"User-Agent": "Mozilla/5.0"}
    try:
        r = requests.get(f"{YF_HOST}%5ENSEI?interval=5m&range=1d", headers=hdr, timeout=6).json()["chart"]["result"][0]
        m = r["meta"]; q = r["indicators"]["quote"][0]
        data["spot"] = round(float(m.get("regularMarketPrice", 25050.0)), 2)
        data["op"] = round(float(m.get("regularMarketOpen", data["spot"])), 2)
        data["hi"] = round(float(m.get("regularMarketDayHigh", data["spot"])), 2)
        data["lo"] = round(float(m.get("regularMarketDayLow", data["spot"])), 2)
        for i, cl in enumerate(q.get("close", [])):
            if cl is not None:
                data["c"].append(round(float(cl), 2))
                data["h"].append(round(float(q["high"][i] or cl), 2))
                data["l"].append(round(float(q["low"][i] or cl), 2))
                data["v"].append(float(q["volume"][i] or 0))
    except Exception: pass
    try:
        vx = requests.get(f"{YF_HOST}%5EINDIAVIX?interval=1m&range=1d", headers=hdr, timeout=5).json()["chart"]["result"][0]["meta"].get("regularMarketPrice")
        if vx: data["vix"] = round(float(vx), 2)
    except Exception: pass
    return data

def ema_calc(vals, p):
    if not vals: return 0.0
    k = 2 / (p + 1); e = vals[0]
    for x in vals[1:]: e = x * k + e * (1 - k)
    return round(e, 2)

def analyze(d):
    s, vix, op, hi, lo, cls, highs, lows, vols = d["spot"], d["vix"], d["op"], d["hi"], d["lo"], d["c"], d["h"], d["l"], d["v"]
    if len(cls) < 6: return 0, "SIDEWAYS", s, s, "Waiting for 6 candles"
    e9 = ema_calc(cls[-15:], 9)
    e9_prev = ema_calc(cls[-16:-1], 9)
    e20 = ema_calc(cls[-25:], 20)
    crosses = sum(1 for i in range(-5, -1) if (cls[i] > e9) != (cls[i+1] > e9))
    rng5 = max(highs[-5:]) - min(lows[-5:])
    if crosses >= 3 or rng5 < 45:
        return 25, "SIDEWAYS", e9, e20, f"Whipsaw/Tight Range ({round(rng5)} pts) - NO TREND"
    sc, dr, reasons = 0, "NEUTRAL", []
    if (hi - s >= 30) and s < op and s < e9 and s < e20 and e9 < e9_prev:
        dr = "BEARISH"; sc += 40; reasons.append("High Reject + <9/20EMA")
    elif (s - lo >= 30) and s > op and s > e9 and s > e20 and e9 > e9_prev:
        dr = "BULLISH"; sc += 40; reasons.append("Low Bounce + >9/20EMA")
    if dr == "BEARISH" and max(highs[-3:]) < max(highs[-6:-3]) and min(lows[-3:]) < min(lows[-6:-3]):
        sc += 25; reasons.append("LH-LL Pattern")
    elif dr == "BULLISH" and max(highs[-3:]) > max(highs[-6:-3]) and min(lows[-3:]) > min(lows[-6:-3]):
        sc += 25; reasons.append("HH-HL Pattern")
    avg_v = sum(vols[-6:-1]) / 5 if len(vols) >= 6 else 0
    if avg_v > 0 and vols[-1] >= avg_v * 1.1:
        sc += 15; reasons.append("Vol Surge")
    if vix <= 17.5: sc += 20
    if dr == "NEUTRAL": dr = "SIDEWAYS"
    return sc, dr, e9, e20, (" + ".join(reasons) if reasons else "No Clear Pattern")

def opt_val(spot, strike, typ, vix, days=4.0):
    intr = max(0.0, spot - strike) if typ == "CE" else max(0.0, strike - spot)
    dist = abs(spot - strike)
    tv = (spot * (vix / 100.0) * math.sqrt(max(days, 0.2) / 365.0) * 0.4) * math.exp(-dist / 260.0)
    return round(intr + tv, 2)

def leg_val(spot, vix, legs, days):
    return round(sum(q * opt_val(spot, k, tp, vix, days) * LOT for q, k, tp in legs), 0)

def run_mtm(eng, spot, vix, days):
    if not eng["act"] or not eng["legs"]: return 0.0
    return round(leg_val(spot, vix, eng["legs"], days) - eng["ent"], 0)

def pnl_text(title="3-ENGINE LIVE REPORT"):
    d = market(); s, v = d["spot"], d["vix"]
    r1, r2, r3 = run_mtm(E1, s, v, 4.0), run_mtm(E2, s, v, 0.5), run_mtm(E3, s, v, 4.0)
    b1, b2, b3 = round(E1["g"]-E1["c"], 0), round(E2["g"]-E2["c"], 0), round(E3["g"]-E3["c"], 0)
    tr, tb = r1 + r2 + r3, b1 + b2 + b3
    return (
        f"📊 {title} | NIFTY {s} | VIX {v}\n\n"
        f"1️⃣ E1 (Positional 4.1):\n• Trade: {E1['det']}\n• Running MTM: Rs.{r1:+.0f}\n• Booked Net: Rs.{b1:+.0f}\n\n"
        f"2️⃣ E2 (Intraday Spread):\n• Trade: {E2['det']}\n• Running MTM: Rs.{r2:+.0f}\n• Booked Net: Rs.{b2:+.0f}\n\n"
        f"3️⃣ E3 (S-Tier Lab):\n• Trade: {E3['det']}\n• Running MTM: Rs.{r3:+.0f}\n• Booked Net: Rs.{b3:+.0f}\n\n"
        f"=============================\n"
        f"💰 TOTAL RUNNING MTM: Rs.{tr:+.0f}\n"
        f"✅ TOTAL BOOKED NET: Rs.{tb:+.0f}\n"
        f"🏆 GRAND TOTAL NET: Rs.{tr+tb:+.0f}"
    )

def num(s):
    d = ''.join(filter(str.isdigit, s))
    return int(d) if d else 0

def cmd_run(txt):
    p = txt.split(); c = p[0]; d = market(); s, v = d["spot"], d["vix"]
    if c == "/SCAN":
        sc, dr, e9, e20, rsn = analyze(d)
        tg(f"5-STEP TREND SCAN: NIFTY {s} | VIX {v}\n9EMA: {e9} | 20EMA: {e20}\nResult: {dr} ({sc}%)\nLogic: {rsn}")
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
        d = market(); s, v = d["spot"], d["vix"]
        sc, dr, e9, e20, rsn = analyze(d)
        win = (datetime.time(9,45) <= t <= datetime.time(11,0)) or (datetime.time(12,0) <= t <= datetime.time(13,30))
        if win and not E2["act"] and E2["cnt"] < 1 and sc >= 75 and dr in ["BEARISH", "BULLISH"]:
            atm = round(s/50)*50
            sl, bl = (f"{atm+150}CE", f"{atm+250}CE") if dr == "BEARISH" else (f"{atm-150}PE", f"{atm-250}PE")
            tp = "CE" if dr == "BEARISH" else "PE"
            legs = [(-1, num(sl), tp), (1, num(bl), tp)]
            E2.update({"act": True, "legs": legs, "det": f"AUTO SELL {sl} / BUY {bl}", "ent": leg_val(s, v, legs, 0.5), "cnt": 1, "c": E2["c"]+38})
            tg(f"🚀 5-STEP TREND AUTO-ENTRY E2 ({dr} {sc}%):\nBUY {bl} / SELL {sl} | NIFTY {s}\nConfirm: {rsn}")
    if datetime.time(9,30) <= t < datetime.time(9,35) and not ST["0930"]:
        d = market(); sc, dr, e9, e20, rsn = analyze(d)
        tg(f"🌅 09:30 AM CHECK-IN: NIFTY {d['spot']} | VIX {d['vix']}\nTrend: {dr} ({sc}%) | {rsn}"); ST["0930"] = True
    if datetime.time(14,50) <= t < datetime.time(14,55) and not ST["1450"]:
        d = market(); sc, dr, _, _, rsn = analyze(d)
        tg(f"⏰ 02:50 PM CHECK-IN: NIFTY {d['spot']} | VIX {d['vix']} | {dr} ({sc}%) | Sahi chart moklo."); ST["1450"] = True
    if datetime.time(15,10) <= t < datetime.time(15,15) and not ST["1510"]:
        if E2["act"]:
            d = market(); m = run_mtm(E2, d["spot"], d["vix"], 0.2); E2["g"] += m
            E2.update({"act": False, "legs": [], "det": "AUTO-CLOSED 3:10PM"})
            tg(f"🛑 03:10 PM AUTO-EXIT E2! Booked: Rs.{m:+.0f}")
        ST["1510"] = True
    if datetime.time(15,19) <= t < datetime.time(15,20) and not ST["1519"]:
        tg(pnl_text("03:19 PM AUTO-EOD REPORT"))
        ST["1519"] = True

d0 = market()
tg(f"AI 6-Factor 3-Engine Brain 4.3 Sharu! NIFTY {d0['spot']} | VIX {d0['vix']}")
while True:
    now = datetime.datetime.now(IST)
    if now.time() >= datetime.time(15, 20):
        tg("03:20 PM: Market Bandh. Bot Auto-Stop.")
        break
    tick(now)
    try:
        res = requests.get(f"{TG_BASE}/getUpdates?offset={LAST_ID+1}&timeout=2", timeout=5).json()
        for u in res.get("result", list()):
            LAST_ID = u["update_id"]
            m = u.get("message", dict())
            if str(m.get("chat", dict()).get("id", "")).strip() == CHAT_ID:
                tx = m.get("text", "").strip().upper()
                if tx.startswith("/"):
                    cmd_run(tx)
    except Exception:
        pass
    time.sleep(3)
