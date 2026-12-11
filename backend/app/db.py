"""Database initialization and multi-user data access helpers (SQLite + Supabase PostgreSQL)."""

from __future__ import annotations

import json
import os
import re
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

from app.config import get_settings


def utc_now() -> str:
    """Return ISO-8601 UTC timestamp string."""
    return datetime.now(timezone.utc).isoformat()


def ensure_str_list(val: Any) -> list[str]:
    """Coerce list, JSON array string, comma/newline string, or None into list[str]."""
    if val is None:
        return []
    if isinstance(val, list):
        return [str(x).strip() for x in val if str(x).strip()]
    if isinstance(val, tuple | set):
        return [str(x).strip() for x in val if str(x).strip()]
    if isinstance(val, str):
        s = val.strip()
        if not s:
            return []
        if s.startswith("["):
            try:
                parsed = json.loads(s)
                if isinstance(parsed, list):
                    return [str(x).strip() for x in parsed if str(x).strip()]
            except json.JSONDecodeError:
                pass
        parts = [p.strip() for p in s.replace("\n", ",").split(",")]
        return [p for p in parts if p]
    return [str(val).strip()] if str(val).strip() else []


def _json_dumps(value: Any) -> str:
    return json.dumps(ensure_str_list(value))


def _json_loads(value: Any, default: Any = None) -> Any:
    if value is None or value == "":
        return [] if default is None else default
    if isinstance(value, (list, dict)):
        return value
    try:
        return json.loads(value)
    except (json.JSONDecodeError, TypeError):
        return [] if default is None else default


class _PgCursorWrapper:
    """Minimal cursor wrapper giving psycopg cursors sqlite3.Cursor compatibility (lastrowid + ? params)."""

    def __init__(self, cur: Any, lastrowid: int | None = None) -> None:
        self._cur = cur
        self.lastrowid = lastrowid

    def fetchone(self) -> Any:
        return self._cur.fetchone()

    def fetchall(self) -> list[Any]:
        return self._cur.fetchall()


class _PgConnWrapper:
    """Minimal connection wrapper giving psycopg connections sqlite3.Connection compatibility."""

    def __init__(self, pg_conn: Any) -> None:
        self._conn = pg_conn

    @staticmethod
    def _translate_sql(sql: str) -> str:
        # Convert SQLite ? placeholders to %s
        return sql.replace("?", "%s")

    def execute(self, sql: str, params: tuple[Any, ...] | list[Any] = ()) -> _PgCursorWrapper:
        pg_sql = self._translate_sql(sql).strip()
        is_insert = pg_sql.upper().startswith("INSERT INTO")
        has_returning = "RETURNING" in pg_sql.upper()
        if is_insert and not has_returning:
            pg_sql = f"{pg_sql.rstrip(';')} RETURNING id"
        cur = self._conn.execute(pg_sql, tuple(params) if params else None)
        lastrowid: int | None = None
        if is_insert and not has_returning:
            row = cur.fetchone()
            if row and "id" in row:
                lastrowid = int(row["id"])
        return _PgCursorWrapper(cur, lastrowid=lastrowid)

    def executescript(self, script: str) -> None:
        # Convert SQLite DDL to PostgreSQL DDL and execute statement-by-statement
        pg_script = (
            script.replace("INTEGER PRIMARY KEY AUTOINCREMENT", "SERIAL PRIMARY KEY")
            .replace("REAL NOT NULL", "DOUBLE PRECISION NOT NULL")
        )
        for stmt in pg_script.split(";"):
            clean = stmt.strip()
            if clean:
                self._conn.execute(clean)

    def commit(self) -> None:
        self._conn.commit()

    def rollback(self) -> None:
        self._conn.rollback()

    def close(self) -> None:
        self._conn.close()


def _resolve_postgres_dsn() -> str | None:
    """Resolve PostgreSQL DSN from env or Encore-managed Postgres runtime."""
    cfg = get_settings()
    if cfg.database_url:
        return cfg.database_url
    if os.getenv("ENCORE_LISTEN_ADDR") and not os.getenv("ENCORE_TEST"):
        try:
            from app.encore_db import pagent_db

            return pagent_db.admin().connection_string
        except Exception:
            return None
    return None


@contextmanager
def get_conn(db_path: str | None = None) -> Iterator[Any]:
    """Open a PostgreSQL (if configured) or SQLite connection with row/dict access."""
    cfg = get_settings()
    pg_dsn = _resolve_postgres_dsn() if db_path is None else None
    if pg_dsn:
        try:
            import psycopg
            from psycopg.rows import dict_row

            pg_conn = psycopg.connect(pg_dsn, row_factory=dict_row)
        except Exception:
            if cfg.database_url:
                raise
            pg_conn = None
        if pg_conn is not None:
            wrapper = _PgConnWrapper(pg_conn)
            try:
                yield wrapper
                wrapper.commit()
            except Exception:
                wrapper.rollback()
                raise
            finally:
                wrapper.close()
            return

    path = db_path or cfg.db_path
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


BLANK_PROFILE = {
    "name": "",
    "role": "",
    "bio": "",
    "skills": [],
    "interests": [],
    "projects": [],
    "voice_style": "thoughtful, concise, technical, non-promotional",
    "subreddits": [],
    "hn_queries": [],
    "github_queries": [],
    "rss_feeds": [],
}


def init_db(db_path: str | None = None) -> str:
    """Create tables if missing and seed only user1 and user2 with empty workspaces."""
    from app.auth import hash_password

    cfg = get_settings()
    path = db_path or cfg.db_path
    with get_conn(db_path) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                display_name TEXT NOT NULL DEFAULT '',
                tutorial_completed INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS profiles (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL UNIQUE REFERENCES users(id) ON DELETE CASCADE,
                name TEXT NOT NULL DEFAULT '',
                role TEXT NOT NULL DEFAULT '',
                bio TEXT NOT NULL DEFAULT '',
                skills TEXT NOT NULL DEFAULT '[]',
                interests TEXT NOT NULL DEFAULT '[]',
                projects TEXT NOT NULL DEFAULT '[]',
                voice_style TEXT NOT NULL DEFAULT '',
                subreddits TEXT NOT NULL DEFAULT '[]',
                hn_queries TEXT NOT NULL DEFAULT '[]',
                github_queries TEXT NOT NULL DEFAULT '[]',
                rss_feeds TEXT NOT NULL DEFAULT '[]',
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS conversations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                external_id TEXT,
                platform TEXT NOT NULL,
                title TEXT NOT NULL DEFAULT '',
                content TEXT NOT NULL,
                url TEXT,
                author_name TEXT,
                author_handle TEXT,
                score INTEGER NOT NULL DEFAULT 0,
                relevance_score REAL NOT NULL DEFAULT 0.0,
                relevance_reason TEXT NOT NULL DEFAULT '',
                context_brief TEXT NOT NULL DEFAULT '',
                topics TEXT NOT NULL DEFAULT '[]',
                status TEXT NOT NULL DEFAULT 'new',
                published_at TEXT,
                created_at TEXT NOT NULL,
                UNIQUE(user_id, platform, external_id)
            );

            CREATE TABLE IF NOT EXISTS people (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                name TEXT NOT NULL,
                handle TEXT,
                platform TEXT NOT NULL DEFAULT 'other',
                profile_url TEXT,
                role_or_bio TEXT NOT NULL DEFAULT '',
                relevance_reason TEXT NOT NULL DEFAULT '',
                context_brief TEXT NOT NULL DEFAULT '',
                shared_interests TEXT NOT NULL DEFAULT '[]',
                stage TEXT NOT NULL DEFAULT 'discovered',
                topics TEXT NOT NULL DEFAULT '[]',
                last_interaction_at TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS drafts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                conversation_id INTEGER REFERENCES conversations(id) ON DELETE CASCADE,
                person_id INTEGER REFERENCES people(id) ON DELETE SET NULL,
                platform TEXT NOT NULL,
                draft_type TEXT NOT NULL DEFAULT 'reply',
                content TEXT NOT NULL,
                tone TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL DEFAULT 'pending',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS interactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                person_id INTEGER NOT NULL REFERENCES people(id) ON DELETE CASCADE,
                interaction_type TEXT NOT NULL,
                content TEXT NOT NULL,
                conversation_id INTEGER REFERENCES conversations(id) ON DELETE SET NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS branding_ideas (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                platform TEXT NOT NULL,
                title TEXT NOT NULL,
                hook TEXT NOT NULL DEFAULT '',
                content TEXT NOT NULL,
                topics TEXT NOT NULL DEFAULT '[]',
                grounded_in TEXT NOT NULL DEFAULT '[]',
                status TEXT NOT NULL DEFAULT 'idea',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS swarm_runs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                status TEXT NOT NULL DEFAULT 'running',
                started_at TEXT NOT NULL,
                finished_at TEXT,
                summary TEXT NOT NULL DEFAULT ''
            );

            CREATE TABLE IF NOT EXISTS agent_steps (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                run_id INTEGER NOT NULL REFERENCES swarm_runs(id) ON DELETE CASCADE,
                agent_name TEXT NOT NULL,
                role TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL DEFAULT 'completed',
                output_count INTEGER NOT NULL DEFAULT 0,
                summary TEXT NOT NULL DEFAULT '',
                details TEXT NOT NULL DEFAULT '{}',
                started_at TEXT NOT NULL,
                finished_at TEXT
            );

            CREATE TABLE IF NOT EXISTS feedback_memory (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                draft_id INTEGER REFERENCES drafts(id) ON DELETE SET NULL,
                platform TEXT NOT NULL,
                action TEXT NOT NULL,
                was_edited INTEGER NOT NULL DEFAULT 0,
                feedback_note TEXT NOT NULL DEFAULT '',
                draft_content TEXT NOT NULL DEFAULT '',
                topics TEXT NOT NULL DEFAULT '[]',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS user_keys (
                user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
                preferred_provider TEXT NOT NULL DEFAULT 'auto',
                preferred_model TEXT NOT NULL DEFAULT '',
                openrouter_api_key_enc TEXT NOT NULL DEFAULT '',
                gemini_api_key_enc TEXT NOT NULL DEFAULT '',
                openai_api_key_enc TEXT NOT NULL DEFAULT '',
                anthropic_api_key_enc TEXT NOT NULL DEFAULT '',
                gnews_api_key_enc TEXT NOT NULL DEFAULT '',
                updated_at TEXT NOT NULL
            );
            """
        )

        # Seed ONLY user1 and user2 (completely empty workspaces, zero dummy data)
        for username, display_name in [("user1", "User 1"), ("user2", "User 2")]:
            existing = conn.execute(
                "SELECT id FROM users WHERE lower(username) = lower(?)", (username,)
            ).fetchone()
            if not existing:
                create_user(
                    conn,
                    username=username,
                    password_hash=hash_password("pagent123"),
                    display_name=display_name,
                )
    return path


def _row_to_user(row: Any) -> dict[str, Any]:
    return {
        "id": row["id"],
        "username": row["username"],
        "display_name": row["display_name"],
        "tutorial_completed": bool(row["tutorial_completed"]),
        "created_at": row["created_at"],
    }


def create_user(
    conn: Any,
    username: str,
    password_hash: str,
    display_name: str | None = None,
) -> dict[str, Any]:
    now = utc_now()
    clean_username = username.strip()
    clean_display = (display_name or clean_username).strip()
    cur = conn.execute(
        """
        INSERT INTO users (username, password_hash, display_name, tutorial_completed, created_at)
        VALUES (?, ?, ?, 0, ?)
        """,
        (clean_username, password_hash, clean_display, now),
    )
    user_id = int(cur.lastrowid)
    conn.execute(
        """
        INSERT INTO profiles (
            user_id, name, role, bio, skills, interests, projects,
            voice_style, subreddits, hn_queries, github_queries, rss_feeds, updated_at
        ) VALUES (?, ?, '', '', '[]', '[]', '[]', ?, '[]', '[]', '[]', '[]', ?)
        """,
        (user_id, clean_display, BLANK_PROFILE["voice_style"], now),
    )
    row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    return _row_to_user(row)


def get_user_by_username(conn: Any, username: str) -> Any | None:
    return conn.execute(
        "SELECT * FROM users WHERE lower(username) = lower(?)", (username.strip(),)
    ).fetchone()


def get_user_by_id(conn: Any, user_id: int) -> dict[str, Any] | None:
    row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    return _row_to_user(row) if row else None


def mark_tutorial_completed(conn: Any, user_id: int) -> dict[str, Any] | None:
    conn.execute("UPDATE users SET tutorial_completed = 1 WHERE id = ?", (user_id,))
    return get_user_by_id(conn, user_id)


def _row_to_profile(row: Any) -> dict[str, Any]:
    return {
        "id": row["id"],
        "name": row["name"],
        "role": row["role"],
        "bio": row["bio"],
        "skills": ensure_str_list(_json_loads(row["skills"])),
        "interests": ensure_str_list(_json_loads(row["interests"])),
        "projects": ensure_str_list(_json_loads(row["projects"])),
        "voice_style": row["voice_style"],
        "subreddits": ensure_str_list(_json_loads(row["subreddits"])),
        "hn_queries": ensure_str_list(_json_loads(row["hn_queries"])),
        "github_queries": ensure_str_list(_json_loads(row["github_queries"])),
        "rss_feeds": ensure_str_list(_json_loads(row["rss_feeds"])),
        "updated_at": row["updated_at"],
    }


def get_profile(conn: Any, user_id: int) -> dict[str, Any]:
    row = conn.execute("SELECT * FROM profiles WHERE user_id = ?", (user_id,)).fetchone()
    if not row:
        now = utc_now()
        user = get_user_by_id(conn, user_id)
        name = user["display_name"] if user else "User"
        conn.execute(
            """
            INSERT INTO profiles (
                user_id, name, role, bio, skills, interests, projects,
                voice_style, subreddits, hn_queries, github_queries, rss_feeds, updated_at
            ) VALUES (?, ?, '', '', '[]', '[]', '[]', ?, '[]', '[]', '[]', '[]', ?)
            """,
            (user_id, name, BLANK_PROFILE["voice_style"], now),
        )
        row = conn.execute("SELECT * FROM profiles WHERE user_id = ?", (user_id,)).fetchone()
    return _row_to_profile(row)


def update_profile(conn: Any, user_id: int, updates: dict[str, Any]) -> dict[str, Any]:
    current = get_profile(conn, user_id)
    merged = {**current, **{k: v for k, v in updates.items() if v is not None}}
    now = utc_now()
    conn.execute(
        """
        UPDATE profiles SET
            name = ?, role = ?, bio = ?, skills = ?, interests = ?, projects = ?,
            voice_style = ?, subreddits = ?, hn_queries = ?, github_queries = ?, rss_feeds = ?, updated_at = ?
        WHERE user_id = ?
        """,
        (
            merged["name"],
            merged["role"],
            merged["bio"],
            _json_dumps(merged["skills"]),
            _json_dumps(merged["interests"]),
            _json_dumps(merged["projects"]),
            merged["voice_style"],
            _json_dumps(merged["subreddits"]),
            _json_dumps(merged["hn_queries"]),
            _json_dumps(merged["github_queries"]),
            _json_dumps(merged["rss_feeds"]),
            now,
            user_id,
        ),
    )
    return get_profile(conn, user_id)


def _row_to_draft(row: Any) -> dict[str, Any]:
    return {
        "id": row["id"],
        "conversation_id": row["conversation_id"],
        "person_id": row["person_id"],
        "platform": row["platform"],
        "draft_type": row["draft_type"],
        "content": row["content"],
        "tone": row["tone"],
        "status": row["status"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


def _row_to_conversation(row: Any, drafts: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    return {
        "id": row["id"],
        "external_id": row["external_id"],
        "platform": row["platform"],
        "title": row["title"],
        "content": row["content"],
        "url": row["url"],
        "author_name": row["author_name"],
        "author_handle": row["author_handle"],
        "score": row["score"],
        "relevance_score": row["relevance_score"],
        "relevance_reason": row["relevance_reason"],
        "context_brief": row["context_brief"] or "",
        "topics": ensure_str_list(_json_loads(row["topics"])),
        "status": row["status"],
        "published_at": row["published_at"],
        "created_at": row["created_at"],
        "drafts": drafts if drafts is not None else [],
    }


def _row_to_interaction(row: Any) -> dict[str, Any]:
    return {
        "id": row["id"],
        "person_id": row["person_id"],
        "interaction_type": row["interaction_type"],
        "content": row["content"],
        "conversation_id": row["conversation_id"],
        "created_at": row["created_at"],
    }


def _row_to_person(row: Any, interactions: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    return {
        "id": row["id"],
        "name": row["name"],
        "handle": row["handle"],
        "platform": row["platform"],
        "profile_url": row["profile_url"],
        "role_or_bio": row["role_or_bio"],
        "relevance_reason": row["relevance_reason"],
        "context_brief": row["context_brief"] or "",
        "shared_interests": ensure_str_list(_json_loads(row["shared_interests"])),
        "stage": row["stage"],
        "topics": ensure_str_list(_json_loads(row["topics"])),
        "last_interaction_at": row["last_interaction_at"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
        "interactions": interactions if interactions is not None else [],
    }


def _row_to_branding_idea(row: Any) -> dict[str, Any]:
    raw_grounded = row["grounded_in"]
    # Handle legacy string or JSON list cleanly
    if isinstance(raw_grounded, str) and raw_grounded.strip().startswith("["):
        grounded_list = ensure_str_list(_json_loads(raw_grounded))
    else:
        grounded_list = ensure_str_list(raw_grounded)
    return {
        "id": row["id"],
        "platform": row["platform"],
        "title": row["title"],
        "hook": row["hook"],
        "content": row["content"],
        "topics": ensure_str_list(_json_loads(row["topics"])),
        "grounded_in": grounded_list,
        "status": row["status"],
        "created_at": row["created_at"],
    }


def upsert_conversation(
    conn: Any, user_id: int, data: dict[str, Any]
) -> tuple[dict[str, Any], bool]:
    """Insert or return existing conversation by (user_id, platform, external_id)."""
    ext_id = data.get("external_id")
    platform = data["platform"]
    if ext_id:
        existing = conn.execute(
            "SELECT * FROM conversations WHERE user_id = ? AND platform = ? AND external_id = ?",
            (user_id, platform, ext_id),
        ).fetchone()
        if existing:
            drafts = [
                _row_to_draft(d)
                for d in conn.execute(
                    "SELECT * FROM drafts WHERE user_id = ? AND conversation_id = ? ORDER BY id DESC",
                    (user_id, existing["id"]),
                ).fetchall()
            ]
            return _row_to_conversation(existing, drafts), False

    now = utc_now()
    cur = conn.execute(
        """
        INSERT INTO conversations (
            user_id, external_id, platform, title, content, url, author_name, author_handle,
            score, relevance_score, relevance_reason, context_brief, topics, status, published_at, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            user_id,
            ext_id,
            platform,
            data.get("title") or "",
            data["content"],
            data.get("url"),
            data.get("author_name"),
            data.get("author_handle"),
            int(data.get("score") or 0),
            float(data.get("relevance_score") or 0.0),
            data.get("relevance_reason") or "",
            data.get("context_brief") or "",
            _json_dumps(data.get("topics") or []),
            data.get("status") or "new",
            data.get("published_at"),
            now,
        ),
    )
    row = conn.execute("SELECT * FROM conversations WHERE id = ?", (cur.lastrowid,)).fetchone()
    return _row_to_conversation(row, []), True


def list_conversations(
    conn: Any,
    user_id: int,
    platform: str | None = None,
    status: str | None = None,
    limit: int = 100,
) -> list[dict[str, Any]]:
    query = "SELECT * FROM conversations WHERE user_id = ?"
    params: list[Any] = [user_id]
    if platform and platform != "all":
        query += " AND platform = ?"
        params.append(platform)
    if status and status != "all":
        query += " AND status = ?"
        params.append(status)
    query += " ORDER BY relevance_score DESC, id DESC LIMIT ?"
    params.append(limit)
    rows = conn.execute(query, params).fetchall()
    result = []
    for row in rows:
        drafts = [
            _row_to_draft(d)
            for d in conn.execute(
                "SELECT * FROM drafts WHERE user_id = ? AND conversation_id = ? ORDER BY id DESC",
                (user_id, row["id"]),
            ).fetchall()
        ]
        result.append(_row_to_conversation(row, drafts))
    return result


def get_conversation(
    conn: Any, user_id: int, conversation_id: int
) -> dict[str, Any] | None:
    row = conn.execute(
        "SELECT * FROM conversations WHERE id = ? AND user_id = ?",
        (conversation_id, user_id),
    ).fetchone()
    if not row:
        return None
    drafts = [
        _row_to_draft(d)
        for d in conn.execute(
            "SELECT * FROM drafts WHERE user_id = ? AND conversation_id = ? ORDER BY id DESC",
            (user_id, row["id"]),
        ).fetchall()
    ]
    return _row_to_conversation(row, drafts)


def update_conversation_context(
    conn: Any, user_id: int, conversation_id: int, context_brief: str
) -> dict[str, Any] | None:
    if not get_conversation(conn, user_id, conversation_id):
        return None
    conn.execute(
        "UPDATE conversations SET context_brief = ? WHERE id = ? AND user_id = ?",
        (context_brief, conversation_id, user_id),
    )
    return get_conversation(conn, user_id, conversation_id)


def upsert_person(
    conn: Any, user_id: int, data: dict[str, Any]
) -> tuple[dict[str, Any], bool]:
    """Find person by (user_id, platform, handle/name) or insert new."""
    platform = data.get("platform") or "other"
    handle = (data.get("handle") or "").strip() or None
    name = (data.get("name") or handle or "Unknown").strip()

    existing = None
    if handle:
        existing = conn.execute(
            "SELECT * FROM people WHERE user_id = ? AND platform = ? AND lower(handle) = lower(?)",
            (user_id, platform, handle),
        ).fetchone()
    if not existing and name:
        existing = conn.execute(
            "SELECT * FROM people WHERE user_id = ? AND platform = ? AND lower(name) = lower(?)",
            (user_id, platform, name),
        ).fetchone()

    if existing:
        old_topics = ensure_str_list(_json_loads(existing["topics"]))
        new_topics = list(dict.fromkeys([*old_topics, *ensure_str_list(data.get("topics"))]))[:8]
        now = utc_now()
        conn.execute(
            """
            UPDATE people SET
                topics = ?,
                relevance_reason = CASE WHEN relevance_reason = '' THEN ? ELSE relevance_reason END,
                profile_url = COALESCE(profile_url, ?),
                updated_at = ?
            WHERE id = ? AND user_id = ?
            """,
            (
                _json_dumps(new_topics),
                data.get("relevance_reason") or "",
                data.get("profile_url"),
                now,
                existing["id"],
                user_id,
            ),
        )
        updated = conn.execute(
            "SELECT * FROM people WHERE id = ? AND user_id = ?", (existing["id"], user_id)
        ).fetchone()
        return _row_to_person(updated, get_person_interactions(conn, user_id, existing["id"])), False

    now = utc_now()
    cur = conn.execute(
        """
        INSERT INTO people (
            user_id, name, handle, platform, profile_url, role_or_bio, relevance_reason,
            context_brief, shared_interests, stage, topics, last_interaction_at, created_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, NULL, ?, ?)
        """,
        (
            user_id,
            name,
            handle,
            platform,
            data.get("profile_url"),
            data.get("role_or_bio") or "",
            data.get("relevance_reason") or "",
            data.get("context_brief") or "",
            _json_dumps(data.get("shared_interests") or []),
            data.get("stage") or "discovered",
            _json_dumps(data.get("topics") or []),
            now,
            now,
        ),
    )
    row = conn.execute("SELECT * FROM people WHERE id = ?", (cur.lastrowid,)).fetchone()
    return _row_to_person(row, []), True


def get_person_interactions(
    conn: Any, user_id: int, person_id: int
) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT * FROM interactions WHERE user_id = ? AND person_id = ? ORDER BY id DESC",
        (user_id, person_id),
    ).fetchall()
    return [_row_to_interaction(r) for r in rows]


def list_people(
    conn: Any, user_id: int, stage: str | None = None
) -> list[dict[str, Any]]:
    query = "SELECT * FROM people WHERE user_id = ?"
    params: list[Any] = [user_id]
    if stage and stage != "all":
        query += " AND stage = ?"
        params.append(stage)
    query += " ORDER BY updated_at DESC, id DESC"
    rows = conn.execute(query, params).fetchall()
    return [_row_to_person(r, get_person_interactions(conn, user_id, r["id"])) for r in rows]


def get_person(conn: Any, user_id: int, person_id: int) -> dict[str, Any] | None:
    row = conn.execute(
        "SELECT * FROM people WHERE id = ? AND user_id = ?", (person_id, user_id)
    ).fetchone()
    if not row:
        return None
    return _row_to_person(row, get_person_interactions(conn, user_id, person_id))


def update_person(
    conn: Any, user_id: int, person_id: int, updates: dict[str, Any]
) -> dict[str, Any] | None:
    current = get_person(conn, user_id, person_id)
    if not current:
        return None
    merged = {**current, **{k: v for k, v in updates.items() if v is not None}}
    now = utc_now()
    conn.execute(
        """
        UPDATE people SET
            name = ?, handle = ?, platform = ?, profile_url = ?, role_or_bio = ?,
            relevance_reason = ?, context_brief = ?, shared_interests = ?,
            stage = ?, topics = ?, updated_at = ?
        WHERE id = ? AND user_id = ?
        """,
        (
            merged["name"],
            merged["handle"],
            merged["platform"],
            merged["profile_url"],
            merged["role_or_bio"],
            merged["relevance_reason"],
            merged["context_brief"],
            _json_dumps(merged["shared_interests"]),
            merged["stage"],
            _json_dumps(merged["topics"]),
            now,
            person_id,
            user_id,
        ),
    )
    return get_person(conn, user_id, person_id)


def add_interaction(
    conn: Any,
    user_id: int,
    person_id: int,
    interaction_type: str,
    content: str,
    conversation_id: int | None = None,
) -> dict[str, Any]:
    now = utc_now()
    cur = conn.execute(
        """
        INSERT INTO interactions (user_id, person_id, interaction_type, content, conversation_id, created_at)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (user_id, person_id, interaction_type, content, conversation_id, now),
    )
    conn.execute(
        """
        UPDATE people SET
            last_interaction_at = ?,
            stage = CASE WHEN stage = 'discovered' THEN 'engaged' ELSE stage END,
            updated_at = ?
        WHERE id = ? AND user_id = ?
        """,
        (now, now, person_id, user_id),
    )
    row = conn.execute("SELECT * FROM interactions WHERE id = ?", (cur.lastrowid,)).fetchone()
    return _row_to_interaction(row)


def create_draft(conn: Any, user_id: int, data: dict[str, Any]) -> dict[str, Any]:
    now = utc_now()
    cur = conn.execute(
        """
        INSERT INTO drafts (
            user_id, conversation_id, person_id, platform, draft_type, content, tone, status, created_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            user_id,
            data.get("conversation_id"),
            data.get("person_id"),
            data["platform"],
            data.get("draft_type") or "reply",
            data["content"],
            data.get("tone") or "",
            data.get("status") or "pending",
            now,
            now,
        ),
    )
    row = conn.execute("SELECT * FROM drafts WHERE id = ?", (cur.lastrowid,)).fetchone()
    return _row_to_draft(row)


def list_drafts(
    conn: Any, user_id: int, status: str | None = None
) -> list[dict[str, Any]]:
    query = "SELECT * FROM drafts WHERE user_id = ?"
    params: list[Any] = [user_id]
    if status and status != "all":
        query += " AND status = ?"
        params.append(status)
    query += " ORDER BY id DESC"
    rows = conn.execute(query, params).fetchall()
    return [_row_to_draft(r) for r in rows]


def update_draft(
    conn: Any, user_id: int, draft_id: int, updates: dict[str, Any]
) -> dict[str, Any] | None:
    row = conn.execute(
        "SELECT * FROM drafts WHERE id = ? AND user_id = ?", (draft_id, user_id)
    ).fetchone()
    if not row:
        return None
    new_status = updates.get("status") or row["status"]
    new_content = updates.get("content") if updates.get("content") is not None else row["content"]
    was_edited = bool(updates.get("was_edited")) or (
        updates.get("content") is not None and updates.get("content") != row["content"]
    )
    feedback_note = (updates.get("feedback_note") or "").strip()
    now = utc_now()
    conn.execute(
        "UPDATE drafts SET status = ?, content = ?, updated_at = ? WHERE id = ? AND user_id = ?",
        (new_status, new_content, now, draft_id, user_id),
    )

    conv_topics: list[str] = []
    if row["conversation_id"]:
        conv_row = conn.execute(
            "SELECT topics FROM conversations WHERE id = ? AND user_id = ?",
            (row["conversation_id"], user_id),
        ).fetchone()
        if conv_row:
            conv_topics = ensure_str_list(_json_loads(conv_row["topics"]))

    if new_status in ("approved", "published") and row["status"] != new_status:
        if row["conversation_id"]:
            conv_status = "replied" if new_status == "published" else "reviewed"
            conn.execute(
                "UPDATE conversations SET status = ? WHERE id = ? AND user_id = ?",
                (conv_status, row["conversation_id"], user_id),
            )
        person_id = row["person_id"]
        if not person_id and row["conversation_id"]:
            conv = conn.execute(
                "SELECT author_name, author_handle, platform FROM conversations WHERE id = ? AND user_id = ?",
                (row["conversation_id"], user_id),
            ).fetchone()
            if conv and (conv["author_name"] or conv["author_handle"]):
                found = None
                if conv["author_handle"]:
                    found = conn.execute(
                        "SELECT id FROM people WHERE user_id = ? AND platform = ? AND lower(handle) = lower(?)",
                        (user_id, conv["platform"], conv["author_handle"]),
                    ).fetchone()
                if not found and conv["author_name"]:
                    found = conn.execute(
                        "SELECT id FROM people WHERE user_id = ? AND platform = ? AND lower(name) = lower(?)",
                        (user_id, conv["platform"], conv["author_name"]),
                    ).fetchone()
                if found:
                    person_id = found["id"]
        if person_id:
            add_interaction(
                conn,
                user_id=user_id,
                person_id=person_id,
                interaction_type=f"draft_{new_status}",
                content=new_content,
                conversation_id=row["conversation_id"],
            )
    elif new_status == "dismissed" and row["conversation_id"]:
        conn.execute(
            "UPDATE conversations SET status = 'dismissed' WHERE id = ? AND user_id = ? AND status = 'new'",
            (row["conversation_id"], user_id),
        )

    if new_status in ("approved", "published", "dismissed") and (
        row["status"] != new_status or feedback_note or was_edited
    ):
        action = "edited" if was_edited and new_status == "approved" else new_status
        conn.execute(
            """
            INSERT INTO feedback_memory (
                user_id, draft_id, platform, action, was_edited, feedback_note, draft_content, topics, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                user_id,
                draft_id,
                row["platform"],
                action,
                1 if was_edited else 0,
                feedback_note,
                new_content[:600],
                _json_dumps(conv_topics),
                now,
            ),
        )

    updated = conn.execute(
        "SELECT * FROM drafts WHERE id = ? AND user_id = ?", (draft_id, user_id)
    ).fetchone()
    return _row_to_draft(updated)


def create_branding_idea(
    conn: Any, user_id: int, data: dict[str, Any]
) -> dict[str, Any]:
    now = utc_now()
    cur = conn.execute(
        """
        INSERT INTO branding_ideas (user_id, platform, title, hook, content, topics, grounded_in, status, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            user_id,
            data["platform"],
            data["title"],
            data.get("hook") or "",
            data["content"],
            _json_dumps(data.get("topics") or []),
            _json_dumps(data.get("grounded_in") or []),
            data.get("status") or "idea",
            now,
        ),
    )
    row = conn.execute("SELECT * FROM branding_ideas WHERE id = ?", (cur.lastrowid,)).fetchone()
    return _row_to_branding_idea(row)


def list_branding_ideas(
    conn: Any, user_id: int, platform: str | None = None
) -> list[dict[str, Any]]:
    query = "SELECT * FROM branding_ideas WHERE user_id = ?"
    params: list[Any] = [user_id]
    if platform and platform != "all":
        query += " AND platform = ?"
        params.append(platform)
    query += " ORDER BY id DESC"
    rows = conn.execute(query, params).fetchall()
    return [_row_to_branding_idea(r) for r in rows]


def update_branding_idea(
    conn: Any, user_id: int, idea_id: int, updates: dict[str, Any]
) -> dict[str, Any] | None:
    row = conn.execute(
        "SELECT * FROM branding_ideas WHERE id = ? AND user_id = ?", (idea_id, user_id)
    ).fetchone()
    if not row:
        return None
    new_title = updates.get("title") if updates.get("title") is not None else row["title"]
    new_status = updates.get("status") or row["status"]
    new_content = updates.get("content") if updates.get("content") is not None else row["content"]
    new_platform = updates.get("platform") or row["platform"]
    conn.execute(
        "UPDATE branding_ideas SET title = ?, status = ?, content = ?, platform = ? WHERE id = ? AND user_id = ?",
        (new_title, new_status, new_content, new_platform, idea_id, user_id),
    )
    updated = conn.execute(
        "SELECT * FROM branding_ideas WHERE id = ? AND user_id = ?", (idea_id, user_id)
    ).fetchone()
    return _row_to_branding_idea(updated)


def create_swarm_run(conn: Any, user_id: int) -> int:
    now = utc_now()
    cur = conn.execute(
        "INSERT INTO swarm_runs (user_id, status, started_at, summary) VALUES (?, 'running', ?, '')",
        (user_id, now),
    )
    return int(cur.lastrowid)


def finish_swarm_run(conn: Any, run_id: int, status: str, summary: str) -> None:
    now = utc_now()
    conn.execute(
        "UPDATE swarm_runs SET status = ?, finished_at = ?, summary = ? WHERE id = ?",
        (status, now, summary, run_id),
    )


def create_agent_step(
    conn: Any,
    run_id: int,
    agent_name: str,
    role: str,
    status: str,
    output_count: int,
    summary: str,
    details: dict[str, Any] | None = None,
    started_at: str | None = None,
) -> dict[str, Any]:
    now = utc_now()
    s_at = started_at or now
    cur = conn.execute(
        """
        INSERT INTO agent_steps (
            run_id, agent_name, role, status, output_count, summary, details, started_at, finished_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            run_id,
            agent_name,
            role,
            status,
            output_count,
            summary,
            json.dumps(details or {}),
            s_at,
            now,
        ),
    )
    row = conn.execute("SELECT * FROM agent_steps WHERE id = ?", (cur.lastrowid,)).fetchone()
    return _row_to_agent_step(row)


def _row_to_agent_step(row: Any) -> dict[str, Any]:
    return {
        "id": row["id"],
        "run_id": row["run_id"],
        "agent_name": row["agent_name"],
        "role": row["role"],
        "status": row["status"],
        "output_count": row["output_count"],
        "summary": row["summary"],
        "details": _json_loads(row["details"], default={}),
        "started_at": row["started_at"],
        "finished_at": row["finished_at"],
    }


def get_swarm_run(conn: Any, user_id: int, run_id: int) -> dict[str, Any] | None:
    row = conn.execute(
        "SELECT * FROM swarm_runs WHERE id = ? AND user_id = ?", (run_id, user_id)
    ).fetchone()
    if not row:
        return None
    steps = [
        _row_to_agent_step(s)
        for s in conn.execute("SELECT * FROM agent_steps WHERE run_id = ? ORDER BY id ASC", (run_id,)).fetchall()
    ]
    return {
        "id": row["id"],
        "status": row["status"],
        "started_at": row["started_at"],
        "finished_at": row["finished_at"],
        "summary": row["summary"],
        "steps": steps,
    }


def list_swarm_runs(conn: Any, user_id: int, limit: int = 10) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT id FROM swarm_runs WHERE user_id = ? ORDER BY id DESC LIMIT ?",
        (user_id, limit),
    ).fetchall()
    return [r for r in (get_swarm_run(conn, user_id, row["id"]) for row in rows) if r is not None]


KEY_PROVIDER_COLUMNS = {
    "openrouter": "openrouter_api_key_enc",
    "gemini": "gemini_api_key_enc",
    "openai": "openai_api_key_enc",
    "anthropic": "anthropic_api_key_enc",
    "gnews": "gnews_api_key_enc",
}


def get_decrypted_user_keys(conn: Any, user_id: int) -> dict[str, str]:
    """Return decrypted user API keys and preferences for internal runtime use only."""
    from app.auth import decrypt_secret

    row = conn.execute("SELECT * FROM user_keys WHERE user_id = ?", (user_id,)).fetchone()
    if not row:
        return {
            "preferred_provider": "auto",
            "preferred_model": "",
            "openrouter_api_key": "",
            "gemini_api_key": "",
            "openai_api_key": "",
            "anthropic_api_key": "",
            "gnews_api_key": "",
        }
    return {
        "preferred_provider": row["preferred_provider"] or "auto",
        "preferred_model": row["preferred_model"] or "",
        "openrouter_api_key": decrypt_secret(row["openrouter_api_key_enc"]),
        "gemini_api_key": decrypt_secret(row["gemini_api_key_enc"]),
        "openai_api_key": decrypt_secret(row["openai_api_key_enc"]),
        "anthropic_api_key": decrypt_secret(row["anthropic_api_key_enc"]),
        "gnews_api_key": decrypt_secret(row["gnews_api_key_enc"]),
    }


def get_user_keys_status(conn: Any, user_id: int) -> dict[str, Any]:
    """Return masked key status (never raw keys) for the given user."""
    from app.auth import decrypt_secret, mask_secret

    row = conn.execute("SELECT * FROM user_keys WHERE user_id = ?", (user_id,)).fetchone()
    if not row:
        empty_providers = {
            p: {"configured": False, "hint": None}
            for p in KEY_PROVIDER_COLUMNS
        }
        res: dict[str, Any] = {
            "preferred_provider": "auto",
            "preferred_model": None,
            "providers": empty_providers,
            "updated_at": None,
        }
        for p, slot in empty_providers.items():
            res[p] = slot
            res[f"{p}_configured"] = False
            res[f"{p}_hint"] = None
        return res

    providers: dict[str, dict[str, Any]] = {}
    for p, col in KEY_PROVIDER_COLUMNS.items():
        dec = decrypt_secret(row[col])
        providers[p] = {
            "configured": bool(dec),
            "hint": mask_secret(dec) if dec else None,
        }
    res = {
        "preferred_provider": row["preferred_provider"] or "auto",
        "preferred_model": (row["preferred_model"] or None),
        "providers": providers,
        "updated_at": row["updated_at"],
    }
    for p, slot in providers.items():
        res[p] = slot
        res[f"{p}_configured"] = slot["configured"]
        res[f"{p}_hint"] = slot["hint"]
    return res


def upsert_user_keys(conn: Any, user_id: int, payload: dict[str, Any]) -> dict[str, Any]:
    """Insert or update encrypted user API keys and provider preferences."""
    from app.auth import encrypt_secret

    now = utc_now()
    existing = conn.execute("SELECT * FROM user_keys WHERE user_id = ?", (user_id,)).fetchone()
    if not existing:
        conn.execute(
            """
            INSERT INTO user_keys (
                user_id, preferred_provider, preferred_model,
                openrouter_api_key_enc, gemini_api_key_enc, openai_api_key_enc,
                anthropic_api_key_enc, gnews_api_key_enc, updated_at
            ) VALUES (?, 'auto', '', '', '', '', '', '', ?)
            """,
            (user_id, now),
        )
        existing = conn.execute("SELECT * FROM user_keys WHERE user_id = ?", (user_id,)).fetchone()

    pref_provider = (
        payload["preferred_provider"]
        if payload.get("preferred_provider") is not None
        else existing["preferred_provider"]
    )
    pref_model = (
        payload["preferred_model"].strip()
        if payload.get("preferred_model") is not None
        else existing["preferred_model"]
    )

    enc_values: dict[str, str] = {}
    for p, col in KEY_PROVIDER_COLUMNS.items():
        raw_val = payload.get(f"{p}_api_key")
        if raw_val is not None and str(raw_val).strip():
            enc_values[col] = encrypt_secret(str(raw_val).strip())
        else:
            enc_values[col] = existing[col]

    conn.execute(
        """
        UPDATE user_keys SET
            preferred_provider = ?, preferred_model = ?,
            openrouter_api_key_enc = ?, gemini_api_key_enc = ?,
            openai_api_key_enc = ?, anthropic_api_key_enc = ?,
            gnews_api_key_enc = ?, updated_at = ?
        WHERE user_id = ?
        """,
        (
            pref_provider,
            pref_model,
            enc_values["openrouter_api_key_enc"],
            enc_values["gemini_api_key_enc"],
            enc_values["openai_api_key_enc"],
            enc_values["anthropic_api_key_enc"],
            enc_values["gnews_api_key_enc"],
            now,
            user_id,
        ),
    )
    return get_user_keys_status(conn, user_id)


def delete_user_key(conn: Any, user_id: int, provider: str) -> dict[str, Any]:
    """Remove a single provider's encrypted key for the user."""
    col = KEY_PROVIDER_COLUMNS.get(provider)
    if not col:
        raise ValueError(f"Unknown provider: {provider}")
    now = utc_now()
    existing = conn.execute("SELECT user_id FROM user_keys WHERE user_id = ?", (user_id,)).fetchone()
    if existing:
        conn.execute(
            f"UPDATE user_keys SET {col} = '', updated_at = ? WHERE user_id = ?",
            (now, user_id),
        )
    return get_user_keys_status(conn, user_id)
