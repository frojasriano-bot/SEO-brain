"""Google Analytics 4 connector — sessions, conversions, revenue by landing page."""
import logging
from datetime import datetime, timedelta
from typing import Optional

from google.analytics.data_v1beta import BetaAnalyticsDataClient
from google.analytics.data_v1beta.types import (
    DateRange, Dimension, Metric, RunReportRequest,
)
from google.oauth2.credentials import Credentials

from core.config import cfg
from core.database import db, log_pull

log = logging.getLogger(__name__)


def _client():
    creds = Credentials(
        token=None,
        refresh_token=cfg.GOOGLE_REFRESH_TOKEN,
        client_id=cfg.GOOGLE_CLIENT_ID,
        client_secret=cfg.GOOGLE_CLIENT_SECRET,
        token_uri="https://oauth2.googleapis.com/token",
        scopes=["https://www.googleapis.com/auth/analytics.readonly"],
    )
    return BetaAnalyticsDataClient(credentials=creds)


def pull_ga4(
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
) -> int:
    started = datetime.now()
    if not end_date:
        end_date = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")
    if not start_date:
        start_date = (
            datetime.now() - timedelta(days=cfg.DATA_COLLECTION["ga4_lookback_days"])
        ).strftime("%Y-%m-%d")

    log.info("Pulling GA4 %s → %s", start_date, end_date)
    client = _client()
    rows_saved = 0

    try:
        request = RunReportRequest(
            property=f"properties/{cfg.GA4_PROPERTY_ID}",
            date_ranges=[DateRange(start_date=start_date, end_date=end_date)],
            dimensions=[
                Dimension(name="date"),
                Dimension(name="landingPagePlusQueryString"),
                Dimension(name="sessionDefaultChannelGroup"),
            ],
            metrics=[
                Metric(name="sessions"),
                Metric(name="engagedSessions"),
                Metric(name="conversions"),
                Metric(name="totalRevenue"),
                Metric(name="bounceRate"),
                Metric(name="averageSessionDuration"),
            ],
            dimension_filter={
                "filter": {
                    "field_name": "sessionDefaultChannelGroup",
                    "string_filter": {"value": "Organic Search"},
                }
            },
            limit=100000,
        )

        response = client.run_report(request)

        records = []
        for row in response.rows:
            date = row.dimension_values[0].value
            page = row.dimension_values[1].value.split("?")[0]
            records.append((
                date,
                page,
                int(row.metric_values[0].value or 0),
                int(row.metric_values[1].value or 0),
                int(row.metric_values[2].value or 0),
                float(row.metric_values[3].value or 0),
                float(row.metric_values[4].value or 0),
                float(row.metric_values[5].value or 0),
            ))

        with db() as conn:
            conn.executemany(
                """INSERT OR REPLACE INTO ga4_pages
                   (date, page_path, sessions, engaged_sessions, conversions,
                    revenue, bounce_rate, avg_session_duration)
                   VALUES (?,?,?,?,?,?,?,?)""",
                records,
            )
        rows_saved = len(records)
        log_pull("ga4", "success", rows_saved, started=started)
        log.info("GA4 pull complete: %d rows", rows_saved)
        return rows_saved

    except Exception as e:
        log_pull("ga4", "error", rows_saved, str(e), started=started)
        log.error("GA4 pull failed: %s", e)
        raise


def get_top_pages(limit: int = 100, days: int = 30) -> list[dict]:
    cutoff = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")
    with db() as conn:
        rows = conn.execute(
            """SELECT page_path,
                      SUM(sessions)      AS sessions,
                      SUM(conversions)   AS conversions,
                      SUM(revenue)       AS revenue,
                      CASE WHEN SUM(sessions) > 0
                           THEN CAST(SUM(conversions) AS REAL) / SUM(sessions)
                           ELSE 0 END AS conv_rate
               FROM ga4_pages
               WHERE date >= ?
               GROUP BY page_path
               ORDER BY revenue DESC
               LIMIT ?""",
            (cutoff, limit),
        ).fetchall()
    return [dict(r) for r in rows]


def get_conversion_rate_by_page() -> dict[str, float]:
    """Returns {page_path: conversion_rate} for use in opportunity scoring."""
    with db() as conn:
        rows = conn.execute(
            """SELECT page_path,
                      CASE WHEN SUM(sessions) > 0
                           THEN CAST(SUM(conversions) AS REAL) / SUM(sessions)
                           ELSE 0 END AS conv_rate
               FROM ga4_pages
               WHERE date >= date('now', '-90 days')
               GROUP BY page_path"""
        ).fetchall()
    return {r["page_path"]: r["conv_rate"] for r in rows}


def get_revenue_by_page() -> dict[str, float]:
    with db() as conn:
        rows = conn.execute(
            """SELECT page_path, SUM(revenue) AS revenue
               FROM ga4_pages
               WHERE date >= date('now', '-90 days')
               GROUP BY page_path"""
        ).fetchall()
    return {r["page_path"]: r["revenue"] for r in rows}
