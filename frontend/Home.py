import streamlit as st
from api_client import login, is_authenticated, logout, get
from theme import inject_global_styles, render_header, PALETTE

st.set_page_config(page_title="AutoIntel Motors", page_icon="🚗", layout="wide")
inject_global_styles()

if not is_authenticated():
    st.markdown(f"""
    <div style="display:flex; align-items:center; gap:14px; margin-bottom:0.5rem; animation: fadeSlideIn 0.5s ease-out;">
        <div style="width:52px; height:52px; border-radius:14px; background:{PALETTE['primary_light']};
                    display:flex; align-items:center; justify-content:center;">
            <i class="ti ti-car" style="font-size:26px; color:{PALETTE['primary_dark']};"></i>
        </div>
        <div>
            <p style="font-size:28px; font-weight:700; color:{PALETTE['ink']}; margin:0;">AutoIntel Motors</p>
            <p style="font-size:14px; color:{PALETTE['ink_muted']}; margin:0;">
                Digital Twin Analytics Platform — Sales · Manufacturing · Quality · Supply Chain · Predictive Maintenance
            </p>
        </div>
    </div>
    <div style="height:1px; background:#E8E4DD; margin:1rem 0 1.5rem;"></div>
    """, unsafe_allow_html=True)

    col1, col2 = st.columns([1, 1.3], gap="large")
    with col1:
        st.markdown(f"""
        <p style="font-size:16px; font-weight:600; color:{PALETTE['ink']}; margin-bottom:0.75rem;">Sign in</p>
        """, unsafe_allow_html=True)
        with st.form("login_form"):
            username = st.text_input("Username", value="executive")
            password = st.text_input("Password", type="password", value="exec12345")
            submitted = st.form_submit_button("Log in", use_container_width=True)
            if submitted:
                if login(username, password):
                    st.success("Logged in.")
                    st.rerun()
                else:
                    st.error("Invalid credentials.")

        st.markdown(f"""
        <div class="aim-card" style="margin-top:0.5rem;">
            <p style="font-size:13px; font-weight:600; color:{PALETTE['ink']}; margin:0 0 8px;">
                <i class="ti ti-key" style="color:{PALETTE['primary']};"></i>&nbsp; Demo accounts
            </p>
            <p style="font-size:13px; color:{PALETTE['ink_muted']}; margin:0 0 4px;">
                <code>executive</code> / <code>exec12345</code>
            </p>
            <p style="font-size:13px; color:{PALETTE['ink_muted']}; margin:0;">
                <code>analyst</code> / <code>analyst12345</code>
            </p>
        </div>
        """, unsafe_allow_html=True)

    with col2:
        st.markdown(f"""
        <div class="aim-card" style="height:100%;">
            <p style="font-size:15px; font-weight:600; color:{PALETTE['ink']}; margin:0 0 10px;">About this platform</p>
            <p style="font-size:14px; color:{PALETTE['ink_muted']}; line-height:1.6; margin:0 0 12px;">
                AutoIntel Motors is a fictional automotive manufacturer used to demonstrate an
                end-to-end enterprise analytics platform: a normalized relational schema, a FastAPI
                backend with JWT auth, three production-trained ML models (sales forecasting,
                predictive maintenance, and customer churn — all with SHAP explainability), and this
                Streamlit dashboard layer.
            </p>
            <p style="font-size:14px; color:{PALETTE['ink_muted']}; line-height:1.6; margin:0;">
                Log in to explore Executive KPIs, Sales Intelligence, Manufacturing & Quality
                analytics, ML-driven Maintenance Risk scoring, and Customer Churn Intelligence.
            </p>
        </div>
        """, unsafe_allow_html=True)

else:
    render_header("AutoIntel Motors", f"Logged in as {st.session_state['username']} ({st.session_state['role']})")

    with st.sidebar:
        st.markdown(f"""
        <div style="padding:0.5rem 0 1rem;">
            <p style="font-size:13px; color:#D8CFC6; margin:0;">Signed in as</p>
            <p style="font-size:14px; font-weight:600; color:white; margin:0;">{st.session_state['username']}</p>
        </div>
        """, unsafe_allow_html=True)
        if st.button("Log out", use_container_width=True):
            logout()
            st.rerun()

    kpi = get("/api/executive/kpi-summary")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Total Revenue", f"${kpi['total_revenue']:,.0f}")
    c2.metric("Units Sold", f"{kpi['total_units_sold']:,}")
    c3.metric("Quality Pass Rate", f"{kpi['quality_pass_rate']*100:.1f}%")
    c4.metric("Open Service Issues", f"{kpi['open_service_issues']:,}")

    st.markdown("<div style='height:0.75rem;'></div>", unsafe_allow_html=True)

    st.markdown(f"""
    <p style="font-size:14px; font-weight:600; color:{PALETTE['ink']}; margin:0 0 10px;">
        Navigate using the sidebar
    </p>
    """, unsafe_allow_html=True)

    nav_items = [
        ("chart-bar", "Executive", "KPIs, business recommendations"),
        ("currency-dollar", "Sales Intelligence", "Revenue trends, regions, dealers, forecast"),
        ("settings", "Manufacturing & Quality", "Factory efficiency, supplier scoring, quality trends"),
        ("tool", "Maintenance Risk", "ML-driven fleet risk scoring with SHAP explainability"),
        ("users", "Customer Intelligence", "ML-driven churn risk scoring, segments, loyalty"),
    ]
    cols = st.columns(len(nav_items))
    for col, (icon, title, desc) in zip(cols, nav_items):
        with col:
            st.markdown(f"""
            <div class="aim-card" style="height:150px;">
                <i class="ti ti-{icon}" style="font-size:20px; color:{PALETTE['primary']};"></i>
                <p style="font-size:13px; font-weight:600; color:{PALETTE['ink']}; margin:8px 0 4px;">{title}</p>
                <p style="font-size:12px; color:{PALETTE['ink_muted']}; margin:0; line-height:1.4;">{desc}</p>
            </div>
            """, unsafe_allow_html=True)
