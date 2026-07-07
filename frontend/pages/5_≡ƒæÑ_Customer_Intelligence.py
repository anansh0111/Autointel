import streamlit as st
import pandas as pd
import plotly.express as px
from api_client import is_authenticated, get
from theme import inject_global_styles, render_header, apply_plotly_theme, PALETTE, RISK_COLORS

st.set_page_config(page_title="Customer Intelligence | AutoIntel Motors", page_icon="👥", layout="wide")
inject_global_styles()

if not is_authenticated():
    st.warning("Please log in from the Home page.")
    st.stop()

render_header("Customer Intelligence", "LightGBM classifier predicting repeat-purchase churn risk", icon="users")

tab1, tab2 = st.tabs(["Churn Risk", "Segments & Loyalty"])

with tab1:
    top_n = st.slider("Number of highest-risk customers to show", 10, 300, 50)
    risk_data = get("/api/customers/churn-risk", params={"top_n": top_n})

    if risk_data:
        df = pd.DataFrame(risk_data)

        c1, c2, c3 = st.columns(3)
        c1.metric("High Risk Customers Shown", int((df["risk_band"] == "HIGH").sum()))
        c2.metric("Avg Churn Risk Score", f"{df['churn_risk_score'].mean()*100:.1f}%")
        c3.metric("Avg Batch Defect Rate (this cohort)", f"{df['batch_defect_rate'].mean():.2f}")

        col1, col2 = st.columns([2, 1])
        with col1:
            fig = px.bar(
                df.head(25), x="churn_risk_score", y="customer_name", orientation="h", color="risk_band",
                color_discrete_map=RISK_COLORS,
                hover_data=["segment", "region", "batch_defect_rate"],
            )
            fig = apply_plotly_theme(fig, height=650)
            fig.update_layout(yaxis={"categoryorder": "total ascending"}, title="Top 25 Highest-Risk Customers")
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
            importance = get("/api/customers/churn-feature-importance")
            if importance:
                imp_df = pd.DataFrame(importance).head(6)
                fig3 = px.bar(imp_df, x="mean_abs_shap", y="feature", orientation="h",
                              color_discrete_sequence=[PALETTE["primary"]])
                fig3 = apply_plotly_theme(fig3, height=300)
                fig3.update_layout(yaxis={"categoryorder": "total ascending"}, title="What drives churn predictions")
                st.plotly_chart(fig3, use_container_width=True)

        st.caption(
            "Model note: customers are only scored once their first purchase is at least 90 days old "
            "(so early-ownership features are fully observed). Customers who already bought a second "
            "vehicle are excluded — they're retained, not at risk."
        )

        st.markdown(f"<p style='font-size:13px; color:{PALETTE['ink_muted']}; margin-top:0.5rem;'>Full Risk-Ranked Customer Table</p>",
                    unsafe_allow_html=True)
        st.dataframe(df, use_container_width=True)

with tab2:
    col1, col2 = st.columns(2)
    with col1:
        st.markdown(f"<p style='font-weight:600; color:{PALETTE['ink']};'>Customer Segments</p>", unsafe_allow_html=True)
        segments = get("/api/customers/segments")
        if segments:
            df = pd.DataFrame(segments)
            fig = px.pie(df, names="segment", values="customer_count", hole=0.5,
                         color_discrete_sequence=[PALETTE["primary"], PALETTE["contrast"], PALETTE["success"], PALETTE["warning"]])
            fig = apply_plotly_theme(fig, height=400)
            st.plotly_chart(fig, use_container_width=True)

    with col2:
        st.markdown(f"<p style='font-weight:600; color:{PALETTE['ink']};'>Repeat Purchase Rate by Segment</p>", unsafe_allow_html=True)
        repeat = get("/api/customers/repeat-purchase-rate")
        if repeat:
            df = pd.DataFrame(repeat)
            fig = px.bar(df, x="segment", y="repeat_rate", color="repeat_rate",
                         color_continuous_scale=[PALETTE["primary_light"], PALETTE["success"]])
            fig = apply_plotly_theme(fig, height=400)
            fig.update_layout(yaxis_tickformat=".0%")
            st.plotly_chart(fig, use_container_width=True)
            st.dataframe(df, use_container_width=True)
