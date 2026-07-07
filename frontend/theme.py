"""
Shared visual design system for the AutoIntel Motors dashboard.

Palette (warm/editorial, not corporate-blue):
  primary        #C96F44   terracotta      -- accents, active states, primary buttons
  primary_light  #F3DED6   blush           -- soft fills, hover backgrounds
  ink            #3A3835   warm charcoal   -- body text
  contrast       #B9C0C4   cool slate gray -- muted UI, secondary borders
  surface_bg     #F5F3EF   warm off-white  -- page background
  surface_card   #FFFFFF   white           -- card backgrounds

Semantic colors are muted variants that harmonize with terracotta rather than
clashing primary red/green/amber, so risk bands don't look like a different app.

Streamlit reruns the whole script on every interaction, so true page-transition
animation isn't possible (that needs a persistent DOM, which is a React-app
thing, not a Streamlit thing) — but component-level entrance animation on each
render, hover micro-interactions, and animated chart transitions all work well
and are what's applied here.
"""
import streamlit as st

PALETTE = {
    "primary": "#C96F44",
    "primary_light": "#F3DED6",
    "primary_dark": "#A85834",
    "ink": "#3A3835",
    "ink_muted": "#6B6763",
    "contrast": "#B9C0C4",
    "contrast_dark": "#8B9296",
    "surface_bg": "#F5F3EF",
    "surface_card": "#FFFFFF",
    "success": "#7A9B6E",
    "success_bg": "#E7EEE3",
    "warning": "#C99A44",
    "warning_bg": "#F3E9D6",
    "danger": "#B85C3E",
    "danger_bg": "#F3DED9",
}

# Plotly template matching the palette — used by every chart instead of "plotly_dark"
PLOTLY_TEMPLATE = {
    "layout": {
        "paper_bgcolor": "rgba(0,0,0,0)",
        "plot_bgcolor": "rgba(0,0,0,0)",
        "font": {"color": PALETTE["ink"], "family": "sans-serif"},
        "colorway": [
            PALETTE["primary"], PALETTE["contrast_dark"], PALETTE["success"],
            PALETTE["warning"], PALETTE["danger"], PALETTE["primary_dark"],
        ],
        "xaxis": {"gridcolor": "#E8E4DD", "linecolor": "#D8D3CA", "zerolinecolor": "#D8D3CA"},
        "yaxis": {"gridcolor": "#E8E4DD", "linecolor": "#D8D3CA", "zerolinecolor": "#D8D3CA"},
        "transition": {"duration": 400, "easing": "cubic-in-out"},
    }
}

RISK_COLORS = {"HIGH": PALETTE["danger"], "MEDIUM": PALETTE["warning"], "LOW": PALETTE["success"]}


def inject_global_styles():
    """Call once per page, near the top, before any other st.* calls that render content."""
    st.markdown(f"""
    <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/tabler-icons/2.44.0/tabler-icons.min.css">
    <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');

        html, body, [class*="css"] {{
            font-family: 'Inter', sans-serif;
        }}

        .stApp {{
            background-color: {PALETTE["surface_bg"]};
        }}

        /* Sidebar */
        section[data-testid="stSidebar"] {{
            background-color: {PALETTE["ink"]};
        }}
        section[data-testid="stSidebar"] * {{
            color: #F0EDE8 !important;
        }}
        section[data-testid="stSidebar"] a {{
            border-radius: 8px;
            transition: background-color 0.2s ease, transform 0.15s ease;
        }}
        section[data-testid="stSidebar"] a:hover {{
            background-color: rgba(201,111,68,0.25) !important;
            transform: translateX(2px);
        }}
        section[data-testid="stSidebar"] [aria-current="page"] {{
            background-color: {PALETTE["primary"]} !important;
            border-radius: 8px;
        }}

        /* Page entrance animation — replays on every rerun, gives a "loaded" feel */
        section.main > div.block-container {{
            animation: fadeSlideIn 0.45s ease-out;
        }}
        @keyframes fadeSlideIn {{
            from {{ opacity: 0; transform: translateY(8px); }}
            to   {{ opacity: 1; transform: translateY(0); }}
        }}

        /* Native metric widgets */
        div[data-testid="stMetric"] {{
            background-color: {PALETTE["surface_card"]};
            border: 1px solid #E8E4DD;
            border-radius: 12px;
            padding: 1rem 1.1rem;
            transition: transform 0.2s ease, box-shadow 0.2s ease;
        }}
        div[data-testid="stMetric"]:hover {{
            transform: translateY(-2px);
            box-shadow: 0 6px 16px rgba(58,56,53,0.08);
        }}
        div[data-testid="stMetricLabel"] {{ color: {PALETTE["ink_muted"]} !important; }}
        div[data-testid="stMetricValue"] {{ color: {PALETTE["ink"]} !important; }}

        /* Buttons */
        .stButton button, .stFormSubmitButton button {{
            background-color: {PALETTE["primary"]};
            color: white;
            border: none;
            border-radius: 8px;
            transition: background-color 0.2s ease, transform 0.15s ease;
        }}
        .stButton button:hover, .stFormSubmitButton button:hover {{
            background-color: {PALETTE["primary_dark"]};
            transform: translateY(-1px);
        }}
        .stButton button:active, .stFormSubmitButton button:active {{
            transform: translateY(0);
        }}

        /* Tabs */
        .stTabs [data-baseweb="tab"] {{
            transition: color 0.2s ease;
        }}
        .stTabs [aria-selected="true"] {{
            color: {PALETTE["primary"]} !important;
        }}
        .stTabs [data-baseweb="tab-highlight"] {{
            background-color: {PALETTE["primary"]} !important;
        }}

        /* Sliders */
        div[data-testid="stSlider"] [role="slider"] {{
            background-color: {PALETTE["primary"]} !important;
        }}

        /* Dataframes */
        div[data-testid="stDataFrame"] {{
            border-radius: 10px;
            overflow: hidden;
        }}

        /* Custom card component (used by render_card / render_recommendation) */
        .aim-card {{
            background-color: {PALETTE["surface_card"]};
            border: 1px solid #E8E4DD;
            border-radius: 12px;
            padding: 1rem 1.25rem;
            margin-bottom: 0.75rem;
            transition: transform 0.2s ease, box-shadow 0.2s ease;
            animation: fadeSlideIn 0.5s ease-out;
        }}
        .aim-card:hover {{
            transform: translateY(-2px);
            box-shadow: 0 6px 16px rgba(58,56,53,0.08);
        }}
        .aim-pill {{
            display: inline-flex;
            align-items: center;
            gap: 6px;
            font-size: 12px;
            font-weight: 600;
            padding: 3px 10px;
            border-radius: 999px;
        }}
    </style>
    """, unsafe_allow_html=True)


def render_header(title: str, subtitle: str, icon: str = "car"):
    st.markdown(f"""
    <div style="display:flex; align-items:center; gap:12px; margin-bottom:0.25rem; animation: fadeSlideIn 0.4s ease-out;">
        <div style="width:40px; height:40px; border-radius:10px; background:{PALETTE['primary_light']};
                    display:flex; align-items:center; justify-content:center;">
            <i class="ti ti-{icon}" style="font-size:20px; color:{PALETTE['primary_dark']};"></i>
        </div>
        <div>
            <p style="font-size:20px; font-weight:600; color:{PALETTE['ink']}; margin:0;">{title}</p>
            <p style="font-size:13px; color:{PALETTE['ink_muted']}; margin:0;">{subtitle}</p>
        </div>
    </div>
    <div style="height:1px; background:#E8E4DD; margin:0.75rem 0 1.25rem;"></div>
    """, unsafe_allow_html=True)


def render_recommendation(priority: str, domain: str, message: str):
    band = {"HIGH": "danger", "MEDIUM": "warning", "LOW": "success"}.get(priority, "success")
    icon = {"HIGH": "alert-triangle", "MEDIUM": "alert-circle", "LOW": "circle-check"}.get(priority, "circle-check")
    color = PALETTE[band]
    bg = PALETTE[f"{band}_bg"]
    st.markdown(f"""
    <div class="aim-card">
        <div style="display:flex; align-items:center; gap:8px; margin-bottom:8px;">
            <span class="aim-pill" style="background:{bg}; color:{color};">
                <i class="ti ti-{icon}" style="font-size:14px;"></i>{priority}
            </span>
            <span style="font-size:13px; font-weight:600; color:{PALETTE['ink_muted']};">{domain}</span>
        </div>
        <p style="font-size:14px; color:{PALETTE['ink']}; margin:0; line-height:1.5;">{message}</p>
    </div>
    """, unsafe_allow_html=True)


def apply_plotly_theme(fig, height: int = 400):
    """Apply the shared palette/template to a Plotly figure and enable smooth transitions."""
    fig.update_layout(**PLOTLY_TEMPLATE["layout"], height=height, uirevision="constant")
    return fig
