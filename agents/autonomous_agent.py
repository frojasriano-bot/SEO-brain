"""
The Autonomous Weekly SEO Agent.

Runs every Monday at 07:00 (or on demand) and:
1. Pulls all data sources
2. Runs opportunity scoring
3. Detects anomalies + pre-drops
4. Mines new reviews
5. Checks seasonal alerts
6. Enriches top opportunities with Claude recommendations
7. Creates Asana tasks for top 10 opportunities + critical issues
8. Generates and distributes the weekly intelligence report
9. Posts Slack summary (optional)

Zero human input required for the analysis layer.
~20 min human review to action the output.
"""
import json
import logging
import smtplib
import traceback
from datetime import datetime
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from pathlib import Path
from typing import Optional

import anthropic
import requests

from core.config import cfg
from core.database import db, init_db
from connectors.gsc import pull_gsc
from connectors.ga4 import pull_ga4
from connectors.semrush import pull_domain_keywords, pull_all_competitors
from connectors.reviews import get_unprocessed_reviews
from intelligence.opportunity_scorer import OpportunityScorer, get_top_opportunities, enrich_top_opportunities
from intelligence.review_miner import process_reviews, generate_faq_content, get_review_summary_stats
from intelligence.anomaly_detector import run_all_detectors, get_unacknowledged_alerts
from intelligence.seasonal_forecaster import get_content_calendar_alerts
from connectors.asana_client import bulk_create_opportunity_tasks, create_task
from connectors.screaming_frog import get_critical_issues

log = logging.getLogger(__name__)


class AutonomousAgent:
    def __init__(self):
        self.run_id = datetime.now().strftime("%Y%m%d_%H%M")
        self.report: dict = {
            "run_id": self.run_id,
            "started_at": datetime.now().isoformat(),
            "data_pulls": {},
            "opportunities": [],
            "anomalies": {},
            "crawl_issues": [],
            "seasonal_alerts": [],
            "review_insights": {},
            "asana_tasks_created": 0,
            "errors": [],
        }

    def _safe(self, step_name: str, fn, *args, **kwargs):
        """Run a step safely, logging errors without stopping the agent."""
        try:
            log.info("▶ %s", step_name)
            result = fn(*args, **kwargs)
            log.info("✓ %s", step_name)
            return result
        except Exception as e:
            log.error("✗ %s: %s", step_name, e)
            self.report["errors"].append({"step": step_name, "error": str(e)})
            return None

    # ── Step 1: Pull all data ──────────────────────────────────────────────────

    def pull_data(self):
        gsc_rows = self._safe("GSC pull", pull_gsc)
        ga4_rows = self._safe("GA4 pull", pull_ga4)
        sem_rows = self._safe("Semrush domain pull", pull_domain_keywords)
        gap_rows = self._safe("Semrush competitor gap pull", pull_all_competitors)

        self.report["data_pulls"] = {
            "gsc_rows": gsc_rows,
            "ga4_rows": ga4_rows,
            "semrush_rows": sem_rows,
            "competitor_gap_rows": gap_rows,
        }

    # ── Step 2: Score opportunities ────────────────────────────────────────────

    def score_opportunities(self):
        scorer = OpportunityScorer()
        scored = self._safe("Opportunity scoring", scorer.run, 500)
        if scored:
            self.report["opportunities"] = scored[:20]

    # ── Step 3: Detect anomalies ───────────────────────────────────────────────

    def detect_anomalies(self):
        result = self._safe("Anomaly detection", run_all_detectors)
        if result:
            self.report["anomalies"] = result

    # ── Step 4: Process reviews ────────────────────────────────────────────────

    def process_new_reviews(self):
        count = self._safe("Review mining", process_reviews, 200)
        faq_count = self._safe("FAQ generation", generate_faq_content, 10)
        stats = self._safe("Review stats", get_review_summary_stats)
        self.report["review_insights"] = {
            "newly_processed": count,
            "faqs_generated": len(faq_count) if faq_count else 0,
            "stats": stats,
        }

    # ── Step 5: Seasonal alerts ────────────────────────────────────────────────

    def check_seasonal(self):
        alerts = self._safe("Seasonal forecasting", get_content_calendar_alerts)
        self.report["seasonal_alerts"] = alerts or []

    # ── Step 6: Enrich top opportunities ──────────────────────────────────────

    def enrich_opportunities(self):
        self._safe("Claude opportunity enrichment", enrich_top_opportunities, 15)

    # ── Step 7: Crawl issues ───────────────────────────────────────────────────

    def gather_crawl_issues(self):
        issues = self._safe("Crawl issues", get_critical_issues, 20)
        self.report["crawl_issues"] = issues or []

    # ── Step 8: Create Asana tasks ────────────────────────────────────────────

    def create_asana_tasks(self):
        opportunities = get_top_opportunities(limit=10)
        created = self._safe("Asana opportunity tasks", bulk_create_opportunity_tasks, opportunities, 10)
        self.report["asana_tasks_created"] = (created or 0)

        # Create tasks for critical crawl issues
        for issue in self.report.get("crawl_issues", [])[:5]:
            if issue.get("severity") in ("critical", "high") and not issue.get("asana_task_id"):
                title = f"[CRAWL] {issue['issue_type']}: {issue['url'][:60]}"
                notes = f"""## Technical SEO Issue

**Issue:** {issue['issue_type']}
**URL:** {issue['url']}
**Severity:** {issue['severity'].upper()}
**HTTP Status:** {issue.get('http_status', 'N/A')}
**GSC Traffic Impact:** {issue.get('traffic_impact', 0):.0f} clicks/mo

{issue.get('fix_brief') or 'Review and fix this crawl issue.'}
"""
                self._safe(
                    f"Asana task: {issue['issue_type']}",
                    create_task,
                    title=title,
                    notes=notes,
                    task_type="crawl_issue",
                    priority="high" if issue["severity"] == "critical" else "medium",
                )

    # ── Step 9: Generate intelligence report ──────────────────────────────────

    def generate_report(self) -> str:
        self.report["finished_at"] = datetime.now().isoformat()
        opportunities = get_top_opportunities(limit=10)
        alerts = get_unacknowledged_alerts(limit=10)

        client = anthropic.Anthropic(api_key=cfg.ANTHROPIC_API_KEY)

        opp_summary = "\n".join(
            f"  {i+1}. '{o['keyword']}' — pos {o.get('current_position','?')}, "
            f"£{o.get('estimated_rev_uplift',0):,.0f}/mo uplift, score {o.get('opp_score',0):.0f}/100"
            for i, o in enumerate(opportunities[:10])
        ) or "  No scored opportunities yet."

        alert_summary = "\n".join(
            f"  [{a['severity'].upper()}] {a['title']}"
            for a in alerts[:5]
        ) or "  No active alerts."

        pre_drops = self.report.get("anomalies", {}).get("pre_drop_keywords", [])
        pre_drop_summary = "\n".join(
            f"  ⚠️  '{k['keyword']}' — pos {k['current_position']}, signals: {', '.join(k['reasons'][:1])}"
            for k in pre_drops[:5]
        ) or "  No pre-drop signals detected."

        seasonal = self.report.get("seasonal_alerts", [])
        seasonal_summary = "\n".join(
            f"  📅 '{s['keyword']}' peaks {', '.join(s['peak_months'])} — {s['weeks_until_peak']} weeks away"
            for s in seasonal[:5]
        ) or "  No urgent seasonal alerts."

        prompt = f"""You are the SEO Director for {cfg.BRAND_NAME}. Write a concise, high-impact weekly SEO intelligence report.

DATA FROM THIS WEEK'S AUTOMATED ANALYSIS:

TOP OPPORTUNITIES (revenue-ranked):
{opp_summary}

ACTIVE ALERTS:
{alert_summary}

PRE-DROP SIGNALS (keywords at risk):
{pre_drop_summary}

SEASONAL ALERTS (upcoming peaks):
{seasonal_summary}

DATA PULLS:
- GSC rows: {self.report['data_pulls'].get('gsc_rows', 0):,}
- GA4 rows: {self.report['data_pulls'].get('ga4_rows', 0):,}
- Reviews processed: {self.report['review_insights'].get('newly_processed', 0)}
- Asana tasks created: {self.report.get('asana_tasks_created', 0)}
- Errors: {len(self.report.get('errors', []))}

Write the report in this format:
1. **Executive Summary** (3 sentences max — what matters most this week)
2. **Top 3 Actions This Sprint** (specific, numbered, with expected impact)
3. **Risks to Watch** (pre-drops + anomalies, max 3)
4. **Seasonal Preparation** (what to publish/refresh and when)
5. **System Health** (data pulls, tasks created, any issues)

Tone: Confident, direct, like a senior SEO strategist briefing the team. No waffle."""

        resp = client.messages.create(
            model=cfg.CLAUDE_MODEL,
            max_tokens=1500,
            messages=[{"role": "user", "content": prompt}],
        )

        report_text = resp.content[0].text

        # Save report to file
        report_dir = cfg.EXPORTS_DIR / "reports"
        report_dir.mkdir(parents=True, exist_ok=True)
        report_path = report_dir / f"weekly_report_{self.run_id}.md"
        report_path.write_text(f"# SEO Brain Weekly Report — {datetime.now().strftime('%d %B %Y')}\n\n{report_text}")

        # Save JSON data
        json_path = report_dir / f"report_data_{self.run_id}.json"
        json_path.write_text(json.dumps(self.report, indent=2, default=str))

        log.info("Report saved: %s", report_path)
        return report_text

    def post_slack(self, report_text: str):
        """Post a condensed version to Slack."""
        if not cfg.SLACK_WEBHOOK_URL:
            return

        # Take just the executive summary + top 3 actions
        lines = report_text.split("\n")
        summary_lines = []
        for line in lines:
            summary_lines.append(line)
            if len(summary_lines) > 20:
                break

        payload = {
            "channel": cfg.SLACK_CHANNEL,
            "text": f"🧠 *SEO Brain Weekly Report — {datetime.now().strftime('%d %B %Y')}*\n\n" + "\n".join(summary_lines[:20]),
        }
        try:
            requests.post(cfg.SLACK_WEBHOOK_URL, json=payload, timeout=10)
            log.info("Slack notification sent")
        except Exception as e:
            log.error("Slack post failed: %s", e)

    # ── Main run ───────────────────────────────────────────────────────────────

    def run(self, pull_data: bool = True, create_tasks: bool = True) -> str:
        log.info("=" * 60)
        log.info("SEO Brain Autonomous Agent — Run %s", self.run_id)
        log.info("=" * 60)

        init_db()

        if pull_data:
            self.pull_data()

        self.score_opportunities()
        self.detect_anomalies()
        self.process_new_reviews()
        self.check_seasonal()
        self.enrich_opportunities()
        self.gather_crawl_issues()

        if create_tasks:
            self.create_asana_tasks()

        report = self.generate_report()
        self.post_slack(report)

        log.info("=" * 60)
        log.info("Agent run complete. Tasks created: %d. Errors: %d",
                 self.report["asana_tasks_created"], len(self.report["errors"]))
        log.info("=" * 60)

        return report


def run_weekly_agent(pull_data: bool = True, create_tasks: bool = True) -> str:
    """Entry point for scheduler and CLI."""
    agent = AutonomousAgent()
    return agent.run(pull_data=pull_data, create_tasks=create_tasks)
