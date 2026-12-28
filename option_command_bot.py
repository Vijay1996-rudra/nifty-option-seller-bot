import os
import time
import datetime
import pytz
import requests

# ==============================================================================
# 3-ENGINE AI OPTION BRAIN 4.1 (AUTO-ENTRY E2 + MANDATORY AUTO-EXIT + S-TIER LAB)
# ==============================================================================
PAPER_TRADE = True      # 31-Dec-2026 સુધી True (1-Jan-2027 થી False કરવું)
LOT_SIZE = 65           # NIFTY 1 Lot = 65 Qty
MSTOCK_CHARGE = 5.0

TG_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
AUTHORIZED_CHAT_ID = str(os.getenv("TELEGRAM_CHAT_ID", "5869558078")).strip()

TG_BASE_URL = "https://" + "api.telegram.org" + "/bot" + str(TG_TOKEN)
YF_BASE_URL = "https://" + "https://yahoo.com" + "/v8/finance/chart/"
IST = pytz.timezone('Asia/Kolkata')
LAST_UPDATE_ID = 0

# 1. ENGINE 1: POSITIONAL 300-PT IRON CONDOR (1-Jan-2027 Real Money Engine)
E1 = {
    "active": False, "details": "NONE",
    "short_pe": 0, "short_ce": 0,
    "booked_gross": 6396.0, "charges": 385.0,
    "sl": -2500.0, "target": 1702.0, "adj_used": 0, "adj_alerted": False
}

# 2. ENGINE 2: INTRADAY 100-PT CREDIT SPREAD (Auto-Entry on High-Score Breakout + Auto-Exit)
E2 = {
    "active": False, "details": "NONE",
    "booked_gross": 533.0, "charges": 162.0,
    "sl": -1200.0, "target": 1000.0, "auto_trades_today": 0
}

# 3. ENGINE 3: S-TIER LAB (1:2 Hedged Ratio Spread — Separate Paper Calculation)
E3 = {
    "active": False, "details": "NONE",
    "booked_gross": 0.0, "charges": 0.0,
    "sl": -2000.0, "target": 1800.0
}

SPOT_HISTORY = []

def send_telegram(msg):
    if not TG_TOKEN:
        return
    url = f"{TG_BASE_URL}/sendMessage"
    payload = {
        "chat_id": AUTHORIZED_CHAT_ID,
        "text": f"🧠 *[AI 3-ENGINE BRAIN 4.1]*\n{msg}",
        "parse_mode": "Markdown"
    }
    try:
        requests.post(url, json=payload, timeout=10)
    except Exception:
        pass

def get_live_price(symbol, fallback):
    try:
        headers = {"User-Agent": "Mozilla/5.0"}
        res = requests.get(f"{YF_BASE_URL}{symbol}?interval=1m&range=1d", headers=headers, timeout=6)
        if res.ok:
            price = res.json()["chart"]["result"][0]["meta"].get("regularMarketPrice")
            if price:
                return round(float(price), 2)
    except Exception:
        pass
    return fallback

def fetch_market():
    spot = get_live_price("%5ENSEI", 25333.15)
    vix = get_live_price("%5EINDIAVIX", 12.57)
    return spot, vix

def extract_num(s):
    d = ''.join(filter(str.isdigit, s))
    return int(d) if d else 0

def auto_exit_e2(reason):
    if not E2["active"]:
        return
    send_telegram(f"🚨 *MANDATORY AUTO-EXIT (Engine 2 — {reason}):*\n• 1️⃣ પહેલા SELL લેગ બંધ | 2️⃣ પછી BUY હેજ બંધ.\n• Closed: `{E2['details']}`")
    E2["active"] = False
    E2["details"] = f"AUTO-CLOSED ({reason})"

def auto_exit_e1(reason):
    if not E1["active"]:
        return
    send_telegram(f"🚨 *MANDATORY AUTO-EXIT (Engine 1 — {reason}):*\n• 1️⃣ પહેલા SELL લેગ્સ બંધ | 2️⃣ પછી BUY હેજ બંધ.\n• Closed: `{E1['details']}`")
    E1["active"] = False
    E1["details"] = f"AUTO-CLOSED ({reason})"

def auto_exit_e3(reason):
    if not E3["active"]:
        return
    send_telegram(f"🚨 *MANDATORY AUTO-EXIT (Engine 3 S-Tier — {reason}):*\n• 1️⃣ પહેલા 2 Lots SELL બંધ | 2️⃣ પછી 2 BUY હેજ બંધ.\n• Closed: `{E3['details']}`")
    E3["active"] = False
    E3["details"] = f"AUTO-CLOSED ({reason})"

def check_auto_engine2_and_guards(now_ist, spot, vix):
    t = now_ist.time()

    # 1. Engine 1 Boundary Guard Alert (જાતે બંધ નહીં કરે, ફક્ત Adjustment એલર્ટ આપશે)
    if E1["active"] and E1["adj_used"] < 1 and not E1["adj_alerted"]:
        if E1["short_pe"] > 0 and spot <= (E1["short_pe"] + 35):
            send_telegram(f"⚠️ *E1 ADJUSTMENT ALERT:* NIFTY `{spot}` (`{E1['short_pe']}PE` નજીક!)\nCall Side નીચે લાવવા `/adjust` કમાન્ડ મોકલો.")
            E1["adj_alerted"] = True
        elif E1["short_ce"] > 0 and spot >= (E1["short_ce"] - 35):
            send_telegram(f"⚠️ *E1 ADJUSTMENT ALERT:* NIFTY `{spot}` (`{E1['short_ce']}CE` નજીક!)\nPut Side ઉપર લાવવા `/adjust` કમાન્ડ મોકલો.")
            E1["adj_alerted"] = True

    # 2. Engine 2 Auto-Entry (9:45–11:00 અથવા 12:00–1:30 વચ્ચે મજબૂત 5M બ્રેકઆઉટ પર)
    in_window = (datetime.time(9, 45) <= t <= datetime.time(11, 0)) or (datetime.time(12, 0) <= t <= datetime.time(13, 30))
    if in_window and not E2["active"] and E2["auto_trades_today"] < 1 and len(SPOT_HISTORY) >= 4 and vix <= 17.5:
        ema_fast = sum(SPOT_HISTORY[-4:]) / 4.0
        move_5m = spot - SPOT_HISTORY[-2]
        atm = round(spot / 50) * 50

        if spot < ema_fast and move_5m <= -40:
            s_leg, b_leg = f"{atm + 200}CE", f"{atm + 300}CE"
            E2.update({"active": True, "details": f"AUTO SELL {s_leg} / BUY {b_leg}", "auto_trades_today": 1})
            E2["charges"] += 38.0
            send_telegram(f"⚡ *AUTO-ENTRY EXECUTED (Engine 2 — Bearish Breakdown):*\n• 1️⃣ BUY Hedge: `{b_leg}` | 2️⃣ SELL: `{s_leg}`\n• NIFTY: `{spot}` (5M Drop: `{move_5m:.1f} pts`) | SL: `-₹1,200` | Target: `+₹1,000`")

        elif spot > ema_fast and move_5m >= 40:
            s_leg, b_leg = f"{atm - 200}PE", f"{atm - 300}PE"
            E2.update({"active": True, "details": f"AUTO SELL {s_leg} / BUY {b_leg}", "auto_trades_today": 1})
            E2["charges"] += 38.0
            send_telegram(f"⚡ *AUTO-ENTRY EXECUTED (Engine 2 — Bullish Breakout):*\n• 1️⃣ BUY Hedge: `{b_leg}` | 2️⃣ SELL: `{s_leg}`\n• NIFTY: `{spot}` (5M Jump: `+{move_5m:.1f} pts`) | SL: `-₹1,200` | Target: `+₹1,000`")

def handle_cmd(text):
    parts = text.split()
    if not parts:
        return
    cmd = parts[0]

    # /PNL -> ત્રણેય એન્જિનનો અલગ-અલગ હિસાબ
    if cmd in ["/PNL", "/STATUS", "/START"]:
        spot, vix = fetch_market()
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

    # /IC BUY_PE SELL_PE SELL_CE BUY_CE (Engine 1 — 300-Pt Wing ફરજિયાત)
    elif cmd == "/IC" and len(parts) == 5:
        w_pe = abs(extract_num(parts[2]) - extract_num(parts[1]))
        w_ce = abs(extract_num(parts[3]) - extract_num(parts[4]))
        if w_pe != 300 or w_ce != 300:
            send_telegram(f"🚫 *REJECTED:* Engine 1 માં બંને બાજુ `300-Pt Wing` ફરજિયાત છે! (PE:{w_pe}, CE:{w_ce})")
            return
        E1.update({"active": True, "short_pe": extract_num(parts[2]), "short_ce": extract_num(parts[3]), "adj_used": 0, "adj_alerted": False})
        E1["details"] = f"BUY {parts[1]} | SELL {parts[2]} | SELL {parts[3]} | BUY {parts[4]}"
        E1["charges"] += 70.0
        send_telegram(f"✅ *Engine 1 Iron Condor (300-Pt) એન્ટ્રી સફળ:*\n`{E1['details']}`")

    # /STIER BUY_IN_1 SELL_MID_2 BUY_OUT_1 (Engine 3 — S-Tier 1:2 Hedged Ratio)
    elif cmd == "/STIER" and len(parts) == 4:
        E3["active"] = True
        E3["details"] = f"BUY 1x {parts[1]} | SELL 2x {parts[2]} | BUY 1x {parts[3]}"
        E3["charges"] += 50.0
        send_telegram(f"🏆 *Engine 3 (S-Tier 1:2 Ratio) એન્ટ્રી સફળ (PAPER):*\n`{E3['details']}`\n• 1️⃣ પહેલા BUY હેજ | 2️⃣ પછી 2 Lots SELL")

    # /SPREAD SELL_LEG BUY_LEG (Engine 2 — 100-Pt Wing ફરજિયાત)
    elif cmd == "/SPREAD" and len(parts) == 3:
        w = abs(extract_num(parts[1]) - extract_num(parts[2]))
        if w != 100:
            send_telegram(f"🚫 *REJECTED:* Engine 2 માં ફક્ત `100-Pt Wing` માન્ય છે (`{w}` નાખી છે)!")
            return
        E2.update({"active": True, "details": f"SELL {parts[1]} / BUY {parts[2]}"})
        E2["charges"] += 38.0
        send_telegram(f"✅ *Engine 2 Credit Spread (100-Pt) એન્ટ્રી સફળ:*\n`{E2['details']}`")

    elif cmd == "/EXIT_E1":
        auto_exit_e1("MANUAL COMMAND")
    elif cmd == "/EXIT":
        auto_exit_e2("MANUAL COMMAND")
    elif cmd == "/EXIT_S":
        auto_exit_e3("MANUAL COMMAND")
    else:
        send_telegram("ℹ️ *કમાન્ડ્સ:* `/pnl`, `/ic 24850PE 25150PE 25650CE 25950CE`, `/stier 25150PE 24950PE 24750PE`, `/spread 25500CE 25600CE`, `/exit_e1`, `/exit`, `/exit_s`")

def run_main():
    global LAST_UPDATE_ID
    spot, vix = fetch_market()
    send_telegram(f"🚀 *AI 3-Engine Option Brain શરૂ!*\n• Live NIFTY: `{spot}` | VIX: `{vix}`\n• E2 Auto-Breakout + Mandatory Auto-Exits + S-Tier Lab તૈયાર.")
    last_5m = -1
    sent_0930 = sent_1450 = sent_1510 = False

    while True:
        now = datetime.datetime.now(IST)
        t = now.time()

        if t >= datetime.time(15, 20):
            send_telegram("🛑 *03:20 PM:* માર્કેટ બંધ. 3-Engine બોટ ઓટો-સ્ટોપ.")
            break

        if now.minute % 5 == 0 and now.minute != last_5m:
            last_5m = now.minute
            spot, vix = fetch_market()
            SPOT_HISTORY.append(spot)
            check_auto_engine2_and_guards(now, spot, vix)

        if datetime.time(9, 30) <= t < datetime.time(9, 35) and not sent_0930:
            spot, vix = fetch_market()
            send_telegram(f"📊 *09:30 AM CHECK-IN:* Live NIFTY `{spot}` | VIX `{vix}` | આજે 29-Dec Expiry છે.")
            sent_0930 = True

        if datetime.time(14, 50) <= t < datetime.time(14, 55) and not sent_1450:
            spot, vix = fetch_market()
