"""Asana connector — creates, updates, and syncs SEO tasks."""
import logging
from datetime import datetime
from typing import Optional

import asana
from asana.rest import ApiException

from core.config import cfg
from core.database import db

log = logging.getLogger(__name__)


def _client():
    configuration = asana.Configuration()
    configuration.access_token = cfg.ASANA_PAT
    return asana.ApiClient(configuration)


def create_task(
    title: str,
    notes: str,
    task_type: str,
    entity_id: Optional[int] = None,
    due_on: Optional[str] = None,
    tags: Optional[list[str]] = None,
    priority: str = "medium",
) -> Optional[str]:
    """Creates an Asana task and logs it. Returns task GID."""
    try:
        api_client = _client()
        tasks_api = asana.TasksApi(api_client)

        tag_map = {
            "high": "🔴 High Priority",
            "medium": "🟡 Medium Priority",
            "low": "🟢 Low Priority",
        }
        full_notes = f"{notes}\n\n---\n**Priority:** {tag_map.get(priority, priority)}\n**Created by:** SEO Brain 🧠\n**Date:** {datetime.now().strftime('%Y-%m-%d')}"

        body = {
            "data": {
                "name": title,
                "notes": full_notes,
                "projects": [cfg.ASANA_PROJECT_ID],
                "workspace": cfg.ASANA_WORKSPACE_ID,
            }
        }
        if due_on:
            body["data"]["due_on"] = due_on

        result = tasks_api.create_task(body, {})
        task_gid = result["gid"]

        with db() as conn:
            conn.execute(
                """INSERT OR IGNORE INTO asana_tasks
                   (asana_task_id, task_type, entity_id, title)
                   VALUES (?,?,?,?)""",
                (task_gid, task_type, entity_id, title),
            )

        log.info("Asana task created: %s (%s)", title, task_gid)
        return task_gid

    except ApiException as e:
        log.error("Asana task creation failed: %s", e)
        return None


def close_task(task_gid: str) -> bool:
    try:
        api_client = _client()
        tasks_api = asana.TasksApi(api_client)
        tasks_api.update_task({"data": {"completed": True}}, task_gid, {})
        with db() as conn:
            conn.execute(
                "UPDATE asana_tasks SET status='completed', completed_at=datetime('now') WHERE asana_task_id=?",
                (task_gid,),
            )
        return True
    except ApiException as e:
        log.error("Asana close task failed: %s", e)
        return False


def get_open_seo_tasks() -> list[dict]:
    with db() as conn:
        rows = conn.execute(
            "SELECT * FROM asana_tasks WHERE status='open' ORDER BY created_at DESC"
        ).fetchall()
    return [dict(r) for r in rows]


def bulk_create_opportunity_tasks(opportunities: list[dict], limit: int = 10) -> int:
    """Create Asana tasks for top N opportunities not yet in Asana."""
    created = 0
    for opp in opportunities[:limit]:
        existing = None
        with db() as conn:
            existing = conn.execute(
                "SELECT asana_task_id FROM opportunities WHERE keyword=? AND page=?",
                (opp["keyword"], opp.get("page", "")),
            ).fetchone()

        if existing and existing["asana_task_id"]:
            continue

        notes = f"""## SEO Opportunity Brief

**Keyword:** {opp['keyword']}
**Current Position:** {opp.get('current_position', 'Not ranking')}
**Search Volume:** {opp.get('search_volume', 0):,}/mo
**Keyword Difficulty:** {opp.get('keyword_difficulty', 0)}/100
**Estimated Revenue Uplift:** £{opp.get('estimated_rev_uplift', 0):,.0f}/mo
**Opportunity Score:** {opp.get('opp_score', 0):.1f}/100

## Recommendation
{opp.get('recommendation', 'See SEO Brain for full analysis.')}

## Target Page
{opp.get('page', 'New page required')}
"""
        priority = "high" if opp.get("opp_score", 0) > 70 else "medium"
        task_gid = create_task(
            title=f"[SEO] {opp['keyword']} — pos {opp.get('current_position', '?')} → #1",
            notes=notes,
            task_type="opportunity",
            priority=priority,
        )

        if task_gid:
            with db() as conn:
                conn.execute(
                    "UPDATE opportunities SET asana_task_id=? WHERE keyword=? AND page=?",
                    (task_gid, opp["keyword"], opp.get("page", "")),
                )
            created += 1

    log.info("Created %d Asana opportunity tasks", created)
    return created
