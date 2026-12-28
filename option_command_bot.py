import os
import time
import datetime
import pytz
import requests

# ==============================================================================
# 6-FACTOR HIGH-ACCURACY AI OPTION BRAIN 4.1 (3-ENGINE + AUTO-SCANNER)
# ==============================================================================
PAPER_TRADE = True
LOT_SIZE = 65
MSTOCK_CHARGE = 5.0

TG_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
AUTHORIZED_CHAT_ID = str(os.getenv("TELEGRAM_CHAT_ID", "5869558078")).strip()

TG_BASE_URL = "https://" + "api.telegram.org" + "/bot" + str(TG_TOKEN)
YF_BASE_URL = "https://" + "query1.finance." + "yahoo.com" + "/v8/finance/chart/"
IST = pytz.timezone('Asia/Kolkata')
LAST_UPDATE_ID = 0

# મુખ્ય સપોર્ટ અને રેઝિસ્ટન્સ ઝોન (Sahi App 'Elephant Edge v2' મુજબ)
KEY_ZONES = {"res_top": 25375.0, "sup_bot": 25190.0}

E1 = {
    "active": False, "details": "NONE",
    "short_pe": 0, "short_ce": 0,
    "booked_gross": 6396.0, "charges": 385.0,
    "adj_used": 0, "adj_alerted": False
}

E2 = {
    "active": False, "details": "NONE",
    "booked_gross": 533.0, "charges": 162.0,
    "auto_trades_today": 0
}

E3 = {
    "active": False, "details": "NONE",
    "booked_gross": 0.0, "charges": 0.0
}

STATE = {"0930": False, "1450": False, "1510": False}

def send_telegram(msg):
    if not TG_TOKEN:
        return
    url = f"{TG_BASE_URL}/sendMessage"
    payload = {
        "chat_id": AUTHORIZED_CHAT_ID,
        "text": f"🧠 *[AI 6-FACTOR BRAIN 4.1]*\n{msg}",
        "parse_mode": "Markdown"
    }
    try:
        requests.post(url, json=payload, timeout=10)
    except Exception:
        pass

def fetch_5m_candles_and_vix():
    """લાઈવ 5-મિનિટની કેન્ડલ્સ (NIFTY) અને India VIX ફેચ કરશે"""
    closes = []
    spot = 25333.15
    vix = 12.57
    headers = {"User-Agent": "Mozilla/5.0"}
    try:
        r1 = requests.get(f"{YF_BASE_URL}%5ENSEI?interval=5m&range=1d", headers=headers, timeout=6)
        if r1.ok:
            res = r1.json()["chart"]["result"][0]
            spot = round(float(res["meta"].get("regularMarketPrice", spot)), 2)
            raw_c = res["indicators"]["quote"][0].get("close", [])
            closes = [round(float(c), 2) for c in raw_c if c is not None]
    except Exception:
        pass

    try:
        r2 = requests.get(f"{YF_BASE_URL}%5EINDIAVIX?interval=1m&range=1d", headers=headers, timeout=5)
        if r2.ok:
            v = r2.json()["chart"]["result"][0]["meta"].get("regularMarketPrice")
            if v:
                vix = round(float(v), 2)
    except Exception:
        pass
    return spot, vix, closes

def compute_ema(prices, period=20):
    if len(prices) < period:
        return sum(prices) / len(prices) if prices else 25333.15
    k = 2 / (period + 1)
    ema = sum(prices[:period]) / period
    for p in prices[period:]:
        ema = (p * k) + (ema * (1 - k))
    return round(ema, 2)

def compute_rsi(prices, period=14):
    if len(prices) <= period:
        return 50.0
    gains, losses = [], []
    for i in range(1, len(prices)):
        diff = prices[i] - prices[i - 1]
        gains.append(max(diff, 0))
        losses.append(max(-diff, 0))
    avg_g = sum(gains[-period:]) / period
    avg_l = sum(losses[-period:]) / period
    if avg_l == 0:
        return 100.0
    rs = avg_g / avg_l
    return round(100 - (100 / (1 + rs)), 1)

def run_6_factor_analysis(spot, vix, closes):
    """6-ફેક્ટર હાઈ-એક્યુરેસી સ્કોરિંગ (70%+ જરૂરી)"""
    ema20 = compute_ema(closes, 20)
    rsi14 = compute_rsi(closes, 14)
    move_5m = round(closes[-1] - closes[-2], 2) if len(closes) >= 2 else 0.0

    score = 0
    direction = "NEUTRAL"
    notes = []

    # 1. Key Zone Breakout Filter (વચ્ચેના 'હવા' ઝોનમાં NO TRADE)
    if spot > KEY_ZONES["res_top"]:
        score += 25
        direction = "BULLISH"
        notes.append("Resistance Break (>25375)")
    elif spot < KEY_ZONES["sup_bot"]:
        score += 25
        direction = "BEARISH"
        notes.append("Support Break (<25190)")
    else:
        notes.append("Inside Air Zone (25190-25375)")

    # 2. 20 EMA Alignment
    if direction == "BULLISH" and spot > ema20:
        score += 20
        notes.append("Above 20 EMA")
    elif direction == "BEARISH" and spot < ema20:
        score += 20
        notes.append("Below 20 EMA")

    # 3. 5M Candle Momentum
    if direction == "BULLISH" and move_5m >= 20:
        score += 20
        notes.append(f"5M Jump (+{move_5m})")
    elif direction == "BEARISH" and move_5m <= -20:
        score += 20
        notes.append(f"5M Drop ({move_5m})")

    # 4. RSI Filter
    if (direction == "BULLISH" and 52 <= rsi14 <= 74) or (direction == "BEARISH" and 26 <= rsi14 <= 48):
        score += 15
        notes.append(f"RSI ({rsi14}) Healthy")

    # 5. India VIX Stability
    if vix <= 17.5:
        score += 20
        notes.append(f"VIX ({vix}) Safe")
    else:
        notes.append(f"HIGH VIX ({vix}) WARNING!")

    return score, direction, ema20, rsi14, " | ".join(notes)

def extract_num(s):
    d = ''.join(filter(str.isdigit, s))
    return int(d) if d else 0

def auto_exit_e2(reason):
    if not E2["active"]:
        return
    send_telegram(f"🚨 *MANDATORY AUTO-EXIT (Engine 2 — {reason}):*\n• 1️⃣ SELL બંધ | 2️⃣ BUY હેજ બંધ.\n• Closed: `{E2['details']}`")
    E2["active"] = False
    E2["details"] = f"AUTO-CLOSED ({reason})"

def auto_exit_e1(reason):
    if not E1["active"]:
        return
    send_telegram(f"🚨 *MANDATORY AUTO-EXIT (Engine 1 — {reason}):*\n• 1️⃣ SELL લેગ્સ બંધ | 2️⃣ BUY હેજ બંધ.\n• Closed: `{E1['details']}`")
    E1["active"] = False
    E1["details"] = f"AUTO-CLOSED ({reason})"

def auto_exit_e3(reason):
    if not E3["active"]:
        return
    send_telegram(f"🚨 *MANDATORY AUTO-EXIT (Engine 3 S-Tier — {reason}):*\n• 1️⃣ 2 Lots SELL બંધ | 2️⃣ 2 BUY હેજ બંધ.\n• Closed: `{E3['details']}`")
    E3["active"] = False
    E3["details"] = f"AUTO-CLOSED ({reason})"

def evaluate_market_and_trade(now_ist):
    spot, vix, closes = fetch_5m_candles_and_vix()
    score, direction, ema20, rsi14, summary = run_6_factor_analysis(spot, vix, closes)
    t = now_ist.time()

    # Engine 1 Boundary Guard Alert
    if E1["active"] and E1["adj_used"] < 1 and not E1["adj_alerted"]:
        if E1["short_pe"] > 0 and spot <= (E1["short_pe"] + 35):
            send_telegram(f"⚠️ *E1 ADJUSTMENT ALERT:* NIFTY `{spot}` (`{E1['short_pe']}PE` નજીક!)\nCall Side નીચે લાવવા `/adjust` મોકલો.")
            E1["adj_alerted"] = True
        elif E1["short_ce"] > 0 and spot >= (E1["short_ce"] - 35):
            send_telegram(f"⚠️ *E1 ADJUSTMENT ALERT:* NIFTY `{spot}` (`{E1['short_ce']}CE` નજીક!)\nPut Side ઉપર લાવવા `/adjust` મોકલો.")
            E1["adj_alerted"] = True

    # Engine 2 Auto-Entry (ફક્ત 70%+ 6-Factor Score પાસ થાય તો જ!)
    in_window = (datetime.time(9, 45) <= t <= datetime.time(11, 0)) or (datetime.time(12, 0) <= t <= datetime.time(13, 30))
    if in_window and not E2["active"] and E2["auto_trades_today"] < 1 and score >= 70:
        atm = round(spot / 50) * 50
        if direction == "BEARISH":
            s_leg, b_leg = f"{atm + 200}CE", f"{atm + 300}CE"
            E2.update({"active": True, "details": f"AUTO SELL {s_leg} / BUY {b_leg}", "auto_trades_today": 1})
            E2["charges"] += 38.0
            send_telegram(f"⚡ *HIGH-ACCURACY AUTO-ENTRY (Score: {score}%):*\n• Strategy: `OTM Bear Call Spread (100-Pt)`\n• 1️⃣ BUY: `{b_leg}` | 2️⃣ SELL: `{s_leg}`\n• NIFTY: `{spot}` | EMA20: `{ema20}` | RSI: `{rsi14}`")
        elif direction == "BULLISH":
            s_leg, b_leg = f"{atm - 200}PE", f"{atm - 300}PE"
            E2.update({"active": True, "details": f"AUTO SELL {s_leg} / BUY {b_leg}", "auto_trades_today": 1})
            E2["charges"] += 38.0
            send_telegram(f"⚡ *HIGH-ACCURACY AUTO-ENTRY (Score: {score}%):*\n• Strategy: `OTM Bull Put Spread (100-Pt)`\n• 1️⃣ BUY: `{b_leg}` | 2️⃣ SELL: `{s_leg}`\n• NIFTY: `{spot}` | EMA20: `{ema20}` | RSI: `{rsi14}`")

def handle_cmd(text):
    parts = text.split()
    if not parts:
        return
    cmd = parts[0]

    if cmd == "/SCAN":
        spot, vix, closes = fetch_5m_candles_and_vix()
        score, direction, ema20, rsi14, summary = run_6_factor_analysis(spot, vix, closes)
        verdict = "✅ TRADE READY" if score >= 70 else "🔴 NO TRADE (Wait)"
        send_telegram(
            f"🔍 *LIVE 6-FACTOR AI SCANNER*\n"
            f"• NIFTY: `{spot}` | VIX: `{vix}`\n"
            f"• 20 EMA: `{ema20}` | RSI (14): `{rsi14}`\n"
            f"• Score: `{score}%` ({direction}) -> *{verdict}*\n"
            f"• Notes: `{summary}`"
        )

    elif cmd in ["/PNL", "/STATUS", "/START"]:
        spot, vix, _ = fetch_5m_candles_and_vix()
        e1_net = E1["booked_gross"] - E1["charges"]
        e2_net = E2["booked_gross"] - E2["charges"]
        e3_net = E3["booked_gross"] - E3["charges"]
        tot_gross = E1["booked_gross"] + E2["booked_gross"] + E3["booked_gross"]
        tot_net = e1_net + e2_net + e3_net
        send_telegram(
            f"📊 *3-ENGINE SEPARATE P&L REPORT*\n"
            f"• Live NIFTY: `{spot}` | VIX: `{vix}`\n"
            f"1️⃣ *Engine 1 (Positional 4.1):* `{E1['details']}`\n"
            f"   Gross: `₹{E1['booked_gross']:+.0f}` | Net: `₹{e1_net:+.0f}`\n"
            f"2️⃣ *Engine 2 (Intraday Auto):* `{E2['details']}`\n"
            f"   Gross: `₹{E2['booked_gross']:+.0f}` | Net: `₹{e2_net:+.0f}`\n"
            f"3️⃣ *Engine 3 (S-Tier Lab):* `{E3['details']}`\n"
            f"   Gross: `₹{E3['booked_gross']:+.0f}` | Net: `₹{e3_net:+.0f}`\n"
            f"💰 *Combined Total:* Gross `₹{tot_gross:+.0f}` | Net `₹{tot_net:+.0f}`"
        )

    elif cmd == "/IC" and len(parts) == 5:
        w_pe = abs(extract_num(parts[2]) - extract_num(parts[1]))
        w_ce = abs(extract_num(parts[3]) - extract_num(parts[4]))
        if w_pe != 300 or w_ce != 300:
            send_telegram(f"🚫 *REJECTED:* Engine 1 માં બંને બાજુ `300-Pt Wing` ફરજિયાત છે! (PE:{w_pe}, CE:{w_ce})")
            return
