# ... (باقي الكود في الأعلى كما هو) ...

@st.cache_data(ttl=60)
def _get_portfolio_summary():
    try:
        # نقرأ من A15 إلى E15 (نفترض أن E15 مخصصة للسيولة النقدية)
        row = sheet_dashboard.get("A15:E15", value_render_option="UNFORMATTED_VALUE")
    except Exception:
        return "0", "0", "0", "0"
    vals = next(iter(row), []) if row else []
    padded = (list(vals) + ["0", "0", "0", "0", "0"])[:5]
    gold_balance = padded[0]
    market_value_kwd = padded[1]
    avg_cost = padded[3]
    cash_balance = padded[4]  # ✅ رصيد الكاش
    return str(gold_balance), str(market_value_kwd), str(avg_cost), str(cash_balance)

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

# ... (باقي الكود كما هو) ...

if page == "🏠 الرئيسية والشموع":
    # ✅ نمرر رصيد الكاش للدالة
    views.render_home_and_chart(gold_balance_str, total_cost_str, avg_cost_str, curr_cash, curr_avg, net_pnl_kwd)
# ... (باقي الكود كما هو) ...
