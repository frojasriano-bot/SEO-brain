"""
Semantic content gap analysis — identifies entire topic clusters we don't own,
not just missing keywords. Goes beyond Semrush to find strategic blind spots.
"""
import json
import logging
import re
from collections import defaultdict

import anthropic

from core.config import cfg
from core.database import db

log = logging.getLogger(__name__)

# Car rental topic taxonomy — seeded with domain knowledge
TOPIC_TAXONOMY = {
    "Vehicle Types": ["suv hire", "electric car hire", "van hire", "luxury car hire",
                      "convertible hire", "7 seater hire", "minivan hire", "4x4 hire"],
    "Trip Types": ["one way car rental", "long term car rental", "weekend car hire",
                   "airport to airport", "cross border hire", "campervan hire"],
    "Traveller Types": ["under 25 car hire", "young driver hire", "over 70 car hire",
                        "corporate car hire", "family car hire", "disabled driver hire"],
    "Insurance & Terms": ["car hire excess insurance", "full coverage car hire",
                          "car hire deposit", "fuel policy car hire", "additional driver"],
    "Locations": [f"car hire {loc}" for loc in cfg.KEY_LOCATIONS] +
                 [f"{loc} airport car hire" for loc in cfg.KEY_LOCATIONS],
    "Comparison": ["cheapest car hire", "best car hire", "car hire deals",
                   "compare car hire", "car hire price comparison"],
    "Electric & Sustainable": ["electric car rental", "hybrid car hire", "ev rental",
                               "green car hire", "sustainable car hire"],
}


def cluster_gsc_keywords() -> dict[str, list[dict]]:
    """Group all GSC queries into topic clusters using keyword matching + Claude."""
    with db() as conn:
        rows = conn.execute(
            """SELECT query, SUM(impressions) AS impressions, SUM(clicks) AS clicks,
                      AVG(position) AS avg_position
               FROM gsc_queries
               WHERE date >= date('now', '-90 days')
               GROUP BY query
               HAVING impressions > 50
               ORDER BY impressions DESC
               LIMIT 2000"""
        ).fetchall()

    keywords = [dict(r) for r in rows]
    clusters = defaultdict(list)
    unclustered = []

    # First pass: taxonomy matching
    for kw in keywords:
        query = kw["query"].lower()
        matched = False
        for topic, seeds in TOPIC_TAXONOMY.items():
            for seed in seeds:
                if any(word in query for word in seed.split()):
                    clusters[topic].append(kw)
                    matched = True
                    break
            if matched:
                break
        if not matched:
            unclustered.append(kw)

    # Second pass: Claude clusters the unclustered batch
    if unclustered:
        batch = unclustered[:100]
        kw_list = "\n".join(f"- {k['query']}" for k in batch)
        client = anthropic.Anthropic(api_key=cfg.ANTHROPIC_API_KEY)
        resp = client.messages.create(
            model=cfg.CLAUDE_MODEL,
            max_tokens=2000,
            messages=[{
                "role": "user",
                "content": f"""Group these car rental keywords into topic clusters (max 10 clusters).
Return JSON: {{"ClusterName": ["keyword1", "keyword2", ...]}}

Keywords:
{kw_list}

Return ONLY the JSON object.""",
            }],
        )
        try:
            text = resp.content[0].text
            start = text.find("{")
            end = text.rfind("}") + 1
            ai_clusters = json.loads(text[start:end])
            for topic, kws in ai_clusters.items():
                for kw_str in kws:
                    matching = [k for k in batch if k["query"].lower() == kw_str.lower()]
                    clusters[f"AI: {topic}"].extend(matching)
        except Exception as e:
            log.debug("AI clustering parse error: %s", e)
            clusters["Uncategorised"].extend(unclustered)

    return dict(clusters)


def identify_coverage_gaps() -> list[dict]:
    """
    Find topic clusters where:
    - Competitors rank (from Semrush data)
    - We rank poorly or not at all
    - There's meaningful search volume
    """
    with db() as conn:
        # Our coverage: avg position per cluster keyword
        our_keywords = conn.execute(
            """SELECT keyword, MIN(our_position) AS our_position, MAX(volume) AS volume
               FROM semrush_keywords
               WHERE our_position IS NOT NULL
               GROUP BY keyword"""
        ).fetchall()

        # Competitor strong keywords
        competitor_keywords = conn.execute(
            """SELECT keyword, competitor, competitor_position, MAX(volume) AS volume
               FROM semrush_keywords
               WHERE competitor_position BETWEEN 1 AND 5
                 AND (our_position IS NULL OR our_position > 10)
                 AND volume >= 200
               GROUP BY keyword
               ORDER BY volume DESC
               LIMIT 500"""
        ).fetchall()

    our_map = {r["keyword"]: r["our_position"] for r in our_keywords}

    gaps = []
    for r in competitor_keywords:
        kw = r["keyword"]
        our_pos = our_map.get(kw, None)

        # Classify into topic
        topic = "Other"
        for t, seeds in TOPIC_TAXONOMY.items():
            if any(s in kw.lower() for s in seeds):
                topic = t
                break

        gaps.append({
            "keyword": kw,
            "topic_cluster": topic,
            "our_position": our_pos,
            "competitor": r["competitor"],
            "competitor_position": r["competitor_position"],
            "volume": r["volume"],
            "gap_severity": "critical" if not our_pos else (
                "high" if our_pos > 20 else "medium"
            ),
        })

    # Aggregate by topic
    topic_gaps = defaultdict(lambda: {"keywords": [], "total_volume": 0, "avg_competitor_pos": 0})
    for gap in gaps:
        t = gap["topic_cluster"]
        topic_gaps[t]["keywords"].append(gap)
        topic_gaps[t]["total_volume"] += gap["volume"] or 0

    result = sorted(
        [{"topic": t, **v} for t, v in topic_gaps.items()],
        key=lambda x: x["total_volume"],
        reverse=True,
    )

    log.info("Content gap analysis: %d topic gaps found", len(result))
    return result


def generate_topic_brief(topic: str, gap_keywords: list[dict]) -> str:
    """Generate a content strategy brief for a topic cluster gap."""
    client = anthropic.Anthropic(api_key=cfg.ANTHROPIC_API_KEY)

    kw_summary = "\n".join(
        f"- {k['keyword']} (vol: {k.get('volume',0):,}, competitor pos: {k.get('competitor_position','?')})"
        for k in gap_keywords[:10]
    )

    resp = client.messages.create(
        model=cfg.CLAUDE_MODEL,
        max_tokens=800,
        messages=[{
            "role": "user",
            "content": f"""You are an SEO content strategist for {cfg.BRAND_NAME}, a UK car rental company.

We have a content gap in the topic cluster: **{topic}**

Keywords we're missing (competitor ranks, we don't):
{kw_summary}

Write a content strategy brief (max 200 words):
1. What page(s) to create or optimise
2. Key headings and content sections to include
3. Schema markup to implement
4. Internal linking opportunities
5. Estimated timeline to rank

Be specific to car rental and the {topic} cluster.""",
        }],
    )
    return resp.content[0].text


def get_cannibalization_issues() -> list[dict]:
    """Find keywords where multiple pages compete against each other."""
    with db() as conn:
        rows = conn.execute(
            """SELECT query,
                      COUNT(DISTINCT page) AS page_count,
                      GROUP_CONCAT(DISTINCT page) AS pages,
                      AVG(position) AS avg_position,
                      SUM(clicks) AS total_clicks
               FROM gsc_queries
               WHERE date >= date('now', '-30 days')
               GROUP BY query
               HAVING page_count > 1
                  AND total_clicks > 10
               ORDER BY total_clicks DESC
               LIMIT 100"""
        ).fetchall()

    issues = []
    for r in rows:
        pages = r["pages"].split(",") if r["pages"] else []
        issues.append({
            "keyword": r["query"],
            "competing_pages": pages,
            "page_count": r["page_count"],
            "avg_position": round(r["avg_position"], 1),
            "monthly_clicks": r["total_clicks"],
            "recommendation": "consolidate" if r["page_count"] > 2 else "differentiate",
        })

    log.info("Cannibalization check: %d issues found", len(issues))
    return issues
