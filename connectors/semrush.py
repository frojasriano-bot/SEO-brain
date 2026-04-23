"""Semrush API connector — keywords, rankings, competitor gaps, backlinks."""
import logging
import csv
import io
import time
from datetime import datetime
from typing import Optional

import requests

from core.config import cfg
from core.database import db, log_pull

log = logging.getLogger(__name__)
BASE_URL = "https://api.semrush.com"


def _get(params: dict) -> str:
    params["key"] = cfg.SEMRUSH_API_KEY
    resp = requests.get(BASE_URL, params=params, timeout=30)
    resp.raise_for_status()
    return resp.text


def _parse_csv(raw: str) -> list[dict]:
    reader = csv.DictReader(io.StringIO(raw), delimiter=";")
    return list(reader)


def pull_domain_keywords(domain: Optional[str] = None, database: str = None) -> int:
    """Pull all ranking keywords for our domain from Semrush."""
    started = datetime.now()
    domain = domain or cfg.DOMAIN
    database = database or cfg.SEMRUSH_DB
    rows_saved = 0

    log.info("Pulling Semrush domain keywords for %s", domain)
    try:
        raw = _get({
            "type": "domain_organic",
            "domain": domain,
            "database": database,
            "display_limit": 10000,
            "export_columns": "Ph,Po,Nq,Cp,Co,Kd,In,Ur",
        })

        records = []
        for r in _parse_csv(raw):
            records.append((
                r.get("Keyword", ""),
                database,
                int(r.get("Search Volume", 0) or 0),
                int(r.get("Keyword Difficulty Index", 0) or 0),
                float(r.get("CPC", 0) or 0),
                float(r.get("Competition", 0) or 0),
                r.get("Intent", ""),
                int(r.get("Position", 0) or 0),
                r.get("URL", ""),
                domain,
                None,
            ))

        with db() as conn:
            conn.executemany(
                """INSERT OR REPLACE INTO semrush_keywords
                   (keyword, database, volume, difficulty, cpc, competition,
                    intent, our_position, our_url, competitor, competitor_position)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
                records,
            )
        rows_saved = len(records)
        log_pull("semrush_domain", "success", rows_saved, started=started)
        log.info("Semrush domain pull: %d keywords", rows_saved)
        return rows_saved

    except Exception as e:
        log_pull("semrush_domain", "error", rows_saved, str(e), started=started)
        log.error("Semrush domain pull failed: %s", e)
        raise


def pull_competitor_gap(competitor: str, database: str = None) -> int:
    """Pull keywords competitor ranks for that we don't."""
    started = datetime.now()
    database = database or cfg.SEMRUSH_DB
    rows_saved = 0

    log.info("Pulling Semrush gap: %s vs %s", cfg.DOMAIN, competitor)
    try:
        raw = _get({
            "type": "domain_organic_organic",
            "domains[0]": cfg.DOMAIN,
            "domains[1]": competitor,
            "database": database,
            "display_limit": 5000,
            "display_filter": "+|Po|Lt|11",
            "export_columns": "Ph,P0,P1,Nq,Cp,Kd",
        })

        records = []
        for r in _parse_csv(raw):
            kw = r.get("Keyword", "")
            if not kw:
                continue
            records.append((
                kw,
                database,
                int(r.get("Search Volume", 0) or 0),
                int(r.get("Keyword Difficulty Index", 0) or 0),
                float(r.get("CPC", 0) or 0),
                0, None, None,
                competitor,
                int(r.get(f"Position ({competitor})", 0) or 0),
            ))

        with db() as conn:
            conn.executemany(
                """INSERT OR REPLACE INTO semrush_keywords
                   (keyword, database, volume, difficulty, cpc, competition,
                    intent, our_position, our_url, competitor, competitor_position)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
                records,
            )
        rows_saved = len(records)
        log_pull(f"semrush_gap_{competitor}", "success", rows_saved, started=started)
        return rows_saved

    except Exception as e:
        log_pull(f"semrush_gap_{competitor}", "error", rows_saved, str(e), started=started)
        log.error("Semrush gap pull failed: %s", e)
        raise


def pull_all_competitors(delay: float = 1.0) -> int:
    total = 0
    for competitor in cfg.COMPETITORS:
        total += pull_competitor_gap(competitor)
        time.sleep(delay)
    return total


def get_keyword_opportunities(
    max_difficulty: int = 60,
    min_volume: int = 100,
    max_our_position: int = 30,
) -> list[dict]:
    """Keywords we're ranking 4-30 with good volume and manageable difficulty."""
    with db() as conn:
        rows = conn.execute(
            """SELECT keyword, volume, difficulty, cpc, intent,
                      our_position, our_url,
                      MIN(competitor_position) AS best_competitor_pos
               FROM semrush_keywords
               WHERE difficulty <= ?
                 AND volume >= ?
                 AND our_position BETWEEN 4 AND ?
               GROUP BY keyword
               ORDER BY volume DESC""",
            (max_difficulty, min_volume, max_our_position),
        ).fetchall()
    return [dict(r) for r in rows]


def get_competitor_gap_keywords(competitor: Optional[str] = None, limit: int = 200) -> list[dict]:
    """Keywords where competitor ranks but we don't (position NULL or > 30)."""
    with db() as conn:
        query = """
            SELECT keyword, volume, difficulty, cpc, competitor, competitor_position
            FROM semrush_keywords
            WHERE (our_position IS NULL OR our_position > 30)
              AND competitor_position BETWEEN 1 AND 10
              AND volume >= 200
        """
        params = []
        if competitor:
            query += " AND competitor = ?"
            params.append(competitor)
        query += " ORDER BY volume DESC LIMIT ?"
        params.append(limit)
        rows = conn.execute(query, params).fetchall()
    return [dict(r) for r in rows]
