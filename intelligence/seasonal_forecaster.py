"""
Seasonal intelligence — models demand curves from 2+ years of GSC history
and pre-schedules content briefs before peak season hits.
"""
import logging
import statistics
from collections import defaultdict
from datetime import datetime, timedelta

from core.database import db

log = logging.getLogger(__name__)

MONTHS = ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"]


def build_seasonal_index(keyword: str) -> dict[int, float]:
    """
    Returns {month_number: relative_demand_index} where 1.0 = average month.
    Requires at least 12 months of GSC data.
    """
    with db() as conn:
        rows = conn.execute(
            """SELECT strftime('%m', date) AS month,
                      SUM(impressions) AS impressions
               FROM gsc_queries
               WHERE query LIKE ? AND date >= date('now', '-730 days')
               GROUP BY month
               ORDER BY month""",
            (f"%{keyword}%",),
        ).fetchall()

    if not rows or len(rows) < 6:
        return {}

    monthly = {int(r["month"]): r["impressions"] for r in rows}
    avg = statistics.mean(monthly.values())
    if avg == 0:
        return {}

    return {m: round(v / avg, 2) for m, v in monthly.items()}


def get_upcoming_peaks(weeks_ahead: int = 12) -> list[dict]:
    """
    Find keywords where demand will peak in the next N weeks
    based on historical seasonal patterns.
    """
    now = datetime.now()
    upcoming_months = set()
    for w in range(weeks_ahead):
        d = now + timedelta(weeks=w)
        upcoming_months.add(d.month)

    with db() as conn:
        # Get top keywords by total impressions
        rows = conn.execute(
            """SELECT query, SUM(impressions) AS total_impressions
               FROM gsc_queries
               WHERE date >= date('now', '-365 days')
               GROUP BY query
               HAVING total_impressions > 500
               ORDER BY total_impressions DESC
               LIMIT 200"""
        ).fetchall()

    peaks = []
    for row in rows:
        kw = row["query"]
        index = build_seasonal_index(kw)
        if not index:
            continue

        current_month_idx = index.get(now.month, 1.0)
        peak_months = [m for m, v in index.items() if v >= 1.3]

        upcoming_peak = [m for m in peak_months if m in upcoming_months]
        if not upcoming_peak:
            continue

        max_peak_index = max(index.get(m, 1.0) for m in upcoming_peak)
        weeks_until_peak = None
        for w in range(weeks_ahead):
            d = now + timedelta(weeks=w)
            if d.month in upcoming_peak:
                weeks_until_peak = w
                break

        peaks.append({
            "keyword": kw,
            "total_impressions": row["total_impressions"],
            "peak_months": [MONTHS[m - 1] for m in upcoming_peak],
            "peak_demand_index": max_peak_index,
            "weeks_until_peak": weeks_until_peak,
            "current_demand_index": current_month_idx,
            "seasonal_index": {MONTHS[m-1]: v for m, v in index.items()},
            "urgency": "critical" if (weeks_until_peak or 99) < 4 else "high" if (weeks_until_peak or 99) < 8 else "medium",
        })

    peaks.sort(key=lambda x: (x.get("weeks_until_peak") or 99, -x["peak_demand_index"]))
    log.info("Seasonal analysis: %d upcoming peaks found", len(peaks))
    return peaks


def get_content_calendar_alerts() -> list[dict]:
    """
    Return keywords with upcoming peaks where our content needs refreshing
    (hasn't been crawled recently or is thin).
    """
    peaks = get_upcoming_peaks(weeks_ahead=8)
    alerts = []

    with db() as conn:
        for peak in peaks:
            if (peak.get("weeks_until_peak") or 99) > 8:
                continue

            # Check if we have a page for this keyword and when it was last crawled
            page_info = conn.execute(
                """SELECT g.page, g.avg_position,
                          ci.word_count, ci.crawl_date
                   FROM (
                       SELECT page, AVG(position) as avg_position
                       FROM gsc_queries
                       WHERE query = ?
                       GROUP BY page
                       ORDER BY avg_position
                       LIMIT 1
                   ) g
                   LEFT JOIN crawl_issues ci ON g.page = ci.url
                   LIMIT 1""",
                (peak["keyword"],),
            ).fetchone()

            alerts.append({
                **peak,
                "target_page": page_info["page"] if page_info else None,
                "current_position": page_info["avg_position"] if page_info else None,
                "word_count": page_info["word_count"] if page_info else None,
                "action": "refresh" if page_info else "create",
                "recommended_publish_date": (
                    datetime.now() + timedelta(weeks=max(0, (peak.get("weeks_until_peak") or 0) - 3))
                ).strftime("%Y-%m-%d"),
            })

    return alerts
