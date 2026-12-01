import os
import re
import json
import time
import requests
import feedparser
from datetime import datetime
import gspread
from google import genai
import yfinance as yf
import config

def _env(key, default=""):
    return str(os.environ.get(key, default)).strip().strip('"').strip("'")

GEMINI_API_KEY = _env("GEMINI_API_KEY")
if not GEMINI_API_KEY:
    raise RuntimeError("GEMINI_API_KEY غير موجود في المتغيرات البيئية.")

RAW_TG_TOKEN = _env("TELEGRAM_TOKEN")
if "bot" in RAW_TG_TOKEN and "/" in RAW_TG_TOKEN:
    TELEGRAM_TOKEN = next(iter(RAW_TG_TOKEN.split("bot")[-1].split("/")))
else:
    TELEGRAM_TOKEN = RAW_TG_TOKEN

CHAT_ID = _env("CHAT_ID")
GOOGLE_CREDENTIALS = os.environ.get("GOOGLE_CREDENTIALS", "")
if not GOOGLE_CREDENTIALS:
    raise RuntimeError("GOOGLE_CREDENTIALS غير موجود.")
NTFY_TOPIC = _env("NTFY_TOPIC", "semsem_gold_kw_99")

ai_client = genai.Client(api_key=GEMINI_API_KEY)

def get_spot_ounce():
    try:
        tv_url = "https://tradingview.com"
        payload = {"symbols": {"tickers": ["OANDA:XAUUSD"]}, "columns": ["close"]}
        headers = {"User-Agent": config.RSS_HEADERS["User-Agent"], "Content-Type": "application/json"}
        tv_res = requests.post(tv_url, json=payload, headers=headers, timeout=6).json()
        rows = tv_res.get("data", [])
        if rows:
            first = rows[0] if isinstance(rows, list) else next(iter(rows))
            vals = first.get("d", []) if isinstance(first, dict) else []
            if vals and vals[0] is not None and float(vals[0]) > 0:
                return round(float(vals[0]), 3)
    except Exception:
        pass

    try:
        h = yf.Ticker("GC=F").history(period="2d", interval="1m")
        if not h.empty:
            return round(float(h["Close"].iloc[-1]), 3)
    except Exception:
        pass
    return 0.0

def call_gemini_safe(prompt):
    last_err = ""
    for model_name in config.GEMINI_MODELS:
        try:
            res = ai_client.models.generate_content(model=model_name, contents=prompt)
            txt = getattr(res, "text", None)
            if txt:
                return txt
        except Exception as e:
            last_err = str(e)
            continue
    return f"⚠️ تعذر توليد التحليل حالياً. ({last_err or 'غير معروف'})"

def send_all_channels(title, html_message, is_urgent=False):
    if TELEGRAM_TOKEN and ":" in TELEGRAM_TOKEN and CHAT_ID:
        try:
            tg_url = f"https://telegram.org{TELEGRAM_TOKEN}/sendMessage"
            r = requests.post(
                tg_url,
                json={"chat_id": CHAT_ID, "text": html_message[:4000], "parse_mode": "HTML"},
                timeout=15,
            )
            if r.status_code != 200:
                plain = re.sub(r"<[^>]+>", "", html_message)[:4000]
                r2 = requests.post(tg_url, json={"chat_id": CHAT_ID, "text": plain}, timeout=15)
                print("Telegram fallback:", r2.status_code)
            else:
                print("Telegram sent OK")
        except Exception as e:
            print("Telegram warning:", e)

    if NTFY_TOPIC:
        try:
            plain_text = re.sub(r"<[^>]+>", "", html_message)
            ntfy_url = f"https://ntfy.sh{NTFY_TOPIC}"
            requests.post(
                ntfy_url,
                data=plain_text.encode("utf-8"),
                headers={
                    "Title": title.encode("utf-8"),
                    "Priority": "urgent" if is_urgent else "high",
                    "Tags": "rotating_light" if is_urgent else "coin",
                },
                timeout=15,
            )
        except Exception as e:
            print("ntfy warning:", e)

def run_quarter_hourly_monitor():
    gc = gspread.service_account_from_dict(json.loads(GOOGLE_CREDENTIALS))
    sh = gc.open_by_key(config.SPREADSHEET_ID)
    sheet_dashboard = sh.worksheet(config.SHEET_DASHBOARD_NAME)

    ticker = yf.Ticker("GC=F")
    hist_15m = ticker.history(period="1d", interval="15m")
    hist_1h = ticker.history(period="2d", interval="1h")
    hist_1d = ticker.history(period="2d")

    if hist_15m.empty or hist_1h.empty or hist_1d.empty:
        print("⚠️ بيانات yfinance غير كافية، تم تخطي الدورة.")
        return

    spot = get_spot_ounce()
    ounce = spot if spot > 0 else round(float(hist_15m["Close"].iloc[-1]), 2)
    prev_day_close = round(float(hist_1d["Close"].iloc[-2]), 2) if len(hist_1d) > 1 else ounce
    ch_day = round(ounce - prev_day_close, 2)
    chp_day = round((ch_day / prev_day_close) * 100, 2) if prev_day_close else 0.0

    buy_24k = round((ounce / config.OUNCE_TO_GRAM) * config.KUWAIT_FACTOR, 3)
    sell_24k = round(buy_24k - config.SELL_SPREAD_KWD, 3)

    # 1. قراءة جميع القيم المطلوبة من لوحة التحكم في طلب واحد (Batch Get)
    try:
        batch_data = sheet_dashboard.batch_get(["A5:N21"])
        grid = batch_data[0] if batch_data else []

        def get_cell_val(r_idx, c_idx, default=""):
            if len(grid) > r_idx and len(grid[r_idx]) > c_idx:
                return str(grid[r_idx][c_idx]).strip()
            return default

        # الصف 15 (فهرس 10 بالنسبة للصف 5): B15 (عمود 1)، D15 (عمود 3)
        curr_grams = float(get_cell_val(10, 1, "0").replace(",", "") or "0")
        curr_avg = float(get_cell_val(10, 3, "0").replace(",", "") or "0")

        # الصف 5 (فهرس 0): K5 (عمود 10)، L5 (عمود 11)، N5 (عمود 13)
        val_1h = get_cell_val(0, 10)
        last_1h = float(val_1h.replace(",", "")) if val_1h else ounce
        last_trend = get_cell_val(0, 11) or "NEUTRAL"
        val_15m = get_cell_val(0, 13)
        last_15m = float(val_15m.replace(",", "")) if val_15m else ounce

        # استخراج نصوص المحفظة والأهداف من نفس البيانات المقروءة
        portfolio_rows = [r[:9] for r in grid[0:14] if any(r[:9])]
        targets_rows = [r[:2] for r in grid[14:17] if any(r[:2])]
        portfolio_text = "\n".join([" | ".join(r) for r in portfolio_rows])
        targets_text = "\n".join([" | ".join(r) for r in targets_rows])
    except Exception as e:
        print("⚠️ تعذر قراءة بيانات اللوحة بالكامل:", e)
        curr_grams, curr_avg = 0.0, 0.0
        last_15m, last_1h, last_trend = ounce, ounce, "NEUTRAL"
        portfolio_text, targets_text = "", ""

    try:
        sheet_alerts = sh.worksheet(config.SHEET_ALERTS_NAME)
        alert_rows = sheet_alerts.get_all_values()
        for idx, row in enumerate(alert_rows[1:], start=2):
            if len(row) >= 4 and str(row[3]).strip().upper() == "ON":
                t_price = float(str(row[1]).replace(",", ""))
                direction = str(row[2]).strip().upper()
                hit = (direction == "DOWN" and ounce <= t_price) or (direction == "UP" and ounce >= t_price)
                if hit:
                    plan_grams = float(str(row[4]).replace(",", "")) if (len(row) > 4 and str(row[4]).strip()) else 0.0
                    note = str(row[5]) if len(row) > 5 else ""
                    dir_ar = "هبوطاً (فرصة شراء 📉)" if direction == "DOWN" else "صعوداً (مستهدف بيع 📈)"

                    avg_impact_txt = ""
                    if direction == "DOWN" and plan_grams > 0 and curr_grams > 0 and curr_avg > 0:
                        new_avg = round(((curr_grams * curr_avg) + (plan_grams * buy_24k)) / (curr_grams + plan_grams), 3)
                        avg_impact_txt = f"\n• <b>تأثير شراء {plan_grams} جم:</b> ينخفض متوسطك من {curr_avg:.3f} إلى <b>{new_avg:.3f} د.ك</b>"

                    msg_target = (
                        f"🎯🚨 <b>تنبيه سعري: الذهب وصل إلى {t_price:,.2f}$ {dir_ar}!</b>\n\n"
                        f"• <b>الأونصة الفورية الآن:</b> {ounce:,.2f}$\n"
                        f"• <b>شراء جرام 24 (دار السبائك):</b> {buy_24k:.3f} د.ك\n"
                        f"• <b>بيع جرام 24:</b> {sell_24k:.3f} د.ك"
                        f"{avg_impact_txt}"
                        f"{(chr(10) + '• <b>ملاحظتك:</b> ' + note) if note else ''}"
                    )
                    send_all_channels(f"🎯 الذهب وصل {ounce}$ ({buy_24k} د.ك)", msg_target, is_urgent=True)
                    sheet_alerts.update_acell(f"D{idx}", "TRIGGERED")
    except Exception as e:
        print("Alerts sheet check:", e)

    diff_15m = round(ounce - last_15m, 2)
    diff_1h = round(ounce - last_1h, 2)

    now_kw_dt = datetime.now(config.KUWAIT_TZ)
    now_kw = now_kw_dt.strftime("%A, %Y-%m-%d %H:%M")
    hh, mm = now_kw_dt.hour, now_kw_dt.minute

    alert_header = ""
    if diff_15m >= 25.0:
        alert_header = f"⚡🚀 <b>إنذار صعود عنيف (15 دقيقة): الذهب قفز +{diff_15m}$ في ربع ساعة!</b>"
    elif diff_15m <= -25.0:
        alert_header = f"⚡🔻 <b>إنذار هبوط عنيف (15 دقيقة): الذهب هبط {diff_15m}$ في ربع ساعة!</b>"

    sma_12h = round(float(hist_1h["Close"].tail(12).mean()), 2)
    current_trend = "UP" if ounce > sma_12h else "DOWN"

    # 2. تجميع كل تحديثات الخلايا (C5, N5, K5, L5) في طلب كتابة واحد مع إعادة المحاولة
    updates = []
    if ounce > 0:
        updates.append({"range": "C5", "values": [[float(ounce)]]})
    updates.append({"range": "N5", "values": [[float(ounce)]]})

    if mm < 15:
        if not alert_header:
            if last_trend == "DOWN" and current_trend == "UP" and diff_1h >= 6.0:
                alert_header = "🔄📈 <b>تنبيه انقلاب صعودي: الذهب يرتد ويخترق المقاومة الساعية!</b>"
            elif last_trend == "UP" and current_trend == "DOWN" and diff_1h <= -6.0:
                alert_header = "🔄📉 <b>تنبيه انقلاب هبوطي: الذهب يكسر الدعم الساعي ويتجه للهبوط!</b>"
            elif diff_1h >= 12.0:
                alert_header = f"🚀 <b>قفزة صعودية ساعية: الذهب ارتفع +{diff_1h}$ خلال ساعة!</b>"
            elif diff_1h <= -12.0:
                alert_header = f"🔻 <b>هبوط ساعي سريع: الذهب تراجع {diff_1h}$ خلال ساعة!</b>"
        updates.append({"range": "K5", "values": [[float(ounce)]]})
        updates.append({"range": "L5", "values": [[current_trend]]})

    for attempt in range(3):
        try:
            sheet_dashboard.batch_update(updates)
            break

