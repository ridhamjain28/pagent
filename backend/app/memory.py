"""Feedback and similarity memory for pagent."""

from __future__ import annotations

import json
import sqlite3
from typing import Any


def _parse_topics(raw: str | None) -> list[str]:
    if not raw:
        return []
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return []


def get_feedback_summary(
    conn: sqlite3.Connection, user_id: int, limit: int = 12
) -> dict[str, Any]:
    """Return aggregate feedback counts and recent learned lessons for a user."""
    rows = conn.execute(
        "SELECT * FROM feedback_memory WHERE user_id = ? ORDER BY id DESC LIMIT 200",
        (user_id,),
    ).fetchall()

    approved_count = 0
    edited_count = 0
    dismissed_count = 0
    items: list[dict[str, Any]] = []

    for row in rows:
        if row["action"] in ("approved", "published"):
            approved_count += 1
        elif row["action"] == "edited":
            approved_count += 1
            edited_count += 1
        elif row["action"] == "dismissed":
            dismissed_count += 1

        if row["was_edited"] and row["action"] != "edited":
            edited_count += 1

        if len(items) < limit:
            items.append(
                {
                    "id": row["id"],
                    "draft_id": row["draft_id"],
                    "platform": row["platform"],
                    "action": row["action"],
                    "was_edited": bool(row["was_edited"]),
                    "feedback_note": row["feedback_note"] or "",
                    "draft_content": row["draft_content"] or "",
                    "topics": _parse_topics(row["topics"]),
                    "created_at": row["created_at"],
                }
            )

    return {
        "total_feedback": len(rows),
        "approved_count": approved_count,
        "edited_count": edited_count,
        "dismissed_count": dismissed_count,
        "recent_lessons": items,
    }


def retrieve_relevant_lessons(
    conn: sqlite3.Connection,
    user_id: int,
    topics: list[str] | None = None,
    platform: str | None = None,
    limit: int = 4,
) -> list[str]:
    """Retrieve top relevant past feedback lessons for a user by topic/platform similarity."""
    rows = conn.execute(
        "SELECT * FROM feedback_memory WHERE user_id = ? ORDER BY id DESC LIMIT 100",
        (user_id,),
    ).fetchall()
    if not rows:
        return []

    target_topics = {t.lower().strip() for t in (topics or []) if t}
    scored: list[tuple[float, str]] = []

    for idx, row in enumerate(rows):
        row_topics = {t.lower().strip() for t in _parse_topics(row["topics"])}
        overlap = len(target_topics & row_topics)
        score = overlap * 3.0
        if platform and row["platform"] == platform:
            score += 1.5
        if row["feedback_note"]:
            score += 2.0
        if row["was_edited"]:
            score += 1.5
        score += max(0.0, 1.0 - idx * 0.05)

        note = (row["feedback_note"] or "").strip()
        snippet = (row["draft_content"] or "").strip()[:140]
        if row["action"] == "dismissed":
            lesson = f"Avoid ({row['platform']}): {note or snippet}"
        elif row["was_edited"]:
            lesson = f"User-edited preferred style ({row['platform']}): {note + ' | ' if note else ''}{snippet}"
        else:
            lesson = f"Approved example ({row['platform']}): {note + ' | ' if note else ''}{snippet}"
        scored.append((score, lesson))

    scored.sort(key=lambda x: x[0], reverse=True)
    return [lesson for _, lesson in scored[:limit]]
