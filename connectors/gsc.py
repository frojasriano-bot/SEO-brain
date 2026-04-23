"""Google Search Console connector — pulls queries, pages, positions daily."""
import logging
from datetime import datetime, timedelta
from typing import Optional

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

from core.config import cfg
from core.database import db, log_pull

log = logging.getLogger(__name__)

SCOPES = ["https://www.googleapis.com/auth/webmasters.readonly"]


def _service():
    creds = Credentials(
        token=None,
        refresh_token=cfg.GOOGLE_REFRESH_TOKEN,
        client_id=cfg.GOOGLE_CLIENT_ID,
        client_secret=cfg.GOOGLE_CLIENT_SECRET,
        token_uri="https://oauth2.googleapis.com/token",
        scopes=SCOPES,
    )
    return build("searchconsole", "v1", credentials=creds, cache_discovery=False)


def pull_gsc(
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    row_limit: int = 25000,
) -> int:
    started = datetime.now()
    if not end_date:
        end_date = (datetime.now() - timedelta(days=3)).strftime("%Y-%m-%d")
    if not start_date:
        start_date = (
            datetime.now() - timedelta(days=cfg.DATA_COLLECTION["gsc_lookback_days"] + 3)
        ).strftime("%Y-%m-%d")

    log.info("Pulling GSC %s → %s", start_date, end_date)
    svc = _service()
    rows_saved = 0

    try:
        body = {
            "startDate": start_date,
            "endDate": end_date,
            "dimensions": ["query", "page", "country", "device"],
            "rowLimit": row_limit,
            "startRow": 0,
        }

        while True:
            resp = (
                svc.searchanalytics()
                .query(siteUrl=cfg.GSC_SITE_URL, body=body)
                .execute()
            )
            rows = resp.get("rows", [])
            if not rows:
                break

            with db() as conn:
                conn.executemany(
                    """INSERT OR REPLACE INTO gsc_queries
                       (date, query, page, country, device, clicks, impressions, ctr, position)
                       VALUES (?,?,?,?,?,?,?,?,?)""",
                    [
                        (
                            start_date,
                            r["keys"][0],
                            r["keys"][1],
                            r["keys"][2],
                            r["keys"][3],
                            r["clicks"],
                            r["impressions"],
                            r["ctr"],
                            r["position"],
                        )
                        for r in rows
                    ],
                )
            rows_saved += len(rows)

            if len(rows) < row_limit:
                break
            body["startRow"] += row_limit

        log_pull("gsc", "success", rows_saved, started=started)
        log.info("GSC pull complete: %d rows", rows_saved)
        return rows_saved

    except Exception as e:
        log_pull("gsc", "error", rows_saved, str(e), started=started)
        log.error("GSC pull failed: %s", e)
        raise


def get_top_queries(limit: int = 100, days: int = 30) -> list[dict]:
    cutoff = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")
    with db() as conn:
        rows = conn.execute(
            """SELECT query,
                      SUM(clicks)      AS clicks,
                      SUM(impressions) AS impressions,
                      AVG(ctr)         AS ctr,
                      AVG(position)    AS avg_position
               FROM gsc_queries
               WHERE date >= ?
               GROUP BY query
               ORDER BY clicks DESC
               LIMIT ?""",
            (cutoff, limit),
        ).fetchall()
    return [dict(r) for r in rows]


def get_position_trend(keyword: str, days: int = 90) -> list[dict]:
    cutoff = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")
    with db() as conn:
        rows = conn.execute(
            """SELECT date, AVG(position) AS position
               FROM gsc_queries
               WHERE query = ? AND date >= ?
               GROUP BY date
               ORDER BY date""",
            (keyword, cutoff),
        ).fetchall()
    return [dict(r) for r in rows]


def get_pages_losing_position(days_compare: int = 28, drop_threshold: int = 2) -> list[dict]:
    """Pages where avg position worsened vs prior period."""
    with db() as conn:
        rows = conn.execute(
            """WITH recent AS (
                 SELECT page,
                        AVG(position) as pos_recent,
                        SUM(clicks) as clicks_recent
                 FROM gsc_queries
                 WHERE date >= date('now', ?)
                 GROUP BY page
               ), prior AS (
                 SELECT page,
                        AVG(position) as pos_prior
                 FROM gsc_queries
                 WHERE date BETWEEN date('now', ?) AND date('now', ?)
                 GROUP BY page
               )
               SELECT r.page,
                      r.pos_recent,
                      p.pos_prior,
                      r.pos_recent - p.pos_prior AS position_change,
                      r.clicks_recent
               FROM recent r
               JOIN prior p ON r.page = p.page
               WHERE (r.pos_recent - p.pos_prior) >= ?
               ORDER BY position_change DESC""",
            (
                f"-{days_compare} days",
                f"-{days_compare * 2} days",
                f"-{days_compare} days",
                drop_threshold,
            ),
        ).fetchall()
    return [dict(r) for r in rows]
