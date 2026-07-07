import streamlit as st
import pandas as pd
import plotly.express as px
from api_client import is_authenticated, get
from theme import inject_global_styles, render_header, apply_plotly_theme, PALETTE, RISK_COLORS

st.set_page_config(page_title="Maintenance Risk | AutoIntel Motors", page_icon="🔧", layout="wide")
inject_global_styles()

if not is_authenticated():
    st.warning("Please log in from the Home page.")
    st.stop()

render_header("Predictive Maintenance", "LightGBM classifier predicting service needs 30 days out", icon="tool")

top_n = st.slider("Number of highest-risk vehicles to show", 10, 200, 50)
risk_data = get("/api/maintenance/risk-scores", params={"top_n": top_n})

if risk_data:
    df = pd.DataFrame(risk_data)

    c1, c2, c3 = st.columns(3)
    c1.metric("High Risk Vehicles Shown", int((df["risk_band"] == "HIGH").sum()))
    c2.metric("Avg Risk Score", f"{df['risk_score'].mean()*100:.1f}%")
    c3.metric("Avg Mileage (this cohort)", f"{df['mileage'].mean():,.0f} km")

    col1, col2 = st.columns([2, 1])
    with col1:
        fig = px.bar(
            df.head(25), x="risk_score", y="vin", orientation="h", color="risk_band",
            color_discrete_map=RISK_COLORS,
            hover_data=["model_name", "mileage", "age_days", "past_service_count"],
        )
        fig = apply_plotly_theme(fig, height=650)
        fig.update_layout(yaxis={"categoryorder": "total ascending"}, title="Top 25 Highest-Risk Vehicles")
        st.plotly_chart(fig, use_container_width=True)
    with col2:
        band_counts = df["risk_band"].value_counts().reset_index()
        band_counts.columns = ["risk_band", "count"]
        fig2 = px.pie(band_counts, names="risk_band", values="count",
                      color="risk_band", color_discrete_map=RISK_COLORS, hole=0.5)
        fig2 = apply_plotly_theme(fig2, height=300)
        fig2.update_layout(title="Risk Band Distribution")
        st.plotly_chart(fig2, use_container_width=True)

        st.markdown(f"<p style='font-weight:600; color:{PALETTE['ink']};'>Explainable AI — SHAP Feature Importance</p>",
                    unsafe_allow_html=True)
        importance = get("/api/maintenance/feature-importance")
        if importance:
            imp_df = pd.DataFrame(importance).head(6)
            fig3 = px.bar(imp_df, x="mean_abs_shap", y="feature", orientation="h",
                          color_discrete_sequence=[PALETTE["primary"]])
            fig3 = apply_plotly_theme(fig3, height=300)
            fig3.update_layout(yaxis={"categoryorder": "total ascending"}, title="What drives risk predictions")
            st.plotly_chart(fig3, use_container_width=True)

    st.markdown(f"<p style='font-size:13px; color:{PALETTE['ink_muted']}; margin-top:0.5rem;'>Full Risk-Ranked Fleet Table</p>",
                unsafe_allow_html=True)
    st.dataframe(df, use_container_width=True)
