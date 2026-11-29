import os
from pathlib import Path
import appdirs as ad

# ✅ إصلاح مشكلة yfinance على Streamlit Cloud
# إجبار المكتبة على استخدام مجلد قابل للكتابة لحفظ ملفات الكاش
CACHE_DIR = ".cache"
ad.user_cache_dir = lambda *args: CACHE_DIR
Path(CACHE_DIR).mkdir(exist_ok=True)
os.environ["YF_CACHE_DIR"] = CACHE_DIR

# الآن يمكنك استيراد باقي المكتبات
import re
import time
import streamlit as st
import services
import views

st.set_page_config(
    page_title="دار السبائك AI", page_icon="🪙", layout="centered",
    initial_sidebar_state="collapsed",
)

# ✅ تحديث الـ CSS ليتناسب مع الوضع الداكن الجديد
css_style = (
    "<style>"
    ".main { direction: rtl; text-align: right; }"
    ".sabaek-top { display: flex; justify-content: space-between; align-items: center; padding: 8px 4px 12px 4px; border-bottom: 1px solid #333333; margin-bottom: 10px; }"
    ".sabaek-logo { color: #E6C25A; font-size: 1.65rem; font-weight: 900; }"
    ".gold-ticker-box { background-color: #1C1C1E; border: 1px solid #2E2E32; border-radius: 14px; padding: 14px 16px; margin-bottom: 10px; direction: ltr; text-align: left; }"
    ".gold-ticker-title { color: #E6C25A; font-weight: 800; font-size: 1rem; display: flex; justify-content: space-between; }"
    ".gold-ticker-price { font-size: 1.45rem; font-weight: 800; margin-top: 6px; }"
    ".karats-grid { display: grid; grid-template-columns: repeat(4, 1fr); background-color: #1C1C1E; border: 1px solid #2E2E32; border-radius: 14px; padding: 12px 6px; margin-bottom: 14px; text-align: center; direction: rtl; }"
    ".karat-item { border-left: 1px solid #2E2E32; padding: 0 4px; }"
    ".karat-item:last-child { border-left: none; }"
    ".karat-name { color: #B0B0B0; font-size: 0.85rem; margin-bottom: 4px; }"
    ".karat-val { font-size: 1.02rem; font-weight: 800; }"
    ".price-up { color: #00E676; }"
    ".price-down { color: #FF3D00; }"
    ".price-same { color: #111111; background-color: #E0E0E0; padding: 1px 6px; border-radius: 6px; }"
    ".buy-price { color: #00E676; font-size: 0.9rem; }"
    ".sell-price { color: #FF3D00; font-size: 0.9rem; }"
    'div[role="radiogroup"] { direction: rtl; justify-content: center; background-color: #1C1C1E !important; padding: 8px; border-radius: 14px; border: 1px solid #333333; gap: 6px; }'
    'div[role="radiogroup"] label, div[role="radiogroup"] label * { color: #FFFFFF !important; font-weight: 700 !important; }'
    ".stButton>button { width: 100%; border-radius: 12px; height: 3.1em; font-weight: 800; }"
    "</style>"
)
st.markdown(css_style, unsafe_allow_html=True)

sheet_dashboard, sheet_log = services.init_sheets()

if st.query_params.get("cron") == "run":
    services.generate_and_send_report(sheet_dashboard, send_notifications=True)
    st.success("CRON_OK")
    st.stop()

APP_PIN = st.secrets.get("APP_PIN", "1234")
if "authenticated" not in st.session_state:
    st.session_state.authenticated = False

if not st.session_state.authenticated:
    st.markdown(
        '<div style="text-align:center; padding:20px;">'
        '<span class="sabaek-logo">🪙 دار السبائك AI</span></div>',
        unsafe_allow_html=True,
    )
    pin_input = st.text_input("أدخل الرقم السري للدخول", type="password", max_chars=8)
    if st.button("🔓 دخول المحفظة"):
        if pin_input == str(APP_PIN):
            st.session_state.authenticated = True
            st.rerun()
        else:
            st.error("❌ الرقم السري غير صحيح")
    st.stop()


@st.fragment(run_every=15)
def live_sabaek_karats():
    try:
        data = services.get_live_gold()
        ounce, chp = data["ounce"], data["chp"]
        buy_24k, sell_24k = data["buy_24k"], data["sell_24k"]
        k22, k21, k18 = data["k22"], data["k21"], data["k18"]
        k22_sell, k21_sell, k18_sell = data["k22_sell"], data["k21_sell"], data["k18_sell"]

        src_lbl = data.get("source", "AlSabaek Match")

        st.session_state["live_ounce"] = ounce
        st.session_state["live_buy_24k"] = buy_24k
        st.session_state["live_sell_24k"] = sell_24k

        prev_ounce = st.session_state.get("prev_tick_ounce", ounce)
        color_cls = "price-up" if ounce > prev_ounce else ("price-down" if ounce < prev_ounce else "price-same")
        arrow = "▲" if ounce > prev_ounce else ("▼" if ounce < prev_ounce else "•")
        st.session_state["prev_tick_ounce"] = ounce

        now_ts = time.time()
        last_sync = st.session_state.get("last_sheet_sync", 0)
        if ounce > 0 and (now_ts - last_sync) >= 300:
            try:
                sheet_dashboard.update_acell("C5", ounce)
                st.session_state["last_sheet_sync"] = now_ts
                services.get_live_gold.clear()
            except Exception:
                pass

        ticker_html = (
            f'<div class="sabaek-top"><span class="sabaek-logo">🪙 دار السبائك AI</span>'
            f'<span style="color:#B0B0B0; font-size:0.8rem;">{src_lbl} • 15ث ⏱️</span></div>'
            '<div class="gold-ticker-box">'
            f'<div class="gold-ticker-title"><span>🪙 GOLD SPOT (XAU/USD)</span>'
            f'<span style="color:#E6C25A;">د.ك</span></div>'
            f'<div class="gold-ticker-price"><span class="{color_cls}">{ounce:,.3f}</span>'
            f'<span style="font-size:0.9rem; color:#BDBDBD;"> USD </span>'
            f'<span class="{color_cls}" style="font-size:0.95rem;">{arrow} {chp:+.2f}%</span></div>'
            '</div>'
            '<div class="karats-grid">'
            f'<div class="karat-item"><div class="karat-name">عيار ٢٤</div>'
            f'<div class="karat-val buy-price">{buy_24k:.3f} د.ك</div>'
            f'<div class="karat-val sell-price">{sell_24k:.3f} د.ك</div></div>'
            f'<div class="karat-item"><div class="karat-name">عيار ٢٢</div>'
            f'<div class="karat-val buy-price">{k22:.3f} د.ك</div>'
            f'<div class="karat-val sell-price">{k22_sell:.3f} د.ك</div></div>'
            f'<div class="karat-item"><div class="karat-name">عيار ٢١</div>'
            f'<div class="karat-val buy-price">{k21:.3f} د.ك</div>'
            f'<div class="karat-val sell-price">{k21_sell:.3f} د.ك</div></div>'
            f'<div class="karat-item"><div class="karat-name">عيار ١٨</div>'
            f'<div class="karat-val buy-price">{k18:.3f} د.ك</div>'
            f'<div class="karat-val sell-price">{k18_sell:.3f} د.ك</div></div>'
            '</div>'
        )
        st.markdown(ticker_html, unsafe_allow_html=True)
    except Exception as e:
        st.error(f"خطأ في تحديث العيارات: {e}")


live_sabaek_karats()

ounce = st.session_state.get("live_ounce", 0.0)
buy_24k = st.session_state.get("live_buy_24k", 0.0)
sell_24k = st.session_state.get("live_sell_24k", 0.0)

# ✅ توحيد دوال التحويل: نستخدم _safe_float من views.py بدل تكرار الكود
_safe_float = views._safe_float

@st.cache_data(ttl=60)
def _get_portfolio_summary():
    try:
        # قراءة بيانات المحفظة من الصف 15 (الرصيد، القيمة السوقية، متوسط التكلفة)
        row = sheet_dashboard.get("A15:D15", value_render_option="UNFORMATTED_VALUE")
        vals = next(iter(row), []) if row else []
        padded = (list(vals) + ["0", "0", "0", "0"])[:4]
        gold_balance = padded[0]
        market_value_kwd = padded[1]
        avg_cost = padded[3]
        
        # ✅ قراءة الرصيد النقدي من الخانة B10 بناءً على الشيت الفعلي
        try:
            cash_val = sheet_dashboard.acell("B10", value_render_option="UNFORMATTED_VALUE").value
            cash_balance = cash_val if cash_val else "0"
        except Exception:
            cash_balance = "0"
            
        return str(gold_balance), str(market_value_kwd), str(avg_cost), str(cash_balance)
    except Exception:
        return "0", "0", "0", "0"


gold_balance_str, total_cost_str, avg_cost_str, cash_balance_str = _get_portfolio_summary()
curr_grams = _safe_float(gold_balance_str)
curr_total_cost = _safe_float(total_cost_str)
curr_avg = _safe_float(avg_cost_str)
curr_cash = _safe_float(cash_balance_str)

if curr_avg <= 0 and curr_grams > 0 and curr_total_cost > 0:
    curr_avg = round(curr_total_cost / curr_grams, 3)
    avg_cost_str = f"{curr_avg:.3f}"

if curr_grams > 0 and sell_24k > 0 and curr_avg > 0:
    net_pnl_kwd = round((sell_24k - curr_avg) * curr_grams, 3)
else:
    net_pnl_kwd = 0.0

# ✅ تمرير دالة مسح الكاش المحددة لـ views بدل مسح كل الكاش
def _refresh_portfolio_cache():
    _get_portfolio_summary.clear()

page = st.radio(
    "القائمة",
    ["🏠 الرئيسية والشموع", "🎯 مناطق الشراء", "🧮 الحاسبة والزكاة", "➕ صفقة", "📜 السجل"],
    horizontal=True, label_visibility="collapsed",
)
st.write("")

if page == "🏠 الرئيسية والشموع":
    # ✅ نمرر رصيد الكاش للدالة
    views.render_home_and_chart(gold_balance_str, total_cost_str, avg_cost_str, curr_cash, curr_avg, net_pnl_kwd)
elif page == "🎯 مناطق الشراء":
    views.render_buy_zones(sheet_dashboard, ounce, buy_24k, sell_24k, curr_avg, curr_grams)
elif page == "🧮 الحاسبة والزكاة":
    views.render_calculator_and_zakat(buy_24k, sell_24k, curr_grams, curr_avg)
elif page == "➕ صفقة":
    # ✅ نمرر الدالة هنا
    views.render_add_trade(sheet_log, refresh_callback=_refresh_portfolio_cache)
elif page == "📜 السجل":
    views.render_trade_log(sheet_log, refresh_callback=_refresh_portfolio_cache)
