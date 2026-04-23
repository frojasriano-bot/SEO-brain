"""
AI Copilot — natural language interface over all SEO Brain data.
Ask it anything about your SEO performance and it queries the DB + responds.
"""
import json
import logging
import sqlite3
from datetime import datetime
from typing import Optional

import anthropic

from core.config import cfg
from core.database import get_connection

log = logging.getLogger(__name__)


SYSTEM_PROMPT = f"""You are the SEO Brain Copilot for {cfg.BRAND_NAME}, an expert AI SEO analyst.

You have access to a SQLite database with these tables:
- gsc_queries: Google Search Console data (query, page, clicks, impressions, ctr, position, date)
- ga4_pages: GA4 organic traffic (page_path, sessions, conversions, revenue, date)
- semrush_keywords: Semrush keyword data (keyword, volume, difficulty, our_position, competitor)
- opportunities: Scored SEO opportunities (keyword, opp_score, estimated_rev_uplift, current_position)
- crawl_issues: Technical issues (url, issue_type, severity, status)
- reviews: Customer reviews (source, rating, body, sentiment_score, topics, keywords)
- review_insights: Aggregated review intelligence (insight_type, value, frequency)
- alerts: Active alerts (alert_type, severity, title, entity)
- ranking_history: Position over time (keyword, position, date)
- gbp_metrics: Google Business Profile metrics
- competitor_pages: Competitor content monitoring

When asked a question:
1. Write a SQL query to answer it
2. Execute it mentally (I'll run it for you)
3. Interpret the results clearly
4. Give a specific, actionable recommendation

Always be specific about numbers, pages, and keywords. Reference actual data from the database.
If data isn't available yet, say so and explain what would need to be pulled first.

Today's date: {datetime.now().strftime('%Y-%m-%d')}
Brand: {cfg.BRAND_NAME} | Domain: {cfg.DOMAIN}
"""

QUERY_PROMPT = """Based on the user's question, generate a SQL query to answer it.
Return ONLY the SQL query, nothing else. The query must be valid SQLite syntax.

User question: {question}

Available tables and key columns:
- gsc_queries: date, query, page, clicks, impressions, ctr, position
- ga4_pages: date, page_path, sessions, conversions, revenue, bounce_rate
- semrush_keywords: keyword, volume, difficulty, our_position, our_url, competitor, competitor_position
- opportunities: keyword, page, opp_score, estimated_rev_uplift, current_position, search_volume, recommendation, status
- crawl_issues: crawl_date, url, issue_type, severity, status, word_count, http_status
- reviews: source, rating, body, sentiment_score, topics, keywords, date
- review_insights: insight_type, value, frequency, avg_sentiment, content_opportunity
- alerts: alert_type, severity, title, detail, entity, created_at, acknowledged
- gbp_metrics: date, location_name, views_search, views_maps, clicks_website

SQL query:"""


class Copilot:
    def __init__(self):
        self.client = anthropic.Anthropic(api_key=cfg.ANTHROPIC_API_KEY)
        self.conversation_history = []

    def _generate_query(self, question: str) -> Optional[str]:
        """Ask Claude to generate a SQL query for the question."""
        resp = self.client.messages.create(
            model=cfg.CLAUDE_MODEL,
            max_tokens=500,
            messages=[{
                "role": "user",
                "content": QUERY_PROMPT.format(question=question),
            }],
        )
        sql = resp.content[0].text.strip()
        # Safety: only allow SELECT
        if not sql.upper().startswith("SELECT"):
            return None
        return sql

    def _execute_query(self, sql: str) -> tuple[list[dict], Optional[str]]:
        """Execute SQL and return (results, error)."""
        try:
            conn = get_connection()
            rows = conn.execute(sql).fetchall()
            conn.close()
            return [dict(r) for r in rows[:100]], None  # cap at 100 rows
        except sqlite3.Error as e:
            return [], str(e)

    def ask(self, question: str) -> str:
        """Process a natural language question and return an answer."""
        self.conversation_history.append({"role": "user", "content": question})

        # Step 1: Generate SQL
        sql = None
        data = []
        sql_error = None

        try:
            sql = self._generate_query(question)
            if sql:
                data, sql_error = self._execute_query(sql)
        except Exception as e:
            sql_error = str(e)

        # Step 2: Build context for answer
        data_context = ""
        if sql and not sql_error:
            data_context = f"\n\nDATA FROM DATABASE (SQL: {sql}):\n{json.dumps(data[:20], indent=2, default=str)}"
        elif sql_error:
            data_context = f"\n\nNote: SQL query failed ({sql_error}). Answer based on general knowledge of the system."

        # Step 3: Generate answer
        messages = self.conversation_history.copy()
        messages[-1]["content"] = question + data_context

        resp = self.client.messages.create(
            model=cfg.CLAUDE_MODEL,
            max_tokens=1000,
            system=SYSTEM_PROMPT,
            messages=messages,
        )

        answer = resp.content[0].text
        self.conversation_history.append({"role": "assistant", "content": answer})

        return answer

    def reset(self):
        self.conversation_history = []


def quick_ask(question: str) -> str:
    """One-shot question without maintaining conversation history."""
    copilot = Copilot()
    return copilot.ask(question)
