import os
import pytz
import streamlit as st


def _get_secret(key, required=True):
    """
    يقرأ القيمة من st.secrets أولاً ثم من متغيرات البيئة، مع تنظيف آمن.
    يرفع استثناءً إذا كانت القيمة مطلوبة وغير موجودة.
    """
    try:
        val = st.secrets.get(key, None)
        if val is not None and str(val).strip():
            return str(val).strip()
    except Exception:
        pass
    val = os.environ.get(key, "")
    if not val and required:
        raise RuntimeError(
            f"❌ المفتاح '{key}' غير موجود في secrets أو متغيرات البيئة."
        )
    return str(val).strip()


# ================= إعدادات Google Sheets =================
SPREADSHEET_ID = "11s82rxEoX0TwGgzyp8LTYC2XeWJK9Jp3hk_KS14szuo"
SHEET_DASHBOARD_NAME = "لوحة التحليل العام"
SHEET_LOG_NAME = "سجل العمليات"
SHEET_ALERTS_NAME = "التنبيهات"

# ================= إعدادات التنبيهات (بدون قيم افتراضية مكشوفة) =================
CHAT_ID = _get_secret("CHAT_ID", required=False)
WHATSAPP_PHONE = _get_secret("WHATSAPP_PHONE", required=False)
WHATSAPP_APIKEY = _get_secret("WHATSAPP_APIKEY", required=False)
NTFY_TOPIC = _get_secret("NTFY_TOPIC", required=False)

KUWAIT_TZ = pytz.timezone("Asia/Kuwait")

# ================= روابط RSS حقيقية ومتعددة (احتياطية) =================
RSS_NEWS_URLS = [
    "https://feeds.a.dj.com/rss/RSSMarketsMain.xml",
    "https://www.investing.com/rss/news_285.rss",
    "https://feeds.bbci.co.uk/news/business/rss.xml",
    "https://finance.yahoo.com/news/rssindex",
]
RSS_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
    )
}

# ================= معادلات التسعير (دار السبائك - الكويت) =================
OUNCE_TO_GRAM = 31.1035
KUWAIT_FACTOR = 0.3145          # ✅ القيمة الموحدة
SELL_SPREAD_KWD = 0.295
ZAKAT_NISAB_GRAMS = 85.0
ZAKAT_RATE = 0.025


def compute_prices(ounce):
    """
    حساب أسعار البيع والشراء لجميع العيارات من سعر الأونصة.
    تُستخدم في services.py و cron_worker.py لضمان الاتساق.
    """
    if not ounce or ounce <= 0:
        return {
            "buy_24k": 0.0, "sell_24k": 0.0,
            "k22": 0.0, "k21": 0.0, "k18": 0.0,
            "k22_sell": 0.0, "k21_sell": 0.0, "k18_sell": 0.0,
        }
    gram_usd = ounce / OUNCE_TO_GRAM
    buy_24k = round(gram_usd * KUWAIT_FACTOR, 3)
    sell_24k = round(buy_24k - SELL_SPREAD_KWD, 3)

    return {
        "buy_24k": buy_24k,
        "sell_24k": sell_24k,
        "k22": round(buy_24k * (22 / 24), 3),
        "k21": round(buy_24k * (21 / 24), 3),
        "k18": round(buy_24k * (18 / 24), 3),
        "k22_sell": round(sell_24k * (22 / 24), 3),
        "k21_sell": round(sell_24k * (21 / 24), 3),
        "k18_sell": round(sell_24k * (18 / 24), 3),
    }


# ================= نماذج Gemini المتاحة (محدثة 2026) =================
GEMINI_MODELS = [
    "gemini-3.5-flash",
    "gemini-3.5-flash-lite",
    "gemini-3.6-flash",
    "gemini-3.8-flash",
]


def build_buy_zones_prompt(ounce, buy_24k, avg_cost, balance, tech_summary, news_text):
    return (
        "أنت كبير محللي أسواق الذهب ومستشار مالي في الكويت (تطبيق دار السبائك).\n"
        "بناءً على التحليل الفني لآخر 30 يوماً والأخبار الاقتصادية، اقترح لي أفضل 3 مستويات سعرية للشراء لتعزيز محفظتي وتخفيض متوسط تكلفتي.\n\n"
        f"- سعر الأونصة الفوري: {ounce}$ | سعر شراء جرام 24 في دار السبائك: {buy_24k} د.ك\n"
        f"- رصيدي الحالي: {balance} جرام | متوسط تكلفتي الحالي: {avg_cost} د.ك\n"
        f"- المؤشرات الفنية لآخر 30 يوماً: {tech_summary}\n"
        f"- أهم الأخبار الحية: {news_text}\n\n"
        "المطلوب (اكتب بالعربية وبشكل منظم ومختصر جداً):\n"
        "1. تقييم الاتجاه الفني الحالي (صاعد / هابط / عرضي) وهل السعر الحالي مناسب للدخول أم يُفضل الانتظار؟\n"
        "2. نقاط واضحة بـ أفضل 3 مناطق شراء مقترحة (بالدولار للأونصة وما يعادلها بالدينار الكويتي للجرام في دار السبائك):\n"
        "   - الدفعة الأولى (دعم قريب): السعر بالدولار + السعر بالكويتي + نسبة السيولة المقترحة.\n"
        "   - الدفعة الثانية (دعم متوسط): السعر بالدولار + السعر بالكويتي + نسبة السيولة المقترحة.\n"
        "   - الدفعة الثالثة (قاع قوي/قنص): السعر بالدولار + السعر بالكويتي + نسبة السيولة المقترحة.\n"
        "3. نصيحة لإدارة المخاطر بناءً على الأخبار القادمة."
    )


def build_report_prompt(now_kw, ounce, ch, chp, buy_24k, portfolio_text, targets_text, news_text):
    return (
        "أنت مستشاري المالي ومحلل أسواق الذهب في الكويت (تطبيق دار السبائك).\n"
        f"🗓️ اليوم والوقت الحالي بتوقيت الكويت: {now_kw}\n\n"
        "قواعد صارمة وحسابية:\n"
        "1. تنسيق الرسالة: اكتب التقرير بتنسيق HTML المتوافق مع تليجرام فقط. استخدم وسوم <b>العنوان</b> للخط العريض، ويُمنع تماماً استخدام النجوم ** أو علامات # أو أي رموز Markdown.\n"
        "2. قاعدة التقرير الأسبوعي: إذا كان اسم اليوم هو Sunday وكانت الساعة حوالي 18، اكتب <b>التقرير الأسبوعي الشامل لما قبل افتتاح البورصة</b>.\n"
        "3. اعتمد دائماً على الأرقام الفعلية لرصيدي ومتوسط تكلفتي الموجودة في (بيانات محفظتي). إذا كان متوسط تكلفتي أعلى من سعر السوق الحالي، فأنا في حالة خسارة دفترية ويُمنع تماماً اقتراح البيع.\n"
        "4. لدي سيولة نقدية مقسمة على 3 دفعات لخفض المتوسط، وأترقب استمرار الهبوط.\n"
        "5. بروتوكول الطوارئ: إذا تحركت الأونصة صعوداً أو هبوطاً بأكثر من 35$ (أو أكثر من 1.2%) خلال اليوم، ابدأ بـ:\n"
        "<b>⚠️🚨 إنذار طوارئ: حركة عنيفة في سوق الذهب الآن! 🚨⚠️</b>\n"
        "6. تنبيهات القنص الذكية: قارن سعر جرام 24 المحسوب "
        f"({buy_24k} د.ك) بـ (مستهدفات الشراء الديناميكية من ملفي). إذا كان أقل من أو يساوي أياً من المستهدفات، ابدأ بـ:\n"
        "<b>🎯🚨 تنبيه قنص ذكي: السعر وصل لمنطقة الشراء المستهدفة! 🚨🎯</b>\n\n"
        "اكتب التقرير بالعربية بشكل منظم ومختصر جداً كالتالي:\n"
        "<b>📉 تحليل السوق واتجاه الأسعار:</b>\n"
        "<b>📅 الأخبار المنتظرة ومواعيدها:</b>\n"
        "<b>🚨 قرار الشراء الآن (خطة السيولة):</b>\n"
        "<b>📊 أسعار اللحظة والمحفظة:</b>\n\n"
        f"• السعر الحي للأونصة ($): {ounce}\n"
        f"• التغير اليومي ($): {ch} | نسبة التغير (%): {chp}%\n"
        f"• بيانات محفظتي: {portfolio_text}\n"
        f"• مستهدفات الشراء الديناميكية من ملفي: {targets_text}\n"
        f"• الأخبار والتحليلات الحية: {news_text}\n"
    )
