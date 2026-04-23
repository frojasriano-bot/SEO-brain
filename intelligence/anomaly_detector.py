"""
Predictive anomaly detection — spots ranking drops BEFORE they fully land.
Also detects traffic anomalies and crawl issue spikes.
"""
import logging
import statistics
from datetime import datetime, timedelta

from core.config import cfg
from core.database import db, create_alert

log = logging.getLogger(__name__)


def detect_position_pre_drops(lookback_days: int = 14) -> list[dict]:
    """
    Detects early-warning signals of upcoming position drops:
    - CTR declining while impressions hold (content relevance dropping)
    - Position trending up (worse) over 2 weeks
    - Click velocity slowing
    """
    with db() as conn:
        rows = conn.execute(
            """SELECT query,
                      AVG(CASE WHEN date >= date('now', '-7 days')  THEN position END) AS pos_last_7,
                      AVG(CASE WHEN date >= date('now', '-14 days') AND date < date('now', '-7 days') THEN position END) AS pos_prev_7,
                      AVG(CASE WHEN date >= date('now', '-7 days')  THEN ctr END) AS ctr_last_7,
                      AVG(CASE WHEN date >= date('now', '-14 days') AND date < date('now', '-7 days') THEN ctr END) AS ctr_prev_7,
                      SUM(CASE WHEN date >= date('now', '-7 days')  THEN impressions END) AS imp_last_7,
                      SUM(CASE WHEN date >= date('now', '-14 days') AND date < date('now', '-7 days') THEN impressions END) AS imp_prev_7,
                      SUM(CASE WHEN date >= date('now', '-7 days')  THEN clicks END) AS clicks_last_7
               FROM gsc_queries
               WHERE date >= date('now', '-14 days')
               GROUP BY query
               HAVING pos_last_7 IS NOT NULL AND pos_prev_7 IS NOT NULL
                  AND clicks_last_7 > 5""",
        ).fetchall()

    at_risk = []
    for row in rows:
        pos_delta = (row["pos_last_7"] or 0) - (row["pos_prev_7"] or 0)
        ctr_delta = (row["ctr_last_7"] or 0) - (row["ctr_prev_7"] or 0)

        signals = 0
        reasons = []

        if pos_delta > 0.5:
            signals += 2
            reasons.append(f"Position worsening ({row['pos_prev_7']:.1f} → {row['pos_last_7']:.1f})")

        if ctr_delta < -0.01 and (row["imp_last_7"] or 0) >= (row["imp_prev_7"] or 0) * 0.9:
            signals += 2
            reasons.append(f"CTR dropping while impressions stable ({row['ctr_prev_7']*100:.1f}% → {row['ctr_last_7']*100:.1f}%)")

        imp_ratio = (row["imp_last_7"] or 0) / max(row["imp_prev_7"] or 1, 1)
        if imp_ratio < 0.7:
            signals += 1
            reasons.append(f"Impression volume dropping ({imp_ratio*100:.0f}% of prior week)")

        if signals >= 2:
            risk = {
                "keyword": row["query"],
                "signal_count": signals,
                "reasons": reasons,
                "current_position": round(row["pos_last_7"], 1),
                "position_trend": round(pos_delta, 2),
                "risk_level": "high" if signals >= 4 else "medium",
            }
            at_risk.append(risk)

            create_alert(
                alert_type="pre_drop",
                title=f"⚠️ Pre-drop signal: '{row['query']}'",
                detail=" | ".join(reasons),
                entity=row["query"],
                severity="warning" if signals < 4 else "high",
                before=row["pos_prev_7"],
                after=row["pos_last_7"],
            )

    at_risk.sort(key=lambda x: x["signal_count"], reverse=True)
    log.info("Pre-drop detection: %d at-risk keywords", len(at_risk))
    return at_risk


def detect_traffic_anomalies() -> list[dict]:
    """Detect pages where organic traffic dropped significantly vs prior period."""
    threshold = cfg.ALERTS["traffic_drop_threshold"]

    with db() as conn:
        rows = conn.execute(
            """SELECT page_path,
                      SUM(CASE WHEN date >= date('now', '-14 days') THEN sessions END) AS sessions_recent,
                      SUM(CASE WHEN date >= date('now', '-28 days') AND date < date('now', '-14 days') THEN sessions END) AS sessions_prior,
                      SUM(CASE WHEN date >= date('now', '-14 days') THEN revenue END) AS revenue_recent
               FROM ga4_pages
               WHERE date >= date('now', '-28 days')
               GROUP BY page_path
               HAVING sessions_prior > 50 AND sessions_recent IS NOT NULL""",
        ).fetchall()

    anomalies = []
    for row in rows:
        recent = row["sessions_recent"] or 0
        prior = row["sessions_prior"] or 1
        drop_pct = (prior - recent) / prior

        if drop_pct >= threshold:
            anomalies.append({
                "page": row["page_path"],
                "sessions_recent": recent,
                "sessions_prior": prior,
                "drop_pct": round(drop_pct * 100, 1),
                "revenue_at_risk": round(row["revenue_recent"] or 0, 2),
            })
            create_alert(
                alert_type="traffic_drop",
                title=f"📉 Traffic drop: {row['page_path']}",
                detail=f"Sessions dropped {drop_pct*100:.0f}% vs prior 2 weeks",
                entity=row["page_path"],
                severity="high" if drop_pct > 0.3 else "warning",
                before=prior,
                after=recent,
            )

    anomalies.sort(key=lambda x: x["drop_pct"], reverse=True)
    log.info("Traffic anomaly detection: %d pages flagged", len(anomalies))
    return anomalies


def detect_crawl_spikes() -> dict:
    """Alert if new crawl has significantly more errors than previous."""
    with db() as conn:
        current_crawl = conn.execute(
            """SELECT crawl_date, COUNT(*) AS issue_count
               FROM crawl_issues
               WHERE crawl_date = (SELECT MAX(crawl_date) FROM crawl_issues)
               GROUP BY crawl_date"""
        ).fetchone()

        previous_crawl = conn.execute(
            """SELECT crawl_date, COUNT(*) AS issue_count
               FROM crawl_issues
               WHERE crawl_date = (
                   SELECT crawl_date FROM crawl_issues
                   WHERE crawl_date < (SELECT MAX(crawl_date) FROM crawl_issues)
                   GROUP BY crawl_date ORDER BY crawl_date DESC LIMIT 1
               )
               GROUP BY crawl_date"""
        ).fetchone()

    if not current_crawl or not previous_crawl:
        return {}

    delta = current_crawl["issue_count"] - previous_crawl["issue_count"]
    threshold = cfg.ALERTS["crawl_error_threshold"]

    if delta > threshold:
        create_alert(
            alert_type="crawl_spike",
            title=f"🕷️ Crawl issue spike: +{delta} new issues",
            detail=f"Previous: {previous_crawl['issue_count']}, Current: {current_crawl['issue_count']}",
            severity="high",
            before=previous_crawl["issue_count"],
            after=current_crawl["issue_count"],
        )

    return {
        "current_crawl": dict(current_crawl),
        "previous_crawl": dict(previous_crawl),
        "delta": delta,
        "alert_triggered": delta > threshold,
    }


def run_all_detectors() -> dict:
    """Run all anomaly detectors and return combined report."""
    log.info("Running anomaly detection suite...")
    return {
        "pre_drop_keywords": detect_position_pre_drops(),
        "traffic_anomalies": detect_traffic_anomalies(),
        "crawl_spike": detect_crawl_spikes(),
        "run_at": datetime.now().isoformat(),
    }


def get_unacknowledged_alerts(limit: int = 20) -> list[dict]:
    with db() as conn:
        rows = conn.execute(
            """SELECT * FROM alerts
               WHERE acknowledged = 0
               ORDER BY
                   CASE severity WHEN 'critical' THEN 1 WHEN 'high' THEN 2 ELSE 3 END,
                   created_at DESC
               LIMIT ?""",
            (limit,),
        ).fetchall()
    return [dict(r) for r in rows]
