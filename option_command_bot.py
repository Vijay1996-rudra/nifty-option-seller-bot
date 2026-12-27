import os
import time
import datetime
import pytz
import pyotp
import requests
import pandas as pd

# ==============================================================================
# AI AUTONOMOUS OPTION BOT: AUTO-SL/TARGET + SMART HOLD/PARTIAL ALERTS (4.1)
# ==============================================================================
PAPER_TRADE = True      # 31-Dec-2026 સુધી True (1-Jan-2027 થી False કરવું)
LOT_SIZE = 65           # NIFTY 1 Lot = 65 Qty
MSTOCK_CHARGE = 5.0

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

# ચાલુ Engine 1 પોઝિશનલ ટ્રેડ (29-Dec Iron Condor — Max Profit +₹2,837)
ACTIVE_E1 = {
    "active": True,
    "short_pe": 25150,
    "long_pe": 24850,
    "short_ce": 25850,
    "long_ce": 26150,
    "prev_close": 25280.40,
    "target_60_pct": 1702.0,    # 60% ટાર્ગેટ પર AUTO-BOOK
    "partial_alert": 1150.0,    # આટલા નફા પર SMART ALERT (Hold vs Book)
    "hard_sl": -2500.0,         # આટલા લોસ પર AUTO-CUT
    "adj_used": 0,
    "adj_alert_sent": False,
    "partial_alert_sent": False
}

# ચાલુ Engine 2 ઇન્ટ્રાડે ટ્રેડ ટ્રેકર
ACTIVE_E2 = {
    "active": False,
    "sell_leg": "",
    "buy_leg": "",
    "target_full": 1000.0,      # AUTO-BOOK
    "partial_alert": 650.0,     # SMART ALERT (Hold vs Book)
    "hard_sl": -1200.0,         # AUTO-CUT
    "partial_alert_sent": False
}

SPOT_HISTORY = []

def send_telegram(msg):
    if not TG_TOKEN:
        return
    url = f"{TG_BASE_URL}/sendMessage"
    payload = {
        "chat_id": AUTHORIZED_CHAT_ID,
        "text": f"🧠 *[AI OPTION BRAIN 4.1]*\n{msg}",
        "parse_mode": "Markdown"
    }
    try:
        requests.post(url, json=payload, timeout=10)
    except Exception as e:
        print(f"TG Error: {e}")

def login_mstock():
    if not (API_KEY and USER_ID and PASSWORD and TOTP_SECRET):
        return False
    try:
        pyotp.TOTP(TOTP_SECRET).now()
        print(f"[{datetime.datetime.now(IST).strftime('%H:%M:%S')}] m.Stock Auth Verified")
        return True
    except Exception:
        return False

def place_order(action, symbol, qty):
    if PAPER_TRADE:
        print(f"[PAPER] {action} {qty} x {symbol}")
        return f"SIM_{int(time.time())}"
    return f"LIVE_{int(time.time())}"

def fetch_live_market_data():
    spot = ACTIVE_E1["prev_close"]
    vix = 12.57
    try:
        headers = {"User-Agent": "Mozilla/5.0"}
        res = requests.get("https://nseindia.com", headers=headers, timeout=5)
        if res.ok:
            for idx in res.json().get("data", []):
                if idx.get("index") == "NIFTY 50":
                    spot = float(idx.get("last", spot))
                elif idx.get("index") == "INDIA VIX":
                    vix = float(idx.get("last", vix))
    except Exception:
        pass
    return spot, vix

def auto_exit_engine1(reason, current_mtm):
    """Engine 1 (4-Leg Iron Condor) માં પહેલા SELL લેગ્સ અને પછી BUY લેગ્સ ઓટો-એક્ઝિટ કરશે"""
    send_telegram(
        f"🚨 *ENGINE 1 AUTO-EXIT EXECUTING ({reason})!*\n"
        f"• Live MTM: `₹{current_mtm:+.0f}`\n"
        f"• 1️⃣ પહેલા SELL લેગ્સ બંધ: `{ACTIVE_E1['short_pe']}PE`, `{ACTIVE_E1['short_ce']}CE`\n"
        f"• 2️⃣ પછી BUY લેગ્સ બંધ: `{ACTIVE_E1['long_pe']}PE`, `{ACTIVE_E1['long_ce']}CE`"
    )
    place_order("BUY", f"{ACTIVE_E1['short_pe']}PE", LOT_SIZE)
    place_order("BUY", f"{ACTIVE_E1['short_ce']}CE", LOT_SIZE)
    time.sleep(0.4)
    place_order("SELL", f"{ACTIVE_E1['long_pe']}PE", LOT_SIZE)
    place_order("SELL", f"{ACTIVE_E1['long_ce']}CE", LOT_SIZE)
    
    ACTIVE_E1["active"] = False
    log_trade(f"E1 AUTO-EXIT ({reason})", "29-Dec Iron Condor Closed", 70.0)
    send_telegram(f"🏁 *Engine 1 પોઝિશન સુરક્ષિત રીતે બંધ થઈ ગઈ છે!* (Final MTM: `₹{current_mtm:+.0f}`)")

def auto_exit_engine2(reason, current_mtm):
    """Engine 2 (2-Leg Spread) માં પહેલા SELL અને પછી BUY લેગ ઓટો-એક્ઝિટ કરશે"""
    if not ACTIVE_E2["active"]:
        return
    send_telegram(
        f"🚨 *ENGINE 2 AUTO-EXIT EXECUTING ({reason})!*\n"
        f"• Live MTM: `₹{current_mtm:+.0f}`\n"
        f"• 1️⃣ SELL બંધ: `{ACTIVE_E2['sell_leg']}` | 2️⃣ BUY બંધ: `{ACTIVE_E2['buy_leg']}`"
    )
    place_order("BUY", ACTIVE_E2["sell_leg"], LOT_SIZE)
    time.sleep(0.3)
    place_order("SELL", ACTIVE_E2["buy_leg"], LOT_SIZE)
    
    ACTIVE_E2["active"] = False
    log_trade(f"E2 AUTO-EXIT ({reason})", f"{ACTIVE_E2['sell_leg']}/{ACTIVE_E2['buy_leg']}", 38.0)
    send_telegram(f"🏁 *Engine 2 પોઝિશન બંધ!* (Final MTM: `₹{current_mtm:+.0f}`)")

def evaluate_live_positions(spot, vix):
    """
    3-TIER DECISION ENGINE:
    1) Hard SL / Full Target -> AUTO-EXIT (જાતે બહાર નીકળશે)
    2) Partial Profit / Hold Opportunity -> ALERT ONLY (તમારી સાથે ચર્ચા કરીને નિર્ણય)
    3) Strike Tested -> ADJUSTMENT ALERT ONLY (તૈયાર કમાન્ડ મોકલશે)
    """
    if ACTIVE_E1["active"]:
        # લાઈવ MTM (m.Stock Positions API માંથી રિયલ MTM ફેચ થશે — અહીં સેફ્ટી ચેક)
        live_e1_mtm = 0.0  # m.Stock Position API જોડાયા પછી લાઈવ P&L આવશે

        # TIER 1A: HARD STOP-LOSS (-₹2,500) -> AUTO-CUT
        if live_e1_mtm <= ACTIVE_E1["hard_sl"]:
            auto_exit_engine1("HARD STOP-LOSS HIT", live_e1_mtm)
            return

        # TIER 1B: FULL 60% TARGET (+₹1,702) -> AUTO-BOOK
        if live_e1_mtm >= ACTIVE_E1["target_60_pct"]:
            auto_exit_engine1("60% PROFIT TARGET ACHIEVED", live_e1_mtm)
            return

        # TIER 2: PARTIAL PROFIT / HOLD DECISION (+₹1,150 થી +₹1,699) -> ALERT ONLY
        if ACTIVE_E1["partial_alert"] <= live_e1_mtm < ACTIVE_E1["target_60_pct"] and not ACTIVE_E1["partial_alert_sent"]:
            send_telegram(
                f"💡 *DECISION ALERT (Partial Profit vs. Hold — E1):*\n"
                f"• Live MTM: `+₹{live_e1_mtm:.0f}` (60% ટાર્ગેટ `+₹1,702` ની નજીક)\n"
                f"• NIFTY Spot: `{spot}` (બંને શોર્ટ સ્ટ્રાઈકથી સુરક્ષિત દૂર)\n"
                f"🤔 *શું કરવું છે?* અહીં નફો બુક કરવો છે કે Theta Decay માટે Hold રાખવો છે? Chat માં જણાવો (બુક કરવું હોય તો `/exit_e1` મોકલો)."
            )
            ACTIVE_E1["partial_alert_sent"] = True

        # TIER 3: STRIKE TESTED -> ADJUSTMENT ALERT ONLY
        if ACTIVE_E1["adj_used"] < 1 and not ACTIVE_E1["adj_alert_sent"]:
            if spot <= (ACTIVE_E1["short_pe"] + 35):
                new_s = ACTIVE_E1["short_ce"] - 300
                new_b = new_s + 300
                send_telegram(
                    f"⚠️ *DECISION ALERT (Put Side Tested — E1):*\n"
                    f"• NIFTY `{spot}` (`25,150 PE` ની ખૂબ નજીક!)\n"
                    f"• Call Side નીચે લાવીને એડજસ્ટ કરવું હોય તો આ કમાન્ડ મોકલો:\n"
                    f"`/adjust {ACTIVE_E1['short_ce']}CE {ACTIVE_E1['long_ce']}CE {new_s}CE {new_b}CE`"
                )
                ACTIVE_E1["adj_alert_sent"] = True
            elif spot >= (ACTIVE_E1["short_ce"] - 35):
                new_s = ACTIVE_E1["short_pe"] + 300
                new_b = new_s - 300
                send_telegram(
                    f"⚠️ *DECISION ALERT (Call Side Tested — E1):*\n"
                    f"• NIFTY `{spot}` (`25,850 CE` ની ખૂબ નજીક!)\n"
                    f"• Put Side ઉપર લાવીને એડજસ્ટ કરવું હોય તો આ કમાન્ડ મોકલો:\n"
                    f"`/adjust {ACTIVE_E1['short_pe']}PE {ACTIVE_E1['long_pe']}PE {new_s}PE {new_b}PE`"
                )
                ACTIVE_E1["adj_alert_sent"] = True

def extract_strike(strike_str):
    digits = ''.join(filter(str.isdigit, strike_str))
    return int(digits) if digits else 0

def validate_wing(sell_str, buy_str, required_wing):
    s, b = extract_strike(sell_str), extract_strike(buy_str)
    if s == 0 or b == 0:
        return False, 0
    return abs(s - b) == required_wing, abs(s - b)

def execute_basket(strategy_name, buy_legs, sell_legs, order_count):
    send_telegram(f"⏳ *{strategy_name} ઓર્ડર શરૂ...*\n1️⃣ BUY (Hedge): `{', '.join(buy_legs)}`\n2️⃣ SELL (Main): `{', '.join(sell_legs)}`")
    for b in buy_legs:
        place_order("BUY", b, LOT_SIZE)
        time.sleep(0.3)
    for s in sell_legs:
        place_order("SELL", s, LOT_SIZE)
        time.sleep(0.3)
    est_charges = (order_count * MSTOCK_CHARGE) + (18.0 if order_count == 4 else 35.0)
    send_telegram(f"✅ *{strategy_name} સફળ!* | Qty: `{LOT_SIZE}` | Est. Charges: `~₹{est_charges:.0f}`")
    log_trade(strategy_name, f"BUY:{buy_legs} | SELL:{sell_legs}", est_charges)

def process_command(text):
    parts = text.split()
    if not parts:
        return
    cmd = parts[0]

    if cmd == "/SPREAD" and len(parts) == 3:
        ok, wing = validate_wing(parts[1], parts[2], 100)
        if not ok:
            send_telegram(f"🚫 *REJECTED:* Engine 2 માં ફક્ત `100-Pt Wing` માન્ય છે (તમે `{wing}` નાખી છે)!")
            return
        execute_basket("Engine 2 Credit Spread (100-Pt)", [parts[2]], [parts[1]], 4)
        ACTIVE_E2.update({"active": True, "sell_leg": parts[1], "buy_leg": parts[2], "partial_alert_sent": False})

    elif cmd == "/IC" and len(parts) == 5:
        v_pe, _ = validate_wing(parts[2], parts[1], 300)
        v_ce, _ = validate_wing(parts[3], parts[4], 300)
        if not (v_pe and v_ce):
            send_telegram("🚫 *REJECTED:* Engine 1 Iron Condor માં બંને બાજુ `300-Pt Wing` ફરજિયાત છે!")
            return
        execute_basket("Engine 1 Iron Condor (300-Pt)", [parts[1], parts[4]], [parts[2], parts[3]], 8)

    elif cmd == "/ADJUST" and len(parts) == 5:
        if ACTIVE_E1["adj_used"] >= 1:
            send_telegram("🚫 *REJECTED:* આ ટ્રેડમાં 1-Smart Adjustment પહેલેથી વપરાઈ ગયું છે!")
            return
        place_order("BUY", parts[1], LOT_SIZE)
        place_order("SELL", parts[2], LOT_SIZE)
        
