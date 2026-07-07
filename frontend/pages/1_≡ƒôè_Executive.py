import streamlit as st
import plotly.graph_objects as go
from api_client import is_authenticated, get
from theme import inject_global_styles, render_header, render_recommendation, apply_plotly_theme, PALETTE

st.set_page_config(page_title="Executive | AutoIntel Motors", page_icon="📊", layout="wide")
inject_global_styles()

if not is_authenticated():
    st.warning("Please log in from the Home page.")
    st.stop()

render_header("Executive Intelligence", "Company-wide KPIs and decision-support recommendations", icon="chart-bar")

kpi = get("/api/executive/kpi-summary")

c1, c2, c3 = st.columns(3)
c1.metric("Total Revenue", f"${kpi['total_revenue']:,.0f}")
c2.metric("Avg Sale Price", f"${kpi['avg_sale_price']:,.0f}")
c3.metric("Units Sold", f"{kpi['total_units_sold']:,}")

c4, c5, c6 = st.columns(3)
c4.metric("Active Production Orders", kpi["active_production_orders"])
c5.metric("Delayed Production Orders", kpi["delayed_production_orders"])
c6.metric("Quality Pass Rate", f"{kpi['quality_pass_rate']*100:.1f}%")

c7, c8 = st.columns(2)
c7.metric("Open Service Issues", f"{kpi['open_service_issues']:,}")
c8.metric("Total Service Cost", f"${kpi['total_service_cost']:,.0f}")

st.caption(f"Period: {kpi['period_start']} to {kpi['period_end']}")

st.markdown("<div style='height:1rem;'></div>", unsafe_allow_html=True)
st.markdown(f"""
<p style="font-size:15px; font-weight:600; color:{PALETTE['ink']}; margin:0 0 4px;">
    <i class="ti ti-bulb" style="color:{PALETTE['primary']};"></i>&nbsp; Business Recommendations
</p>
<p style="font-size:13px; color:{PALETTE['ink_muted']}; margin:0 0 12px;">
    Rule-based decision-support engine — surfaces the highest-impact issues across domains.
</p>
""", unsafe_allow_html=True)

recs = get("/api/executive/recommendations")["recommendations"]
for r in recs:
    render_recommendation(r["priority"], r["domain"], r["message"])

st.markdown("<div style='height:0.5rem;'></div>", unsafe_allow_html=True)
render_header("Revenue Trend", "Monthly revenue over the last 24 months", icon="trending-up")

monthly = get("/api/sales/monthly-revenue", params={"months": 24})
if monthly:
    months = [m["month"] for m in monthly]
    revenue = [m["revenue"] for m in monthly]
    fig = go.Figure(go.Scatter(
        x=months, y=revenue, mode="lines+markers",
        line=dict(color=PALETTE["primary"], width=3),
        marker=dict(size=6, color=PALETTE["primary"]),
        fill="tozeroy", fillcolor="rgba(201,111,68,0.08)",
    ))
    fig = apply_plotly_theme(fig, height=400)
    fig.update_layout(yaxis_title="Revenue ($)", xaxis_title="Month", margin=dict(l=20, r=20, t=10, b=20))
    st.plotly_chart(fig, use_container_width=True)
