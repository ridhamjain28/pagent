"""Multi-stage Intelligence Engine with OpenAI/Gemini/Anthropic support and offline heuristic fallback."""

from __future__ import annotations

import json
import re
from collections import Counter
from typing import Any

from app import db
from app.config import Settings, get_settings

WORD_RE = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9\-\+#\.]{1,}")

STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "from", "are", "was", "were",
    "have", "has", "had", "not", "but", "you", "your", "our", "out", "about",
    "into", "what", "when", "how", "why", "who", "will", "can", "all", "more",
    "just", "like", "use", "using", "used", "new", "one", "two", "get", "make",
}


def _tokenize(text: str) -> list[str]:
    return [w.lower() for w in WORD_RE.findall(text or "") if w.lower() not in STOPWORDS]


def _clean_json_text(raw: str) -> str:
    """Strip <think> blocks and markdown code fences from LLM JSON responses."""
    cleaned = re.sub(r"<think>.*?</think>", "", raw or "", flags=re.DOTALL).strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", cleaned, flags=re.DOTALL).strip()
    return cleaned


def _call_single_provider_json(
    provider: str, prompt: str, settings: Settings
) -> dict[str, Any] | None:
    """Call a single LLM provider and parse JSON; return None on failure."""
    try:
        if provider == "openrouter" and settings.openrouter_api_key:
            import httpx

            base_url = settings.openrouter_base_url.rstrip("/")
            model = settings.llm_model or settings.openrouter_model
            resp = httpx.post(
                f"{base_url}/chat/completions",
                headers={
                    "Authorization": f"Bearer {settings.openrouter_api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": model,
                    "messages": [
                        {
                            "role": "system",
                            "content": "Return valid JSON only. Be concise, authentic, and non-robotic.",
                        },
                        {"role": "user", "content": prompt},
                    ],
                    "stream": False,
                    "temperature": 0.4,
                },
                timeout=settings.request_timeout,
            )
            resp.raise_for_status()
            data = resp.json()
            raw = data["choices"][0]["message"]["content"] or "{}"
            return json.loads(_clean_json_text(raw))

        if provider == "ollama":
            import httpx

            base_url = settings.ollama_base_url.rstrip("/")
            model = settings.ollama_model or settings.llm_model or "qwen3:4b-instruct"
            resp = httpx.post(
                f"{base_url}/api/chat",
                json={
                    "model": model,
                    "messages": [
                        {
                            "role": "system",
                            "content": "Return valid JSON only. Be concise, authentic, and non-robotic.",
                        },
                        {"role": "user", "content": prompt},
                    ],
                    "stream": False,
                    "think": False,
                    "format": "json",
                },
                timeout=max(settings.request_timeout, 30.0),
            )
            resp.raise_for_status()
            data = resp.json()
            raw = (data.get("message") or {}).get("content") or "{}"
            return json.loads(_clean_json_text(raw))

        if provider == "openai" and settings.openai_api_key:
            from openai import OpenAI

            client = OpenAI(api_key=settings.openai_api_key)
            model = settings.llm_model or "gpt-4o-mini"
            resp = client.chat.completions.create(
                model=model,
                messages=[
                    {"role": "system", "content": "Return valid JSON only. Be concise, authentic, and non-robotic."},
                    {"role": "user", "content": prompt},
                ],
                response_format={"type": "json_object"},
                temperature=0.4,
            )
            text = resp.choices[0].message.content or "{}"
            return json.loads(_clean_json_text(text))

        if provider == "gemini" and settings.gemini_api_key:
            from google import genai

            client = genai.Client(api_key=settings.gemini_api_key)
            model = settings.llm_model or "gemini-2.5-flash"
            resp = client.models.generate_content(
                model=model,
                contents=f"Return valid JSON only.\n\n{prompt}",
            )
            raw = (resp.text or "{}").strip()
            return json.loads(_clean_json_text(raw))

        if provider == "anthropic" and settings.anthropic_api_key:
            import httpx

            model = settings.llm_model or "claude-3-5-haiku-latest"
            resp = httpx.post(
                "https://api.anthropic.com/v1/messages",
                headers={
                    "x-api-key": settings.anthropic_api_key,
                    "anthropic-version": "2023-06-01",
                    "content-type": "application/json",
                },
                json={
                    "model": model,
                    "max_tokens": 800,
                    "messages": [{"role": "user", "content": f"Return valid JSON only.\n\n{prompt}"}],
                },
                timeout=settings.request_timeout,
            )
            resp.raise_for_status()
            data = resp.json()
            text = data["content"][0]["text"]
            return json.loads(_clean_json_text(text))
    except Exception:
        return None
    return None


def _call_llm_json(prompt: str, settings: Settings) -> dict[str, Any] | None:
    """Attempt structured JSON generation via active provider, falling back to Ollama if OpenRouter fails."""
    provider = settings.active_provider
    if not provider:
        return None

    result = _call_single_provider_json(provider, prompt, settings)
    if result is not None:
        return result

    if (
        provider == "openrouter"
        and settings.ollama_available
        and settings.ollama_base_url.strip().lower() != "disabled"
    ):
        return _call_single_provider_json("ollama", prompt, settings)
    return None


def analyze_conversation(
    conv: dict[str, Any],
    profile: dict[str, Any],
    settings: Settings | None = None,
) -> dict[str, Any]:
    """Stage 1: Domain & Conversation Intelligence (relevance score, topics, why-it-matters)."""
    cfg = settings or get_settings()
    if cfg.llm_configured:
        prompt = (
            f"User profile: role={profile.get('role')}, skills={profile.get('skills')}, "
            f"interests={profile.get('interests')}, projects={profile.get('projects')}.\n"
            f"Post ({conv.get('platform')}): title={conv.get('title')!r}, content={conv.get('content', '')[:1200]!r}.\n"
            'Return JSON: {"relevance_score": number 0-100, "topics": [up to 4 short strings], '
            '"relevance_reason": "1-2 sentence explanation of why this matters to the user"}'
        )
        llm_res = _call_llm_json(prompt, cfg)
        if llm_res and "relevance_score" in llm_res:
            return {
                "relevance_score": max(0.0, min(100.0, float(llm_res.get("relevance_score", 50)))),
                "topics": [str(t) for t in (llm_res.get("topics") or [])[:4]],
                "relevance_reason": str(llm_res.get("relevance_reason") or "").strip(),
            }

    # Heuristic offline fallback
    text = f"{conv.get('title', '')} {conv.get('content', '')}".lower()
    tokens = set(_tokenize(text))

    profile_terms = [
        *(profile.get("interests") or []),
        *(profile.get("skills") or []),
    ]
    matched_terms: list[str] = []
    for term in profile_terms:
        t_low = term.lower().strip()
        if not t_low:
            continue
        if t_low in text or any(part in tokens for part in _tokenize(t_low)):
            matched_terms.append(term)

    matched_projects = [
        proj.split("(")[0].strip()
        for proj in (profile.get("projects") or [])
        if any(part in tokens for part in _tokenize(proj))
    ]

    base_score = 32.0 + min(42.0, len(matched_terms) * 14.0) + min(15.0, len(matched_projects) * 10.0)
    engagement_bonus = min(10.0, (int(conv.get("score") or 0) / 50.0) * 5.0)
    relevance_score = round(min(98.0, base_score + engagement_bonus), 1)

    topics = list(dict.fromkeys(matched_terms))[:4]
    if not topics:
        freq = Counter(_tokenize(conv.get("title", "")))
        topics = [w for w, _ in freq.most_common(3)] or [conv.get("platform", "tech")]

    if matched_terms and matched_projects:
        reason = (
            f"Directly aligns with your focus on {', '.join(matched_terms[:3])} "
            f"and connects to {matched_projects[0]}."
        )
    elif matched_terms:
        reason = (
            f"Matches your active interests/skills in {', '.join(matched_terms[:3])} "
            f"on {conv.get('platform', 'this channel')}."
        )
    else:
        reason = (
            f"Relevant industry signal on {conv.get('platform', 'feed')} covering {', '.join(topics[:2])}."
        )

    return {
        "relevance_score": relevance_score,
        "topics": topics,
        "relevance_reason": reason,
    }


def generate_reply_draft(
    conv: dict[str, Any],
    profile: dict[str, Any],
    settings: Settings | None = None,
    lessons: list[str] | None = None,
    tone: str | None = None,
) -> dict[str, Any]:
    """Stage 3a: Communication & Branding — authentic, non-bot reply draft."""
    cfg = settings or get_settings()
    voice = profile.get("voice_style") or "thoughtful, concise, technical"
    effective_tone = (tone or "").strip().lower() or voice.split(",")[0].strip() or "thoughtful"
    if cfg.llm_configured:
        lessons_block = (
            f"\nLearned user style feedback:\n- " + "\n- ".join(lessons)
            if lessons
            else ""
        )
        context_block = (
            f"\nContext brief: {conv.get('context_brief')}"
            if conv.get("context_brief")
            else ""
        )
        tone_instruction = f"\nRequested reply tone: {effective_tone}." if tone else ""
        prompt = (
            f"Write an authentic, non-bot reply as {profile.get('name')} ({profile.get('role')}).\n"
            f"Voice style: {voice}. Projects: {profile.get('projects')}.{tone_instruction}{lessons_block}{context_block}\n"
            f"Post ({conv.get('platform')}) by {conv.get('author_name') or 'author'}: "
            f"title={conv.get('title')!r}, content={conv.get('content', '')[:1200]!r}.\n"
            'Return JSON: {"content": "reply text (2-4 sentences, no hashtags/fluff)", "tone": "short tone label"}'
        )
        llm_res = _call_llm_json(prompt, cfg)
        if llm_res and llm_res.get("content"):
            return {
                "content": str(llm_res["content"]).strip(),
                "tone": str(tone or llm_res.get("tone") or effective_tone).strip(),
            }

    # Heuristic template fallback grounded in post title/topics and user's projects
    topics = conv.get("topics") or []
    topic_str = topics[0] if topics else "this workflow"
    projects = profile.get("projects") or []
    project_ref = projects[0].split("(")[0].strip() if projects else "my own tooling"
    author = conv.get("author_name") or conv.get("author_handle")
    greeting = f"Really interesting point on {topic_str}" if not author else f"@{author.lstrip('@')} — solid take on {topic_str}"
    platform = conv.get("platform", "other")

    if effective_tone == "punchy":
        content = (
            f"{greeting}. One lesson from {project_ref}: fast local feedback loops beat extra orchestration every time. "
            f"What's been your biggest bottleneck?"
        )
    elif effective_tone == "question":
        content = (
            f"{greeting}. Curious how you're handling edge cases around {topic_str} — "
            f"in {project_ref} we found deterministic checks caught issues way earlier. What's working best for you?"
        )
    elif effective_tone == "conversational":
        content = (
            f"{greeting}! Loved how you framed {topic_str}. We've been experimenting with a similar approach in {project_ref} "
            f"and it's been night-and-day for iteration speed. Would love to compare notes."
        )
    elif platform == "x":
        content = (
            f"{greeting}. We ran into the exact same trade-off while building {project_ref} — "
            f"keeping the feedback loop fast and local-first made a bigger difference than adding more complexity. "
            f"Curious what you're using for evaluation?"
        )
    elif platform == "linkedin":
        content = (
            f"{greeting}. In our work on {project_ref}, we've seen that practical reliability beats novelty every time. "
            f"Especially liked your framing around {topic_str} — would love to compare notes on how you're measuring quality in production."
        )
    else:
        content = (
            f"Great breakdown on {topic_str}. While working on {project_ref}, we noticed a similar pattern: "
            f"starting with deterministic baselines before layering heavier automation saves a lot of debugging later. "
            f"How has this held up for you at scale?"
        )

    return {
        "content": content,
        "tone": effective_tone,
    }


def generate_person_followup(
    person: dict[str, Any],
    profile: dict[str, Any],
    goal: str | None = None,
    settings: Settings | None = None,
) -> dict[str, str]:
    """Stage 2: People & Relationship Intelligence — tailored connection note / follow-up."""
    cfg = settings or get_settings()
    stage = person.get("stage", "discovered")
    topics = person.get("topics") or profile.get("interests") or ["AI systems"]
    shared_topic = topics[0]
    projects = profile.get("projects") or ["our current work"]
    project_name = projects[0].split("(")[0].strip()

    if cfg.llm_configured:
        prompt = (
            f"Draft a short, authentic follow-up or connection note from {profile.get('name')} to {person.get('name')} "
            f"(platform={person.get('platform')}, stage={stage}, context={person.get('relevance_reason')}).\n"
            f"Goal: {goal or 'build genuine technical rapport'}.\n"
            'Return JSON: {"draft_type": "connection_note|followup", "content": "message text"}'
        )
        llm_res = _call_llm_json(prompt, cfg)
        if llm_res and llm_res.get("content"):
            return {
                "draft_type": str(llm_res.get("draft_type") or "followup"),
                "content": str(llm_res["content"]).strip(),
            }

    if stage == "discovered":
        draft_type = "connection_note"
        content = (
            f"Hi {person['name']}, saw your recent post on {shared_topic} — really appreciated the practical perspective. "
            f"I'm working on {project_name} and exploring similar ideas. Would be great to connect and follow your work."
        )
    else:
        draft_type = "followup"
        goal_clause = f" especially around {goal}" if goal else ""
        content = (
            f"Hey {person['name']}, hope your week is going well! Been thinking more about {shared_topic}{goal_clause} "
            f"since our last exchange. Happy to share what we've been testing with {project_name} if that's useful."
        )

    return {"draft_type": draft_type, "content": content}


def generate_branding_ideas(
    profile: dict[str, Any],
    conversations: list[dict[str, Any]],
    platform: str = "both",
    count: int = 3,
    settings: Settings | None = None,
    lessons: list[str] | None = None,
) -> list[dict[str, Any]]:
    """Stage 3b: Personal Branding — LinkedIn posts, X threads, and technical discussions."""
    cfg = settings or get_settings()
    top_topics = Counter()
    for c in conversations[:20]:
        for t in c.get("topics") or []:
            top_topics[t] += 1
    trending = [t for t, _ in top_topics.most_common(5)] or (profile.get("interests") or ["AI engineering"])[:3]

    if cfg.llm_configured:
        lessons_block = (
            "\nLearned style preferences:\n- " + "\n- ".join(lessons)
            if lessons
            else ""
        )
        prompt = (
            f"Generate {count} personal branding post ideas for {profile.get('name')} ({profile.get('role')}).\n"
            f"Target platform(s): {platform}. Projects: {profile.get('projects')}. "
            f"Trending topics from feed: {trending}. Voice: {profile.get('voice_style')}.{lessons_block}\n"
            'Return JSON: {"ideas": [{"platform": "linkedin|x|discussion", "title": "...", "hook": "...", '
            '"content": "...", "topics": ["..."], "grounded_in": ["short source/project strings"]}]}'
        )
        llm_res = _call_llm_json(prompt, cfg)
        if llm_res and isinstance(llm_res.get("ideas"), list) and llm_res["ideas"]:
            normalized = []
            for raw in llm_res["ideas"][:count]:
                if isinstance(raw, dict):
                    normalized.append(
                        {
                            "platform": str(raw.get("platform") or "linkedin"),
                            "title": str(raw.get("title") or "Post Idea"),
                            "hook": str(raw.get("hook") or ""),
                            "content": str(raw.get("content") or ""),
                            "topics": db.ensure_str_list(raw.get("topics")),
                            "grounded_in": db.ensure_str_list(raw.get("grounded_in")),
                        }
                    )
            if normalized:
                return normalized

    projects = profile.get("projects") or ["our local-first stack"]
    ideas: list[dict[str, Any]] = []
    platforms = ["linkedin", "x", "discussion"] if platform == "both" else [platform]

    for idx in range(count):
        target_plat = platforms[idx % len(platforms)]
        topic = trending[idx % len(trending)]
        project = projects[idx % len(projects)].split("(")[0].strip()

        if target_plat == "linkedin":
            title = f"What building {project} taught us about {topic}"
            hook = f"Most teams overcomplicate {topic} before they even have a baseline."
            content = (
                f"{hook}\n\n"
                f"While building {project}, we noticed three things that actually moved the needle:\n"
                f"1. Start with deterministic heuristics before reaching for heavy orchestration.\n"
                f"2. Keep state local and inspectable so debugging takes seconds, not hours.\n"
                f"3. Measure real user workflows instead of synthetic benchmarks.\n\n"
                f"What's been your biggest lesson with {topic} lately?"
            )
        elif target_plat == "discussion":
            title = f"Technical Discussion: Trade-offs in {topic} for {project}"
            hook = f"Open question for engineers working on {topic}:"
            content = (
                f"{hook} Where do you draw the line between deterministic heuristics and LLM calls?\n\n"
                f"In {project}, keeping scoring and state local while reserving LLM calls for synthesis "
                f"cut latency and failure modes significantly. Curious how others structure this boundary."
            )
        else:
            title = f"Thread: Practical {topic} lessons from {project}"
            hook = f"1/ Everyone is talking about {topic} this week. Here's what actually worked in {project}:"
            content = (
                f"{hook}\n\n"
                f"2/ Keep the core loop fast and testable offline.\n"
                f"3/ Use LLMs where judgment helps, not where simple rules already win.\n"
                f"4/ Track every interaction in one place so context compounds over time."
            )

        ideas.append(
            {
                "platform": target_plat,
                "title": title,
                "hook": hook,
                "content": content,
                "topics": [topic],
                "grounded_in": [f"Project: {project}", f"Trend: {topic}"],
            }
        )
    return ideas


def conversation_to_studio_post(
    conv: dict[str, Any],
    profile: dict[str, Any],
    platform: str = "linkedin",
    settings: Settings | None = None,
    lessons: list[str] | None = None,
) -> dict[str, Any]:
    """Turn a Radar conversation/trend into a ready-to-edit Studio post."""
    cfg = settings or get_settings()
    topics = db.ensure_str_list(conv.get("topics")) or ["AI engineering"]
    topic = topics[0]
    projects = db.ensure_str_list(profile.get("projects"))
    project = projects[0].split("(")[0].strip() if projects else "our current work"

    if cfg.llm_configured:
        lessons_block = "\nLearned style:\n- " + "\n- ".join(lessons) if lessons else ""
        prompt = (
            f"Turn this trending conversation into a {platform} post for {profile.get('name')} ({profile.get('role')}).\n"
            f"Source ({conv.get('platform')}): title={conv.get('title')!r}, content={conv.get('content', '')[:1000]!r}.\n"
            f"User projects: {projects}. Voice: {profile.get('voice_style')}.{lessons_block}\n"
            'Return JSON: {"title": "...", "hook": "...", "content": "...", "topics": ["..."], "grounded_in": ["..."]}'
        )
        llm_res = _call_llm_json(prompt, cfg)
        if llm_res and llm_res.get("content"):
            return {
                "platform": platform,
                "title": str(llm_res.get("title") or conv.get("title") or "Post Draft"),
                "hook": str(llm_res.get("hook") or ""),
                "content": str(llm_res["content"]).strip(),
                "topics": db.ensure_str_list(llm_res.get("topics")) or topics,
                "grounded_in": db.ensure_str_list(llm_res.get("grounded_in")) or [f"Signal: {conv.get('title', '')[:60]}"],
                "status": "draft",
            }

    if platform == "x":
        hook = f"Interesting signal on {topic} today:"
        content = (
            f"{hook}\n\n"
            f"Saw a great discussion on \"{conv.get('title', topic)}\".\n\n"
            f"In {project}, the biggest takeaway for us has been keeping workflows simple, local, and measurable.\n\n"
            f"How are you approaching {topic}?"
        )
    else:
        hook = f"A sharp discussion on {topic} caught my eye today."
        content = (
            f"{hook}\n\n"
            f"Context: {conv.get('title', topic)} ({conv.get('platform', 'feed')}).\n\n"
            f"While building {project}, we've seen the same pattern: teams get far more leverage from "
            f"fast feedback loops and clear evaluation than from adding complexity.\n\n"
            f"What's your experience been with {topic}?"
        )

    return {
        "platform": platform,
        "title": f"{platform.capitalize()} take: {conv.get('title', topic)[:70]}",
        "hook": hook,
        "content": content,
        "topics": topics,
        "grounded_in": [f"Signal: {conv.get('title', topic)[:60]}", f"Project: {project}"],
        "status": "draft",
    }


def build_daily_briefing(
    profile: dict[str, Any],
    conversations: list[dict[str, Any]],
    people: list[dict[str, Any]],
    drafts: list[dict[str, Any]],
) -> dict[str, Any]:
    """Aggregate briefing summary, top trends, stats, and top opportunities."""
    topic_counts: Counter[str] = Counter()
    platform_counts: Counter[str] = Counter()
    for c in conversations:
        platform_counts[c["platform"]] += 1
        for t in c.get("topics") or []:
            topic_counts[t] += 1

    top_trends = [
        {"topic": topic, "mentions": count}
        for topic, count in topic_counts.most_common(6)
    ]
    top_opportunities = sorted(
        [c for c in conversations if c.get("status") != "dismissed"],
        key=lambda x: x.get("relevance_score", 0.0),
        reverse=True,
    )[:5]

    pending_drafts = sum(1 for d in drafts if d.get("status") == "pending")
    approved_drafts = sum(1 for d in drafts if d.get("status") in ("approved", "published"))
    stats = {
        "total_conversations": len(conversations),
        "total_people": len(people),
        "pending_drafts": pending_drafts,
        "approved_drafts": approved_drafts,
        "by_platform": dict(platform_counts),
    }

    if conversations:
        top_topic_names = ", ".join(t["topic"] for t in top_trends[:3]) or "core engineering topics"
        summary = (
            f"Tracked {len(conversations)} conversations across {len(platform_counts)} platforms for {profile['name']}. "
            f"Top signals center on {top_topic_names}. "
            f"You have {pending_drafts} pending reply drafts and {len(people)} people in your network pipeline."
        )
    else:
        summary = (
            f"Welcome, {profile['name']}. No conversations synced yet — click 'Sync Sources' to pull live "
            f"Reddit, Hacker News, and RSS signals or capture a LinkedIn/X post manually."
        )

    return {
        "summary": summary,
        "top_trends": top_trends,
        "stats": stats,
        "top_opportunities": top_opportunities,
    }
