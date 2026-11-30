import os
import pytz
import streamlit as st

def _get_secret(key, required=True):
    try:
        val = st.secrets.get(key, None)
        if val is not None and str(val).strip():
            return str(val).strip()
    except Exception:
        pass
    val = os.environ.get(key, "")
    if not val and required:
        raise RuntimeError(f"❌ المفتاح '{key}' غير موجود في secrets أو متغيرات البيئة.")
    return str(val).strip()

# ================= إعدادات Google Sheets =================
SPREADSHEET_ID = "11s82rxEoX0TwGgzyp8LTYC2XeWJK9Jp3hk_KS14szuo"
SHEET_DASHBOARD_NAME = "لوحة التحليل العام"
SHEET_LOG_NAME = "سجل العمليات"
SHEET_ALERTS_NAME = "التنبيهات"

# ================= إعدادات التنبيهات =================
CHAT_ID = _get_secret("CHAT_ID", required=False)
WHATSAPP_PHONE = _get_secret("WHATSAPP_PHONE", required=False)
WHATSAPP_APIKEY = _get_secret("WHATSAPP_APIKEY", required=False)
NTFY_TOPIC = _get_secret("NTFY_TOPIC", required=False)

KUWAIT_TZ = pytz.timezone("Asia/Kuwait")

# ================= روابط RSS =================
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

# ================= معادلات التسعير =================
OUNCE_TO_GRAM = 31.1035
KUWAIT_FACTOR = 0.3145
SELL_SPREAD_KWD = 0.295
ZAKAT_NISAB_GRAMS = 85.0
ZAKAT_RATE = 0.025

def compute_prices(ounce):
    if not ounce or ounce <= 0:
        return {
            "buy_24k": 0.0, "sell_24k": 0.0, "k22": 0.0, "k21": 0.0, "k18": 0.0,
            "k22_sell": 0.0, "k21_sell": 0.0, "k18_sell": 0.0,
        }
    gram_usd = ounce / OUNCE_TO_GRAM
    buy_24k = round(gram_usd * KUWAIT_FACTOR, 3)
    sell_24k = round(buy_24k - SELL_SPREAD_KWD, 3)

    return {
        "buy_24k": buy_24k, "sell_24k": sell_24k,
        "k22": round(buy_24k * (22 / 24), 3),
        "k21": round(buy_24k * (21 / 24), 3),
        "k18": round(buy_24k * (18 / 24), 3),
        "k22_sell": round(sell_24k * (22 / 24), 3),
        "k21_sell": round(sell_24k * (21 / 24), 3),
        "k18_sell": round(sell_24k * (18 / 24), 3),
    }

# ================= نماذج Gemini =================
GEMINI_MODELS = [
    "gemini-3.5-flash",
    "gemini-3.6-flash",
    "gemini-2.0-flash",
]

def build_buy_zones_prompt(ounce, buy_24k, avg_cost, balance, tech_summary, news_text):
    return (
        "أنت كبير محللي أسواق الذهب ومستشار استثماري في الكويت (تطبيق دار السبائك).\n"
        "بناءً على التحليل الفني والأخبار، اقترح خطة شراء احترافية لتعزيز محفظتي.\n\n"
        f"- سعر الأونصة الفوري: {ounce}$ | شراء جرام 24: {buy_24k} د.ك\n"
        f"- رصيدي: {balance} جم | متوسط تكلفتي: {avg_cost} د.ك\n"
        f"- المؤشرات الفنية: {tech_summary}\n"
        f"- أخبار السوق: {news_text}\n\n"
        "المطلوب (بالعربية، وباستخدام تنسيق HTML: <b> و <blockquote>):\n"
        "1. <b>تقييم الاتجاه:</b> (صاعد / هابط / عرضي) وهل ندخل الآن أم ننتظر؟\n"
        "2. <b>خطة الشراء (3 مناطق):</b>\n"
        "   - <blockquote>المنطقة الأولى (دعم قريب): السعر بالدولار + بالدينار + نسبة السيولة</blockquote>\n"
        "   - <blockquote>المنطقة الثانية (دعم متوسط): السعر بالدولار + بالدينار + نسبة السيولة</blockquote>\n"
        "   - <blockquote>المنطقة الثالثة (قنص قوي): السعر بالدولار + بالدينار + نسبة السيولة</blockquote>\n"
        "3. <b>إدارة المخاطر:</b> (نصيحة بناءً على الأخبار وتحركات السوق)."
    )

def build_report_prompt(now_kw, ounce, ch, chp, buy_24k, portfolio_text, targets_text, news_text):
    is_sunday = "Sunday" in now_kw
    weekly_rule = ""
    if is_sunday:
        weekly_rule = (
            "⚠️ تنبيه هام: اليوم هو الأحد. يُرجى كتابة <b>التقرير الأسبوعي الشامل لما قبل افتتاح البورصة</b>.\n"
            "اجعل التقرير أطول وأكثر تفصيلاً، وقم بتحليل أداء المحفظة طوال الأسبوع الماضي، واستعرض المؤشرات الفنية الكبرى، "
            "وقدم خطة استثمارية دقيقة للأسبوع القادم.\n\n"
        )
    else:
        weekly_rule = "اكتب تقريراً يومياً موجزاً ومهنياً.\n\n"

    return (
        "أنت مستشاري المالي وكبير محللي أسواق الذهب في الكويت (تطبيق دار السبائك).\n"
        f"🗓️ اليوم والوقت الحالي بتوقيت الكويت: {now_kw}\n\n"
        f"{weekly_rule}"
        "قواعد صارمة لتنسيق الرسالة (HTML فقط):\n"
        "1. استخدم وسوم <b> للخط العريض، و <blockquote> للاقتباسات (لإبراز التنبيهات والقرارات المهمة).\n"
        "2. يُمنع تماماً استخدام النجوم ** أو علامات # أو أي رموز Markdown.\n"
        "3. إذا تحركت الأونصة بأكثر من 35$ (أو 1.2%) خلال اليوم، ابدأ التقرير فوراً بـ:\n"
        "<blockquote><b>⚠️🚨 إنذار طوارئ: حركة عنيفة في سوق الذهب الآن! 🚨⚠️</b></blockquote>\n"
        "4. إذا كان سعر شراء جرام 24 المحسوب أقل من أو يساوي مستهدفات الشراء في ملفي، ابدأ بـ:\n"
        "<blockquote><b>🎯🚨 تنبيه قنص ذكي: السعر وصل لمنطقة الشراء المستهدفة! 🚨🎯</b></blockquote>\n"
        "5. اعتمد دائماً على الأرقام الفعلية لرصيدي ومتوسط تكلفتي. إذا كنت في خسارة دفترية، يُمنع اقتراح البيع.\n"
        "6. قم بتحليل نسبة التركز (إذا كان الذهب يشكل أكثر من 80% من محفظتي، أضف نصيحة احترافية لإدارة المخاطر وتنويع الأصول).\n\n"
        "المطلوب كتابة التقرير بالعربية بأسلوب احترافي (مثل مستشاري الثروات الخاصة)، وبتنسيق HTML كالتالي:\n\n"
        "<b>📊 الخلاصة التنفيذية:</b>\n"
        "(سطر أو سطرين يلخصان حالة السوق والقرار الفوري).\n\n"
        "<b>📉 تحليل السوق واتجاه الأسعار:</b>\n"
        "(تحليل فني وأساسي موجز).\n\n"
        "<b>📅 الأخبار المنتظرة وتأثيرها:</b>\n"
        "(مواعيد الأحداث الاقتصادية الهامة).\n\n"
        "<b>🚨 قرار الشراء / البيع (خطة السيولة):</b>\n"
        "<blockquote>(اكتب قرارك بوضوح هنا: هل نشتري، نبيع، أم ننتظر؟ وما هي خطة الدفعات الثلاث؟)</blockquote>\n\n"
        "<b>💼 تفاصيل المحفظة والأسعار:</b>\n"
        "• الأونصة الفورية: {ounce}$ (التغير: {ch:+}$ | {chp}%)\n"
        "• سعر الشراء (24): {buy_24k} د.ك\n"
        "(قم بتنسيق بيانات المحفظة التالية بذكاء وجمالية لتظهر كجدول أو نقاط واضحة):\n"
        f"{portfolio_text}\n"
        f"• مستهدفاتي: {targets_text}\n\n"
        f"📰 <b>أهم العناوين الحية:</b>\n{news_text}\n"
    )
