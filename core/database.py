"""
Single source of truth: SQLite schema + helpers.
Every module reads/writes through here — no raw SQL elsewhere.
"""
import sqlite3
import logging
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

from core.config import cfg

log = logging.getLogger(__name__)


def get_connection() -> sqlite3.Connection:
    cfg.DATA_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(cfg.DATABASE_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


@contextmanager
def db():
    conn = get_connection()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


# ─── Schema ───────────────────────────────────────────────────────────────────

SCHEMA = """
-- ── GSC ─────────────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS gsc_queries (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    date        TEXT NOT NULL,
    query       TEXT NOT NULL,
    page        TEXT NOT NULL,
    country     TEXT,
    device      TEXT,
    clicks      INTEGER DEFAULT 0,
    impressions INTEGER DEFAULT 0,
    ctr         REAL DEFAULT 0,
    position    REAL DEFAULT 0,
    pulled_at   TEXT DEFAULT (datetime('now')),
    UNIQUE(date, query, page, country, device)
);

CREATE INDEX IF NOT EXISTS idx_gsc_query    ON gsc_queries(query);
CREATE INDEX IF NOT EXISTS idx_gsc_page     ON gsc_queries(page);
CREATE INDEX IF NOT EXISTS idx_gsc_date     ON gsc_queries(date);
CREATE INDEX IF NOT EXISTS idx_gsc_position ON gsc_queries(position);

-- ── GA4 ──────────────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS ga4_pages (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    date            TEXT NOT NULL,
    page_path       TEXT NOT NULL,
    sessions        INTEGER DEFAULT 0,
    engaged_sessions INTEGER DEFAULT 0,
    conversions     INTEGER DEFAULT 0,
    revenue         REAL DEFAULT 0,
    bounce_rate     REAL DEFAULT 0,
    avg_session_duration REAL DEFAULT 0,
    pulled_at       TEXT DEFAULT (datetime('now')),
    UNIQUE(date, page_path)
);

CREATE INDEX IF NOT EXISTS idx_ga4_page ON ga4_pages(page_path);
CREATE INDEX IF NOT EXISTS idx_ga4_date ON ga4_pages(date);

-- ── Semrush Keywords ─────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS semrush_keywords (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    keyword         TEXT NOT NULL,
    database        TEXT NOT NULL DEFAULT 'uk',
    volume          INTEGER DEFAULT 0,
    difficulty      INTEGER DEFAULT 0,
    cpc             REAL DEFAULT 0,
    competition     REAL DEFAULT 0,
    intent          TEXT,
    our_position    INTEGER,
    our_url         TEXT,
    competitor      TEXT,
    competitor_position INTEGER,
    pulled_at       TEXT DEFAULT (datetime('now')),
    UNIQUE(keyword, database, competitor)
);

CREATE INDEX IF NOT EXISTS idx_sem_keyword ON semrush_keywords(keyword);
CREATE INDEX IF NOT EXISTS idx_sem_volume  ON semrush_keywords(volume);

-- ── Opportunity Scores ───────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS opportunities (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    keyword             TEXT NOT NULL,
    page                TEXT,
    opp_score           REAL NOT NULL,
    revenue_potential   REAL DEFAULT 0,
    ranking_gap_score   REAL DEFAULT 0,
    competition_gap     REAL DEFAULT 0,
    intent_score        REAL DEFAULT 0,
    effort_penalty      REAL DEFAULT 0,
    current_position    REAL,
    search_volume       INTEGER,
    keyword_difficulty  INTEGER,
    estimated_rev_uplift REAL DEFAULT 0,
    recommendation      TEXT,
    status              TEXT DEFAULT 'new',
    asana_task_id       TEXT,
    scored_at           TEXT DEFAULT (datetime('now')),
    UNIQUE(keyword, page)
);

CREATE INDEX IF NOT EXISTS idx_opp_score  ON opportunities(opp_score DESC);
CREATE INDEX IF NOT EXISTS idx_opp_status ON opportunities(status);

-- ── Technical Issues (Screaming Frog) ────────────────────────────────────────
CREATE TABLE IF NOT EXISTS crawl_issues (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    crawl_date      TEXT NOT NULL,
    url             TEXT NOT NULL,
    issue_type      TEXT NOT NULL,
    issue_detail    TEXT,
    severity        TEXT DEFAULT 'medium',
    http_status     INTEGER,
    title           TEXT,
    meta_description TEXT,
    word_count      INTEGER,
    page_speed_score INTEGER,
    traffic_impact  REAL DEFAULT 0,
    fix_brief       TEXT,
    status          TEXT DEFAULT 'open',
    asana_task_id   TEXT,
    UNIQUE(crawl_date, url, issue_type)
);

CREATE INDEX IF NOT EXISTS idx_crawl_url      ON crawl_issues(url);
CREATE INDEX IF NOT EXISTS idx_crawl_severity ON crawl_issues(severity);
CREATE INDEX IF NOT EXISTS idx_crawl_status   ON crawl_issues(status);

-- ── Reviews ──────────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS reviews (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    source          TEXT NOT NULL,
    review_id       TEXT NOT NULL,
    rating          INTEGER,
    title           TEXT,
    body            TEXT NOT NULL,
    author          TEXT,
    location        TEXT,
    date            TEXT,
    language        TEXT DEFAULT 'en',
    sentiment_score REAL,
    topics          TEXT,           -- JSON array
    keywords        TEXT,           -- JSON array
    questions       TEXT,           -- JSON array
    pain_points     TEXT,           -- JSON array
    processed       INTEGER DEFAULT 0,
    imported_at     TEXT DEFAULT (datetime('now')),
    UNIQUE(source, review_id)
);

CREATE INDEX IF NOT EXISTS idx_reviews_source    ON reviews(source);
CREATE INDEX IF NOT EXISTS idx_reviews_rating    ON reviews(rating);
CREATE INDEX IF NOT EXISTS idx_reviews_processed ON reviews(processed);

-- ── Review Insights (aggregated) ─────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS review_insights (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    insight_type    TEXT NOT NULL,  -- 'topic', 'question', 'keyword', 'pain_point'
    value           TEXT NOT NULL,
    frequency       INTEGER DEFAULT 1,
    avg_sentiment   REAL,
    example_review_ids TEXT,        -- JSON array
    content_opportunity TEXT,       -- Claude-generated content brief
    mapped_gsc_query TEXT,          -- matching GSC query if found
    gsc_impressions INTEGER DEFAULT 0,
    created_at      TEXT DEFAULT (datetime('now')),
    updated_at      TEXT DEFAULT (datetime('now')),
    UNIQUE(insight_type, value)
);

-- ── Competitor Pages ──────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS competitor_pages (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    competitor      TEXT NOT NULL,
    url             TEXT NOT NULL,
    title           TEXT,
    word_count      INTEGER,
    first_seen      TEXT,
    last_seen       TEXT DEFAULT (datetime('now')),
    is_new          INTEGER DEFAULT 1,
    keywords        TEXT,           -- JSON array
    threat_score    REAL DEFAULT 0,
    UNIQUE(competitor, url)
);

-- ── GBP Metrics ──────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS gbp_metrics (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    date            TEXT NOT NULL,
    location_id     TEXT NOT NULL,
    location_name   TEXT,
    views_maps      INTEGER DEFAULT 0,
    views_search    INTEGER DEFAULT 0,
    clicks_website  INTEGER DEFAULT 0,
    clicks_call     INTEGER DEFAULT 0,
    clicks_driving  INTEGER DEFAULT 0,
    avg_rating      REAL,
    review_count    INTEGER DEFAULT 0,
    pulled_at       TEXT DEFAULT (datetime('now')),
    UNIQUE(date, location_id)
);

-- ── Ranking History (for trend / predictive) ─────────────────────────────────
CREATE TABLE IF NOT EXISTS ranking_history (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    date        TEXT NOT NULL,
    keyword     TEXT NOT NULL,
    position    REAL,
    page        TEXT,
    UNIQUE(date, keyword)
);

-- ── SERP Features ────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS serp_features (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    date            TEXT NOT NULL,
    keyword         TEXT NOT NULL,
    feature_type    TEXT NOT NULL,  -- 'featured_snippet','paa','local_pack','image'
    we_own          INTEGER DEFAULT 0,
    competitor_owns TEXT,
    UNIQUE(date, keyword, feature_type)
);

-- ── Alerts ───────────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS alerts (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    alert_type      TEXT NOT NULL,
    severity        TEXT NOT NULL DEFAULT 'warning',
    title           TEXT NOT NULL,
    detail          TEXT,
    entity          TEXT,           -- url or keyword affected
    metric_before   REAL,
    metric_after    REAL,
    acknowledged    INTEGER DEFAULT 0,
    created_at      TEXT DEFAULT (datetime('now'))
);

-- ── Asana Sync Log ───────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS asana_tasks (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    asana_task_id   TEXT UNIQUE NOT NULL,
    task_type       TEXT NOT NULL,  -- 'opportunity','crawl_issue','content_brief'
    entity_id       INTEGER,
    title           TEXT,
    status          TEXT DEFAULT 'open',
    created_at      TEXT DEFAULT (datetime('now')),
    completed_at    TEXT
);

-- ── Pull Log ─────────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS pull_log (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    source      TEXT NOT NULL,
    status      TEXT NOT NULL,
    rows_pulled INTEGER DEFAULT 0,
    error       TEXT,
    started_at  TEXT,
    finished_at TEXT DEFAULT (datetime('now'))
);
"""


def init_db() -> None:
    with db() as conn:
        conn.executescript(SCHEMA)
    log.info("Database initialised at %s", cfg.DATABASE_PATH)


def log_pull(source: str, status: str, rows: int = 0, error: str = None, started: datetime = None):
    with db() as conn:
        conn.execute(
            """INSERT INTO pull_log(source, status, rows_pulled, error, started_at)
               VALUES (?,?,?,?,?)""",
            (source, status, rows, error, started.isoformat() if started else None),
        )


def create_alert(alert_type: str, title: str, detail: str = None,
                 entity: str = None, severity: str = "warning",
                 before: float = None, after: float = None):
    with db() as conn:
        conn.execute(
            """INSERT INTO alerts(alert_type, severity, title, detail, entity, metric_before, metric_after)
               VALUES (?,?,?,?,?,?,?)""",
            (alert_type, severity, title, detail, entity, before, after),
        )
    log.warning("ALERT [%s] %s — %s", severity, title, entity)
