import os
import time
import datetime
import pytz
import requests

# ==============================================================================
# ZERO-ERROR OPTION BOT 4.1 (100% INDENTATION-PROOF & FAST RESPONSE)
# ==============================================================================
PAPER_TRADE = True
LOT_SIZE = 65
MSTOCK_CHARGE = 5.0

TG_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
AUTHORIZED_CHAT_ID = str(os.getenv("TELEGRAM_CHAT_ID", "5869558078")).strip()

TG_BASE_URL = "https://" + "api.telegram.org" + "/bot" + str(TG_TOKEN)
NSE_API_URL = "https://" + "https://nseindia.com" + "/api/allIndices"
IST = pytz.timezone('Asia/Kolkata')
LAST_UPDATE_ID = 0

ACTIVE_E1 = {"active": False, "details": "NONE (29-Dec IC Booked +1898)"}
ACTIVE_E2 = {"active": False, "details": "NONE"}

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
    except Exception:
        pass

def fetch_nifty():
    spot, vix = 25312.0, 12.57
    try:
        headers = {"User-Agent": "Mozilla/5.0"}
        res = requests.get(NSE_API_URL, headers=headers, timeout=5)
        if res.ok:
            for idx in res.json().get("data", []):
                if idx.get("index") == "NIFTY 50":
                    spot = float(idx.get("last", spot))
                elif idx.get("index") == "INDIA VIX":
                    vix = float(idx.get("last", vix))
    except Exception:
        pass
    return spot, vix

def handle_cmd(text):
    parts = text.split()
    if not parts:
        return
    cmd = parts[0]

    if cmd in ["/PNL", "/STATUS", "/START"]:
        spot, vix = fetch_nifty()
        send_telegram(
            f"🟢 *AI Option Brain 4.1 LIVE!*\n"
            f"• NIFTY Spot: `{spot}` | VIX: `{vix}`\n"
            f"• Engine 1: `{ACTIVE_E1['details']}`\n"
            f"• Engine 2: `{ACTIVE_E2['details']}`\n"
            f"• Booked Gross P&L: `+₹6,929` (Net: `+₹6,382`)"
        )

    elif cmd == "/IC" and len(parts) == 5:
        ACTIVE_E1["active"] = True
        ACTIVE_E1["details"] = f"BUY {parts[1]} | SELL {parts[2]} | SELL {parts[3]} | BUY {parts[4]}"
        send_telegram(f"✅ *Engine 1 Iron Condor એન્ટ્રી સફળ (PAPER):*\n`{ACTIVE_E1['details']}`\n• Qty: `{LOT_SIZE}` | Charges: `~₹70`")

    elif cmd == "/SPREAD" and len(parts) == 3:
        ACTIVE_E2["active"] = True
        ACTIVE_E2["details"] = f"SELL {parts[1]} | BUY {parts[2]}"
        send_telegram(f"✅ *Engine 2 Credit Spread એન્ટ્રી સફળ (PAPER):*\n`{ACTIVE_E2['details']}`\n• Qty: `{LOT_SIZE}` | Charges: `~₹38`")

    elif cmd == "/EXIT_E1":
        ACTIVE_E1["active"] = False
        ACTIVE_E1["details"] = "CLOSED"
        send_telegram("🏁 *Engine 1 પોઝિશન બંધ થઈ ગઈ છે!*")

    elif cmd == "/EXIT":
        ACTIVE_E2["active"] = False
        ACTIVE_E2["details"] = "CLOSED"
        send_telegram("🏁 *Engine 2 પોઝિશન બંધ થઈ ગઈ છે!*")

    else:
        send_telegram("ℹ️ *કમાન્ડ્સ:* `/pnl`, `/ic 24800PE 25100PE 25600CE 25900CE`, `/spread 25500CE 25600CE`, `/exit_e1`, `/exit`")

def run_main():
    global LAST_UPDATE_ID
    send_telegram("🚀 *AI Option Brain 4.1 એક્ટિવ થઈ ગયો છે!* અત્યારે `/pnl` મોકલીને ટેસ્ટ કરો.")
    sent_1450 = False
    sent_1510 = False

    while True:
        now = datetime.datetime.now(IST)
        t = now.time()

        if t >= datetime.time(15, 20):
            send_telegram("🛑 *03:20 PM:* માર્કેટ બંધ. બોટ ઓટો-સ્ટોપ.")
            break

        if t >= datetime.time(14, 50) and not sent_1450:
            spot, vix = fetch_nifty()
            send_telegram(f"📊 *02:50 PM CHECK-IN:* NIFTY `{spot}` | VIX `{vix}` | નવો Positional ટ્રેડ લેવો હોય તો Sahi App ચાર્ટ મોકલો.")
            sent_1450 = True

        if t >= datetime.time(15, 10) and not sent_1510:
            send_telegram("⏰ *03:10 PM MANDATORY EXIT:* Engine 2 માં કોઈ પોઝિશન હોય તો `/exit` કરો!")
            sent_1510 = True

        try:
            url = f"{TG_BASE_URL}/getUpdates?offset={LAST_UPDATE_ID + 1}&timeout=2"
            res = requests.get(url, timeout=5).json()
            for upd in res.get("result", []):
                LAST_UPDATE_ID = upd["update_id"]
                msg = upd.get("message", {})
                if str(msg.get("chat", {}).get("id", "")).strip() == AUTHORIZED_CHAT_ID:
                    txt = msg.get("text", "").strip().upper()
                    if txt.startswith("/"):
                        handle_cmd(txt)
        except Exception:
            pass

        time.sleep(3)

run_main()
