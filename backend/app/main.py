"""FastAPI application for pagent (Private Agent — Personal Intelligence & Networking System)."""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import Any

import httpx
from fastapi import Depends, FastAPI, HTTPException, Query, Request, status
from fastapi.middleware.cors import CORSMiddleware

from app import auth, connectors, db, intelligence, memory, swarm_engine
from app.config import get_settings, resolve_user_settings
from app.models import (
    AuthLoginRequest,
    AuthRegisterRequest,
    AuthResponse,
    BrandingGenerateRequest,
    BrandingIdeaResponse,
    BrandingIdeaUpdate,
    BriefingResponse,
    ConversationResponse,
    ConversationToPostRequest,
    DraftResponse,
    DraftToneRequest,
    DraftUpdate,
    FeedbackMemorySummaryResponse,
    FollowupRequest,
    HealthResponse,
    InteractionCreate,
    InteractionResponse,
    KeyProviderName,
    ManualIngestRequest,
    PersonCreate,
    PersonResponse,
    PersonUpdate,
    ProfileParseRequest,
    ProfileResponse,
    ProfileUpdate,
    SwarmRunRequest,
    SwarmRunResponse,
    SyncResponse,
    UserKeysStatusResponse,
    UserKeysUpdateRequest,
    UserResponse,
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    cfg = get_settings()
    target = db._resolve_postgres_dsn() or cfg.db_path
    db.init_db()
    app.state.db_initialized_for = target
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="pagent API",
        description="Private Agent — Personal Intelligence & Networking System",
        version="2.1.0",
        lifespan=lifespan,
    )
    app.state.db_initialized_for = None

    @app.middleware("http")
    async def _ensure_db_ready(request: Request, call_next):
        cfg = get_settings()
        target = db._resolve_postgres_dsn() or cfg.db_path
        if getattr(app.state, "db_initialized_for", None) != target:
            db.init_db()
            app.state.db_initialized_for = target
        return await call_next(request)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/api/health", response_model=HealthResponse)
    def health() -> HealthResponse:
        cfg = get_settings()
        pg_dsn = db._resolve_postgres_dsn()
        backend_kind = "supabase-postgres" if pg_dsn else cfg.storage_backend
        return HealthResponse(
            status="ok",
            app_name="pagent",
            storage_backend=backend_kind,
            gnews_configured=cfg.gnews_configured,
            llm_configured=cfg.llm_configured,
            llm_provider=cfg.active_provider,
            llm_model=cfg.active_model,
            db_path="postgres" if pg_dsn else cfg.db_path,
        )

    @app.post("/api/auth/register", response_model=AuthResponse, status_code=201)
    def register(payload: AuthRegisterRequest) -> dict[str, Any]:
        with db.get_conn() as conn:
            if db.get_user_by_username(conn, payload.username):
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Username already exists",
                )
            user = db.create_user(
                conn,
                username=payload.username,
                password_hash=auth.hash_password(payload.password),
                display_name=payload.display_name,
            )
            token = auth.create_access_token(user["id"], user["username"])
            return {"token": token, "user": user}

    @app.post("/api/auth/login", response_model=AuthResponse)
    def login(payload: AuthLoginRequest) -> dict[str, Any]:
        with db.get_conn() as conn:
            row = db.get_user_by_username(conn, payload.username)
            if not row or not auth.verify_password(payload.password, row["password_hash"]):
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Invalid username or password",
                )
            user = db.get_user_by_id(conn, row["id"])
            assert user is not None
            token = auth.create_access_token(user["id"], user["username"])
            return {"token": token, "user": user}

    @app.get("/api/auth/me", response_model=UserResponse)
    def me(current_user: dict[str, Any] = Depends(auth.get_current_user)) -> dict[str, Any]:
        return current_user

    @app.post("/api/auth/tutorial/complete", response_model=UserResponse)
    def complete_tutorial(
        current_user: dict[str, Any] = Depends(auth.get_current_user),
    ) -> dict[str, Any]:
        with db.get_conn() as conn:
            updated = db.mark_tutorial_completed(conn, current_user["id"])
            assert updated is not None
            return updated

    @app.get("/api/profile", response_model=ProfileResponse)
    def read_profile(
        current_user: dict[str, Any] = Depends(auth.get_current_user),
    ) -> dict[str, Any]:
        with db.get_conn() as conn:
            return db.get_profile(conn, current_user["id"])

    @app.put("/api/profile", response_model=ProfileResponse)
    def save_profile(
        payload: ProfileUpdate,
        current_user: dict[str, Any] = Depends(auth.get_current_user),
    ) -> dict[str, Any]:
        with db.get_conn() as conn:
            return db.update_profile(
                conn, current_user["id"], payload.model_dump(exclude_unset=True)
            )

    @app.get("/api/keys", response_model=UserKeysStatusResponse)
    def get_keys(
        current_user: dict[str, Any] = Depends(auth.get_current_user),
    ) -> dict[str, Any]:
        with db.get_conn() as conn:
            return db.get_user_keys_status(conn, current_user["id"])

    @app.put("/api/keys", response_model=UserKeysStatusResponse)
    def put_keys(
        payload: UserKeysUpdateRequest,
        current_user: dict[str, Any] = Depends(auth.get_current_user),
    ) -> dict[str, Any]:
        with db.get_conn() as conn:
            return db.upsert_user_keys(
                conn, current_user["id"], payload.model_dump(exclude_unset=True)
            )

    @app.delete("/api/keys/{provider}", response_model=UserKeysStatusResponse)
    def remove_key(
        provider: KeyProviderName,
        current_user: dict[str, Any] = Depends(auth.get_current_user),
    ) -> dict[str, Any]:
        with db.get_conn() as conn:
            return db.delete_user_key(conn, current_user["id"], provider)

    @app.post("/api/profile/parse")
    def parse_profile(
        payload: ProfileParseRequest,
        current_user: dict[str, Any] = Depends(auth.get_current_user),
    ) -> dict[str, Any]:
        with db.get_conn() as conn:
            cfg = resolve_user_settings(conn, current_user["id"])
        parsed = swarm_engine.parse_profile_from_text(payload.raw_text, cfg)
        return {"parsed_profile": parsed}

    def _ingest_and_analyze_items(
        user_id: int, items: list[dict[str, Any]]
    ) -> tuple[int, int, int]:
        synced_convs = 0
        new_people = 0
        new_drafts = 0
        with db.get_conn() as conn:
            cfg = resolve_user_settings(conn, user_id)
            profile = db.get_profile(conn, user_id)
            for item in items:
                analysis = intelligence.analyze_conversation(item, profile, cfg)
                conv_data = {**item, **analysis}
                conv, conv_created = db.upsert_conversation(conn, user_id, conv_data)
                if not conv_created:
                    continue
                synced_convs += 1

                person_id: int | None = None
                if conv.get("author_name") or conv.get("author_handle"):
                    person, person_created = db.upsert_person(
                        conn,
                        user_id,
                        {
                            "name": conv.get("author_name") or conv.get("author_handle"),
                            "handle": conv.get("author_handle"),
                            "platform": conv["platform"],
                            "profile_url": conv.get("url"),
                            "relevance_reason": analysis["relevance_reason"],
                            "topics": analysis["topics"],
                        },
                    )
                    person_id = person["id"]
                    if person_created:
                        new_people += 1

                if analysis["relevance_score"] >= 45.0:
                    lessons = memory.retrieve_relevant_lessons(
                        conn, user_id, analysis["topics"], conv["platform"]
                    )
                    draft_out = intelligence.generate_reply_draft(
                        conv, profile, cfg, lessons=lessons
                    )
                    db.create_draft(
                        conn,
                        user_id,
                        {
                            "conversation_id": conv["id"],
                            "person_id": person_id,
                            "platform": conv["platform"],
                            "draft_type": "reply",
                            "content": draft_out["content"],
                            "tone": draft_out["tone"],
                        },
                    )
                    new_drafts += 1
        return synced_convs, new_people, new_drafts

    @app.post("/api/ingest/sync", response_model=SyncResponse)
    async def sync_sources(
        current_user: dict[str, Any] = Depends(auth.get_current_user),
    ) -> SyncResponse:
        user_id = current_user["id"]
        with db.get_conn() as conn:
            cfg = resolve_user_settings(conn, user_id)
            profile = db.get_profile(conn, user_id)

        fetched: list[dict[str, Any]] = []
        sources_count: dict[str, int] = {
            "reddit": 0,
            "hn": 0,
            "github": 0,
            "rss": 0,
            "news": 0,
            "devto": 0,
            "arxiv": 0,
        }
        errors: list[str] = []

        queries = connectors.derive_search_queries(profile, max_queries=3)
        gh_queries = profile.get("github_queries") or queries[:2]
        devto_tags = connectors.derive_devto_tags(profile, max_tags=2)

        async with httpx.AsyncClient(timeout=cfg.request_timeout) as client:
            for sub in profile.get("subreddits", []):
                try:
                    posts = await connectors.fetch_reddit_subreddit(client, sub, limit=6)
                    fetched.extend(posts)
                    sources_count["reddit"] += len(posts)
                except Exception as exc:
                    errors.append(f"reddit/{sub}: {exc}")

            for query in queries:
                try:
                    posts = await connectors.fetch_hn_query(client, query, limit=5)
                    fetched.extend(posts)
                    sources_count["hn"] += len(posts)
                except Exception as exc:
                    errors.append(f"hn/{query}: {exc}")

                try:
                    news_posts = await connectors.fetch_google_news(client, query, limit=4)
                    fetched.extend(news_posts)
                    sources_count["news"] += len(news_posts)
                except Exception as exc:
                    errors.append(f"news/{query}: {exc}")

                if cfg.gnews_api_key:
                    try:
                        gnews_posts = await connectors.fetch_gnews(
                            client, query, cfg.gnews_api_key, limit=4
                        )
                        fetched.extend(gnews_posts)
                        sources_count["news"] += len(gnews_posts)
                    except Exception as exc:
                        errors.append(f"gnews/{query}: {exc}")

            for tag in devto_tags:
                try:
                    dev_posts = await connectors.fetch_devto_articles(client, tag, limit=4)
                    fetched.extend(dev_posts)
                    sources_count["devto"] += len(dev_posts)
                except Exception as exc:
                    errors.append(f"devto/{tag}: {exc}")

            if queries:
                try:
                    arxiv_posts = await connectors.fetch_arxiv_papers(client, queries[0], limit=4)
                    fetched.extend(arxiv_posts)
                    sources_count["arxiv"] += len(arxiv_posts)
                except Exception as exc:
                    errors.append(f"arxiv/{queries[0]}: {exc}")

            for gh_query in gh_queries:
                try:
                    posts = await connectors.fetch_github_repos(
                        client, gh_query, limit=5, token=cfg.github_token
                    )
                    fetched.extend(posts)
                    sources_count["github"] += len(posts)
                except Exception as exc:
                    errors.append(f"github/{gh_query}: {exc}")

            for feed_url in profile.get("rss_feeds", []):
                try:
                    posts = await connectors.fetch_rss_feed(client, feed_url, limit=5)
                    fetched.extend(posts)
                    sources_count["rss"] += len(posts)
                except Exception as exc:
                    errors.append(f"rss/{feed_url}: {exc}")

        synced_convs, new_people, new_drafts = _ingest_and_analyze_items(user_id, fetched)
        return SyncResponse(
            synced_conversations=synced_convs,
            new_people=new_people,
            new_drafts=new_drafts,
            sources=sources_count,
            errors=errors,
        )

    @app.post("/api/ingest/manual")
    def ingest_manual(
        payload: ManualIngestRequest,
        current_user: dict[str, Any] = Depends(auth.get_current_user),
    ) -> dict[str, Any]:
        user_id = current_user["id"]
        normalized = connectors.normalize_manual_post(
            platform=payload.platform,
            content=payload.content,
            url=payload.url,
            author_name=payload.author_name,
            author_handle=payload.author_handle,
            title=payload.title,
        )
        with db.get_conn() as conn:
            cfg = resolve_user_settings(conn, user_id)
            profile = db.get_profile(conn, user_id)
            analysis = intelligence.analyze_conversation(normalized, profile, cfg)
            conv, _ = db.upsert_conversation(conn, user_id, {**normalized, **analysis})

            person = None
            if conv.get("author_name") or conv.get("author_handle"):
                person, _ = db.upsert_person(
                    conn,
                    user_id,
                    {
                        "name": conv.get("author_name") or conv.get("author_handle"),
                        "handle": conv.get("author_handle"),
                        "platform": conv["platform"],
                        "profile_url": conv.get("url"),
                        "relevance_reason": analysis["relevance_reason"],
                        "topics": analysis["topics"],
                    },
                )

            lessons = memory.retrieve_relevant_lessons(
                conn, user_id, analysis["topics"], conv["platform"]
            )
            draft_out = intelligence.generate_reply_draft(conv, profile, cfg, lessons=lessons)
            draft = db.create_draft(
                conn,
                user_id,
                {
                    "conversation_id": conv["id"],
                    "person_id": person["id"] if person else None,
                    "platform": conv["platform"],
                    "draft_type": "reply",
                    "content": draft_out["content"],
                    "tone": draft_out["tone"],
                },
            )
            conv = db.get_conversation(conn, user_id, conv["id"])
            return {"conversation": conv, "draft": draft, "person": person}

    @app.get("/api/briefing", response_model=BriefingResponse)
    def get_briefing(
        current_user: dict[str, Any] = Depends(auth.get_current_user),
    ) -> dict[str, Any]:
        user_id = current_user["id"]
        with db.get_conn() as conn:
            profile = db.get_profile(conn, user_id)
            conversations = db.list_conversations(conn, user_id, limit=100)
            people = db.list_people(conn, user_id)
            drafts = db.list_drafts(conn, user_id)
            return intelligence.build_daily_briefing(profile, conversations, people, drafts)

    @app.get("/api/conversations", response_model=list[ConversationResponse])
    def get_conversations(
        platform: str | None = Query(default=None),
        status: str | None = Query(default=None),
        current_user: dict[str, Any] = Depends(auth.get_current_user),
    ) -> list[dict[str, Any]]:
        with db.get_conn() as conn:
            return db.list_conversations(
                conn, current_user["id"], platform=platform, status=status
            )

    @app.post("/api/conversations/{conversation_id}/draft", response_model=DraftResponse)
    def draft_for_conversation(
        conversation_id: int,
        payload: DraftToneRequest | None = None,
        current_user: dict[str, Any] = Depends(auth.get_current_user),
    ) -> dict[str, Any]:
        user_id = current_user["id"]
        with db.get_conn() as conn:
            cfg = resolve_user_settings(conn, user_id)
            conv = db.get_conversation(conn, user_id, conversation_id)
            if not conv:
                raise HTTPException(status_code=404, detail="Conversation not found")
            profile = db.get_profile(conn, user_id)
            person_id = None
            if conv.get("author_name") or conv.get("author_handle"):
                person, _ = db.upsert_person(
                    conn,
                    user_id,
                    {
                        "name": conv.get("author_name") or conv.get("author_handle"),
                        "handle": conv.get("author_handle"),
                        "platform": conv["platform"],
                        "profile_url": conv.get("url"),
                        "relevance_reason": conv.get("relevance_reason", ""),
                        "topics": conv.get("topics", []),
                    },
                )
                person_id = person["id"]

            lessons = memory.retrieve_relevant_lessons(
                conn, user_id, conv.get("topics"), conv.get("platform")
            )
            draft_out = intelligence.generate_reply_draft(
                conv,
                profile,
                cfg,
                lessons=lessons,
                tone=payload.tone if payload else None,
            )
            return db.create_draft(
                conn,
                user_id,
                {
                    "conversation_id": conv["id"],
                    "person_id": person_id,
                    "platform": conv["platform"],
                    "draft_type": "reply",
                    "content": draft_out["content"],
                    "tone": draft_out["tone"],
                },
            )

    @app.post("/api/conversations/{conversation_id}/to-post", response_model=BrandingIdeaResponse)
    def conversation_to_post(
        conversation_id: int,
        payload: ConversationToPostRequest | None = None,
        current_user: dict[str, Any] = Depends(auth.get_current_user),
    ) -> dict[str, Any]:
        user_id = current_user["id"]
        target_platform = payload.platform if payload else "linkedin"
        with db.get_conn() as conn:
            cfg = resolve_user_settings(conn, user_id)
            conv = db.get_conversation(conn, user_id, conversation_id)
            if not conv:
                raise HTTPException(status_code=404, detail="Conversation not found")
            profile = db.get_profile(conn, user_id)
            lessons = memory.retrieve_relevant_lessons(conn, user_id, conv.get("topics"), target_platform)
            idea_data = intelligence.conversation_to_studio_post(
                conv, profile, platform=target_platform, settings=cfg, lessons=lessons
            )
            return db.create_branding_idea(conn, user_id, idea_data)

    @app.post("/api/conversations/{conversation_id}/research", response_model=ConversationResponse)
    def research_conversation(
        conversation_id: int,
        current_user: dict[str, Any] = Depends(auth.get_current_user),
    ) -> dict[str, Any]:
        user_id = current_user["id"]
        with db.get_conn() as conn:
            cfg = resolve_user_settings(conn, user_id)
            conv = db.get_conversation(conn, user_id, conversation_id)
            if not conv:
                raise HTTPException(status_code=404, detail="Conversation not found")
            profile = db.get_profile(conn, user_id)
            brief = swarm_engine.research_conversation_context(conv, profile, cfg)
            updated = db.update_conversation_context(conn, user_id, conversation_id, brief)
            return updated  # type: ignore[return-value]

    @app.get("/api/drafts", response_model=list[DraftResponse])
    def get_drafts(
        status: str | None = Query(default=None),
        current_user: dict[str, Any] = Depends(auth.get_current_user),
    ) -> list[dict[str, Any]]:
        with db.get_conn() as conn:
            return db.list_drafts(conn, current_user["id"], status=status)

    @app.patch("/api/drafts/{draft_id}", response_model=DraftResponse)
    def patch_draft(
        draft_id: int,
        payload: DraftUpdate,
        current_user: dict[str, Any] = Depends(auth.get_current_user),
    ) -> dict[str, Any]:
        with db.get_conn() as conn:
            updated = db.update_draft(
                conn, current_user["id"], draft_id, payload.model_dump(exclude_unset=True)
            )
            if not updated:
                raise HTTPException(status_code=404, detail="Draft not found")
            return updated

    @app.get("/api/people", response_model=list[PersonResponse])
    def get_people(
        stage: str | None = Query(default=None),
        current_user: dict[str, Any] = Depends(auth.get_current_user),
    ) -> list[dict[str, Any]]:
        with db.get_conn() as conn:
            return db.list_people(conn, current_user["id"], stage=stage)

    @app.post("/api/people", response_model=PersonResponse, status_code=201)
    def create_person(
        payload: PersonCreate,
        current_user: dict[str, Any] = Depends(auth.get_current_user),
    ) -> dict[str, Any]:
        with db.get_conn() as conn:
            person, _ = db.upsert_person(conn, current_user["id"], payload.model_dump())
            return person

    @app.patch("/api/people/{person_id}", response_model=PersonResponse)
    def patch_person(
        person_id: int,
        payload: PersonUpdate,
        current_user: dict[str, Any] = Depends(auth.get_current_user),
    ) -> dict[str, Any]:
        with db.get_conn() as conn:
            updated = db.update_person(
                conn, current_user["id"], person_id, payload.model_dump(exclude_unset=True)
            )
            if not updated:
                raise HTTPException(status_code=404, detail="Person not found")
            return updated

    @app.post("/api/people/{person_id}/interactions", response_model=InteractionResponse, status_code=201)
    def log_interaction(
        person_id: int,
        payload: InteractionCreate,
        current_user: dict[str, Any] = Depends(auth.get_current_user),
    ) -> dict[str, Any]:
        user_id = current_user["id"]
        with db.get_conn() as conn:
            if not db.get_person(conn, user_id, person_id):
                raise HTTPException(status_code=404, detail="Person not found")
            return db.add_interaction(
                conn,
                user_id=user_id,
                person_id=person_id,
                interaction_type=payload.interaction_type,
                content=payload.content,
                conversation_id=payload.conversation_id,
            )

    @app.post("/api/people/{person_id}/followup", response_model=DraftResponse)
    def generate_followup(
        person_id: int,
        payload: FollowupRequest | None = None,
        current_user: dict[str, Any] = Depends(auth.get_current_user),
    ) -> dict[str, Any]:
        user_id = current_user["id"]
        with db.get_conn() as conn:
            cfg = resolve_user_settings(conn, user_id)
            person = db.get_person(conn, user_id, person_id)
            if not person:
                raise HTTPException(status_code=404, detail="Person not found")
            profile = db.get_profile(conn, user_id)
            followup = intelligence.generate_person_followup(
                person,
                profile,
                goal=payload.goal if payload else None,
                settings=cfg,
            )
            return db.create_draft(
                conn,
                user_id,
                {
                    "person_id": person_id,
                    "platform": (payload.channel if payload and payload.channel else person["platform"]),
                    "draft_type": followup["draft_type"],
                    "content": followup["content"],
                    "tone": profile.get("voice_style", "").split(",")[0].strip(),
                },
            )

    @app.post("/api/people/{person_id}/research", response_model=PersonResponse)
    def research_person(
        person_id: int,
        current_user: dict[str, Any] = Depends(auth.get_current_user),
    ) -> dict[str, Any]:
        user_id = current_user["id"]
        with db.get_conn() as conn:
            cfg = resolve_user_settings(conn, user_id)
            person = db.get_person(conn, user_id, person_id)
            if not person:
                raise HTTPException(status_code=404, detail="Person not found")
            profile = db.get_profile(conn, user_id)
            conversations = db.list_conversations(conn, user_id, limit=50)
            research = swarm_engine.research_person_context(person, conversations, profile, cfg)
            updated = db.update_person(conn, user_id, person_id, research)
            return updated  # type: ignore[return-value]

    @app.get("/api/branding/ideas", response_model=list[BrandingIdeaResponse])
    def get_branding_ideas(
        platform: str | None = Query(default=None),
        current_user: dict[str, Any] = Depends(auth.get_current_user),
    ) -> list[dict[str, Any]]:
        with db.get_conn() as conn:
            return db.list_branding_ideas(conn, current_user["id"], platform=platform)

    @app.post("/api/branding/generate", response_model=list[BrandingIdeaResponse])
    def generate_branding(
        payload: BrandingGenerateRequest | None = None,
        current_user: dict[str, Any] = Depends(auth.get_current_user),
    ) -> list[dict[str, Any]]:
        user_id = current_user["id"]
        req = payload or BrandingGenerateRequest()
        with db.get_conn() as conn:
            cfg = resolve_user_settings(conn, user_id)
            profile = db.get_profile(conn, user_id)
            conversations = db.list_conversations(conn, user_id, limit=30)
            lessons = memory.retrieve_relevant_lessons(conn, user_id, profile.get("interests"))
            raw_ideas = intelligence.generate_branding_ideas(
                profile=profile,
                conversations=conversations,
                platform=req.platform or "both",
                count=req.count,
                settings=cfg,
                lessons=lessons,
            )
            return [db.create_branding_idea(conn, user_id, idea) for idea in raw_ideas]

    @app.patch("/api/branding/ideas/{idea_id}", response_model=BrandingIdeaResponse)
    def patch_branding_idea(
        idea_id: int,
        payload: BrandingIdeaUpdate,
        current_user: dict[str, Any] = Depends(auth.get_current_user),
    ) -> dict[str, Any]:
        with db.get_conn() as conn:
            updated = db.update_branding_idea(
                conn, current_user["id"], idea_id, payload.model_dump(exclude_unset=True)
            )
            if not updated:
                raise HTTPException(status_code=404, detail="Branding idea not found")
            return updated

    @app.post("/api/swarm/run")
    async def trigger_swarm_run(
        payload: SwarmRunRequest | None = None,
        current_user: dict[str, Any] = Depends(auth.get_current_user),
    ) -> dict[str, Any]:
        req = payload or SwarmRunRequest()
        run = await swarm_engine.run_swarm(
            user_id=current_user["id"],
            sync_sources=req.sync_sources,
            max_items=req.max_items,
            settings=None,
        )
        return {"run": run}

    @app.get("/api/swarm/runs", response_model=list[SwarmRunResponse])
    def get_swarm_runs(
        limit: int = Query(default=10, ge=1, le=50),
        current_user: dict[str, Any] = Depends(auth.get_current_user),
    ) -> list[dict[str, Any]]:
        with db.get_conn() as conn:
            return db.list_swarm_runs(conn, current_user["id"], limit=limit)

    @app.get("/api/memory/feedback", response_model=FeedbackMemorySummaryResponse)
    def get_feedback_memory(
        current_user: dict[str, Any] = Depends(auth.get_current_user),
    ) -> dict[str, Any]:
        with db.get_conn() as conn:
            return memory.get_feedback_summary(conn, current_user["id"])

    return app


app = create_app()


if __name__ == "__main__":
    import os
    if os.getenv("ENCORE_LISTEN_ADDR"):
        import encore

        encore.run(app)
    else:
        import uvicorn

        uvicorn.run(app, host="127.0.0.1", port=8001)
