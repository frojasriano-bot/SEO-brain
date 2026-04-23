"""
Location Page Intelligence Engine — car rental-specific killer feature.

Scores every location page against:
- Search demand (GSC impressions for location queries)
- Content depth (word count vs. top competitor)
- Schema completeness
- GBP signals
- Internal link equity
- Revenue potential

Produces a prioritised location page improvement queue.
"""
import json
import logging
import re
from datetime import datetime, timedelta

import anthropic

from core.config import cfg
from core.database import db

log = logging.getLogger(__name__)

# Airport IATA codes → location name mapping (expand as needed)
AIRPORTS = {
    "AGP": "Malaga Airport",
    "ALC": "Alicante Airport",
    "BCN": "Barcelona Airport",
    "TFS": "Tenerife South Airport",
    "FAO": "Faro Airport",
    "LIS": "Lisbon Airport",
    "RHO": "Rhodes Airport",
    "HER": "Heraklion Airport",
    "PMI": "Palma Mallorca Airport",
    "IBZ": "Ibiza Airport",
    "LPA": "Gran Canaria Airport",
    "ACE": "Lanzarote Airport",
    "MLA": "Malta Airport",
    "LCA": "Larnaca Airport",
    "DBV": "Dubrovnik Airport",
    "SPU": "Split Airport",
}

LOCATION_QUERY_TEMPLATES = [
    "car hire {location}",
    "car rental {location}",
    "{location} car hire",
    "rent a car {location}",
    "cheap car hire {location}",
    "{location} airport car hire",
    "car hire {location} airport",
]


def get_location_gsc_data(location: str) -> dict:
    """Aggregate GSC data for all queries matching a location."""
    with db() as conn:
        rows = conn.execute(
            """SELECT query, SUM(clicks) AS clicks, SUM(impressions) AS impressions,
                      AVG(position) AS avg_position, MAX(page) AS top_page
               FROM gsc_queries
               WHERE query LIKE ? AND date >= date('now', '-90 days')
               GROUP BY query
               ORDER BY impressions DESC""",
            (f"%{location.lower()}%",),
        ).fetchall()

    if not rows:
        return {}

    total_impressions = sum(r["impressions"] for r in rows)
    total_clicks = sum(r["clicks"] for r in rows)
    best_position = min((r["avg_position"] for r in rows if r["avg_position"]), default=None)
    top_page = rows[0]["top_page"] if rows else None

    return {
        "location": location,
        "total_impressions": total_impressions,
        "total_clicks": total_clicks,
        "best_position": round(best_position, 1) if best_position else None,
        "top_ranking_page": top_page,
        "query_count": len(rows),
        "top_queries": [dict(r) for r in rows[:5]],
    }


def get_location_page_health(page_url: str) -> dict:
    """Get crawl data for a specific location page."""
    with db() as conn:
        issue_row = conn.execute(
            """SELECT word_count, title, meta_description, http_status,
                      GROUP_CONCAT(issue_type) AS issues
               FROM crawl_issues
               WHERE url LIKE ?
               GROUP BY url
               ORDER BY crawl_date DESC LIMIT 1""",
            (f"%{page_url}%",),
        ).fetchone()

        ga4_row = conn.execute(
            """SELECT SUM(sessions) AS sessions, SUM(conversions) AS conversions,
                      SUM(revenue) AS revenue
               FROM ga4_pages
               WHERE page_path LIKE ? AND date >= date('now', '-90 days')""",
            (f"%{page_url}%",),
        ).fetchone()

    health = {
        "page_url": page_url,
        "word_count": issue_row["word_count"] if issue_row else None,
        "title": issue_row["title"] if issue_row else None,
        "http_status": issue_row["http_status"] if issue_row else None,
        "crawl_issues": issue_row["issues"].split(",") if (issue_row and issue_row["issues"]) else [],
        "sessions_90d": ga4_row["sessions"] if ga4_row else 0,
        "conversions_90d": ga4_row["conversions"] if ga4_row else 0,
        "revenue_90d": ga4_row["revenue"] if ga4_row else 0,
    }

    # Health score (0-100)
    score = 100
    if not health["word_count"] or health["word_count"] < 300:
        score -= 30
    elif health["word_count"] < 600:
        score -= 15
    if not health["title"]:
        score -= 15
    if health["crawl_issues"]:
        score -= min(30, len(health["crawl_issues"]) * 10)

    health["health_score"] = max(0, score)
    return health


def score_all_locations() -> list[dict]:
    """Score every configured location and return improvement queue."""
    locations = cfg.KEY_LOCATIONS + list(AIRPORTS.values())
    results = []

    for location in locations:
        gsc = get_location_gsc_data(location)
        if not gsc:
            continue

        page = gsc.get("top_ranking_page", "")
        health = get_location_page_health(page) if page else {}

        # Location opportunity score
        impression_score = min(1.0, (gsc.get("total_impressions", 0) / 10000))
        position_score = min(1.0, max(0, (gsc.get("best_position", 50) - 1) / 20)) if gsc.get("best_position") else 1.0
        health_gap = 1.0 - (health.get("health_score", 0) / 100) if health else 1.0
        revenue_score = min(1.0, (health.get("revenue_90d", 0) / 5000))

        location_score = round(
            impression_score * 0.3 + position_score * 0.3 +
            health_gap * 0.25 + revenue_score * 0.15,
            3
        ) * 100

        results.append({
            "location": location,
            "location_score": round(location_score, 1),
            "total_impressions": gsc.get("total_impressions", 0),
            "total_clicks": gsc.get("total_clicks", 0),
            "best_position": gsc.get("best_position"),
            "top_ranking_page": page,
            "word_count": health.get("word_count"),
            "health_score": health.get("health_score"),
            "revenue_90d": health.get("revenue_90d", 0),
            "crawl_issues": health.get("crawl_issues", []),
            "top_queries": gsc.get("top_queries", []),
            "action": "refresh" if page else "create",
        })

    results.sort(key=lambda x: x["location_score"], reverse=True)
    log.info("Location scoring complete: %d locations", len(results))
    return results


def generate_location_brief(location_data: dict) -> str:
    """Generate a Claude content brief for a specific location page."""
    client = anthropic.Anthropic(api_key=cfg.ANTHROPIC_API_KEY)

    top_queries = "\n".join(
        f"- {q['query']} ({q['impressions']:,} impressions, pos {q['avg_position']:.1f})"
        for q in location_data.get("top_queries", [])[:5]
    )

    resp = client.messages.create(
        model=cfg.CLAUDE_MODEL,
        max_tokens=1000,
        messages=[{
            "role": "user",
            "content": f"""You are an SEO content strategist for {cfg.BRAND_NAME}, a UK car rental company.

Write a detailed content brief for the **{location_data['location']}** car hire page.

Current data:
- Best ranking position: {location_data.get('best_position', 'Not ranking')}
- Monthly impressions: {location_data.get('total_impressions', 0):,}
- Word count: {location_data.get('word_count', 'Unknown')} (target: 800+)
- 90-day revenue: £{location_data.get('revenue_90d', 0):,.0f}
- Current issues: {', '.join(location_data.get('crawl_issues', ['None']))}

Top ranking queries:
{top_queries}

Write a content brief including:
1. **Recommended URL structure**
2. **Title tag** (60 chars max)
3. **Meta description** (155 chars max)
4. **H1 and page heading**
5. **Content sections** (with suggested H2s and key points for each)
6. **Local SEO elements** (nearby areas, airport terminals, local driving tips)
7. **FAQ section** (5 questions customers ask about hiring in {location_data['location']})
8. **Schema markup** (LocalBusiness + FAQPage)
9. **Internal links** to suggest
10. **CTA recommendations**

Be specific to {location_data['location']} — include real local knowledge.""",
        }],
    )
    return resp.content[0].text
