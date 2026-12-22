"""
Reusable Enterprise SaaS UI & Plotly Chart Helpers for Zippto Night Owl.
"""

from __future__ import annotations

from typing import Any

import plotly.graph_objects as go
import streamlit as st

PALETTE = {
    "primary": "#0D9488",      # Teal / Emerald
    "navy": "#0F172A",         # Dark Navy
    "slate": "#475569",        # Slate
    "danger": "#E11D48",       # Rose Red (losses / alerts)
    "amber": "#D97706",        # Amber
    "blue": "#2563EB",         # Indigo/Blue
}


def render_brand_sidebar(active_source: str) -> None:
    """Render Zippto Night Owl branding and active data connection in the dark navy sidebar."""
    st.sidebar.markdown(
        """
        <div class="sidebar-brand">
            <div class="sidebar-brand-title">🦉 ZIPTTO NIGHT OWL</div>
            <div class="sidebar-brand-sub">Enterprise BI Platform</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.sidebar.caption(f"🔌 **Data Source:** `{active_source}`")


def render_page_header(title: str, subtitle: str, badge: str = "Analytics Module") -> None:
    """Render a consistent enterprise SaaS page header."""
    st.markdown(
        f"""
        <div class="saas-header">
            <div class="saas-header-badge">{badge}</div>
            <h1>{title}</h1>
            <p>{subtitle}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_kpi_card(
    label: str,
    value: str,
    delta: str = "",
    icon: str = "📌",
    tone: str = "neu",
) -> None:
    """
    Render a consistent-height KPI card.
    tone: 'pos' (emerald), 'neg' (rose), 'neu' (slate)
    """
    tone_cls = tone if tone in {"pos", "neg", "neu"} else "neu"
    st.markdown(
        f"""
        <div class="kpi-card">
            <div>
                <div class="kpi-top">
                    <span class="kpi-label">{label}</span>
                    <span class="kpi-icon">{icon}</span>
                </div>
                <div class="kpi-value">{value}</div>
            </div>
            <div class="kpi-delta {tone_cls}">{delta}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_insight_card(title: str, body: str) -> None:
    """Render a clean white insight card."""
    st.markdown(
        f"""
        <div class="insight-card">
            <h4>{title}</h4>
            <p>{body}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def style_plotly_fig(fig: go.Figure, title: str | None = None, height: int = 380) -> go.Figure:
    """Apply unified SaaS Plotly styling (clean light theme, minimal gridlines, crisp tooltips)."""
    fig.update_layout(
        template="plotly_white",
        height=height,
        title=dict(text=title, font=dict(size=15, color="#0F172A", family="Inter, sans-serif"), x=0.01)
        if title
        else None,
        font=dict(family="Inter, sans-serif", color="#334155", size=12),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        margin=dict(l=16, r=16, t=48 if title else 24, b=24),
        hovermode="x unified",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1.0, title=None),
    )
    fig.update_xaxes(showgrid=False, linecolor="#CBD5E1", zeroline=False)
    fig.update_yaxes(gridcolor="#F1F5F9", linecolor="#CBD5E1", zerolinecolor="#CBD5E1")
    return fig
