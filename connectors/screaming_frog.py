"""Screaming Frog CLI connector — triggers crawls and imports results."""
import csv
import logging
import subprocess
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Optional

from core.config import cfg
from core.database import db, log_pull

log = logging.getLogger(__name__)

ISSUE_SEVERITY = {
    "Missing title": "high",
    "Duplicate title": "high",
    "Missing meta description": "medium",
    "Duplicate meta description": "medium",
    "404 response code": "critical",
    "500 response code": "critical",
    "Redirect chain": "medium",
    "Thin content": "medium",
    "Duplicate content": "high",
    "Missing H1": "medium",
    "Multiple H1s": "low",
    "Broken link": "high",
    "Missing alt text": "low",
    "Slow page": "medium",
    "Large page size": "low",
    "Missing canonical": "medium",
    "Non-indexable": "high",
}


def run_crawl(target_url: Optional[str] = None, output_dir: Optional[Path] = None) -> Path:
    """Trigger a Screaming Frog crawl via CLI. Returns export directory."""
    target = target_url or f"https://www.{cfg.DOMAIN}"
    export_dir = output_dir or cfg.DATA_DIR / "raw" / f"crawl_{datetime.now().strftime('%Y%m%d_%H%M')}"
    export_dir.mkdir(parents=True, exist_ok=True)

    log.info("Starting Screaming Frog crawl: %s", target)
    cmd = [
        cfg.SF_CLI_PATH,
        "--headless",
        "--crawl", target,
        "--output-folder", str(export_dir),
        "--export-format", "csv",
        "--export-tabs", "Internal:All,Response Codes:All,Page Titles:All,Meta Description:All,H1:All,Images:Missing Alt Text,Links:All",
        "--save-crawl",
    ]

    result = subprocess.run(cmd, capture_output=True, text=True, timeout=3600)
    if result.returncode != 0:
        log.error("Screaming Frog error: %s", result.stderr)
        raise RuntimeError(f"Screaming Frog crawl failed: {result.stderr}")

    log.info("Crawl complete: %s", export_dir)
    return export_dir


def import_crawl_export(export_dir: Path, crawl_date: Optional[str] = None) -> int:
    """Import CSV exports from a Screaming Frog crawl into the database."""
    crawl_date = crawl_date or datetime.now().strftime("%Y-%m-%d")
    rows_saved = 0
    started = datetime.now()

    issue_map: dict[str, dict] = {}

    # ── Internal All ──────────────────────────────────────────────────────────
    internal_file = export_dir / "internal_all.csv"
    if internal_file.exists():
        with open(internal_file, encoding="utf-8-sig") as f:
            for row in csv.DictReader(f):
                url = row.get("Address", "")
                if not url:
                    continue
                issue_map.setdefault(url, {
                    "url": url,
                    "http_status": int(row.get("Status Code", 0) or 0),
                    "title": row.get("Title 1", ""),
                    "word_count": int(row.get("Word Count", 0) or 0),
                    "issues": [],
                })

    # ── Response Codes ────────────────────────────────────────────────────────
    for filename, issue_type in [
        ("response_codes_4xx.csv", "404 response code"),
        ("response_codes_5xx.csv", "500 response code"),
        ("response_codes_3xx.csv", "Redirect chain"),
    ]:
        f = export_dir / filename
        if not f.exists():
            continue
        with open(f, encoding="utf-8-sig") as fh:
            for row in csv.DictReader(fh):
                url = row.get("Address", "")
                if url in issue_map:
                    issue_map[url]["issues"].append(issue_type)

    # ── Page Titles ───────────────────────────────────────────────────────────
    for filename, issue_type in [
        ("page_titles_missing.csv", "Missing title"),
        ("page_titles_duplicate.csv", "Duplicate title"),
    ]:
        f = export_dir / filename
        if not f.exists():
            continue
        with open(f, encoding="utf-8-sig") as fh:
            for row in csv.DictReader(fh):
                url = row.get("Address", "")
                if url in issue_map:
                    issue_map[url]["issues"].append(issue_type)

    # ── Meta Descriptions ─────────────────────────────────────────────────────
    for filename, issue_type in [
        ("meta_description_missing.csv", "Missing meta description"),
        ("meta_description_duplicate.csv", "Duplicate meta description"),
    ]:
        f = export_dir / filename
        if not f.exists():
            continue
        with open(f, encoding="utf-8-sig") as fh:
            for row in csv.DictReader(fh):
                url = row.get("Address", "")
                if url in issue_map:
                    issue_map[url]["issues"].append(issue_type)

    # ── Write to DB ───────────────────────────────────────────────────────────
    records = []
    for url, data in issue_map.items():
        for issue in data.get("issues", []) or ["No issues"]:
            if issue == "No issues" and len(data.get("issues", [])) > 0:
                continue
            severity = ISSUE_SEVERITY.get(issue, "low")
            records.append((
                crawl_date, url, issue, None, severity,
                data.get("http_status"), data.get("title"),
                None, data.get("word_count"), None,
            ))

    if records:
        with db() as conn:
            conn.executemany(
                """INSERT OR REPLACE INTO crawl_issues
                   (crawl_date, url, issue_type, issue_detail, severity,
                    http_status, title, meta_description, word_count, page_speed_score)
                   VALUES (?,?,?,?,?,?,?,?,?,?)""",
                records,
            )
        rows_saved = len(records)

    log_pull("screaming_frog", "success", rows_saved, started=started)
    log.info("Crawl import complete: %d issues", rows_saved)
    return rows_saved


def get_critical_issues(limit: int = 50) -> list[dict]:
    with db() as conn:
        rows = conn.execute(
            """SELECT ci.*, COALESCE(g.clicks, 0) as gsc_clicks
               FROM crawl_issues ci
               LEFT JOIN (
                   SELECT page, SUM(clicks) as clicks
                   FROM gsc_queries
                   WHERE date >= date('now', '-30 days')
                   GROUP BY page
               ) g ON ci.url = g.page
               WHERE ci.status = 'open'
               ORDER BY
                   CASE ci.severity
                       WHEN 'critical' THEN 1
                       WHEN 'high'     THEN 2
                       WHEN 'medium'   THEN 3
                       ELSE 4
                   END,
                   g.clicks DESC
               LIMIT ?""",
            (limit,),
        ).fetchall()
    return [dict(r) for r in rows]
