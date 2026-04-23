"""
Competitor Intelligence Feed — monitors competitor new pages weekly,
detects strategic moves, and alerts when they publish on our keywords.
"""
import json
import logging
from datetime import datetime, timedelta

import requests
from bs4 import BeautifulSoup

import anthropic
from core.config import cfg
from core.database import db, create_alert

log = logging.getLogger(__name__)

HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; SEOBrain/1.0; +https://bluecarrental.com)"
}


def _fetch_sitemap_urls(domain: str) -> list[str]:
    """Fetch URLs from competitor sitemap."""
    urls = []
    for sitemap_path in ["/sitemap.xml", "/sitemap_index.xml", "/sitemaps/sitemap.xml"]:
        try:
            resp = requests.get(f"https://{domain}{sitemap_path}", headers=HEADERS, timeout=10)
            if resp.status_code != 200:
                continue
            soup = BeautifulSoup(resp.text, "xml")
            # Handle sitemap index
            for loc in soup.find_all("loc"):
                url = loc.text.strip()
                if url.endswith(".xml"):
                    # Nested sitemap — fetch it
                    try:
                        inner = requests.get(url, headers=HEADERS, timeout=10)
                        inner_soup = BeautifulSoup(inner.text, "xml")
                        urls.extend(l.text.strip() for l in inner_soup.find_all("loc"))
                    except Exception:
                        pass
                else:
                    urls.append(url)
            if urls:
                break
        except Exception as e:
            log.debug("Sitemap fetch failed for %s%s: %s", domain, sitemap_path, e)
    return urls


def _get_page_metadata(url: str) -> dict:
    """Fetch basic metadata from a competitor URL."""
    try:
        resp = requests.get(url, headers=HEADERS, timeout=10)
        soup = BeautifulSoup(resp.text, "html.parser")
        title = soup.find("title")
        words = len(soup.get_text().split())
        return {
            "title": title.text.strip() if title else "",
            "word_count": words,
        }
    except Exception:
        return {"title": "", "word_count": 0}


def track_competitor_new_pages(competitor: str, limit: int = 100) -> list[dict]:
    """Detect new pages on a competitor site since last check."""
    log.info("Tracking new pages for %s", competitor)
    urls = _fetch_sitemap_urls(competitor)
    if not urls:
        log.warning("No sitemap URLs found for %s", competitor)
        return []

    new_pages = []
    with db() as conn:
        existing = set(
            r[0] for r in conn.execute(
                "SELECT url FROM competitor_pages WHERE competitor=?", (competitor,)
            ).fetchall()
        )

    for url in urls[:limit]:
        if url in existing:
            with db() as conn:
                conn.execute(
                    "UPDATE competitor_pages SET last_seen=datetime('now'), is_new=0 WHERE url=? AND competitor=?",
                    (url, competitor),
                )
            continue

        meta = _get_page_metadata(url)
        with db() as conn:
            conn.execute(
                """INSERT OR IGNORE INTO competitor_pages
                   (competitor, url, title, word_count, first_seen, is_new)
                   VALUES (?,?,?,?,datetime('now'),1)""",
                (competitor, url, meta["title"], meta["word_count"]),
            )
        new_pages.append({"url": url, "competitor": competitor, **meta})

    if new_pages:
        log.info("Found %d new %s pages", len(new_pages), competitor)
        create_alert(
            alert_type="competitor_new_pages",
            title=f"🕵️ {competitor}: {len(new_pages)} new pages detected",
            detail=f"New pages may target your keywords. Review in Competitor Intelligence.",
            entity=competitor,
            severity="warning",
        )

    return new_pages


def analyse_competitor_threat(new_pages: list[dict], competitor: str) -> list[dict]:
    """Score new competitor pages by threat level using Claude."""
    if not new_pages:
        return []

    with db() as conn:
        our_keywords = conn.execute(
            """SELECT query FROM gsc_queries
               WHERE date >= date('now', '-30 days')
               GROUP BY query
               ORDER BY SUM(clicks) DESC LIMIT 200"""
        ).fetchall()

    our_top_kws = [r["query"] for r in our_keywords]

    page_list = "\n".join(
        f"- {p['url']} | {p.get('title','')} | {p.get('word_count',0)} words"
        for p in new_pages[:20]
    )
    kw_list = ", ".join(our_top_kws[:50])

    client = anthropic.Anthropic(api_key=cfg.ANTHROPIC_API_KEY)
    resp = client.messages.create(
        model=cfg.CLAUDE_MODEL,
        max_tokens=1500,
        messages=[{
            "role": "user",
            "content": f"""You are an SEO competitive analyst for {cfg.BRAND_NAME}, a UK car rental company.

Competitor {competitor} just published these new pages:
{page_list}

Our top keywords (that we want to protect):
{kw_list}

For each new competitor page, assess:
1. Which of our keywords does this page likely target?
2. Threat level: critical/high/medium/low
3. Recommended response (create competing content, update existing page, etc.)

Return JSON array:
[{{"url": "...", "likely_keywords": [...], "threat_level": "...", "response": "..."}}]

Return ONLY the JSON array.""",
        }],
    )

    try:
        text = resp.content[0].text
        start = text.find("[")
        end = text.rfind("]") + 1
        threats = json.loads(text[start:end])

        # Save threat scores to DB
        for threat in threats:
            with db() as conn:
                conn.execute(
                    """UPDATE competitor_pages
                       SET threat_score=?, keywords=?
                       WHERE url=? AND competitor=?""",
                    (
                        {"critical": 1.0, "high": 0.75, "medium": 0.5, "low": 0.25}.get(
                            threat.get("threat_level", "low"), 0.25
                        ),
                        json.dumps(threat.get("likely_keywords", [])),
                        threat["url"],
                        competitor,
                    ),
                )
        return threats
    except Exception as e:
        log.error("Threat analysis parse error: %s", e)
        return []


def run_competitor_monitoring() -> dict:
    """Run full competitor monitoring across all configured competitors."""
    results = {}
    for competitor in cfg.COMPETITORS[:3]:  # limit to top 3 to avoid rate limits
        try:
            new_pages = track_competitor_new_pages(competitor, limit=50)
            threats = analyse_competitor_threat(new_pages, competitor) if new_pages else []
            results[competitor] = {
                "new_pages": len(new_pages),
                "high_threats": sum(1 for t in threats if t.get("threat_level") in ("critical", "high")),
                "threats": threats[:5],
            }
        except Exception as e:
            log.error("Competitor monitoring failed for %s: %s", competitor, e)
            results[competitor] = {"error": str(e)}

    return results


def get_recent_competitor_activity(days: int = 7) -> list[dict]:
    cutoff = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")
    with db() as conn:
        rows = conn.execute(
            """SELECT * FROM competitor_pages
               WHERE first_seen >= ? AND is_new=1
               ORDER BY threat_score DESC, first_seen DESC
               LIMIT 50""",
            (cutoff,),
        ).fetchall()
    return [dict(r) for r in rows]
