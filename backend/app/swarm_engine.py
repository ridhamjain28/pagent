"""7-Agent Swarm Orchestrator and Research Agents for NEXUS v2."""

from __future__ import annotations

import re
from collections import Counter
from typing import Any

import httpx

from app import connectors, db, intelligence, memory
from app.config import Settings, get_settings, resolve_user_settings


def parse_profile_from_text(raw_text: str, settings: Settings | None = None) -> dict[str, Any]:
    """Domain Intelligence Agent: parse unstructured bio/resume/notes into a structured Profile."""
    cfg = settings or get_settings()
    if cfg.llm_configured:
        prompt = (
            "Extract a structured personal intelligence profile from the following raw text.\n"
            f"Raw text:\n{raw_text[:4000]}\n\n"
            "Return JSON with exact keys:\n"
            '{"name": "...", "role": "...", "bio": "2-3 sentence summary", '
            '"skills": ["..."], "interests": ["..."], "projects": ["..."], '
            '"voice_style": "short style description", '
            '"subreddits": ["relevant subreddit names without r/"], '
            '"hn_queries": ["2-4 HN search queries"], '
            '"github_queries": ["2-3 GitHub repo search queries"], '
            '"rss_feeds": ["optional RSS URLs if mentioned"]}'
        )
        llm_res = intelligence._call_llm_json(prompt, cfg)
        if llm_res and isinstance(llm_res, dict) and llm_res.get("name"):
            return {
                "name": str(llm_res.get("name") or "User").strip(),
                "role": str(llm_res.get("role") or "").strip(),
                "bio": str(llm_res.get("bio") or raw_text[:300]).strip(),
                "skills": [str(s) for s in (llm_res.get("skills") or [])[:12]],
                "interests": [str(i) for i in (llm_res.get("interests") or [])[:10]],
                "projects": [str(p) for p in (llm_res.get("projects") or [])[:8]],
                "voice_style": str(llm_res.get("voice_style") or "thoughtful, concise, technical").strip(),
                "subreddits": [str(s).lstrip("r/") for s in (llm_res.get("subreddits") or ["LocalLLaMA", "MachineLearning"])[:6]],
                "hn_queries": [str(q) for q in (llm_res.get("hn_queries") or ["AI agents", "developer tools"])[:5]],
                "github_queries": [str(q) for q in (llm_res.get("github_queries") or ["ai agents python"])[:5]],
                "rss_feeds": [str(u) for u in (llm_res.get("rss_feeds") or [])[:5]],
            }

    # Heuristic fallback parser
    lines = [ln.strip() for ln in raw_text.splitlines() if ln.strip()]
    first_line = lines[0] if lines else "User"
    name = first_line.split("—")[0].split("-")[0].split(",")[0].strip()[:60]
    if len(name.split()) > 4 or len(name) < 2:
        name = "Alex Rivera"

    lower = raw_text.lower()
    known_skills = [
        "Python", "FastAPI", "TypeScript", "React", "SQLite", "Postgres", "Docker",
        "LLM", "RAG", "AI Agents", "PyTorch", "Rust", "Go", "Next.js", "Kubernetes",
    ]
    skills = [s for s in known_skills if s.lower() in lower] or ["Python", "AI Agents", "TypeScript"]
    interests = [s for s in ["AI agents", "developer tools", "local-first", "open-source LLMs", "evals", "startups"] if s.lower() in lower]
    if not interests:
        interests = skills[:3]

    projects = []
    for ln in lines:
        if any(k in ln.lower() for k in ("building ", "project", "working on", "created ")):
            projects.append(ln[:120])
    if not projects:
        projects = ["Personal AI & Developer Tooling"]

    subreddits = ["LocalLLaMA", "MachineLearning", "SideProject"]
    if "rust" in lower:
        subreddits.append("rust")
    if "python" in lower:
        subreddits.append("Python")

    return {
        "name": name,
        "role": lines[1][:100] if len(lines) > 1 else "Software & AI Builder",
        "bio": " ".join(lines)[:400],
        "skills": skills,
        "interests": interests,
        "projects": projects[:5],
        "voice_style": "thoughtful, concise, technical, non-promotional",
        "subreddits": list(dict.fromkeys(subreddits))[:5],
        "hn_queries": interests[:3],
        "github_queries": [f"{skills[0].lower()} {interests[0].lower()}"],
        "rss_feeds": re.findall(r"https?://\S+", raw_text)[:4] or ["https://hnrss.org/frontpage"],
    }


def research_conversation_context(
    conv: dict[str, Any],
    profile: dict[str, Any],
    settings: Settings | None = None,
) -> str:
    """Context Research Agent: build a concise context_brief for a conversation."""
    cfg = settings or get_settings()
    if cfg.llm_configured:
        prompt = (
            f"You are the NEXUS Context Research Agent.\n"
            f"User profile: role={profile.get('role')}, interests={profile.get('interests')}, projects={profile.get('projects')}.\n"
            f"Post ({conv.get('platform')}) by {conv.get('author_name') or 'unknown'}: "
            f"title={conv.get('title')!r}, content={conv.get('content', '')[:1400]!r}.\n"
            'Return JSON: {"context_brief": "2-3 sentence brief covering author perspective, core technical/product angle, and best entry point for an authentic reply."}'
        )
        llm_res = intelligence._call_llm_json(prompt, cfg)
        if llm_res and llm_res.get("context_brief"):
            return str(llm_res["context_brief"]).strip()

    topics = ", ".join(conv.get("topics") or [conv.get("platform", "tech")])
    author = conv.get("author_name") or conv.get("author_handle") or "the author"
    proj = (profile.get("projects") or ["your work"])[0]
    return (
        f"{author} is discussing {topics} on {conv.get('platform')}. "
        f"Best entry point: share a concrete observation or trade-off from {proj} "
        f"and ask a specific follow-up question rather than leaving a generic compliment."
    )


def research_person_context(
    person: dict[str, Any],
    conversations: list[dict[str, Any]],
    profile: dict[str, Any],
    settings: Settings | None = None,
) -> dict[str, Any]:
    """Context Research Agent: build context_brief & shared_interests for a person."""
    cfg = settings or get_settings()
    related_posts = [
        c for c in conversations
        if (person.get("handle") and c.get("author_handle") == person.get("handle"))
        or (c.get("author_name") and c.get("author_name") == person.get("name"))
    ][:3]

    if cfg.llm_configured:
        snippets = [{"title": c["title"], "topics": c["topics"], "content": c["content"][:300]} for c in related_posts]
        prompt = (
            f"You are the NEXUS Context Research Agent.\n"
            f"User interests: {profile.get('interests')}, skills: {profile.get('skills')}.\n"
            f"Person: name={person.get('name')}, platform={person.get('platform')}, "
            f"topics={person.get('topics')}, recent_posts={snippets}.\n"
            'Return JSON: {"context_brief": "2-3 sentence brief on who they are and how to engage", '
            '"shared_interests": ["up to 4 shared topics"]}'
        )
        llm_res = intelligence._call_llm_json(prompt, cfg)
        if llm_res and llm_res.get("context_brief"):
            return {
                "context_brief": str(llm_res["context_brief"]).strip(),
                "shared_interests": [str(s) for s in (llm_res.get("shared_interests") or [])[:4]],
            }

    user_terms = {t.lower() for t in [*(profile.get("interests") or []), *(profile.get("skills") or [])]}
    person_topics = person.get("topics") or []
    shared = [t for t in person_topics if t.lower() in user_terms] or person_topics[:3]
    brief = (
        f"{person['name']} ({person['platform']}) focuses on {', '.join(person_topics[:3]) or 'software & AI'}. "
        f"Observed {len(related_posts)} related post(s). Strongest angle: connect over {', '.join(shared[:2]) or 'shared engineering work'}."
    )
    return {"context_brief": brief, "shared_interests": shared[:4]}


async def run_swarm(
    user_id: int,
    sync_sources: bool = True,
    max_items: int = 12,
    settings: Settings | None = None,
) -> dict[str, Any]:
    """Execute the full 7-agent pagent swarm pipeline for a user and persist run + steps."""
    with db.get_conn() as conn:
        cfg = settings or resolve_user_settings(conn, user_id)
        run_id = db.create_swarm_run(conn, user_id)
        profile = db.get_profile(conn, user_id)

    try:
        # Optional live ingestion before/within Domain & Conversation agents
        fetched: list[dict[str, Any]] = []
        sync_errors: list[str] = []
        if sync_sources:
            queries = connectors.derive_search_queries(profile, max_queries=3)
            gh_queries = profile.get("github_queries") or queries[:2]
            devto_tags = connectors.derive_devto_tags(profile, max_tags=2)
            async with httpx.AsyncClient(timeout=cfg.request_timeout) as client:
                for sub in profile.get("subreddits", [])[:3]:
                    try:
                        fetched.extend(await connectors.fetch_reddit_subreddit(client, sub, limit=4))
                    except Exception as exc:
                        sync_errors.append(f"reddit/{sub}: {exc}")
                for q in queries:
                    try:
                        fetched.extend(await connectors.fetch_hn_query(client, q, limit=3))
                    except Exception as exc:
                        sync_errors.append(f"hn/{q}: {exc}")
                    try:
                        fetched.extend(await connectors.fetch_google_news(client, q, limit=3))
                    except Exception as exc:
                        sync_errors.append(f"news/{q}: {exc}")
                    if cfg.gnews_api_key:
                        try:
                            fetched.extend(await connectors.fetch_gnews(client, q, cfg.gnews_api_key, limit=3))
                        except Exception as exc:
                            sync_errors.append(f"gnews/{q}: {exc}")
                for tag in devto_tags:
                    try:
                        fetched.extend(await connectors.fetch_devto_articles(client, tag, limit=3))
                    except Exception as exc:
                        sync_errors.append(f"devto/{tag}: {exc}")
                if queries:
                    try:
                        fetched.extend(await connectors.fetch_arxiv_papers(client, queries[0], limit=3))
                    except Exception as exc:
                        sync_errors.append(f"arxiv/{queries[0]}: {exc}")
                for gh_q in gh_queries[:2]:
                    try:
                        fetched.extend(await connectors.fetch_github_repos(client, gh_q, limit=3, token=cfg.github_token))
                    except Exception as exc:
                        sync_errors.append(f"github/{gh_q}: {exc}")
                for feed_url in profile.get("rss_feeds", [])[:2]:
                    try:
                        fetched.extend(await connectors.fetch_rss_feed(client, feed_url, limit=3))
                    except Exception as exc:
                        sync_errors.append(f"rss/{feed_url}: {exc}")
            fetched = fetched[:max_items]

        with db.get_conn() as conn:
            profile = db.get_profile(conn, user_id)
            # Ingest newly fetched items
            new_convs = 0
            for item in fetched:
                analysis = intelligence.analyze_conversation(item, profile, cfg)
                _, created = db.upsert_conversation(conn, user_id, {**item, **analysis})
                if created:
                    new_convs += 1

            conversations = db.list_conversations(conn, user_id, limit=30)

            # 1. Domain Intelligence Agent
            t1 = db.utc_now()
            topic_counter: Counter[str] = Counter()
            for c in conversations:
                for t in c.get("topics") or []:
                    topic_counter[t] += 1
            top_topics = [t for t, _ in topic_counter.most_common(5)]
            db.create_agent_step(
                conn, run_id,
                agent_name="domain_intelligence",
                role="Analyzes user profile, skills, and live topic trends",
                status="completed",
                output_count=len(top_topics),
                summary=f"Synced {new_convs} new items; top trends: {', '.join(top_topics) or 'none yet'}.",
                details={"new_conversations": new_convs, "top_trends": top_topics, "sync_errors": sync_errors},
                started_at=t1,
            )

            # 2. People Discovery Agent
            t2 = db.utc_now()
            new_people = 0
            for c in conversations[:max_items]:
                if c.get("author_name") or c.get("author_handle"):
                    _, p_created = db.upsert_person(
                        conn,
                        user_id,
                        {
                            "name": c.get("author_name") or c.get("author_handle"),
                            "handle": c.get("author_handle"),
                            "platform": c["platform"],
                            "profile_url": c.get("url"),
                            "relevance_reason": c.get("relevance_reason", ""),
                            "topics": c.get("topics", []),
                        },
                    )
                    if p_created:
                        new_people += 1
            people = db.list_people(conn, user_id)
            db.create_agent_step(
                conn, run_id,
                agent_name="people_discovery",
                role="Identifies relevant builders, researchers, and founders",
                status="completed",
                output_count=new_people,
                summary=f"Discovered {new_people} new contacts ({len(people)} total in CRM).",
                details={"new_people": new_people, "total_people": len(people)},
                started_at=t2,
            )

            # 3. Conversation Intelligence Agent
            t3 = db.utc_now()
            high_leverage = [c for c in conversations if c.get("relevance_score", 0) >= 50.0 and c.get("status") != "dismissed"]
            db.create_agent_step(
                conn, run_id,
                agent_name="conversation_intelligence",
                role="Surfaces high-leverage debates, questions, and opportunities",
                status="completed",
                output_count=len(high_leverage),
                summary=f"Ranked {len(high_leverage)} high-leverage conversations (score >= 50).",
                details={"top_ids": [c["id"] for c in high_leverage[:5]]},
                started_at=t3,
            )

            # 4. Context Research Agent
            t4 = db.utc_now()
            researched_count = 0
            for c in high_leverage[:3]:
                if not c.get("context_brief"):
                    brief = research_conversation_context(c, profile, cfg)
                    db.update_conversation_context(conn, user_id, c["id"], brief)
                    c["context_brief"] = brief
                    researched_count += 1
            for p in people[:3]:
                if not p.get("context_brief"):
                    p_res = research_person_context(p, conversations, profile, cfg)
                    db.update_person(conn, user_id, p["id"], p_res)
                    researched_count += 1
            db.create_agent_step(
                conn, run_id,
                agent_name="context_research",
                role="Researches author viewpoints and shared interests before engagement",
                status="completed",
                output_count=researched_count,
                summary=f"Built {researched_count} context briefs across top conversations and people.",
                details={"researched": researched_count},
                started_at=t4,
            )

            # 5. Communication Agent (with feedback memory)
            t5 = db.utc_now()
            drafts_created = 0
            for c in high_leverage[:3]:
                if not c.get("drafts"):
                    lessons = memory.retrieve_relevant_lessons(conn, user_id, c.get("topics"), c.get("platform"))
                    draft_out = intelligence.generate_reply_draft(c, profile, cfg, lessons=lessons)
                    db.create_draft(
                        conn,
                        user_id,
                        {
                            "conversation_id": c["id"],
                            "platform": c["platform"],
                            "draft_type": "reply",
                            "content": draft_out["content"],
                            "tone": draft_out["tone"],
                        },
                    )
                    drafts_created += 1
            db.create_agent_step(
                conn, run_id,
                agent_name="communication",
                role="Drafts authentic, anti-bot replies grounded in learned feedback",
                status="completed",
                output_count=drafts_created,
                summary=f"Generated {drafts_created} context-aware reply drafts.",
                details={"drafts_created": drafts_created},
                started_at=t5,
            )

            # 6. Personal Branding Agent (with feedback memory)
            t6 = db.utc_now()
            brand_lessons = memory.retrieve_relevant_lessons(conn, user_id, top_topics)
            raw_ideas = intelligence.generate_branding_ideas(
                profile=profile,
                conversations=conversations,
                platform="both",
                count=2,
                settings=cfg,
                lessons=brand_lessons,
            )
            for idea in raw_ideas:
                db.create_branding_idea(conn, user_id, idea)
            db.create_agent_step(
                conn, run_id,
                agent_name="personal_branding",
                role="Drafts LinkedIn posts, X threads, and technical discussions",
                status="completed",
                output_count=len(raw_ideas),
                summary=f"Created {len(raw_ideas)} branding ideas grounded in projects & trends.",
                details={"ideas_created": len(raw_ideas)},
                started_at=t6,
            )

            # 7. Relationship Intelligence Agent
            t7 = db.utc_now()
            followups_created = 0
            for p in people[:2]:
                if not p.get("interactions"):
                    followup = intelligence.generate_person_followup(p, profile, settings=cfg)
                    db.create_draft(
                        conn,
                        user_id,
                        {
                            "person_id": p["id"],
                            "platform": p["platform"],
                            "draft_type": followup["draft_type"],
                            "content": followup["content"],
                            "tone": profile.get("voice_style", "").split(",")[0].strip(),
                        },
                    )
                    followups_created += 1
            db.create_agent_step(
                conn, run_id,
                agent_name="relationship_intelligence",
                role="Tracks stages, interaction history, and next-step follow-ups",
                status="completed",
                output_count=followups_created,
                summary=f"Prepared {followups_created} relationship follow-up/connection drafts.",
                details={"followups_created": followups_created},
                started_at=t7,
            )

            summary = (
                f"7-agent swarm completed: {new_convs} synced, {new_people} people discovered, "
                f"{researched_count} researched, {drafts_created} reply drafts, {len(raw_ideas)} branding ideas."
            )
            db.finish_swarm_run(conn, run_id, "completed", summary)
            return db.get_swarm_run(conn, user_id, run_id)  # type: ignore[return-value]
    except Exception as exc:
        with db.get_conn() as conn:
            db.finish_swarm_run(conn, run_id, "failed", f"Swarm failed: {exc}")
        raise
