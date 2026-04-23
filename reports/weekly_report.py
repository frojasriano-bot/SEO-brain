"""
HTML email report generator — produces a beautiful, styled weekly report
that can be sent directly or opened in browser.
"""
import json
import smtplib
from datetime import datetime
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from pathlib import Path

from core.config import cfg
from core.database import db
from intelligence.opportunity_scorer import get_top_opportunities
from intelligence.anomaly_detector import get_unacknowledged_alerts


def build_html_report(report_data: dict, agent_report_text: str) -> str:
    """Build a styled HTML email report."""
    opportunities = get_top_opportunities(limit=5)
    alerts = get_unacknowledged_alerts(limit=5)

    opp_rows = ""
    for opp in opportunities:
        score = opp.get("opp_score", 0)
        color = "#22c55e" if score >= 70 else "#f59e0b" if score >= 40 else "#ef4444"
        opp_rows += f"""
        <tr>
            <td style="padding:10px;border-bottom:1px solid #e5e7eb;font-weight:600">{opp['keyword']}</td>
            <td style="padding:10px;border-bottom:1px solid #e5e7eb;text-align:center">{opp.get('current_position','—')}</td>
            <td style="padding:10px;border-bottom:1px solid #e5e7eb;text-align:center">{opp.get('search_volume',0):,}</td>
            <td style="padding:10px;border-bottom:1px solid #e5e7eb;text-align:right;color:#059669;font-weight:700">£{opp.get('estimated_rev_uplift',0):,.0f}</td>
            <td style="padding:10px;border-bottom:1px solid #e5e7eb;text-align:center">
                <span style="background:{color};color:white;padding:2px 8px;border-radius:12px;font-size:12px;font-weight:700">{score:.0f}</span>
            </td>
        </tr>"""

    alert_items = ""
    for alert in alerts:
        icon = {"critical": "🔴", "high": "🟠", "warning": "🔵"}.get(alert["severity"], "⚪")
        alert_items += f"""
        <div style="padding:10px;margin:6px 0;background:#f9fafb;border-left:4px solid {'#ef4444' if alert['severity']=='critical' else '#f59e0b'};border-radius:4px">
            {icon} <strong>{alert['title']}</strong><br>
            <small style="color:#6b7280">{alert.get('detail','')[:100]}</small>
        </div>"""

    pulls = report_data.get("data_pulls", {})
    asana_count = report_data.get("asana_tasks_created", 0)
    errors = len(report_data.get("errors", []))

    # Convert markdown-ish text to HTML paragraphs
    report_html = agent_report_text.replace("\n\n", "</p><p>").replace("\n", "<br>")
    report_html = f"<p>{report_html}</p>"
    report_html = report_html.replace("**", "<strong>").replace("**", "</strong>")

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>SEO Brain Weekly Report — {cfg.BRAND_NAME}</title>
</head>
<body style="margin:0;padding:0;background:#f3f4f6;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif">

<div style="max-width:700px;margin:40px auto;background:white;border-radius:12px;overflow:hidden;box-shadow:0 4px 20px rgba(0,0,0,0.08)">

  <!-- Header -->
  <div style="background:linear-gradient(135deg,#1a1f36,#2d3561);padding:32px;color:white">
    <div style="font-size:28px;font-weight:800;letter-spacing:-0.5px">🧠 SEO Brain</div>
    <div style="font-size:16px;opacity:0.8;margin-top:4px">Weekly Intelligence Report</div>
    <div style="font-size:13px;opacity:0.6;margin-top:8px">{cfg.BRAND_NAME} | {datetime.now().strftime('%A, %d %B %Y')}</div>
  </div>

  <!-- KPIs -->
  <div style="display:flex;gap:0;border-bottom:1px solid #e5e7eb">
    {''.join(f"""
    <div style="flex:1;padding:20px;text-align:center;border-right:1px solid #e5e7eb">
      <div style="font-size:22px;font-weight:700;color:#1a1f36">{v}</div>
      <div style="font-size:11px;color:#6b7280;text-transform:uppercase;letter-spacing:1px;margin-top:4px">{k}</div>
    </div>""" for k, v in [
        ("GSC Rows", f"{pulls.get('gsc_rows',0):,}"),
        ("Opportunities", str(len(get_top_opportunities(limit=100)))),
        ("Asana Tasks", str(asana_count)),
        ("Alerts", str(len(alerts))),
    ])}
  </div>

  <!-- Intelligence Report -->
  <div style="padding:28px">
    <h2 style="font-size:18px;font-weight:700;color:#1a1f36;margin:0 0 16px">📋 Weekly Intelligence</h2>
    <div style="color:#374151;line-height:1.7;font-size:14px">{report_html}</div>
  </div>

  <!-- Top Opportunities -->
  <div style="padding:0 28px 28px">
    <h2 style="font-size:18px;font-weight:700;color:#1a1f36;margin:0 0 16px">🎯 Top Revenue Opportunities</h2>
    <table style="width:100%;border-collapse:collapse;font-size:13px">
      <thead>
        <tr style="background:#f9fafb">
          <th style="padding:10px;text-align:left;color:#6b7280;font-weight:600;border-bottom:2px solid #e5e7eb">Keyword</th>
          <th style="padding:10px;text-align:center;color:#6b7280;font-weight:600;border-bottom:2px solid #e5e7eb">Pos</th>
          <th style="padding:10px;text-align:center;color:#6b7280;font-weight:600;border-bottom:2px solid #e5e7eb">Volume</th>
          <th style="padding:10px;text-align:right;color:#6b7280;font-weight:600;border-bottom:2px solid #e5e7eb">Rev Uplift</th>
          <th style="padding:10px;text-align:center;color:#6b7280;font-weight:600;border-bottom:2px solid #e5e7eb">Score</th>
        </tr>
      </thead>
      <tbody>{opp_rows}</tbody>
    </table>
  </div>

  <!-- Alerts -->
  <div style="padding:0 28px 28px">
    <h2 style="font-size:18px;font-weight:700;color:#1a1f36;margin:0 0 16px">⚠️ Active Alerts</h2>
    {alert_items or '<p style="color:#6b7280;font-size:14px">✅ No active alerts this week.</p>'}
  </div>

  <!-- Footer -->
  <div style="background:#f9fafb;padding:20px 28px;border-top:1px solid #e5e7eb">
    <p style="margin:0;font-size:12px;color:#9ca3af">
      Generated by <strong>SEO Brain</strong> — {cfg.BRAND_NAME}'s autonomous SEO operating system.<br>
      {errors} error(s) during this run. View full data in the <a href="http://localhost:8501" style="color:#3b82f6">SEO Brain Dashboard</a>.
    </p>
  </div>

</div>
</body>
</html>"""


def save_html_report(report_data: dict, agent_text: str) -> Path:
    """Save HTML report to exports directory."""
    html = build_html_report(report_data, agent_text)
    run_id = report_data.get("run_id", datetime.now().strftime("%Y%m%d_%H%M"))
    path = cfg.EXPORTS_DIR / "reports" / f"report_{run_id}.html"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(html, encoding="utf-8")
    return path
