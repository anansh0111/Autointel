import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from api_client import is_authenticated, get
from theme import inject_global_styles, render_header, apply_plotly_theme, PALETTE

st.set_page_config(page_title="Sales | AutoIntel Motors", page_icon="💰", layout="wide")
inject_global_styles()

if not is_authenticated():
    st.warning("Please log in from the Home page.")
    st.stop()

render_header("Sales Intelligence", "Revenue trends, regional performance, and demand forecasting", icon="currency-dollar")

tab1, tab2, tab3, tab4 = st.tabs(["Revenue Trend", "Regional & Dealer", "Model Popularity", "Forecast"])

with tab1:
    monthly = get("/api/sales/monthly-revenue", params={"months": 36})
    if monthly:
        df = pd.DataFrame(monthly)
        fig = px.bar(df, x="month", y="revenue", color_discrete_sequence=[PALETTE["primary"]])
        fig = apply_plotly_theme(fig, height=400)
        fig.update_layout(yaxis_title="Revenue ($)")
        st.plotly_chart(fig, use_container_width=True)

        fig2 = px.line(df, x="month", y="units", markers=True, color_discrete_sequence=[PALETTE["contrast_dark"]])
        fig2 = apply_plotly_theme(fig2, height=300)
        fig2.update_layout(yaxis_title="Units Sold", title="Monthly Units Sold")
        st.plotly_chart(fig2, use_container_width=True)

with tab2:
    col1, col2 = st.columns(2)
    with col1:
        st.markdown(f"<p style='font-weight:600; color:{PALETTE['ink']};'>Revenue by Region</p>", unsafe_allow_html=True)
        regional = get("/api/sales/by-region")
        if regional:
            df = pd.DataFrame(regional)
            fig = px.pie(df, names="region", values="revenue", hole=0.5,
                         color_discrete_sequence=[PALETTE["primary"], PALETTE["contrast"], PALETTE["success"],
                                                    PALETTE["warning"], PALETTE["primary_dark"]])
            fig = apply_plotly_theme(fig, height=350)
            st.plotly_chart(fig, use_container_width=True)
    with col2:
        st.markdown(f"<p style='font-weight:600; color:{PALETTE['ink']};'>Top Dealers by Revenue</p>", unsafe_allow_html=True)
        dealers = get("/api/sales/dealer-performance")
        if dealers:
            df = pd.DataFrame(dealers).sort_values("total_revenue", ascending=False).head(10)
            fig = px.bar(df, x="total_revenue", y="dealer_name", orientation="h", color="performance_tier",
                         color_discrete_map={"GOLD": PALETTE["primary"], "SILVER": PALETTE["contrast_dark"], "STANDARD": PALETTE["contrast"]})
            fig = apply_plotly_theme(fig, height=350)
            fig.update_layout(yaxis={"categoryorder": "total ascending"})
            st.plotly_chart(fig, use_container_width=True)

    st.markdown(f"<p style='font-weight:600; color:{PALETTE['ink']}; margin-top:0.5rem;'>Full Dealer Performance Table</p>", unsafe_allow_html=True)
    if dealers:
        st.dataframe(pd.DataFrame(dealers).sort_values("total_revenue", ascending=False), use_container_width=True)

with tab3:
    models = get("/api/sales/model-popularity")
    if models:
        df = pd.DataFrame(models)
        fig = px.treemap(df, path=["vehicle_type", "model_name"], values="units_sold",
                          color="total_revenue", color_continuous_scale=[PALETTE["primary_light"], PALETTE["primary_dark"]])
        fig = apply_plotly_theme(fig, height=500)
        st.plotly_chart(fig, use_container_width=True)
        st.dataframe(df.sort_values("units_sold", ascending=False), use_container_width=True)

with tab4:
    st.markdown(f"<p style='font-weight:600; color:{PALETTE['ink']};'>LightGBM Revenue Forecast</p>"
                f"<p style='font-size:13px; color:{PALETTE['ink_muted']};'>Walk-forward backtested time series model</p>",
                unsafe_allow_html=True)
    months_ahead = st.slider("Months ahead", 1, 6, 3)
    forecast_data = get("/api/sales/forecast", params={"months_ahead": months_ahead})

    if forecast_data:
        history = get("/api/sales/monthly-revenue", params={"months": 12})
        hist_df = pd.DataFrame(history)
        fc_df = pd.DataFrame(forecast_data["forecast"])

        fig = go.Figure()
        fig.add_trace(go.Scatter(x=hist_df["month"], y=hist_df["revenue"], mode="lines+markers",
                                  name="Actual", line=dict(color=PALETTE["contrast_dark"], width=3)))
        fig.add_trace(go.Scatter(x=fc_df["month"], y=fc_df["predicted_revenue"], mode="lines+markers",
                                  name="Forecast", line=dict(color=PALETTE["primary"], width=3, dash="dash")))
        fig.add_trace(go.Scatter(
            x=list(fc_df["month"]) + list(fc_df["month"])[::-1],
            y=list(fc_df["upper_bound"]) + list(fc_df["lower_bound"])[::-1],
            fill="toself", fillcolor="rgba(201,111,68,0.15)", line=dict(width=0),
            name="Confidence Interval", showlegend=True,
        ))
        fig = apply_plotly_theme(fig, height=450)
        fig.update_layout(yaxis_title="Revenue ($)")
        st.plotly_chart(fig, use_container_width=True)

        st.caption(f"Model backtest MAPE: {forecast_data['model_backtest_mape']*100:.1f}% "
                   f"(walk-forward validated) · based on history through {forecast_data['based_on_history_through']}")
        st.dataframe(fc_df, use_container_width=True)
