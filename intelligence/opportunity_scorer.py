"""
The crown jewel: cross-correlates GSC + GA4 + Semrush to score every keyword
by revenue-weighted opportunity and rank them into an actionable queue.

OppScore = (revenue_potential × w1 + ranking_gap × w2 +
            competition_gap × w3 + intent_score × w4) - effort_penalty × w5
"""
import logging
import math
from datetime import datetime
from typing import Optional

import anthropic

from core.config import cfg
from core.database import db

log = logging.getLogger(__name__)

WEIGHTS = cfg.SCORING["weights"]
THRESHOLDS = cfg.SCORING["thresholds"]

# Commercial intent values (Semrush intent codes)
INTENT_VALUES = {
    "Transactional": 1.0,
    "Commercial": 0.85,
    "Navigational": 0.4,
    "Informational": 0.25,
}


class OpportunityScorer:
    def __init__(self):
        self._gsc_data: dict = {}       # keyword → {impressions, clicks, position}
        self._ga4_conv: dict = {}        # page → conv_rate
        self._ga4_revenue: dict = {}     # page → revenue_30d
        self._sem_data: dict = {}        # keyword → {volume, difficulty, intent}
        self._avg_revenue_per_conv: float = 0.0

    def load_data(self):
        log.info("Loading scoring data from DB...")
        with db() as conn:
            # GSC — aggregate 90 days
            rows = conn.execute(
                """SELECT query,
                          SUM(clicks)      AS clicks,
                          SUM(impressions) AS impressions,
                          AVG(position)    AS avg_position,
                          MAX(page)        AS top_page
                   FROM gsc_queries
                   WHERE date >= date('now', '-90 days')
                   GROUP BY query"""
            ).fetchall()
            self._gsc_data = {
                r["query"]: dict(r) for r in rows
            }

            # GA4 — conv rate + revenue by page
            rows = conn.execute(
                """SELECT page_path,
                          CASE WHEN SUM(sessions) > 0
                               THEN CAST(SUM(conversions) AS REAL)/SUM(sessions)
                               ELSE 0 END AS conv_rate,
                          SUM(revenue) AS revenue,
                          SUM(sessions) AS sessions
                   FROM ga4_pages
                   WHERE date >= date('now', '-90 days')
                   GROUP BY page_path"""
            ).fetchall()
            self._ga4_conv = {r["page_path"]: r["conv_rate"] for r in rows}
            self._ga4_revenue = {r["page_path"]: r["revenue"] for r in rows}

            # Average revenue per conversion (site-wide)
            rev_row = conn.execute(
                """SELECT CASE WHEN SUM(conversions) > 0
                               THEN SUM(revenue)/SUM(conversions)
                               ELSE 0 END AS avg_rev
                   FROM ga4_pages
                   WHERE date >= date('now', '-90 days')"""
            ).fetchone()
            self._avg_revenue_per_conv = rev_row["avg_rev"] if rev_row else 0

            # Semrush
            rows = conn.execute(
                """SELECT keyword, MAX(volume) AS volume,
                          MAX(difficulty) AS difficulty,
                          MAX(cpc) AS cpc,
                          MAX(intent) AS intent,
                          MIN(our_position) AS our_position,
                          MAX(our_url) AS our_url
                   FROM semrush_keywords
                   GROUP BY keyword"""
            ).fetchall()
            self._sem_data = {r["keyword"]: dict(r) for r in rows}

        log.info(
            "Loaded: %d GSC queries, %d GA4 pages, %d Semrush keywords",
            len(self._gsc_data), len(self._ga4_conv), len(self._sem_data),
        )

    def _revenue_potential(self, keyword: str, page: Optional[str]) -> float:
        """Estimated monthly revenue if we reach position 1."""
        sem = self._sem_data.get(keyword, {})
        volume = sem.get("volume") or self._gsc_data.get(keyword, {}).get("impressions", 0) / 3
        if not volume:
            return 0.0

        # CTR at position 1 ≈ 0.28 (industry average for car rental SERPs)
        estimated_clicks_p1 = volume * 0.28
        conv_rate = self._ga4_conv.get(page or "", 0) or 0.015  # fallback 1.5%
        avg_rev = self._avg_revenue_per_conv or 150  # fallback £150/booking

        return estimated_clicks_p1 * conv_rate * avg_rev

    def _ranking_gap_score(self, keyword: str) -> float:
        """0-1 score: how much room to improve. pos1=0, pos20+=1."""
        gsc = self._gsc_data.get(keyword, {})
        sem = self._sem_data.get(keyword, {})
        position = (
            gsc.get("avg_position")
            or sem.get("our_position")
            or 100
        )
        if position <= 1:
            return 0.0
        # Logarithmic: pos 2 ≈ 0.1, pos 5 ≈ 0.5, pos 10 ≈ 0.8, pos 20+ ≈ 1.0
        return min(1.0, math.log(position, 20))

    def _competition_gap(self, keyword: str) -> float:
        """0-1: lower difficulty = higher opportunity."""
        sem = self._sem_data.get(keyword, {})
        difficulty = sem.get("difficulty") or 50
        return max(0.0, 1.0 - (difficulty / 100))

    def _intent_score(self, keyword: str) -> float:
        sem = self._sem_data.get(keyword, {})
        intent = sem.get("intent") or ""
        for k, v in INTENT_VALUES.items():
            if k.lower() in intent.lower():
                return v
        kw_lower = keyword.lower()
        if any(w in kw_lower for w in ["hire", "rental", "rent", "book", "cheap", "deal", "price"]):
            return 0.9
        if any(w in kw_lower for w in ["best", "compare", "review", "top"]):
            return 0.7
        return 0.4

    def _effort_penalty(self, keyword: str, page: Optional[str]) -> float:
        """0-1: higher = more effort required (reduces score)."""
        sem = self._sem_data.get(keyword, {})
        difficulty = sem.get("difficulty") or 50
        position = self._gsc_data.get(keyword, {}).get("avg_position") or 100

        # No page = need to create content (high effort)
        has_page = bool(page and page != "")
        effort = (difficulty / 100) * 0.6 + (0.4 if not has_page else 0.1)
        return min(1.0, effort)

    def score_keyword(self, keyword: str, page: Optional[str] = None) -> dict:
        sem = self._sem_data.get(keyword, {})
        gsc = self._gsc_data.get(keyword, {})
        page = page or gsc.get("top_page") or sem.get("our_url") or ""

        rev_pot = self._revenue_potential(keyword, page)
        rank_gap = self._ranking_gap_score(keyword)
        comp_gap = self._competition_gap(keyword)
        intent = self._intent_score(keyword)
        effort = self._effort_penalty(keyword, page)

        raw_score = (
            rev_pot / max(rev_pot, 1) * WEIGHTS["revenue_potential"]  # normalise
            + rank_gap * WEIGHTS["ranking_gap"]
            + comp_gap * WEIGHTS["competition_gap"]
            + intent * WEIGHTS["intent_score"]
            - effort * WEIGHTS["effort_penalty"]
        )

        # Scale 0-100 with revenue as primary driver
        rev_factor = min(1.0, math.log1p(rev_pot) / math.log1p(50000))
        opp_score = round(
            (raw_score * 0.5 + rev_factor * 0.5) * 100, 2
        )

        current_position = (
            gsc.get("avg_position") or sem.get("our_position") or None
        )

        # Estimate uplift: revenue delta between current CTR and position-1 CTR
        volume = sem.get("volume") or (gsc.get("impressions", 0) / 3)
        conv_rate = self._ga4_conv.get(page, 0) or 0.015
        avg_rev = self._avg_revenue_per_conv or 150
        current_ctr = (
            (gsc.get("clicks", 0) / gsc.get("impressions", 1))
            if gsc.get("impressions")
            else 0
        )
        revenue_now = volume * current_ctr * conv_rate * avg_rev
        revenue_p1 = volume * 0.28 * conv_rate * avg_rev
        estimated_uplift = max(0.0, revenue_p1 - revenue_now)

        return {
            "keyword": keyword,
            "page": page,
            "opp_score": opp_score,
            "revenue_potential": round(rev_pot, 2),
            "ranking_gap_score": round(rank_gap, 3),
            "competition_gap": round(comp_gap, 3),
            "intent_score": round(intent, 3),
            "effort_penalty": round(effort, 3),
            "current_position": round(current_position, 1) if current_position else None,
            "search_volume": int(volume or 0),
            "keyword_difficulty": sem.get("difficulty"),
            "estimated_rev_uplift": round(estimated_uplift, 2),
        }

    def run(self, limit: int = 500) -> list[dict]:
        """Score all known keywords and write to opportunities table."""
        self.load_data()
        all_keywords = set(self._gsc_data.keys()) | set(self._sem_data.keys())
        log.info("Scoring %d unique keywords...", len(all_keywords))

        scored = []
        for kw in all_keywords:
            try:
                result = self.score_keyword(kw)
                scored.append(result)
            except Exception as e:
                log.debug("Scoring failed for '%s': %s", kw, e)

        scored.sort(key=lambda x: x["opp_score"], reverse=True)

        # Persist to DB
        with db() as conn:
            conn.executemany(
                """INSERT OR REPLACE INTO opportunities
                   (keyword, page, opp_score, revenue_potential, ranking_gap_score,
                    competition_gap, intent_score, effort_penalty, current_position,
                    search_volume, keyword_difficulty, estimated_rev_uplift, scored_at)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?,datetime('now'))""",
                [
                    (
                        s["keyword"], s["page"], s["opp_score"], s["revenue_potential"],
                        s["ranking_gap_score"], s["competition_gap"], s["intent_score"],
                        s["effort_penalty"], s["current_position"], s["search_volume"],
                        s["keyword_difficulty"], s["estimated_rev_uplift"],
                    )
                    for s in scored[:limit]
                ],
            )

        log.info("Scored and saved top %d opportunities", min(limit, len(scored)))
        return scored[:limit]


def get_top_opportunities(limit: int = 50, status: str = "new") -> list[dict]:
    with db() as conn:
        rows = conn.execute(
            """SELECT * FROM opportunities
               WHERE status = ?
               ORDER BY opp_score DESC
               LIMIT ?""",
            (status, limit),
        ).fetchall()
    return [dict(r) for r in rows]


def generate_recommendation(opp: dict) -> str:
    """Use Claude to write a concise fix brief for an opportunity."""
    client = anthropic.Anthropic(api_key=cfg.ANTHROPIC_API_KEY)

    prompt = f"""You are an expert SEO strategist for {cfg.BRAND_NAME}, a car rental company.

Write a concise, actionable SEO recommendation (max 150 words) for this opportunity:

Keyword: {opp['keyword']}
Current Position: {opp.get('current_position', 'Not ranking')}
Search Volume: {opp.get('search_volume', 0):,}/mo
Keyword Difficulty: {opp.get('keyword_difficulty', 'Unknown')}/100
Estimated Revenue Uplift: £{opp.get('estimated_rev_uplift', 0):,.0f}/month
Target Page: {opp.get('page', 'New page needed')}
Opportunity Score: {opp['opp_score']:.0f}/100

Include: what to optimise (title, content, schema, links), why this keyword matters for a car rental business, and one specific quick win.
Be direct and specific. No fluff."""

    resp = client.messages.create(
        model=cfg.CLAUDE_MODEL,
        max_tokens=300,
        messages=[{"role": "user", "content": prompt}],
    )
    return resp.content[0].text


def enrich_top_opportunities(limit: int = 20):
    """Add Claude-generated recommendations to top opportunities."""
    with db() as conn:
        rows = conn.execute(
            """SELECT * FROM opportunities
               WHERE recommendation IS NULL
               ORDER BY opp_score DESC
               LIMIT ?""",
            (limit,),
        ).fetchall()

    for row in rows:
        opp = dict(row)
        try:
            rec = generate_recommendation(opp)
            with db() as conn:
                conn.execute(
                    "UPDATE opportunities SET recommendation=? WHERE id=?",
                    (rec, opp["id"]),
                )
            log.info("Enriched opportunity: %s", opp["keyword"])
        except Exception as e:
            log.error("Failed to enrich %s: %s", opp["keyword"], e)
