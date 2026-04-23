"""
SEO Brain — Streamlit Dashboard
Run with: streamlit run dashboard/app.py
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from core.config import cfg
from core.database import init_db
from intelligence.opportunity_scorer import get_top_opportunities
from intelligence.anomaly_detector import get_unacknowledged_alerts, detect_position_pre_drops
from intelligence.review_miner import get_top_insights, get_review_summary_stats
from intelligence.seasonal_forecaster import get_upcoming_peaks
from connectors.screaming_frog import get_critical_issues
from connectors.asana_client import get_open_seo_tasks
from connectors.gsc import get_top_queries, get_pages_losing_position
from connectors.ga4 import get_top_pages
from connectors.gbp import get_gbp_summary
from core.database import db

# ── Page config ───────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="SEO Brain | Blue Car Rental",
    page_icon="🧠",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── CSS ───────────────────────────────────────────────────────────────────────
st.markdown("""
<style>
    .metric-card {
        background: linear-gradient(135deg, #1a1f36 0%, #2d3561 100%);
        border: 1px solid #3d4785;
        border-radius: 12px;
        padding: 20px;
        text-align: center;
        color: white;
    }
    .metric-value { font-size: 2.2rem; font-weight: 700; color: #00d4ff; }
    .metric-label { font-size: 0.85rem; color: #a0aec0; text-transform: uppercase; letter-spacing: 1px; }
    .metric-delta { font-size: 0.9rem; margin-top: 4px; }
    .score-pill {
        display: inline-block;
        padding: 2px 10px;
        border-radius: 20px;
        font-size: 0.8rem;
        font-weight: 600;
    }
    .alert-critical { background: #fee2e2; border-left: 4px solid #ef4444; padding: 10px 14px; border-radius: 4px; margin: 6px 0; }
    .alert-high { background: #fef3c7; border-left: 4px solid #f59e0b; padding: 10px 14px; border-radius: 4px; margin: 6px 0; }
    .alert-warning { background: #eff6ff; border-left: 4px solid #3b82f6; padding: 10px 14px; border-radius: 4px; margin: 6px 0; }
    .stTabs [data-baseweb="tab"] { font-size: 0.95rem; font-weight: 600; }
    div[data-testid="stSidebarContent"] { background: #0f1629; }
</style>
""", unsafe_allow_html=True)

init_db()


# ── Sidebar ───────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("## 🧠 SEO Brain")
    st.markdown(f"**{cfg.BRAND_NAME}**")
    st.markdown(f"`{cfg.DOMAIN}`")
    st.divider()

    page = st.selectbox("Navigation", [
        "🏠 Command Centre",
        "🎯 Opportunity Queue",
        "⚠️ Alerts & Anomalies",
        "📝 Review Intelligence",
        "🕷️ Technical Health",
        "📅 Seasonal Intelligence",
        "🗺️ Local & GBP",
        "💬 AI Copilot",
        "🚀 Run Agent",
    ])

    st.divider()
    st.markdown("**Last data pull**")
    with db() as conn:
        last_pull = conn.execute(
            "SELECT source, finished_at FROM pull_log ORDER BY finished_at DESC LIMIT 1"
        ).fetchone()
    if last_pull:
        st.caption(f"{last_pull['source']} — {last_pull['finished_at'][:16]}")
    else:
        st.caption("No pulls yet")


# ── Helper ────────────────────────────────────────────────────────────────────
def score_color(score: float) -> str:
    if score >= 70:
        return "#22c55e"
    if score >= 40:
        return "#f59e0b"
    return "#ef4444"


def opp_score_bar(score: float) -> str:
    color = score_color(score)
    return f'<div style="background:{color};height:6px;width:{score}%;border-radius:3px;"></div>'


# ════════════════════════════════════════════════════════════════════════════
# PAGE: Command Centre
# ════════════════════════════════════════════════════════════════════════════
if page == "🏠 Command Centre":
    st.title("🧠 SEO Brain — Command Centre")
    st.caption(f"Blue Car Rental | {pd.Timestamp.now().strftime('%A, %d %B %Y')}")

    # ── KPI Row ───────────────────────────────────────────────────────────────
    with db() as conn:
        kpis = conn.execute("""
            SELECT
                (SELECT SUM(clicks) FROM gsc_queries WHERE date >= date('now','-30 days')) AS organic_clicks,
                (SELECT SUM(clicks) FROM gsc_queries WHERE date >= date('now','-60 days') AND date < date('now','-30 days')) AS organic_clicks_prior,
                (SELECT AVG(position) FROM gsc_queries WHERE date >= date('now','-30 days')) AS avg_position,
                (SELECT AVG(position) FROM gsc_queries WHERE date >= date('now','-60 days') AND date < date('now','-30 days')) AS avg_position_prior,
                (SELECT SUM(revenue) FROM ga4_pages WHERE date >= date('now','-30 days')) AS organic_revenue,
                (SELECT COUNT(*) FROM opportunities WHERE status='new') AS open_opportunities,
                (SELECT COUNT(*) FROM crawl_issues WHERE status='open' AND severity IN ('critical','high')) AS critical_issues,
                (SELECT COUNT(*) FROM alerts WHERE acknowledged=0) AS active_alerts
        """).fetchone()

    c1, c2, c3, c4, c5, c6 = st.columns(6)

    clicks = kpis["organic_clicks"] or 0
    clicks_prior = kpis["organic_clicks_prior"] or 1
    clicks_delta = ((clicks - clicks_prior) / clicks_prior) * 100

    pos = kpis["avg_position"] or 0
    pos_prior = kpis["avg_position_prior"] or pos

    for col, label, value, delta, fmt in [
        (c1, "Organic Clicks", clicks, clicks_delta, f"{clicks:,.0f}"),
        (c2, "Avg Position", pos, pos_prior - pos, f"{pos:.1f}"),
        (c3, "Organic Revenue", kpis["organic_revenue"] or 0, None, f"£{(kpis['organic_revenue'] or 0):,.0f}"),
        (c4, "Open Opportunities", kpis["open_opportunities"] or 0, None, str(kpis["open_opportunities"] or 0)),
        (c5, "Critical Issues", kpis["critical_issues"] or 0, None, str(kpis["critical_issues"] or 0)),
        (c6, "Active Alerts", kpis["active_alerts"] or 0, None, str(kpis["active_alerts"] or 0)),
    ]:
        with col:
            delta_html = ""
            if delta is not None:
                arrow = "↑" if delta > 0 else "↓"
                color = "#22c55e" if delta > 0 else "#ef4444"
                if label == "Avg Position":
                    color = "#22c55e" if delta > 0 else "#ef4444"  # lower position = better, delta=prior-current
                delta_html = f'<div class="metric-delta" style="color:{color}">{arrow} {abs(delta):.1f}%</div>'

            st.markdown(f"""
            <div class="metric-card">
                <div class="metric-label">{label}</div>
                <div class="metric-value">{fmt}</div>
                {delta_html}
            </div>
            """, unsafe_allow_html=True)

    st.divider()

    # ── Two column layout ─────────────────────────────────────────────────────
    left, right = st.columns([3, 2])

    with left:
        st.subheader("🎯 Top Opportunities")
        opps = get_top_opportunities(limit=8)
        if opps:
            for opp in opps:
                score = opp["opp_score"]
                with st.container():
                    col_kw, col_pos, col_vol, col_rev, col_score = st.columns([3, 1, 1, 1.5, 1.5])
                    with col_kw:
                        st.markdown(f"**{opp['keyword']}**")
                        if opp.get("page"):
                            st.caption(opp["page"][:50])
                    with col_pos:
                        pos_val = opp.get("current_position")
                        st.metric("Position", f"{pos_val:.0f}" if pos_val else "—")
                    with col_vol:
                        st.metric("Volume", f"{opp.get('search_volume',0):,}")
                    with col_rev:
                        st.metric("Rev Uplift", f"£{opp.get('estimated_rev_uplift',0):,.0f}")
                    with col_score:
                        st.markdown(f"**Score: {score:.0f}**")
                        st.markdown(opp_score_bar(score), unsafe_allow_html=True)
                st.divider()
        else:
            st.info("Run the agent to score opportunities.")

    with right:
        st.subheader("⚠️ Active Alerts")
        alerts = get_unacknowledged_alerts(limit=6)
        if alerts:
            for alert in alerts:
                css_class = f"alert-{alert['severity']}"
                icon = {"critical": "🔴", "high": "🟠", "warning": "🔵"}.get(alert["severity"], "⚪")
                st.markdown(
                    f'<div class="{css_class}">{icon} <strong>{alert["title"]}</strong><br>'
                    f'<small>{alert.get("detail","")[:80]}</small></div>',
                    unsafe_allow_html=True,
                )
        else:
            st.success("✅ No active alerts")

        st.divider()
        st.subheader("📈 Traffic Trend")
        with db() as conn:
            trend = conn.execute(
                """SELECT date, SUM(clicks) AS clicks
                   FROM gsc_queries
                   WHERE date >= date('now','-90 days')
                   GROUP BY date ORDER BY date"""
            ).fetchall()
        if trend:
            df = pd.DataFrame([dict(r) for r in trend])
            fig = px.area(df, x="date", y="clicks",
                         color_discrete_sequence=["#00d4ff"])
            fig.update_layout(
                height=200, margin=dict(l=0, r=0, t=0, b=0),
                paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                xaxis=dict(showgrid=False), yaxis=dict(showgrid=True, gridcolor="#2d3561"),
            )
            st.plotly_chart(fig, use_container_width=True)


# ════════════════════════════════════════════════════════════════════════════
# PAGE: Opportunity Queue
# ════════════════════════════════════════════════════════════════════════════
elif page == "🎯 Opportunity Queue":
    st.title("🎯 Revenue-Ranked Opportunity Queue")

    col1, col2, col3 = st.columns(3)
    with col1:
        min_score = st.slider("Min Opportunity Score", 0, 100, 20)
    with col2:
        min_volume = st.number_input("Min Search Volume", 0, 100000, 100)
    with col3:
        show_status = st.selectbox("Status", ["new", "in_progress", "done", "all"])

    opps = get_top_opportunities(limit=100, status=show_status if show_status != "all" else "new")

    if opps:
        df = pd.DataFrame(opps)
        df = df[df["opp_score"] >= min_score]
        df = df[df["search_volume"].fillna(0) >= min_volume]

        # Revenue opportunity waterfall
        st.subheader(f"Revenue Opportunity — Top {min(len(df), 20)} Keywords")
        chart_df = df.head(20).sort_values("estimated_rev_uplift", ascending=True)
        fig = px.bar(
            chart_df, x="estimated_rev_uplift", y="keyword",
            orientation="h",
            color="opp_score",
            color_continuous_scale="RdYlGn",
            labels={"estimated_rev_uplift": "Est. Monthly Revenue Uplift (£)", "keyword": "Keyword"},
        )
        fig.update_layout(height=500, margin=dict(l=0, r=0, t=20, b=0))
        st.plotly_chart(fig, use_container_width=True)

        st.subheader("Full Opportunity Queue")
        display_cols = ["keyword", "current_position", "search_volume", "keyword_difficulty",
                        "estimated_rev_uplift", "opp_score", "recommendation", "asana_task_id"]
        display_df = df[[c for c in display_cols if c in df.columns]].copy()
        display_df["estimated_rev_uplift"] = display_df["estimated_rev_uplift"].apply(lambda x: f"£{x:,.0f}")
        display_df["opp_score"] = display_df["opp_score"].apply(lambda x: f"{x:.0f}/100")
        display_df["asana_task_id"] = display_df["asana_task_id"].apply(
            lambda x: "✅ In Asana" if x else "⬜ Not created"
        )
        st.dataframe(display_df, use_container_width=True, height=500)
    else:
        st.info("No opportunities scored yet. Run the agent first.")


# ════════════════════════════════════════════════════════════════════════════
# PAGE: Alerts & Anomalies
# ════════════════════════════════════════════════════════════════════════════
elif page == "⚠️ Alerts & Anomalies":
    st.title("⚠️ Alerts & Anomaly Detection")

    tab1, tab2, tab3 = st.tabs(["🔔 Active Alerts", "📉 Pre-Drop Signals", "🔍 Traffic Anomalies"])

    with tab1:
        alerts = get_unacknowledged_alerts(limit=50)
        if alerts:
            df = pd.DataFrame(alerts)
            st.dataframe(df[["severity", "alert_type", "title", "detail", "entity", "created_at"]],
                        use_container_width=True)
        else:
            st.success("✅ No unacknowledged alerts")

    with tab2:
        st.markdown("""
        **Pre-drop signals** detect ranking instability *before* the full drop registers.
        Early warning = time to act before losing traffic.
        """)
        pre_drops = detect_position_pre_drops()
        if pre_drops:
            for kw in pre_drops:
                risk_color = "#ef4444" if kw["risk_level"] == "high" else "#f59e0b"
                st.markdown(f"""
                <div style="border-left: 4px solid {risk_color}; padding: 10px 14px; margin: 8px 0; background: #1a1f36; border-radius: 4px;">
                    <strong>{kw['keyword']}</strong> — Position {kw['current_position']}
                    <span style="color:{risk_color}; margin-left:10px">{"🔴 HIGH RISK" if kw['risk_level']=='high' else "🟠 MEDIUM RISK"}</span><br>
                    <small>{'  |  '.join(kw['reasons'])}</small>
                </div>
                """, unsafe_allow_html=True)
        else:
            st.success("✅ No pre-drop signals detected")

    with tab3:
        with db() as conn:
            anomalies = conn.execute(
                """SELECT * FROM alerts WHERE alert_type='traffic_drop' AND acknowledged=0
                   ORDER BY created_at DESC LIMIT 20"""
            ).fetchall()
        if anomalies:
            st.dataframe(pd.DataFrame([dict(r) for r in anomalies]), use_container_width=True)
        else:
            st.success("✅ No traffic anomalies detected")


# ════════════════════════════════════════════════════════════════════════════
# PAGE: Review Intelligence
# ════════════════════════════════════════════════════════════════════════════
elif page == "📝 Review Intelligence":
    st.title("📝 Review Intelligence")
    stats = get_review_summary_stats()

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Total Reviews", f"{stats.get('total',0):,}")
    c2.metric("Processed", f"{stats.get('processed',0):,}")
    c3.metric("Avg Rating", f"{stats.get('avg_rating',0):.1f} ⭐")
    c4.metric("Avg Sentiment", f"{stats.get('avg_sentiment',0):.2f}")

    st.divider()
    tab1, tab2, tab3, tab4 = st.tabs(["🔑 Keywords", "❓ Questions / FAQs", "😤 Pain Points", "🏷️ Topics"])

    for tab, insight_type, label in [
        (tab1, "keyword", "Customer Search Keywords"),
        (tab2, "question", "Top Customer Questions"),
        (tab3, "pain_point", "Pain Points"),
        (tab4, "topic", "Topics"),
    ]:
        with tab:
            st.subheader(f"Top {label} from Reviews")
            insights = get_top_insights(insight_type=insight_type, limit=50)
            if insights:
                df = pd.DataFrame(insights)
                cols = ["value", "frequency", "avg_sentiment", "mapped_gsc_query", "gsc_impressions"]
                display = df[[c for c in cols if c in df.columns]]
                display.columns = [c.replace("_", " ").title() for c in display.columns]
                st.dataframe(display, use_container_width=True, height=400)

                if insight_type == "keyword":
                    st.subheader("Frequency Distribution")
                    fig = px.bar(df.head(20), x="frequency", y="value", orientation="h",
                               color="avg_sentiment", color_continuous_scale="RdYlGn",
                               color_continuous_midpoint=0,
                               labels={"frequency": "Times Mentioned", "value": ""})
                    fig.update_layout(height=500, yaxis={"categoryorder": "total ascending"})
                    st.plotly_chart(fig, use_container_width=True)
            else:
                st.info("Process reviews to see insights. Run the agent first.")


# ════════════════════════════════════════════════════════════════════════════
# PAGE: Technical Health
# ════════════════════════════════════════════════════════════════════════════
elif page == "🕷️ Technical Health":
    st.title("🕷️ Technical SEO Health")

    with db() as conn:
        severity_counts = conn.execute(
            """SELECT severity, COUNT(*) AS cnt
               FROM crawl_issues WHERE status='open'
               GROUP BY severity"""
        ).fetchall()
        type_counts = conn.execute(
            """SELECT issue_type, COUNT(*) AS cnt
               FROM crawl_issues WHERE status='open'
               GROUP BY issue_type ORDER BY cnt DESC LIMIT 10"""
        ).fetchall()

    col1, col2 = st.columns(2)
    with col1:
        if severity_counts:
            df_sev = pd.DataFrame([dict(r) for r in severity_counts])
            colors = {"critical": "#ef4444", "high": "#f97316", "medium": "#f59e0b", "low": "#22c55e"}
            fig = px.pie(df_sev, values="cnt", names="severity",
                        color="severity", color_discrete_map=colors,
                        title="Issues by Severity")
            st.plotly_chart(fig, use_container_width=True)

    with col2:
        if type_counts:
            df_type = pd.DataFrame([dict(r) for r in type_counts])
            fig = px.bar(df_type, x="cnt", y="issue_type", orientation="h",
                        title="Top Issue Types", color="cnt",
                        color_continuous_scale="Reds")
            fig.update_layout(yaxis={"categoryorder": "total ascending"})
            st.plotly_chart(fig, use_container_width=True)

    st.subheader("Critical Issues — Traffic Weighted")
    issues = get_critical_issues(limit=30)
    if issues:
        df = pd.DataFrame(issues)
        st.dataframe(df[["url", "issue_type", "severity", "gsc_clicks", "word_count", "http_status"]],
                    use_container_width=True)
    else:
        st.info("No crawl data yet. Import a Screaming Frog export or run a crawl.")


# ════════════════════════════════════════════════════════════════════════════
# PAGE: Seasonal Intelligence
# ════════════════════════════════════════════════════════════════════════════
elif page == "📅 Seasonal Intelligence":
    st.title("📅 Seasonal Intelligence")
    st.markdown("Keywords peaking in the next 12 weeks — pre-publish content before the wave hits.")

    peaks = get_upcoming_peaks(weeks_ahead=12)
    if peaks:
        urgency_colors = {"critical": "🔴", "high": "🟠", "medium": "🟡"}
        for peak in peaks[:20]:
            col1, col2, col3, col4, col5 = st.columns([3, 1.5, 1, 1.5, 1.5])
            with col1:
                st.markdown(f"{urgency_colors.get(peak['urgency'],'⚪')} **{peak['keyword']}**")
            with col2:
                st.markdown(f"Peaks: **{', '.join(peak['peak_months'])}**")
            with col3:
                st.markdown(f"**{peak['weeks_until_peak']}w** away")
            with col4:
                st.markdown(f"Demand index: **{peak['peak_demand_index']:.1f}x**")
            with col5:
                st.markdown(f"{peak['total_impressions']:,} impressions")
            st.divider()
    else:
        st.info("Need 12+ months of GSC data to build seasonal models.")


# ════════════════════════════════════════════════════════════════════════════
# PAGE: Local & GBP
# ════════════════════════════════════════════════════════════════════════════
elif page == "🗺️ Local & GBP":
    st.title("🗺️ Local SEO & Google Business Profile")

    gbp = get_gbp_summary(days=30)
    if gbp:
        c1, c2, c3, c4, c5 = st.columns(5)
        c1.metric("Search Views", f"{gbp.get('views_search',0):,}")
        c2.metric("Maps Views", f"{gbp.get('views_maps',0):,}")
        c3.metric("Website Clicks", f"{gbp.get('clicks_website',0):,}")
        c4.metric("Call Clicks", f"{gbp.get('clicks_call',0):,}")
        c5.metric("Avg Rating", f"{gbp.get('avg_rating',0):.1f} ⭐")
    else:
        st.info("Pull GBP data by running the agent.")

    st.subheader("Location Performance")
    with db() as conn:
        locs = conn.execute(
            """SELECT location_name,
                      SUM(views_search + views_maps) AS total_views,
                      SUM(clicks_website) AS website_clicks,
                      AVG(avg_rating) AS rating
               FROM gbp_metrics
               WHERE date >= date('now','-30 days')
               GROUP BY location_name
               ORDER BY total_views DESC"""
        ).fetchall()

    if locs:
        df = pd.DataFrame([dict(r) for r in locs])
        fig = px.bar(df, x="location_name", y="total_views", color="rating",
                    color_continuous_scale="RdYlGn", color_continuous_midpoint=4.0,
                    labels={"total_views": "Total Views", "location_name": "Location"})
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("No GBP location data yet.")


# ════════════════════════════════════════════════════════════════════════════
# PAGE: AI Copilot
# ════════════════════════════════════════════════════════════════════════════
elif page == "💬 AI Copilot":
    st.title("💬 AI Copilot")
    st.markdown("Ask anything about your SEO data in plain English.")

    if "copilot_messages" not in st.session_state:
        st.session_state.copilot_messages = []

    # Display conversation
    for msg in st.session_state.copilot_messages:
        with st.chat_message(msg["role"], avatar="🧠" if msg["role"] == "assistant" else "👤"):
            st.markdown(msg["content"])

    # Suggested questions
    if not st.session_state.copilot_messages:
        st.markdown("**Suggested questions:**")
        suggestions = [
            "Why did organic traffic drop last week?",
            "What are our top 10 revenue opportunities?",
            "Which pages are losing positions?",
            "What do customers ask most in reviews?",
            "Show me our top keywords in Malaga",
            "Which competitor is beating us most?",
        ]
        cols = st.columns(2)
        for i, q in enumerate(suggestions):
            if cols[i % 2].button(q, key=f"sug_{i}"):
                st.session_state.copilot_messages.append({"role": "user", "content": q})
                st.rerun()

    # Input
    if prompt := st.chat_input("Ask SEO Brain anything..."):
        st.session_state.copilot_messages.append({"role": "user", "content": prompt})

        with st.chat_message("assistant", avatar="🧠"):
            with st.spinner("Analysing..."):
                from agents.copilot import quick_ask
                response = quick_ask(prompt)
                st.markdown(response)

        st.session_state.copilot_messages.append({"role": "assistant", "content": response})

    if st.session_state.copilot_messages:
        if st.button("🗑️ Clear conversation"):
            st.session_state.copilot_messages = []
            st.rerun()


# ════════════════════════════════════════════════════════════════════════════
# PAGE: Run Agent
# ════════════════════════════════════════════════════════════════════════════
elif page == "🚀 Run Agent":
    st.title("🚀 Run Autonomous Agent")
    st.markdown("""
    The autonomous agent pulls all data sources, scores opportunities, detects anomalies,
    mines reviews, creates Asana tasks, and generates the weekly intelligence report.

    **Estimated runtime:** 10-25 minutes depending on data volume.
    """)

    col1, col2 = st.columns(2)
    with col1:
        pull_data = st.checkbox("Pull fresh data (GSC, GA4, Semrush)", value=True)
        create_tasks = st.checkbox("Create Asana tasks", value=True)

    with col2:
        st.markdown("**What will run:**")
        st.markdown("- ✅ Data pulls (GSC, GA4, Semrush)" if pull_data else "- ⏭️ Skip data pulls")
        st.markdown("- ✅ Opportunity scoring")
        st.markdown("- ✅ Anomaly detection")
        st.markdown("- ✅ Review mining")
        st.markdown("- ✅ Seasonal intelligence")
        st.markdown("- ✅ Asana tasks" if create_tasks else "- ⏭️ Skip Asana tasks")
        st.markdown("- ✅ Weekly report generation")

    if st.button("🚀 Run Agent Now", type="primary", use_container_width=True):
        from agents.autonomous_agent import AutonomousAgent
        agent = AutonomousAgent()

        with st.status("Running SEO Brain autonomous agent...", expanded=True) as status:
            steps = [
                ("Pulling data...", agent.pull_data if pull_data else lambda: None),
                ("Scoring opportunities...", agent.score_opportunities),
                ("Detecting anomalies...", agent.detect_anomalies),
                ("Mining reviews...", agent.process_new_reviews),
                ("Checking seasonal signals...", agent.check_seasonal),
                ("Enriching with Claude...", agent.enrich_opportunities),
                ("Getting crawl issues...", agent.gather_crawl_issues),
                ("Creating Asana tasks...", agent.create_asana_tasks if create_tasks else lambda: None),
            ]

            for label, fn in steps:
                st.write(label)
                try:
                    fn()
                except Exception as e:
                    st.write(f"⚠️ {label} had an error: {e}")

            st.write("Generating intelligence report...")
            report = agent.generate_report()
            status.update(label="✅ Agent complete!", state="complete")

        st.subheader("📋 Weekly Intelligence Report")
        st.markdown(report)

        st.download_button(
            "⬇️ Download Report",
            data=report,
            file_name=f"seo_brain_report_{agent.run_id}.md",
            mime="text/markdown",
        )
