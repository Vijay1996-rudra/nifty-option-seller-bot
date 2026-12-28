import os, time, datetime, pytz, requests

PAPER_TRADE = True
LOT_SIZE = 65
TG_TOKEN = str(os.getenv("TELEGRAM_BOT_TOKEN", "")).strip()
AUTHORIZED_CHAT_ID = str(os.getenv("TELEGRAM_CHAT_ID", "5869558078")).strip()

TG_HOST = "".join(map(chr, [104,116,116,112,115,58,47,47,97,112,105,46,116,101,108,101,103,114,97,109,46,111,114,103,47,98,111,116]))
YF_HOST = "".join(map(chr, [104,116,116,112,115,58,47,47,113,117,101,114,121,49,46,102,105,110,97,110,99,101,46,121,97,104,111,111,46,99,111,109,47,118,56,47,102,105,110,97,110,99,101,47,99,104,97,114,116,47]))

TG_BASE_URL = TG_HOST + TG_TOKEN
IST = pytz.timezone('Asia/Kolkata')
LAST_UPDATE_ID = 0
KEY_ZONES = {"res_top": 25375.0, "sup_bot": 25190.0}

E1 = {"active": False, "details": "NONE", "short_pe": 0, "short_ce": 0, "booked_gross": 6396.0, "charges": 385.0, "adj_used": 0, "adj_alerted": False}
E2 = {"active": False, "details": "NONE", "booked_gross": 533.0, "charges": 162.0, "auto_trades_today": 0}
E3 = {"active": False, "details": "NONE", "booked_gross": 0.0, "charges": 0.0}
STATE = {"0930": False, "1450": False, "1510": False, "last_5m": -1}

def send_telegram(msg):
    if not TG_TOKEN:
        print("NO TG_TOKEN")
        return
    try:
        r = requests.post(f"{TG_BASE_URL}/sendMessage", json={"chat_id": AUTHORIZED_CHAT_ID, "text": f"[AI 6-FACTOR BRAIN 4.1]\n{msg}"}, timeout=10)
        print("TG RESP:", r.status_code, r.text)
    except Exception as e:
        print("TG ERR:", e)

def fetch_5m_candles_and_vix():
    closes, spot, vix = [], 25333.15, 12.57
    headers = {"User-Agent": "Mozilla/5.0"}
    try:
        r1 = requests.get(f"{YF_HOST}%5ENSEI?interval=5m&range=1d", headers=headers, timeout=6)
        if r1.ok:
            res = r1.json()["chart"]["result"][0]
            spot = round(float(res["meta"].get("regularMarketPrice", spot)), 2)
            closes = [round(float(c), 2) for c in res["indicators"]["quote"][0].get("close", []) if c is not None]
    except Exception: pass
    try:
        r2 = requests.get(f"{YF_HOST}%5EINDIAVIX?interval=1m&range=1d", headers=headers, timeout=5)
        if r2.ok:
            v = r2.json()["chart"]["result"][0]["meta"].get("regularMarketPrice")
            if v: vix = round(float(v), 2)
    except Exception: pass
    return spot, vix, closes

def compute_ema(prices, period=20):
    if len(prices) < period: return round(sum(prices) / len(prices), 2) if prices else 25333.15
    k = 2 / (period + 1)
    ema = sum(prices[:period]) / period
    for p in prices[period:]: ema = (p * k) + (ema * (1 - k))
    return round(ema, 2)

def compute_rsi(prices, period=14):
    if len(prices) <= period: return 50.0
    gains = [max(prices[i] - prices[i - 1], 0) for i in range(1, len(prices))]
    losses = [max(prices[i - 1] - prices[i], 0) for i in range(1, len(prices))]
    avg_g, avg_l = sum(gains[-period:]) / period, sum(losses[-period:]) / period
    return 100.0 if avg_l == 0 else round(100 - (100 / (1 + (avg_g / avg_l))), 1)

def run_6_factor_analysis(spot, vix, closes):
    ema20, rsi14 = compute_ema(closes, 20), compute_rsi(closes, 14)
    move_5m = round(closes[-1] - closes[-2], 2) if len(closes) >= 2 else 0.0
    score, direction, notes = 0, "NEUTRAL", []
    if spot > KEY_ZONES["res_top"]: score += 25; direction = "BULLISH"; notes.append("Res Break (>25375)")
    elif spot < KEY_ZONES["sup_bot"]: score += 25; direction = "BEARISH"; notes.append("Sup Break (<25190)")
    else: notes.append("Air Zone (25190-25375)")
    if (direction == "BULLISH" and spot > ema20) or (direction == "BEARISH" and spot < ema20): score += 20; notes.append("EMA20 Match")
    if (direction == "BULLISH" and move_5m >= 20) or (direction == "BEARISH" and move_5m <= -20): score += 20; notes.append(f"5M Move ({move_5m:+.1f})")
    if (direction == "BULLISH" and 52 <= rsi14 <= 74) or (direction == "BEARISH" and 26 <= rsi14 <= 48): score += 15; notes.append(f"RSI ({rsi14}) OK")
    if vix <= 17.5: score += 20; notes.append(f"VIX ({vix}) Safe")
    else: notes.append(f"HIGH VIX ({vix})")
    return score, direction, ema20, rsi14, " | ".join(notes)

def extract_num(s):
    d = ''.join(filter(str.isdigit, s))
    return int(d) if d else 0

def auto_exit_e2(reason):
    if E2["active"]:
        send_telegram(f"MANDATORY AUTO-EXIT (Engine 2 - {reason}): {E2['details']}")
        E2["active"], E2["details"] = False, f"AUTO-CLOSED ({reason})"

def auto_exit_e1(reason):
    if E1["active"]:
        send_telegram(f"MANDATORY AUTO-EXIT (Engine 1 - {reason}): {E1['details']}")
        E1["active"], E1["details"] = False, f"AUTO-CLOSED ({reason})"

def auto_exit_e3(reason):
    if E3["active"]:
        send_telegram(f"MANDATORY AUTO-EXIT (Engine 3 S-Tier - {reason}): {E3['details']}")
        E3["active"], E3["details"] = False, f"AUTO-CLOSED ({reason})"

def evaluate_market(now_ist):
    spot, vix, closes = fetch_5m_candles_and_vix()
    score, direction, ema20, rsi14, _ = run_6_factor_analysis(spot, vix, closes)
    t = now_ist.time()
    if E1["active"] and E1["adj_used"] < 1 and not E1["adj_alerted"]:
        if (E1["short_pe"] > 0 and spot <= E1["short_pe"] + 35) or (E1["short_ce"] > 0 and spot >= E1["short_ce"] - 35):
            send_telegram(f"E1 ADJUSTMENT ALERT: NIFTY {spot} short strike najik che! /adjust moklo.")
            E1["adj_alerted"] = True
    in_win = (datetime.time(9, 45) <= t <= datetime.time(11, 0)) or (datetime.time(12, 0) <= t <= datetime.time(13, 30))
    if in_win and not E2["active"] and E2["auto_trades_today"] < 1 and score >= 70:
        atm = round(spot / 50) * 50
        s_leg, b_leg = (f"{atm + 200}CE", f"{atm + 300}CE") if direction == "BEARISH" else (f"{atm - 200}PE", f"{atm - 300}PE")
        E2.update({"active": True, "details": f"AUTO SELL {s_leg} / BUY {b_leg}", "auto_trades_today": 1, "charges": E2["charges"] + 38.0})
        send_telegram(f"HIGH-ACCURACY AUTO-ENTRY (Score: {score}%):\n1) BUY: {b_leg} | 2) SELL: {s_leg}\nNIFTY: {spot} | EMA20: {ema20} | RSI: {rsi14}")

def handle_cmd(text):
    parts = text.split()
    if not parts: return
    cmd = parts[0]
    if cmd == "/SCAN":
        spot, vix, closes = fetch_5m_candles_and_vix()
        score, direction, ema20, rsi14, summary = run_6_factor_analysis(spot, vix, closes)
        verdict = "TRADE READY" if score >= 70 else "NO TRADE (Wait)"
        send_telegram(f"LIVE 6-FACTOR AI SCANNER\nNIFTY: {spot} | VIX: {vix}\nEMA20: {ema20} | RSI: {rsi14}\nScore: {score}% ({direction}) -> {verdict}\n{summary}")
    elif cmd in ["/PNL", "/STATUS", "/START"]:
        spot, vix, _ = fetch_5m_candles_and_vix()
        e1_n, e2_n, e3_n = E1["booked_gross"] - E1["charges"], E2["booked_gross"] - E2["charges"], E3["booked_gross"] - E3["charges"]
        send_telegram(f"3-ENGINE P&L REPORT\nNIFTY: {spot} | VIX: {vix}\n1) E1: {E1['details']} | Net: Rs.{e1_n:+.0f}\n2) E2: {E2['details']} | Net: Rs.{e2_n:+.0f}\n3) E3 (S-Tier): {E3['details']} | Net: Rs.{e3_n:+.0f}\nTotal Net: Rs.{e1_n + e2_n + e3_n:+.0f}")
    elif cmd == "/IC" and len(parts) == 5:
        if abs(extract_num(parts[2]) - extract_num(parts[1])) != 300 or abs(extract_num(parts[3]) - extract_num(parts[4])) != 300:
            send_telegram("REJECTED: Engine 1 ma 300-Pt Wing farjiyat che!"); return
        E1.update({"active": True, "short_pe": extract_num(parts[2]), "short_ce": extract_num(parts[3]), "details": f"BUY {parts[1]} | SELL {parts[2]} | SELL {parts[3]} | BUY {parts[4]}", "charges": E1["charges"] + 70.0})
        send_telegram(f"E1 Iron Condor Safal: {E1['details']}")
    elif cmd == "/STIER" and len(parts) == 4:
        E3.update({"active": True, "details": f"BUY 1x {parts[1]} | SELL 2x {parts[2]} | BUY 1x {parts[3]}", "charges": E3["charges"] + 50.0})
        send_telegram(f"E3 (S-Tier 1:2 Ratio) Safal: {E3['details']}")
    elif cmd == "/SPREAD" and len(parts) == 3:
        if abs(extract_num(parts[1]) - extract_num(parts[2])) != 100:
            send_telegram("REJECTED: Engine 2 ma 100-Pt Wing farjiyat che!"); return
        E2.update({"active": True, "details": f"SELL {parts[1]} / BUY {parts[2]}", "charges": E2["charges"] + 38.0})
        send_telegram(f"E2 Credit Spread Safal: {E2['details']}")
    elif cmd == "/EXIT_E1": auto_exit_e1("MANUAL")
    elif cmd == "/EXIT": auto_exit_e2("MANUAL")
    elif cmd == "/EXIT_S": auto_exit_e3("MANUAL")
    else: send_telegram("Commands: /scan, /pnl, /ic, /stier, /spread, /exit_e1, /exit, /exit_s")

def poll_tg():
    global LAST_UPDATE_ID
    try:
        res = requests.get(f"{TG_BASE_URL}/getUpdates?offset={LAST_UPDATE_ID + 1}&timeout=2", timeout=5).json()
        for upd in res.get("result", []):
            LAST_UPDATE_ID = upd["update_id"]
            msg = upd.get("message", {})
            if str(msg.get("chat", {}).get("id", "")).strip() == AUTHORIZED_CHAT_ID:
                txt = msg.get("text", "").strip().upper()
                if txt.startswith("/"): handle_cmd(txt)
    except Exception: pass

def step_tick(now):
    t = now.time()
    if now.minute % 5 == 0 and now.minute != STATE["last_5m"]:
        STATE["last_5m"] = now.minute; evaluate_market(now)
    if datetime.time(9, 30) <= t < datetime.time(9, 35) and not STATE["0930"]:
        s, v, c = fetch_5m_candles_and_vix()
        sc, d, e, r, _ = run_6_factor_analysis(s, v, c)
        send_telegram(f"09:30 AM CHECK-IN: NIFTY {s} | VIX {v} | EMA20 {e} | RSI {r} | Score: {sc}% ({d})")
        STATE["0930"] = True
    if datetime.time(14, 50) <= t < datetime.time(14, 55) and not STATE["1450"]:
        s, v, _ = fetch_5m_candles_and_vix()
        send_telegram(f"02:50 PM CHECK-IN: NIFTY {s} | VIX {v} | Jan Expiry mate E1 (/ic) & E3 (/stier) check karva Sahi App chart moklo.")
        STATE["1450"] = True
    if datetime.time(15, 10) <= t < datetime.time(15, 15) and not STATE["1510"]:
        auto_exit_e2("03:10 PM MANDATORY CUTOFF") if E2["active"] else send_telegram("03:10 PM: E2 ma koi position nathi.")
        STATE["1510"] = True

spot, vix, _ = fetch_5m_candles_and_vix()
