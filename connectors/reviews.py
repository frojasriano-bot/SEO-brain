"""Review importer — Google Reviews (GBP API) + Trustpilot API."""
import json
import logging
from datetime import datetime
from typing import Optional

import requests
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

from core.config import cfg
from core.database import db, log_pull

log = logging.getLogger(__name__)


# ─── Google Business Profile ──────────────────────────────────────────────────

def _gbp_service():
    creds = Credentials(
        token=None,
        refresh_token=cfg.GOOGLE_REFRESH_TOKEN,
        client_id=cfg.GOOGLE_CLIENT_ID,
        client_secret=cfg.GOOGLE_CLIENT_SECRET,
        token_uri="https://oauth2.googleapis.com/token",
        scopes=["https://www.googleapis.com/auth/business.manage"],
    )
    return build("mybusinessreviews", "v1", credentials=creds, cache_discovery=False)


def pull_google_reviews(page_token: Optional[str] = None) -> int:
    started = datetime.now()
    location = f"locations/{cfg.GBP_LOCATION_ID}"
    svc = _gbp_service()
    rows_saved = 0

    log.info("Pulling Google reviews for %s", location)
    try:
        while True:
            params = {"parent": location, "pageSize": 200}
            if page_token:
                params["pageToken"] = page_token

            resp = svc.locations().reviews().list(**params).execute()
            reviews = resp.get("reviews", [])

            records = []
            for r in reviews:
                records.append((
                    "google",
                    r.get("reviewId", ""),
                    {"ONE": 1, "TWO": 2, "THREE": 3, "FOUR": 4, "FIVE": 5}.get(
                        r.get("starRating", ""), None
                    ),
                    None,
                    r.get("comment", ""),
                    r.get("reviewer", {}).get("displayName", ""),
                    None,
                    r.get("createTime", "")[:10] if r.get("createTime") else None,
                    "en",
                ))

            if records:
                with db() as conn:
                    conn.executemany(
                        """INSERT OR IGNORE INTO reviews
                           (source, review_id, rating, title, body, author,
                            location, date, language)
                           VALUES (?,?,?,?,?,?,?,?,?)""",
                        records,
                    )
                rows_saved += len(records)

            page_token = resp.get("nextPageToken")
            if not page_token:
                break

        log_pull("google_reviews", "success", rows_saved, started=started)
        log.info("Google reviews imported: %d", rows_saved)
        return rows_saved

    except Exception as e:
        log_pull("google_reviews", "error", rows_saved, str(e), started=started)
        log.error("Google reviews pull failed: %s", e)
        raise


# ─── Trustpilot ──────────────────────────────────────────────────────────────

def pull_trustpilot_reviews(pages: int = 50) -> int:
    started = datetime.now()
    rows_saved = 0
    base = "https://api.trustpilot.com/v1"
    headers = {"apikey": cfg.TRUSTPILOT_API_KEY}

    log.info("Pulling Trustpilot reviews")
    try:
        for page in range(1, pages + 1):
            resp = requests.get(
                f"{base}/business-units/{cfg.TRUSTPILOT_BUSINESS_UNIT_ID}/reviews",
                headers=headers,
                params={"page": page, "perPage": 100, "orderBy": "createdat.desc"},
                timeout=30,
            )
            resp.raise_for_status()
            data = resp.json()
            reviews = data.get("reviews", [])
            if not reviews:
                break

            records = []
            for r in reviews:
                records.append((
                    "trustpilot",
                    r.get("id", ""),
                    r.get("stars"),
                    r.get("title", ""),
                    r.get("text", ""),
                    r.get("consumer", {}).get("displayName", ""),
                    None,
                    r.get("createdAt", "")[:10] if r.get("createdAt") else None,
                    r.get("language", "en"),
                ))

            with db() as conn:
                conn.executemany(
                    """INSERT OR IGNORE INTO reviews
                       (source, review_id, rating, title, body, author,
                        location, date, language)
                       VALUES (?,?,?,?,?,?,?,?,?)""",
                    records,
                )
            rows_saved += len(records)

            if page >= data.get("totalPages", 1):
                break

        log_pull("trustpilot_reviews", "success", rows_saved, started=started)
        log.info("Trustpilot reviews imported: %d", rows_saved)
        return rows_saved

    except Exception as e:
        log_pull("trustpilot_reviews", "error", rows_saved, str(e), started=started)
        log.error("Trustpilot pull failed: %s", e)
        raise


def import_reviews_from_csv(filepath: str, source: str = "google") -> int:
    """Bulk import reviews from a CSV export (columns: rating, title, body, author, date)."""
    import csv
    rows_saved = 0
    started = datetime.now()

    with open(filepath, encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        records = []
        for i, row in enumerate(reader):
            records.append((
                source,
                f"{source}_{i}_{row.get('date', '')}",
                int(row.get("rating", 0) or 0),
                row.get("title", ""),
                row.get("body", row.get("text", row.get("review", ""))),
                row.get("author", row.get("reviewer", "")),
                row.get("location", ""),
                row.get("date", "")[:10] if row.get("date") else None,
                row.get("language", "en"),
            ))

    with db() as conn:
        conn.executemany(
            """INSERT OR IGNORE INTO reviews
               (source, review_id, rating, title, body, author, location, date, language)
               VALUES (?,?,?,?,?,?,?,?,?)""",
            records,
        )
    rows_saved = len(records)
    log_pull(f"csv_reviews_{source}", "success", rows_saved, started=started)
    log.info("Imported %d reviews from %s", rows_saved, filepath)
    return rows_saved


def get_unprocessed_reviews(limit: int = 500) -> list[dict]:
    with db() as conn:
        rows = conn.execute(
            """SELECT id, source, rating, title, body, author, location, date
               FROM reviews
               WHERE processed = 0 AND LENGTH(body) >= ?
               ORDER BY date DESC
               LIMIT ?""",
            (cfg.REVIEW_MINING["min_review_length"], limit),
        ).fetchall()
    return [dict(r) for r in rows]
