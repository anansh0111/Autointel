import streamlit as st
import pandas as pd
import plotly.express as px
from api_client import is_authenticated, get
from theme import inject_global_styles, render_header, apply_plotly_theme, PALETTE

st.set_page_config(page_title="Manufacturing | AutoIntel Motors", page_icon="🏭", layout="wide")
inject_global_styles()

if not is_authenticated():
    st.warning("Please log in from the Home page.")
    st.stop()

render_header("Manufacturing & Quality Intelligence", "Factory efficiency, supplier scoring, and quality trends", icon="settings")

tab1, tab2, tab3 = st.tabs(["Factory Efficiency", "Supplier Scores", "Quality Trend"])

with tab1:
    factories = get("/api/manufacturing/factory-efficiency")
    if factories:
        df = pd.DataFrame(factories)
        col1, col2 = st.columns(2)
        with col1:
            fig = px.bar(df, x="factory_name", y="on_time_rate", color="on_time_rate",
                         color_continuous_scale=[PALETTE["danger"], PALETTE["warning"], PALETTE["success"]],
                         range_color=[0, 1])
            fig = apply_plotly_theme(fig, height=380)
            fig.update_layout(title="On-Time Rate by Factory", yaxis_tickformat=".0%")
            st.plotly_chart(fig, use_container_width=True)
        with col2:
            fig2 = px.bar(df, x="factory_name", y="avg_delay_days", color="avg_delay_days",
                          color_continuous_scale=[PALETTE["primary_light"], PALETTE["danger"]])
            fig2 = apply_plotly_theme(fig2, height=380)
            fig2.update_layout(title="Avg Delay Days by Factory")
            st.plotly_chart(fig2, use_container_width=True)
        st.dataframe(df, use_container_width=True)

with tab2:
    st.caption("Lower reliability score suppliers tend to cause more delay and defects — sorted worst-first.")
    suppliers = get("/api/manufacturing/supplier-scores")
    if suppliers:
        df = pd.DataFrame(suppliers)
        fig = px.scatter(
            df, x="reliability_score", y="avg_defects_caused", size="orders_supplied",
            color="avg_delay_caused", hover_name="supplier_name",
            color_continuous_scale=[PALETTE["success"], PALETTE["warning"], PALETTE["danger"]],
        )
        fig = apply_plotly_theme(fig, height=430)
        fig.update_layout(title="Supplier Risk Map: Reliability vs Defects Caused")
        st.plotly_chart(fig, use_container_width=True)
        st.dataframe(df, use_container_width=True)

with tab3:
    trend = get("/api/manufacturing/quality-trend")
    if trend:
        df = pd.DataFrame(trend)
        fig = px.line(df, x="month", y="pass_rate", markers=True, color_discrete_sequence=[PALETTE["success"]])
        fig = apply_plotly_theme(fig, height=340)
        fig.update_layout(yaxis_tickformat=".0%", title="Quality Pass Rate Over Time")
        st.plotly_chart(fig, use_container_width=True)

        fig2 = px.bar(df, x="month", y="avg_defects", color_discrete_sequence=[PALETTE["primary"]])
        fig2 = apply_plotly_theme(fig2, height=300)
        fig2.update_layout(title="Average Defects per Inspection")
        st.plotly_chart(fig2, use_container_width=True)
