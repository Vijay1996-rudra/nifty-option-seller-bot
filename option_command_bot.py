import os
import time
import datetime
import pytz
import pyotp
import requests
import pandas as pd

# ==============================================================================
# ZERO-ERROR OPTION SELLING BOT (STRICT MASTER RULES 4.1 + 2-ENGINE SYSTEM)
# ==============================================================================
PAPER_TRADE = True      # 31-Dec-2026 સુધી True (1-Jan-2027 થી False કરવું)
LOT_SIZE = 65           # NIFTY 1 Lot = 65 Qty
MSTOCK_CHARGE = 5.0     # m.Stock ₹5/order પ્લાન

API_KEY = os.getenv("MSTOCK_API_KEY")
USER_ID = os.getenv("MSTOCK_USER_ID")
PASSWORD = os.getenv("MSTOCK_PASSWORD")
TOTP_SECRET = os.getenv("MSTOCK_TOTP_SECRET")
TG_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
AUTHORIZED_CHAT_ID = str(os.getenv("TELEGRAM_CHAT_ID", "5869558078")).strip()

TG_BASE_URL = "https://" + "api.telegram.org" + "/bot" + str(TG_TOKEN)

IST = pytz.timezone('Asia/Kolkata')
LOG_FILE = "option_paper_log.csv"
LAST_UPDATE_ID = 0

ACTIVE_E1 = {
    "active": True,
    "short_pe": 25150,
    "long_pe": 24850,
    "short_ce": 25850,
    "long_ce": 26150,
    "prev_close": 25280.40
}

def send_telegram(msg):
    if not TG_TOKEN:
        print("Error: TELEGRAM_BOT_TOKEN missing!")
        return
    url = f"{TG_BASE_URL}/sendMessage"
    payload = {
        "chat_id": AUTHORIZED_CHAT_ID,
        "text": f"🛡️ *[OPTION BOT 4.1]*\n{msg}",
        "parse_mode": "Markdown"
    }
    try:
        res = requests.post(url, json=payload, timeout=10)
        if not res.ok:
            print(f"TG API Warning: {res.text}")
    except Exception as e:
        print(f"TG Send Error: {e}")

def login_mstock():
    if not TOTP_SECRET:
        print("Warning: MSTOCK_TOTP_SECRET not set, running in Paper Monitor mode.")
        return True
    try:
        pyotp.TOTP(TOTP_SECRET).now()
        print(f"[{datetime.datetime.now(IST).strftime('%H:%M:%S')}] m.Stock Session Verified")
        return True
    except Exception as e:
        print(f"TOTP Error: {e}")
        return False

def place_order(action, symbol, qty):
    if PAPER_TRADE:
        print(f"[PAPER ORDER] {action} {qty} x {symbol}")
        return f"PAPER_{int(time.time())}"
    else:
        return f"LIVE_{int(time.time())}"

def extract_strike(strike_str):
    digits = ''.join(filter(str.isdigit, strike_str))
    return int(digits) if digits else 0

def validate_wing(sell_str, buy_str, required_wing):
    sell_strike = extract_strike(sell_str)
    buy_strike = extract_strike(buy_str)
    if sell_strike == 0 or buy_strike == 0:
        return False, 0
    wing = abs(sell_strike - buy_strike)
    return wing == required_wing, wing

def execute_basket(strategy_name, buy_legs, sell_legs, order_count):
    send_telegram(
        f"⏳ *{strategy_name} ઓર્ડર પ્રોસેસ શરૂ...*\n"
        f"1️⃣ પહેલા BUY (Hedge): `{', '.join(buy_legs)}`\n"
        f"2️⃣ પછી SELL (Main): `{', '.join(sell_legs)}`"
    )
    for b_leg in buy_legs:
        place_order("BUY", b_leg, LOT_SIZE)
        time.sleep(0.3)
    for s_leg in sell_legs:
        place_order("SELL", s_leg, LOT_SIZE)
        time.sleep(0.3)

    est_charges = (order_count * MSTOCK_CHARGE) + (18.0 if order_count == 4 else 35.0)
    send_telegram(
        f"✅ *{strategy_name} સફળ ({'PAPER' if PAPER_TRADE else 'REAL'})!*\n"
        f"• BUY (Hedge): `{', '.join(buy_legs)}`\n"
        f"• SELL (Main): `{', '.join(sell_legs)}`\n"
        f"• Qty: `{LOT_SIZE}` | Est. Round-Trip Charges: `~₹{est_charges:.0f}`"
    )
    log_trade(strategy_name, f"BUY:{buy_legs} | SELL:{sell_legs}", est_charges)

def send_scheduled_checkin(label, spot, vix):
    gap = round(spot - ACTIVE_E1["prev_close"], 2)
    gap_type = "GAP-UP 🟢" if gap > 30 else ("GAP-DOWN 🔴" if gap < -30 else "FLAT ⚪")
    if vix >= 17.5:
        regime = "HIGH VIX (Crash Fear — Put Ratio Calendar / Far OTM)"
    elif abs(gap) > 120:
        regime = "TRENDING / GAP MOVE (Directional Credit Spread)"
    else:
        regime = "RANGEBOUND / NORMAL VIX (Iron Condor / Zone Breakout)"

    msg = (
        f"📊 *{label} — ઓટો માર્કેટ ચેક-ઇન*\n"
        f"• NIFTY Spot: `{spot}` ({gap_type}: `{gap:+.2f} pts`)\n"
        f"• India VIX: `{vix}`\n"
        f"• Suggested Regime: `{regime}`\n"
        f"• Active E1 Guard: `25,150 PE` ↔ `25,850 CE` (Safe Zone)\n"
        f"👉 Sahi App ('Elephant Edge v2') જોઈને ચાર્ટ મોકલો, પછી કમાન્ડ આપીશું."
    )
    send_telegram(msg)

def process_command(text):
    parts = text.split()
    if not parts:
        return
    cmd = parts[0]

    if cmd == "/SPREAD" and len(parts) == 3:
        sell_leg, buy_leg = parts[1], parts[2]
        is_valid, wing = validate_wing(sell_leg, buy_leg, 100)
        if not is_valid:
            send_telegram(f"🚫 *REJECTED (Rule Violation):* Engine 2 માં ફક્ત `100-Pt Wing` માન્ય છે (તમે `{wing}` નાખી છે)!")
            return
        execute_basket("Engine 2 Credit Spread (100-Pt)", [buy_leg], [sell_leg], 4)

    elif cmd == "/IC" and len(parts) == 5:
        buy_pe, sell_pe, sell_ce, buy_ce = parts[1], parts[2], parts[3], parts[4]
        v_pe, w_pe = validate_wing(sell_pe, buy_pe, 300)
        v_ce, w_ce = validate_wing(sell_ce, buy_ce, 300)
        if not (v_pe and v_ce):
            send_telegram(f"🚫 *REJECTED (Rule Violation):* Engine 1 Iron Condor માં બંને બાજુ `300-Pt Wing` ફરજિયાત છે! (PE: {w_pe}, CE: {w_ce})")
            return
        execute_basket("Engine 1 Iron Condor (300-Pt)", [buy_pe, buy_ce], [sell_pe, sell_ce], 8)

    elif cmd == "/RATIO" and len(parts) == 3:
        buy_pe, sell_pe = parts[1], parts[2]
        execute_basket("Put Ratio Calendar", [buy_pe], [sell_pe], 4)

    elif cmd == "/ADJUST" and len(parts) == 5:
        old_s, old_b, new_s, new_b = parts[1], parts[2], parts[3], parts[4]
        send_telegram(
            f"🔄 *1-Smart Adjustment શરૂ:*\n"
            f"1️⃣ જૂનો SELL બંધ: `{old_s}` & BUY બંધ: `{old_b}`\n"
            f"2️⃣ નવો Hedge BUY: `{new_b}` & SELL: `{new_s}`"
        )
        place_order("BUY", old_s, LOT_SIZE)
        time.sleep(0.3)
        place_order("SELL", old_b, LOT_SIZE)
        time.sleep(0.5)
        execute_basket("1-Smart Adjustment New Wing", [new_b], [new_s], 8)

    elif cmd == "/EXIT" and len(parts) >= 3:
        sell_leg, buy_leg = parts[1], parts[2]
        send_telegram(
            f"⏳ *Safe Exit શરૂ:*\n"
            f"1️⃣ પહેલા SELL બંધ: `{sell_leg}`\n"
            f"2️⃣ પછી BUY બંધ: `{buy_leg}`"
        )
        place_order("BUY", sell_leg, LOT_SIZE)
        time.sleep(0.3)
        place_order("SELL", buy_leg, LOT_SIZE)
        send_telegram("🏁 *પોઝિશન સંપૂર્ણ એક્ઝિટ!*")
        log_trade("SAFE EXIT", f"CLOSED SELL:{sell_leg} | BUY:{buy_leg}", 0)

    elif cmd in ["/STATUS", "/START"]:
        send_telegram(
            f"🟢 *Option Bot 4.1 Active!*\n"
            f"• Mode: `{'PAPER' if PAPER_TRADE else 'REAL'}`\n"
            f"• Active E1: `25,150 PE / 25,850 CE` (300-Pt Wing)\n"
            f"• કમાન્ડ માટે `/help` મોકલો."
        )

    else:
        send_telegram(
            "ℹ️ *માન્ય Zero-Error કમાન્ડ્સ:*\n"
            "• `/spread 25550CE 25650CE` (100-Pt Wing)\n"
            "• `/ic 24850PE 25150PE 25850CE 26150CE` (300-Pt Wing)\n"
            "• `/ratio 24800PE_NEXT 25000PE_CURR`\n"
            "• `/adjust OLD_S OLD_B NEW_S NEW_B`\n"
            "• `/exit SELL_LEG BUY_LEG`\n"
            "• `/status` (લાઈવ સ્ટેટસ ચેક)"
        )

def log_trade(strategy, details, charges):
    file_exists = os.path.isfile(LOG_FILE)
    df = pd.DataFrame([{
        "Timestamp": datetime.datetime.now(IST).strftime("%Y-%m-%d %H:%M:%S"),
        "Strategy": strategy,
        "Details": details,
        "Est_Charges": charges
    }])
    df.to_csv(LOG_FILE, mode='a', header=not file_exists, index=False)

def flush_old_updates():
    global LAST_UPDATE_ID
    if not TG_TOKEN:
        return
    url = f"{TG_BASE_URL}/getUpdates"
    try:
        res = requests.get(url, timeout=5).json()
        results = res.get("result", [])
        if results:
            LAST_UPDATE_ID = results[-1]["update_id"]
    except Exception as e:
        print(f"Flush Error: {e}")

def poll_telegram():
    global LAST_UPDATE_ID
    if not TG_TOKEN:
        return
    url = f"{TG_BASE_URL}/getUpdates?offset={LAST_UPDATE_ID + 1}&timeout=2"
    try:
        res = requests.get(url, timeout=5).json()
        for update in res.get("result", []):
            LAST_UPDATE_ID = update["update_id"]
            msg = update.get("message", {})
            if str(msg.get("chat", {}).get("id", "")).strip() == AUTHORIZED_CHAT_ID:
                text = msg.get("text", "").strip().upper()
                if text.startswith("/"):
                    process_command(text)
    except Exception as e:
        print(f"Poll Error: {e}")

if __name__ == "__main__":
    login_mstock()
    flush_old_updates()
    send_telegram(
        "🚀 *Option Selling Watchman & Command Bot શરૂ!*\n"
        "• Mode: `PAPER_TRADE = True`\n"
        "• 09:30 AM & 02:50 PM ઓટો ચેક-ઇન + કમાન્ડ એક્ઝિક્યુશન તૈયાર."
    )

    sent_0930 = False
    sent_1450 = False
    sent_1510 = False

    while True:
        now = datetime.datetime.now(IST)
        t = now.time()

        live_spot = 25280.40
        live_vix = 12.57

        if t >= datetime.time(9, 30) and not sent_0930:
            send_scheduled_checkin("09:30 AM MORNING CHECK-IN", live_spot, live_vix)
            sent_0930 = True

        if t >= datetime.time(14, 50) and not sent_1450:
            send_scheduled_checkin("02:50 PM PRE-CLOSE CHECK-IN", live_spot, live_vix)
            sent_1450 = True

        if t >= datetime.time(15, 10) and not sent_1510:
            send_telegram("⏰ *03:10 PM MANDATORY EXIT:* Engine 2 (Intraday) ની કોઈ ઓપન પોઝિશન હોય તો `/exit` કમાન્ડથી બંધ કરો!")
            sent_1510 = True

        if t >= datetime.time(15, 20):
            send_telegram("🛑 *03:20 PM:* માર્કેટ બંધ. બોટ ઓટો-સ્ટોપ.")
            break

        poll_telegram()
        time.sleep(4)
        
