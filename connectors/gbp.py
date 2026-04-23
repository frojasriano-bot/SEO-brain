"""Google Business Profile connector — insights, Q&A, review responses."""
import logging
from datetime import datetime, timedelta

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

from core.config import cfg
from core.database import db, log_pull

log = logging.getLogger(__name__)


def _service():
    creds = Credentials(
        token=None,
        refresh_token=cfg.GOOGLE_REFRESH_TOKEN,
        client_id=cfg.GOOGLE_CLIENT_ID,
        client_secret=cfg.GOOGLE_CLIENT_SECRET,
        token_uri="https://oauth2.googleapis.com/token",
        scopes=["https://www.googleapis.com/auth/business.manage"],
    )
    return build("mybusinessbusinessinformation", "v1", credentials=creds, cache_discovery=False)


def pull_gbp_insights(days: int = 30) -> int:
    """Pull GBP view/click metrics for all locations."""
    started = datetime.now()
    rows_saved = 0
    end = datetime.now()
    start = end - timedelta(days=days)

    try:
        svc = _service()
        account = f"accounts/{cfg.GBP_ACCOUNT_ID}"

        # List all locations
        locs_resp = (
            build("mybusinessbusinessinformation", "v1",
                  credentials=svc._http.credentials, cache_discovery=False)
            .accounts()
            .locations()
            .list(parent=account)
            .execute()
        )
        locations = locs_resp.get("locations", [])

        for loc in locations:
            loc_id = loc["name"].split("/")[-1]
            loc_name = loc.get("title", loc_id)

            # Insights via reportInsights
            insights_svc = build(
                "mybusiness", "v4",
                credentials=svc._http.credentials, cache_discovery=False
            )
            body = {
                "locationNames": [f"accounts/{cfg.GBP_ACCOUNT_ID}/locations/{loc_id}"],
                "basicRequest": {
                    "metricRequests": [
                        {"metric": "QUERIES_DIRECT"},
                        {"metric": "QUERIES_INDIRECT"},
                        {"metric": "VIEWS_MAPS"},
                        {"metric": "VIEWS_SEARCH"},
                        {"metric": "ACTIONS_WEBSITE"},
                        {"metric": "ACTIONS_PHONE"},
                        {"metric": "ACTIONS_DRIVING_DIRECTIONS"},
                    ],
                    "timeRange": {
                        "startTime": start.strftime("%Y-%m-%dT00:00:00Z"),
                        "endTime": end.strftime("%Y-%m-%dT00:00:00Z"),
                    },
                },
            }

            resp = insights_svc.accounts().locations().reportInsights(
                name=account, body=body
            ).execute()

            for loc_metric in resp.get("locationMetrics", []):
                for metric_val in loc_metric.get("metricValues", []):
                    metric = metric_val.get("metric")
                    for tv in metric_val.get("dimensionalValues", []):
                        date_str = tv.get("timeDimension", {}).get("timeRange", {}).get("startTime", "")[:10]
                        value = int(tv.get("value", 0) or 0)

                        with db() as conn:
                            conn.execute(
                                """INSERT OR IGNORE INTO gbp_metrics
                                   (date, location_id, location_name)
                                   VALUES (?,?,?)""",
                                (date_str, loc_id, loc_name),
                            )
                            col_map = {
                                "VIEWS_MAPS": "views_maps",
                                "VIEWS_SEARCH": "views_search",
                                "ACTIONS_WEBSITE": "clicks_website",
                                "ACTIONS_PHONE": "clicks_call",
                                "ACTIONS_DRIVING_DIRECTIONS": "clicks_driving",
                            }
                            if metric in col_map:
                                conn.execute(
                                    f"UPDATE gbp_metrics SET {col_map[metric]}=? WHERE date=? AND location_id=?",
                                    (value, date_str, loc_id),
                                )
                        rows_saved += 1

        log_pull("gbp_insights", "success", rows_saved, started=started)
        return rows_saved

    except Exception as e:
        log_pull("gbp_insights", "error", rows_saved, str(e), started=started)
        log.error("GBP insights pull failed: %s", e)
        raise


def get_gbp_summary(days: int = 30) -> dict:
    cutoff = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")
    with db() as conn:
        row = conn.execute(
            """SELECT
                   SUM(views_search)  AS views_search,
                   SUM(views_maps)    AS views_maps,
                   SUM(clicks_website) AS clicks_website,
                   SUM(clicks_call)   AS clicks_call,
                   SUM(clicks_driving) AS clicks_driving,
                   AVG(avg_rating)    AS avg_rating,
                   MAX(review_count)  AS review_count
               FROM gbp_metrics
               WHERE date >= ?""",
            (cutoff,),
        ).fetchone()
    return dict(row) if row else {}
