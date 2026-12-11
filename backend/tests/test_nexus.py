"""Unit and integration tests for pagent (Private Agent) backend."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from app import connectors, db, intelligence
from app.config import Settings
from app.main import create_app

SAMPLE_PROFILE = {
    "name": "Alex Rivera",
    "role": "Staff AI Systems Engineer",
    "bio": "Building local-first AI developer tools.",
    "skills": ["Python", "FastAPI", "SQLite", "LLM Agents"],
    "interests": ["AI agents", "local-first software", "evals"],
    "projects": ["PromptBench (Lightweight LLM regression harness)"],
    "voice_style": "thoughtful, concise, technical",
    "subreddits": ["LocalLLaMA"],
    "hn_queries": ["AI agents"],
    "github_queries": ["ai agents python"],
    "rss_feeds": ["https://hnrss.org/frontpage"],
}


@pytest.fixture()
def temp_db(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> str:
    db_file = str(tmp_path / "test_pagent.db")
    monkeypatch.setenv("PAGENT_DB_PATH", db_file)
    monkeypatch.setenv("NEXUS_DB_PATH", db_file)
    monkeypatch.setenv("PAGENT_AUTH_SECRET", "test-secret-key-for-pytest")
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("LLM_PROVIDER", raising=False)
    monkeypatch.delenv("LLM_MODEL", raising=False)
    monkeypatch.delenv("OLLAMA_MODEL", raising=False)
    monkeypatch.setenv("OLLAMA_BASE_URL", "disabled")
    db.init_db(db_file)
    return db_file


@pytest.fixture()
def client(temp_db: str) -> TestClient:
    app = create_app()
    with TestClient(app) as c:
        yield c


def _login_headers(client: TestClient, username: str = "user1", password: str = "pagent123") -> dict[str, str]:
    resp = client.post("/api/auth/login", json={"username": username, "password": password})
    assert resp.status_code == 200
    token = resp.json()["token"]
    return {"Authorization": f"Bearer {token}"}


def test_db_init_seeds_only_user1_and_user2_empty(temp_db: str) -> None:
    with db.get_conn(temp_db) as conn:
        u1 = db.get_user_by_username(conn, "user1")
        u2 = db.get_user_by_username(conn, "user2")
        assert u1 is not None and u2 is not None
        assert u1["tutorial_completed"] == 0
        assert u2["tutorial_completed"] == 0

        # Zero dummy data in every table
        for uid in (u1["id"], u2["id"]):
            prof = db.get_profile(conn, uid)
            assert prof["skills"] == []
            assert prof["interests"] == []
            assert prof["subreddits"] == []
            assert db.list_conversations(conn, uid) == []
            assert db.list_people(conn, uid) == []
            assert db.list_drafts(conn, uid) == []
            assert db.list_branding_ideas(conn, uid) == []
            assert db.list_swarm_runs(conn, uid) == []


def test_auth_enforcement_and_multi_user_isolation(client: TestClient) -> None:
    # 1. Unauthenticated requests must return 401
    for path in ("/api/briefing", "/api/profile", "/api/conversations", "/api/people", "/api/swarm/runs", "/api/auth/me"):
        assert client.get(path).status_code == 401

    # 2. Login as user1 and user2
    h1 = _login_headers(client, "user1", "pagent123")
    h2 = _login_headers(client, "user2", "pagent123")

    me1 = client.get("/api/auth/me", headers=h1)
    assert me1.status_code == 200
    assert me1.json()["username"] == "user1"
    assert me1.json()["tutorial_completed"] is False

    # 3. Complete tutorial for user1 only
    tut = client.post("/api/auth/tutorial/complete", headers=h1)
    assert tut.status_code == 200
    assert tut.json()["tutorial_completed"] is True
    assert client.get("/api/auth/me", headers=h2).json()["tutorial_completed"] is False

    # 4. Both users start with zero dummy data
    b1 = client.get("/api/briefing", headers=h1).json()
    b2 = client.get("/api/briefing", headers=h2).json()
    assert b1["stats"]["total_conversations"] == 0
    assert b2["stats"]["total_conversations"] == 0

    # 5. User1 ingests a post & updates profile; User2 remains completely isolated
    client.put("/api/profile", headers=h1, json={"name": "User One", "skills": ["Python"]})
    manual = client.post(
        "/api/ingest/manual",
        headers=h1,
        json={
            "platform": "linkedin",
            "author_name": "Secret Contact",
            "content": "Private signal for user1 only.",
        },
    )
    assert manual.status_code == 200
    u1_conv_id = manual.json()["conversation"]["id"]
    u1_person_id = manual.json()["person"]["id"]

    assert client.get("/api/briefing", headers=h1).json()["stats"]["total_conversations"] == 1
    assert client.get("/api/briefing", headers=h2).json()["stats"]["total_conversations"] == 0
    assert client.get("/api/conversations", headers=h2).json() == []
    assert client.get("/api/people", headers=h2).json() == []
    assert client.get("/api/profile", headers=h2).json()["skills"] == []
    assert client.post(f"/api/conversations/{u1_conv_id}/research", headers=h2).status_code == 404
    assert client.post(f"/api/people/{u1_person_id}/research", headers=h2).status_code == 404

    # 6. Register a brand-new user3
    reg = client.post(
        "/api/auth/register",
        json={"username": "kidbuilder", "password": "secret123", "display_name": "Kid Builder"},
    )
    assert reg.status_code == 201
    h3 = {"Authorization": f"Bearer {reg.json()['token']}"}
    assert reg.json()["user"]["tutorial_completed"] is False
    assert client.get("/api/briefing", headers=h3).json()["stats"]["total_conversations"] == 0


def test_connectors_parsing() -> None:
    reddit_payload = {
        "data": {
            "children": [
                {"data": {"id": "stick1", "stickied": True, "title": "Sticky"}},
                {
                    "data": {
                        "id": "abc123",
                        "stickied": False,
                        "title": "Local-first AI agents with SQLite",
                        "selftext": "<p>Building fast <b>local</b> evals.</p>",
                        "permalink": "/r/LocalLLaMA/comments/abc123/test/",
                        "author": "dev_jane",
                        "score": 142,
                        "created_utc": 1700000000,
                    }
                },
            ]
        }
    }
    r_items = connectors.parse_reddit_payload(reddit_payload, "LocalLLaMA")
    assert len(r_items) == 1
    assert r_items[0]["external_id"] == "reddit:abc123"
    assert r_items[0]["author_handle"] == "u/dev_jane"
    assert r_items[0]["content"] == "Building fast local evals."

    hn_payload = {
        "hits": [
            {
                "objectID": "998877",
                "title": "Show HN: Lightweight agent harness",
                "story_text": "Built with Python and FastAPI.",
                "author": "pg_fan",
                "points": 88,
                "created_at": "2026-01-01T00:00:00Z",
            }
        ]
    }
    hn_items = connectors.parse_hn_payload(hn_payload, "AI agents")
    assert len(hn_items) == 1
    assert hn_items[0]["platform"] == "hn"
    assert hn_items[0]["score"] == 88

    rss_xml = """<?xml version="1.0" encoding="UTF-8"?>
    <rss version="2.0">
      <channel>
        <title>Dev Blog</title>
        <item>
          <guid>post-1</guid>
          <title>Evaluating LLM Agents</title>
          <link>https://example.com/evals</link>
          <description>&lt;p&gt;Practical eval patterns.&lt;/p&gt;</description>
          <author>Sam Lee</author>
        </item>
      </channel>
    </rss>"""
    rss_items = connectors.parse_rss_feed(rss_xml, "https://example.com/rss")
    assert len(rss_items) == 1
    assert rss_items[0]["platform"] == "rss"
    assert rss_items[0]["content"] == "Practical eval patterns."


def test_intelligence_offline_fallback() -> None:
    offline_cfg = Settings(
        db_path=":memory:",
        database_url=None,
        openrouter_api_key=None,
        openrouter_base_url="https://openrouter.ai/api/v1",
        openrouter_model="nvidia/nemotron-3-ultra-550b-a55b:free",
        openai_api_key=None,
        gemini_api_key=None,
        anthropic_api_key=None,
        ollama_base_url="disabled",
        ollama_model=None,
        ollama_available=False,
        llm_provider=None,
        llm_model=None,
        cors_origins=["*"],
        request_timeout=5.0,
        auth_secret="test",
    )
    conv = {
        "platform": "hn",
        "title": "Why local-first AI agents need better evals in Python",
        "content": "We built a FastAPI + SQLite harness for LLM agents.",
        "author_name": "Elena",
        "score": 120,
    }
    analysis = intelligence.analyze_conversation(conv, SAMPLE_PROFILE, offline_cfg)
    assert analysis["relevance_score"] >= 60.0
    assert len(analysis["topics"]) >= 1
    assert "PromptBench" in analysis["relevance_reason"] or "focus" in analysis["relevance_reason"].lower()

    draft = intelligence.generate_reply_draft({**conv, **analysis}, SAMPLE_PROFILE, offline_cfg)
    assert len(draft["content"]) > 20

    person = {
        "name": "Elena",
        "platform": "hn",
        "stage": "discovered",
        "topics": analysis["topics"],
        "relevance_reason": analysis["relevance_reason"],
    }
    followup = intelligence.generate_person_followup(person, SAMPLE_PROFILE, settings=offline_cfg)
    assert followup["draft_type"] == "connection_note"
    assert "Elena" in followup["content"]

    ideas = intelligence.generate_branding_ideas(
        SAMPLE_PROFILE, [{**conv, **analysis}], platform="both", count=2, settings=offline_cfg
    )
    assert len(ideas) == 2
    assert {i["platform"] for i in ideas} == {"linkedin", "x"}


def test_api_end_to_end_flow(client: TestClient) -> None:
    headers = _login_headers(client, "user1", "pagent123")

    # 1. Health
    health = client.get("/api/health")
    assert health.status_code == 200
    h_data = health.json()
    assert h_data["status"] == "ok"
    assert h_data["app_name"] == "pagent"
    assert h_data["llm_configured"] is False

    # 2. Profile GET & PUT
    prof = client.get("/api/profile", headers=headers)
    assert prof.status_code == 200
    assert prof.json()["name"] == "User 1"

    upd = client.put(
        "/api/profile",
        headers=headers,
        json={"name": "Jordan Kai", "skills": ["Python", "SQLite"], "subreddits": ["LocalLLaMA"]},
    )
    assert upd.status_code == 200
    assert upd.json()["name"] == "Jordan Kai"
    assert upd.json()["subreddits"] == ["LocalLLaMA"]

    # 3. Manual ingest (LinkedIn)
    manual = client.post(
        "/api/ingest/manual",
        headers=headers,
        json={
            "platform": "linkedin",
            "url": "https://linkedin.com/posts/123",
            "author_name": "Maya Lin",
            "author_handle": "mayalin",
            "title": "Local-first AI workflows",
            "content": "We moved our AI agents to Python + SQLite for deterministic evals.",
        },
    )
    assert manual.status_code == 200
    m_data = manual.json()
    conv_id = m_data["conversation"]["id"]
    draft_id = m_data["draft"]["id"]
    person_id = m_data["person"]["id"]
    assert m_data["person"]["stage"] == "discovered"

    # 4. List conversations & generate extra draft
    convs = client.get("/api/conversations?platform=linkedin", headers=headers)
    assert convs.status_code == 200
    assert len(convs.json()) == 1

    extra_draft = client.post(f"/api/conversations/{conv_id}/draft", headers=headers)
    assert extra_draft.status_code == 200

    # 5. Approve draft -> logs interaction & advances person stage to engaged
    patched_draft = client.patch(
        f"/api/drafts/{draft_id}",
        headers=headers,
        json={"status": "approved", "content": "Edited thoughtful reply."},
    )
    assert patched_draft.status_code == 200
    assert patched_draft.json()["status"] == "approved"

    people = client.get("/api/people", headers=headers).json()
    assert len(people) == 1
    assert people[0]["stage"] == "engaged"
    assert len(people[0]["interactions"]) == 1

    # 6. Person update, manual interaction, and followup
    assert client.patch(f"/api/people/{person_id}", headers=headers, json={"stage": "connected"}).json()["stage"] == "connected"
    inter = client.post(
        f"/api/people/{person_id}/interactions",
        headers=headers,
        json={"interaction_type": "note", "content": "Met at AI meetup"},
    )
    assert inter.status_code == 201
    followup = client.post(f"/api/people/{person_id}/followup", headers=headers, json={"goal": "coffee chat"})
    assert followup.status_code == 200
    assert followup.json()["draft_type"] == "followup"

    # 7. Create person manually
    new_p = client.post("/api/people", headers=headers, json={"name": "Samir Patel", "platform": "x", "handle": "@samir"})
    assert new_p.status_code == 201

    # 8. Branding generate & list
    gen = client.post("/api/branding/generate", headers=headers, json={"platform": "both", "count": 2})
    assert gen.status_code == 200
    assert len(gen.json()) == 2
    ideas = client.get("/api/branding/ideas", headers=headers).json()
    assert len(ideas) == 2

    # 9. Sync with mocked connectors
    mock_reddit = [
        {
            "external_id": "reddit:r1",
            "platform": "reddit",
            "title": "Python FastAPI + AI agents benchmark",
            "content": "Testing local-first AI agents with SQLite.",
            "url": "https://reddit.com/r/LocalLLaMA/1",
            "author_name": "reddit_user",
            "author_handle": "u/reddit_user",
            "score": 55,
            "published_at": None,
        }
    ]
    with (
        patch("app.connectors.fetch_reddit_subreddit", new=AsyncMock(return_value=mock_reddit)),
        patch("app.connectors.fetch_hn_query", new=AsyncMock(return_value=[])),
        patch("app.connectors.fetch_google_news", new=AsyncMock(return_value=[])),
        patch("app.connectors.fetch_devto_articles", new=AsyncMock(return_value=[])),
        patch("app.connectors.fetch_arxiv_papers", new=AsyncMock(return_value=[])),
        patch("app.connectors.fetch_github_repos", new=AsyncMock(return_value=[])),
        patch("app.connectors.fetch_rss_feed", new=AsyncMock(return_value=[])),
    ):
        sync_resp = client.post("/api/ingest/sync", headers=headers)
        assert sync_resp.status_code == 200
        s_data = sync_resp.json()
        assert s_data["synced_conversations"] == 1
        assert s_data["new_people"] == 1
        assert s_data["new_drafts"] == 1

    # 10. Briefing
    briefing = client.get("/api/briefing", headers=headers)
    assert briefing.status_code == 200
    b_data = briefing.json()
    assert b_data["stats"]["total_conversations"] == 2
    assert len(b_data["top_trends"]) >= 1
    assert len(b_data["top_opportunities"]) >= 1


def test_ollama_provider_and_think_stripping(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.config import detect_ollama_model, get_settings

    db_file = str(tmp_path / "ollama_test.db")
    monkeypatch.setenv("PAGENT_DB_PATH", db_file)
    monkeypatch.setenv("PAGENT_AUTH_SECRET", "test-secret")
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.setenv("LLM_PROVIDER", "ollama")
    monkeypatch.setenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434")
    monkeypatch.setenv("OLLAMA_MODEL", "qwen3:4b-instruct")

    tags_resp = MagicMock()
    tags_resp.raise_for_status.return_value = None
    tags_resp.json.return_value = {
        "models": [{"name": "qwen3:8b"}, {"name": "qwen3:4b-instruct"}]
    }

    chat_resp = MagicMock()
    chat_resp.raise_for_status.return_value = None
    chat_resp.json.return_value = {
        "message": {
            "content": '<think>internal reasoning</think>{"relevance_score": 88, "topics": ["agents"], "relevance_reason": "Strong match."}'
        }
    }

    with patch("app.config.httpx.get", return_value=tags_resp):
        assert detect_ollama_model("http://127.0.0.1:11434") == "qwen3:4b-instruct"
        cfg = get_settings()
        assert cfg.llm_configured is True
        assert cfg.active_provider == "ollama"
        assert cfg.active_model == "qwen3:4b-instruct"

        with patch("httpx.post", return_value=chat_resp) as mock_post:
            res = intelligence.analyze_conversation(
                {"platform": "hn", "title": "Agents", "content": "Local agents"},
                SAMPLE_PROFILE,
                cfg,
            )
            assert res["relevance_score"] == 88.0
            assert res["topics"] == ["agents"]
            sent_json = mock_post.call_args.kwargs["json"]
            assert sent_json["stream"] is False
            assert sent_json["think"] is False
            assert sent_json["model"] == "qwen3:4b-instruct"

        app = create_app()
        with TestClient(app) as c:
            h = c.get("/api/health").json()
            assert h["llm_configured"] is True
            assert h["llm_provider"] == "ollama"
            assert h["llm_model"] == "qwen3:4b-instruct"


def test_openrouter_provider_and_ollama_fallback(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.config import get_settings

    secret_key = "sk-or-v1-test-secret-do-not-leak"
    db_file = str(tmp_path / "openrouter_test.db")
    monkeypatch.setenv("PAGENT_DB_PATH", db_file)
    monkeypatch.setenv("PAGENT_AUTH_SECRET", "test-secret")
    monkeypatch.setenv("LLM_PROVIDER", "openrouter")
    monkeypatch.setenv("OPENROUTER_API_KEY", secret_key)
    monkeypatch.setenv("OPENROUTER_MODEL", "nvidia/nemotron-3-ultra-550b-a55b:free")
    monkeypatch.setenv("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1")
    monkeypatch.setenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434")
    monkeypatch.setenv("OLLAMA_MODEL", "qwen3:4b-instruct")

    tags_resp = MagicMock()
    tags_resp.raise_for_status.return_value = None
    tags_resp.json.return_value = {"models": [{"name": "qwen3:4b-instruct"}]}

    openrouter_ok = MagicMock()
    openrouter_ok.raise_for_status.return_value = None
    openrouter_ok.json.return_value = {
        "choices": [
            {
                "message": {
                    "content": '{"relevance_score": 91, "topics": ["openrouter"], "relevance_reason": "OpenRouter match."}'
                }
            }
        ]
    }

    ollama_fallback_resp = MagicMock()
    ollama_fallback_resp.raise_for_status.return_value = None
    ollama_fallback_resp.json.return_value = {
        "message": {
            "content": '{"relevance_score": 77, "topics": ["fallback"], "relevance_reason": "Ollama fallback match."}'
        }
    }

    with patch("app.config.httpx.get", return_value=tags_resp):
        cfg = get_settings()
        assert cfg.active_provider == "openrouter"
        assert cfg.active_model == "nvidia/nemotron-3-ultra-550b-a55b:free"

        with patch("httpx.post", return_value=openrouter_ok) as mock_post:
            res = intelligence.analyze_conversation(
                {"platform": "hn", "title": "Agents", "content": "OpenRouter test"},
                SAMPLE_PROFILE,
                cfg,
            )
            assert res["relevance_score"] == 91.0
            call_args = mock_post.call_args
            assert call_args.args[0] == "https://openrouter.ai/api/v1/chat/completions"
            assert call_args.kwargs["headers"]["Authorization"] == f"Bearer {secret_key}"
            assert call_args.kwargs["json"]["stream"] is False

        def post_side_effect(url: str, **kwargs):
            if "openrouter.ai" in url:
                raise RuntimeError("429 Rate Limited")
            return ollama_fallback_resp

        with patch("httpx.post", side_effect=post_side_effect) as mock_post:
            res = intelligence.analyze_conversation(
                {"platform": "hn", "title": "Agents", "content": "Fallback test"},
                SAMPLE_PROFILE,
                cfg,
            )
            assert res["relevance_score"] == 77.0
            assert res["topics"] == ["fallback"]
            assert mock_post.call_count == 2

        app = create_app()
        with TestClient(app) as c:
            headers = _login_headers(c, "user1", "pagent123")
            h_text = c.get("/api/health").text
            p_text = c.get("/api/profile", headers=headers).text
            assert secret_key not in h_text
            assert secret_key not in p_text
            h = c.get("/api/health").json()
            assert h["llm_configured"] is True
            assert h["llm_provider"] == "openrouter"
            assert h["llm_model"] == "nvidia/nemotron-3-ultra-550b-a55b:free"


def test_github_connector_parsing() -> None:
    gh_payload = {
        "items": [
            {
                "id": 424242,
                "full_name": "alex/local-agent-eval",
                "description": "Fast local-first LLM agent evaluation harness",
                "html_url": "https://github.com/alex/local-agent-eval",
                "stargazers_count": 310,
                "language": "Python",
                "topics": ["ai-agents", "sqlite", "evals"],
                "updated_at": "2026-12-01T00:00:00Z",
                "owner": {
                    "login": "alexdev",
                    "html_url": "https://github.com/alexdev",
                },
            }
        ]
    }
    items = connectors.parse_github_payload(gh_payload, "ai agents python")
    assert len(items) == 1
    assert items[0]["platform"] == "github"
    assert items[0]["external_id"] == "github:424242"
    assert items[0]["author_handle"] == "@alexdev"
    assert items[0]["score"] == 310


def test_v2_swarm_research_profile_parse_and_feedback_memory(client: TestClient) -> None:
    headers = _login_headers(client, "user1", "pagent123")

    # 1. Profile parse ("Tell pagent About You")
    parsed_resp = client.post(
        "/api/profile/parse",
        headers=headers,
        json={
            "raw_text": (
                "Priya Nair\n"
                "AI Systems Engineer building local-first developer tools in Python and TypeScript.\n"
                "Working on AgentTrace (evaluation harness for multi-agent workflows)."
            )
        },
    )
    assert parsed_resp.status_code == 200
    parsed = parsed_resp.json()["parsed_profile"]
    assert parsed["name"] == "Priya Nair"
    assert "Python" in parsed["skills"]
    assert len(parsed["github_queries"]) >= 1

    # 2. Manual ingest to seed a conversation & person
    manual = client.post(
        "/api/ingest/manual",
        headers=headers,
        json={
            "platform": "x",
            "url": "https://x.com/nina/status/1",
            "author_name": "Nina Chen",
            "author_handle": "@ninachen",
            "title": "Deterministic evals for AI agents",
            "content": "Keeping AI agent evals local in SQLite + Python saves hours of debugging.",
        },
    )
    assert manual.status_code == 200
    conv_id = manual.json()["conversation"]["id"]
    draft_id = manual.json()["draft"]["id"]
    person_id = manual.json()["person"]["id"]

    # 3. Context Research on conversation & person
    c_res = client.post(f"/api/conversations/{conv_id}/research", headers=headers)
    assert c_res.status_code == 200
    assert len(c_res.json()["context_brief"]) > 20

    p_res = client.post(f"/api/people/{person_id}/research", headers=headers)
    assert p_res.status_code == 200
    assert len(p_res.json()["context_brief"]) > 20
    assert isinstance(p_res.json()["shared_interests"], list)

    # 4. Feedback memory on PATCH /api/drafts/{id}
    patch_resp = client.patch(
        f"/api/drafts/{draft_id}",
        headers=headers,
        json={
            "status": "approved",
            "content": "Great point — keeping evals local in SQLite made our debugging 5x faster.",
            "feedback_note": "Keep replies concise and mention SQLite.",
            "was_edited": True,
        },
    )
    assert patch_resp.status_code == 200

    mem_resp = client.get("/api/memory/feedback", headers=headers)
    assert mem_resp.status_code == 200
    mem_data = mem_resp.json()
    assert mem_data["total_feedback"] == 1
    assert mem_data["approved_count"] == 1
    assert mem_data["edited_count"] == 1
    assert mem_data["recent_lessons"][0]["feedback_note"] == "Keep replies concise and mention SQLite."

    # 5. Full 7-Agent Swarm Run (sync_sources=False for deterministic offline test)
    swarm_resp = client.post("/api/swarm/run", headers=headers, json={"sync_sources": False, "max_items": 5})
    assert swarm_resp.status_code == 200
    run = swarm_resp.json()["run"]
    assert run["status"] == "completed"
    assert len(run["steps"]) == 7
    step_names = [s["agent_name"] for s in run["steps"]]
    assert step_names == [
        "domain_intelligence",
        "people_discovery",
        "conversation_intelligence",
        "context_research",
        "communication",
        "personal_branding",
        "relationship_intelligence",
    ]

    # 6. List swarm runs
    runs_resp = client.get("/api/swarm/runs", headers=headers)
    assert runs_resp.status_code == 200
    assert len(runs_resp.json()) >= 1
    assert len(runs_resp.json()[0]["steps"]) == 7


def test_v3_array_coercion_storage_backend_tone_and_to_post(client: TestClient) -> None:
    # 1. Array coercion helper
    assert db.ensure_str_list(["a", " b ", ""]) == ["a", "b"]
    assert db.ensure_str_list('["x", "y"]') == ["x", "y"]
    assert db.ensure_str_list("Project: A, Trend: B") == ["Project: A", "Trend: B"]
    assert db.ensure_str_list("line1\nline2") == ["line1", "line2"]
    assert db.ensure_str_list(None) == []

    # 2. Health reports storage_backend without leaking DATABASE_URL
    h = client.get("/api/health").json()
    assert h["storage_backend"] == "sqlite"

    headers = _login_headers(client, "user1", "pagent123")

    # 3. Ingest a conversation
    manual = client.post(
        "/api/ingest/manual",
        headers=headers,
        json={
            "platform": "x",
            "author_name": "Sam Lee",
            "title": "Why local evals matter",
            "content": "Running AI agent evals locally in SQLite makes debugging instant.",
        },
    )
    assert manual.status_code == 200
    conv_id = manual.json()["conversation"]["id"]

    # 4. Regenerate reply with specific tone
    punchy = client.post(
        f"/api/conversations/{conv_id}/draft",
        headers=headers,
        json={"tone": "punchy"},
    )
    assert punchy.status_code == 200
    assert punchy.json()["tone"] == "punchy"

    # 5. Turn conversation into a Studio post
    to_post = client.post(
        f"/api/conversations/{conv_id}/to-post",
        headers=headers,
        json={"platform": "linkedin"},
    )
    assert to_post.status_code == 200
    post = to_post.json()
    assert post["platform"] == "linkedin"
    assert post["status"] == "draft"
    assert isinstance(post["grounded_in"], list)
    assert len(post["grounded_in"]) >= 1

    # 6. Edit & mark post as posted
    patched = client.patch(
        f"/api/branding/ideas/{post['id']}",
        headers=headers,
        json={"title": "Edited Title", "content": "Edited body", "status": "posted"},
    )
    assert patched.status_code == 200
    assert patched.json()["title"] == "Edited Title"
    assert patched.json()["status"] == "posted"

    # 7. Branding generate always returns grounded_in as list[str]
    gen = client.post(
        "/api/branding/generate",
        headers=headers,
        json={"platform": "both", "count": 3},
    )
    assert gen.status_code == 200
    for idea in gen.json():
        assert isinstance(idea["grounded_in"], list)
        assert isinstance(idea["topics"], list)


def test_free_news_devto_arxiv_connectors_and_query_derivation(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    # 1. Google News RSS parsing
    gnews_rss = """<?xml version="1.0" encoding="UTF-8"?>
    <rss version="2.0">
      <channel>
        <title>AI agents - Google News</title>
        <item>
          <guid>gn-1</guid>
          <title>Local AI Agents Gain Traction - TechNews</title>
          <link>https://news.google.com/articles/123</link>
          <description>&lt;a href="https://example.com"&gt;Local AI Agents&lt;/a&gt; are growing.</description>
          <source url="https://technews.example">TechNews</source>
        </item>
      </channel>
    </rss>"""
    news_items = connectors.parse_google_news_feed(gnews_rss, "AI agents")
    assert len(news_items) == 1
    assert news_items[0]["platform"] == "news"
    assert news_items[0]["author_name"] == "TechNews"

    # 2. Dev.to JSON parsing
    devto_payload = [
        {
            "id": 777,
            "title": "Building FastAPI + SQLite Agents",
            "description": "A clean local-first pattern.",
            "url": "https://dev.to/alice/fastapi-sqlite-agents",
            "tag_list": ["python", "ai", "fastapi"],
            "public_reactions_count": 42,
            "published_at": "2026-12-01T00:00:00Z",
            "user": {"name": "Alice Dev", "username": "alicedev"},
        }
    ]
    dev_items = connectors.parse_devto_payload(devto_payload, "python")
    assert len(dev_items) == 1
    assert dev_items[0]["platform"] == "devto"
    assert dev_items[0]["author_handle"] == "@alicedev"
    assert dev_items[0]["score"] == 42

    # 3. arXiv Atom parsing
    arxiv_xml = """<?xml version="1.0" encoding="UTF-8"?>
    <feed xmlns="http://www.w3.org/2005/Atom">
      <entry>
        <id>http://arxiv.org/abs/2601.00001v1</id>
        <title>Evaluating Multi-Agent Tool Use</title>
        <summary>We propose deterministic benchmarks for tool-using LLM agents.</summary>
        <author><name>Dr. Jane Doe</name></author>
        <link href="http://arxiv.org/abs/2601.00001v1" rel="alternate" type="text/html"/>
      </entry>
    </feed>"""
    arxiv_items = connectors.parse_arxiv_feed(arxiv_xml, "AI agents")
    assert len(arxiv_items) == 1
    assert arxiv_items[0]["platform"] == "arxiv"
    assert arxiv_items[0]["author_name"] == "Dr. Jane Doe"

    # 4. Query & tag derivation from bio-only profile
    bio_profile = {
        "role": "ML Systems Engineer",
        "skills": ["Python", "PyTorch"],
        "interests": ["AI agents", "evals"],
        "hn_queries": [],
    }
    queries = connectors.derive_search_queries(bio_profile)
    assert "AI agents" in queries
    assert "Python" in queries
    tags = connectors.derive_devto_tags(bio_profile)
    assert "python" in tags

    # 5. gnews_configured in /api/health
    assert client.get("/api/health").json()["gnews_configured"] is False
    monkeypatch.setenv("GNEWS_API_KEY", "test-gnews-key")
    assert client.get("/api/health").json()["gnews_configured"] is True


def test_per_user_encrypted_byok_keys(client: TestClient, temp_db: str) -> None:
    from app.config import resolve_user_settings

    # Unauthenticated /api/keys must 401
    assert client.get("/api/keys").status_code == 401

    h1 = _login_headers(client, "user1", "pagent123")
    h2 = _login_headers(client, "user2", "pagent123")

    raw_or_key = "sk-or-v1-user1-secret-998877"
    raw_gem_key = "AIzaSyUser1SecretGeminiKey123"
    raw_gnews_key = "gnews-user1-secret-abc"

    # 1. User1 saves encrypted keys
    put_resp = client.put(
        "/api/keys",
        headers=h1,
        json={
            "preferred_provider": "gemini",
            "preferred_model": "gemini-2.5-flash",
            "openrouter_api_key": raw_or_key,
            "gemini_api_key": raw_gem_key,
            "gnews_api_key": raw_gnews_key,
        },
    )
    assert put_resp.status_code == 200
    data = put_resp.json()
    assert data["preferred_provider"] == "gemini"
    assert data["preferred_model"] == "gemini-2.5-flash"
    assert data["providers"]["openrouter"]["configured"] is True
    assert raw_or_key not in put_resp.text
    assert raw_gem_key not in put_resp.text
    assert raw_gnews_key not in put_resp.text
    assert data["providers"]["openrouter"]["hint"].startswith("sk-or")
    assert data["providers"]["openrouter"]["hint"].endswith("98877")

    # 2. Raw keys must NOT appear in SQLite DB
    with db.get_conn(temp_db) as conn:
        row = conn.execute("SELECT * FROM user_keys").fetchone()
        assert row is not None
        assert raw_or_key not in row["openrouter_api_key_enc"]
        assert raw_gem_key not in row["gemini_api_key_enc"]
        assert raw_gnews_key not in row["gnews_api_key_enc"]

        u1 = db.get_user_by_username(conn, "user1")
        u2 = db.get_user_by_username(conn, "user2")
        assert u1 is not None and u2 is not None
        u1_cfg = resolve_user_settings(conn, u1["id"])
        u2_cfg = resolve_user_settings(conn, u2["id"])
        assert u1_cfg.active_provider == "gemini"
        assert u1_cfg.active_model == "gemini-2.5-flash"
        assert u1_cfg.openrouter_api_key == raw_or_key
        assert u1_cfg.gnews_api_key == raw_gnews_key
        assert u2_cfg.gemini_api_key is None
        assert u2_cfg.openrouter_api_key is None

    # 3. User2 GET /api/keys is completely isolated
    u2_keys = client.get("/api/keys", headers=h2).json()
    assert u2_keys["providers"]["openrouter"]["configured"] is False
    assert u2_keys["providers"]["gemini"]["configured"] is False

    # 4. User1 deletes gemini key
    del_resp = client.delete("/api/keys/gemini", headers=h1)
    assert del_resp.status_code == 200
    assert del_resp.json()["providers"]["gemini"]["configured"] is False
    assert del_resp.json()["providers"]["openrouter"]["configured"] is True
