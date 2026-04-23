"""
Review Intelligence — mines 8k reviews with Claude to extract:
  • Topics & themes
  • Customer questions (→ FAQ content)
  • Pain points (→ content opportunities)
  • Exact language used (→ keyword seeds)
  • Sentiment by category
Then maps findings to GSC gaps and generates content briefs.
"""
import json
import logging
from datetime import datetime
from typing import Optional

import anthropic

from core.config import cfg
from core.database import db
from connectors.reviews import get_unprocessed_reviews

log = logging.getLogger(__name__)
BATCH_SIZE = 20  # reviews per Claude call (keeps prompts focused)


def _claude():
    return anthropic.Anthropic(api_key=cfg.ANTHROPIC_API_KEY)


def _extract_insights_batch(reviews: list[dict]) -> list[dict]:
    """Send a batch of reviews to Claude and extract structured insights."""
    review_text = "\n\n".join(
        f"[Review {i+1} | {r['source']} | {r['rating']}★ | {r.get('date', '')}]\n{r['body']}"
        for i, r in enumerate(reviews)
    )

    prompt = f"""You are an SEO intelligence analyst for {cfg.BRAND_NAME}, a car rental company.

Analyse these {len(reviews)} customer reviews and extract structured insights.

REVIEWS:
{review_text}

Return a JSON array where each element corresponds to one review (same order) with:
{{
  "review_index": 0,
  "sentiment_score": -1.0 to 1.0,
  "topics": ["list", "of", "topics"],
  "keywords": ["exact phrases customers use when searching"],
  "questions": ["questions the customer raised or implied"],
  "pain_points": ["specific problems or frustrations mentioned"],
  "positive_signals": ["things customers praised specifically"]
}}

For keywords: extract phrases someone would type into Google (e.g., "car hire Malaga airport", "electric car rental", "under 25 car hire").
For questions: extract implicit or explicit questions (e.g., "Is there a baby seat available?", "Can I return to a different location?").
For pain_points: be specific (e.g., "long wait at pickup desk", "unclear fuel policy", "hidden charges").

Return ONLY the JSON array, no other text."""

    client = _claude()
    resp = client.messages.create(
        model=cfg.CLAUDE_MODEL,
        max_tokens=4096,
        messages=[{"role": "user", "content": prompt}],
        system="You are a precise JSON extractor. Return only valid JSON arrays.",
    )

    try:
        return json.loads(resp.content[0].text)
    except json.JSONDecodeError:
        # Try to extract JSON from response
        text = resp.content[0].text
        start = text.find("[")
        end = text.rfind("]") + 1
        if start >= 0 and end > start:
            return json.loads(text[start:end])
        return []


def process_reviews(limit: int = 500) -> int:
    """Process unprocessed reviews through Claude insight extraction."""
    reviews = get_unprocessed_reviews(limit=limit)
    if not reviews:
        log.info("No unprocessed reviews found")
        return 0

    log.info("Processing %d reviews through Claude...", len(reviews))
    processed_count = 0

    for i in range(0, len(reviews), BATCH_SIZE):
        batch = reviews[i: i + BATCH_SIZE]
        log.info("Processing batch %d/%d", i // BATCH_SIZE + 1, math.ceil(len(reviews) / BATCH_SIZE))

        try:
            insights = _extract_insights_batch(batch)

            for j, insight in enumerate(insights):
                if j >= len(batch):
                    break
                review = batch[j]
                review_id = review["id"]

                # Update review with extracted data
                with db() as conn:
                    conn.execute(
                        """UPDATE reviews SET
                           sentiment_score=?, topics=?, keywords=?,
                           questions=?, pain_points=?, processed=1
                           WHERE id=?""",
                        (
                            insight.get("sentiment_score"),
                            json.dumps(insight.get("topics", [])),
                            json.dumps(insight.get("keywords", [])),
                            json.dumps(insight.get("questions", [])),
                            json.dumps(insight.get("pain_points", [])),
                            review_id,
                        ),
                    )

                    # Aggregate into review_insights table
                    for insight_type, values in [
                        ("topic", insight.get("topics", [])),
                        ("keyword", insight.get("keywords", [])),
                        ("question", insight.get("questions", [])),
                        ("pain_point", insight.get("pain_points", [])),
                    ]:
                        for value in values:
                            if not value or len(value) < 3:
                                continue
                            conn.execute(
                                """INSERT INTO review_insights(insight_type, value, frequency, avg_sentiment, example_review_ids)
                                   VALUES (?,?,1,?,json_array(?))
                                   ON CONFLICT(insight_type, value) DO UPDATE SET
                                       frequency = frequency + 1,
                                       avg_sentiment = (avg_sentiment * frequency + excluded.avg_sentiment) / (frequency + 1),
                                       updated_at = datetime('now')""",
                                (
                                    insight_type,
                                    value.strip(),
                                    insight.get("sentiment_score", 0),
                                    str(review_id),
                                ),
                            )

                processed_count += 1

        except Exception as e:
            log.error("Batch processing failed (batch %d): %s", i // BATCH_SIZE, e)
            continue

    log.info("Review processing complete: %d reviews processed", processed_count)
    return processed_count


import math


def map_insights_to_gsc_gaps() -> int:
    """Match review keywords/questions to GSC queries we're missing."""
    with db() as conn:
        # Get all review keywords
        keywords = conn.execute(
            """SELECT id, value, frequency
               FROM review_insights
               WHERE insight_type IN ('keyword', 'question')
               ORDER BY frequency DESC"""
        ).fetchall()

        # Get all GSC queries with their impressions
        gsc_queries = conn.execute(
            """SELECT query, SUM(impressions) AS impressions, AVG(position) AS avg_position
               FROM gsc_queries
               WHERE date >= date('now', '-90 days')
               GROUP BY query"""
        ).fetchall()

    gsc_map = {r["query"].lower(): dict(r) for r in gsc_queries}
    mapped = 0

    for kw_row in keywords:
        value_lower = kw_row["value"].lower()
        # Fuzzy match — check if any GSC query contains key terms
        matching_gsc = None
        best_overlap = 0

        value_words = set(value_lower.split())
        for gsc_query, gsc_data in gsc_map.items():
            gsc_words = set(gsc_query.split())
            overlap = len(value_words & gsc_words)
            if overlap > best_overlap and overlap >= 2:
                best_overlap = overlap
                matching_gsc = gsc_data

        if matching_gsc:
            with db() as conn:
                conn.execute(
                    """UPDATE review_insights
                       SET mapped_gsc_query=?, gsc_impressions=?
                       WHERE id=?""",
                    (
                        matching_gsc["query"],
                        matching_gsc["impressions"],
                        kw_row["id"],
                    ),
                )
            mapped += 1

    log.info("Mapped %d review insights to GSC queries", mapped)
    return mapped


def generate_faq_content(limit: int = 20) -> list[dict]:
    """Generate FAQ content briefs from top review questions."""
    with db() as conn:
        questions = conn.execute(
            """SELECT ri.*, sk.volume AS semrush_volume, sk.difficulty
               FROM review_insights ri
               LEFT JOIN semrush_keywords sk ON ri.mapped_gsc_query = sk.keyword
               WHERE ri.insight_type = 'question'
                 AND ri.content_opportunity IS NULL
               ORDER BY ri.frequency DESC, ri.gsc_impressions DESC
               LIMIT ?""",
            (limit,),
        ).fetchall()

    if not questions:
        return []

    questions_text = "\n".join(
        f"{i+1}. [{r['frequency']}x asked] {r['value']}"
        for i, r in enumerate(questions)
    )

    client = _claude()
    resp = client.messages.create(
        model=cfg.CLAUDE_MODEL,
        max_tokens=4096,
        messages=[{
            "role": "user",
            "content": f"""You are an SEO content strategist for {cfg.BRAND_NAME}, a UK car rental company.

These are the most frequently asked questions extracted from {cfg.BRAND_NAME} customer reviews:

{questions_text}

For each question, write:
1. An SEO-optimised FAQ answer (50-80 words) — clear, helpful, includes natural keywords
2. A suggested page to add this FAQ to (e.g., /faq, /car-hire-malaga, /terms)
3. The FAQPage schema markup snippet (JSON-LD format)

Return as JSON array:
[{{
  "question_number": 1,
  "question": "...",
  "answer": "...",
  "target_page": "...",
  "schema_snippet": "..."
}}]

Return ONLY the JSON array.""",
        }],
    )

    try:
        text = resp.content[0].text
        start = text.find("[")
        end = text.rfind("]") + 1
        faqs = json.loads(text[start:end])

        # Save content briefs back to DB
        for i, faq in enumerate(faqs):
            if i < len(questions):
                with db() as conn:
                    conn.execute(
                        "UPDATE review_insights SET content_opportunity=? WHERE id=?",
                        (json.dumps(faq), questions[i]["id"]),
                    )
        return faqs
    except Exception as e:
        log.error("FAQ generation failed: %s", e)
        return []


def get_top_insights(insight_type: str = "all", limit: int = 50) -> list[dict]:
    with db() as conn:
        query = """SELECT * FROM review_insights"""
        params = []
        if insight_type != "all":
            query += " WHERE insight_type = ?"
            params.append(insight_type)
        query += " ORDER BY frequency DESC LIMIT ?"
        params.append(limit)
        rows = conn.execute(query, params).fetchall()
    return [dict(r) for r in rows]


def get_review_summary_stats() -> dict:
    with db() as conn:
        stats = conn.execute(
            """SELECT
                   COUNT(*) AS total,
                   COUNT(CASE WHEN processed=1 THEN 1 END) AS processed,
                   AVG(CASE WHEN rating IS NOT NULL THEN rating END) AS avg_rating,
                   AVG(CASE WHEN processed=1 THEN sentiment_score END) AS avg_sentiment,
                   COUNT(CASE WHEN source='google' THEN 1 END) AS google_count,
                   COUNT(CASE WHEN source='trustpilot' THEN 1 END) AS trustpilot_count
               FROM reviews"""
        ).fetchone()
        insight_counts = conn.execute(
            """SELECT insight_type, COUNT(*) AS cnt, SUM(frequency) AS total_freq
               FROM review_insights
               GROUP BY insight_type"""
        ).fetchall()

    return {
        **dict(stats),
        "insights": {r["insight_type"]: {"unique": r["cnt"], "total_mentions": r["total_freq"]} for r in insight_counts},
    }
