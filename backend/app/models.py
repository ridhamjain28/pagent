"""Pydantic schemas for NEXUS REST API (v1 + v2)."""

from __future__ import annotations

import json
from typing import Any, Literal, Optional
from pydantic import BaseModel, Field, field_validator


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


PlatformType = Literal["reddit", "hn", "rss", "github", "news", "devto", "arxiv", "linkedin", "x", "other"]
ConversationStatus = Literal["new", "reviewed", "replied", "dismissed"]
DraftStatus = Literal["pending", "approved", "published", "dismissed"]
PersonStage = Literal["discovered", "engaged", "connected", "collaborating"]
BrandingStatus = Literal["idea", "draft", "approved", "posted", "published", "archived"]


class HealthResponse(BaseModel):
    status: str
    app_name: str = "pagent"
    storage_backend: Literal["supabase-postgres", "sqlite"] = "sqlite"
    gnews_configured: bool = False
    llm_configured: bool
    llm_provider: Optional[str] = None
    llm_model: Optional[str] = None
    db_path: str


class AuthRegisterRequest(BaseModel):
    username: str = Field(..., min_length=2, max_length=40)
    password: str = Field(..., min_length=4, max_length=128)
    display_name: Optional[str] = None


class AuthLoginRequest(BaseModel):
    username: str = Field(..., min_length=1)
    password: str = Field(..., min_length=1)


class UserResponse(BaseModel):
    id: int
    username: str
    display_name: str
    tutorial_completed: bool
    created_at: str


class AuthResponse(BaseModel):
    token: str
    user: UserResponse


class ProfileBase(BaseModel):
    name: str = Field(..., min_length=1)
    role: str = ""
    bio: str = ""
    skills: list[str] = Field(default_factory=list)
    interests: list[str] = Field(default_factory=list)
    projects: list[str] = Field(default_factory=list)
    voice_style: str = "thoughtful, concise, technical, non-promotional"
    subreddits: list[str] = Field(default_factory=list)
    hn_queries: list[str] = Field(default_factory=list)
    github_queries: list[str] = Field(default_factory=list)
    rss_feeds: list[str] = Field(default_factory=list)


class ProfileUpdate(BaseModel):
    name: Optional[str] = None
    role: Optional[str] = None
    bio: Optional[str] = None
    skills: Optional[list[str]] = None
    interests: Optional[list[str]] = None
    projects: Optional[list[str]] = None
    voice_style: Optional[str] = None
    subreddits: Optional[list[str]] = None
    hn_queries: Optional[list[str]] = None
    github_queries: Optional[list[str]] = None
    rss_feeds: Optional[list[str]] = None


class ProfileResponse(ProfileBase):
    id: int
    updated_at: str


class ProfileParseRequest(BaseModel):
    raw_text: str = Field(..., min_length=1)


class DraftResponse(BaseModel):
    id: int
    conversation_id: Optional[int] = None
    person_id: Optional[int] = None
    platform: str
    draft_type: str = "reply"
    content: str
    tone: str = ""
    status: str
    created_at: str
    updated_at: str


class DraftUpdate(BaseModel):
    status: Optional[DraftStatus] = None
    content: Optional[str] = None
    feedback_note: Optional[str] = None
    was_edited: Optional[bool] = None


class ConversationResponse(BaseModel):
    id: int
    external_id: Optional[str] = None
    platform: str
    title: str
    content: str
    url: Optional[str] = None
    author_name: Optional[str] = None
    author_handle: Optional[str] = None
    score: int = 0
    relevance_score: float = 0.0
    relevance_reason: str = ""
    context_brief: str = ""
    topics: list[str] = Field(default_factory=list)
    status: str = "new"
    published_at: Optional[str] = None
    created_at: str
    drafts: list[DraftResponse] = Field(default_factory=list)


class ManualIngestRequest(BaseModel):
    platform: str = "linkedin"
    url: Optional[str] = None
    author_name: Optional[str] = None
    author_handle: Optional[str] = None
    title: Optional[str] = None
    content: str = Field(..., min_length=1)


class InteractionResponse(BaseModel):
    id: int
    person_id: int
    interaction_type: str
    content: str
    conversation_id: Optional[int] = None
    created_at: str


class InteractionCreate(BaseModel):
    interaction_type: str = "note"
    content: str = Field(..., min_length=1)
    conversation_id: Optional[int] = None


class PersonCreate(BaseModel):
    name: str = Field(..., min_length=1)
    handle: Optional[str] = None
    platform: str = "other"
    profile_url: Optional[str] = None
    role_or_bio: str = ""
    relevance_reason: str = ""
    context_brief: str = ""
    shared_interests: list[str] = Field(default_factory=list)
    stage: PersonStage = "discovered"
    topics: list[str] = Field(default_factory=list)


class PersonUpdate(BaseModel):
    name: Optional[str] = None
    handle: Optional[str] = None
    platform: Optional[str] = None
    profile_url: Optional[str] = None
    role_or_bio: Optional[str] = None
    relevance_reason: Optional[str] = None
    context_brief: Optional[str] = None
    shared_interests: Optional[list[str]] = None
    stage: Optional[PersonStage] = None
    topics: Optional[list[str]] = None


class PersonResponse(BaseModel):
    id: int
    name: str
    handle: Optional[str] = None
    platform: str
    profile_url: Optional[str] = None
    role_or_bio: str = ""
    relevance_reason: str = ""
    context_brief: str = ""
    shared_interests: list[str] = Field(default_factory=list)
    stage: str
    topics: list[str] = Field(default_factory=list)
    last_interaction_at: Optional[str] = None
    created_at: str
    updated_at: str
    interactions: list[InteractionResponse] = Field(default_factory=list)


class FollowupRequest(BaseModel):
    goal: Optional[str] = None
    channel: Optional[str] = None


class BrandingIdeaResponse(BaseModel):
    id: int
    platform: str
    title: str
    hook: str
    content: str
    topics: list[str] = Field(default_factory=list)
    grounded_in: list[str] = Field(default_factory=list)
    status: str = "idea"
    created_at: str

    @field_validator("topics", "grounded_in", mode="before")
    @classmethod
    def _coerce_list(cls, v: Any) -> list[str]:
        return ensure_str_list(v)


class BrandingGenerateRequest(BaseModel):
    platform: Optional[Literal["linkedin", "x", "discussion", "both"]] = "both"
    count: int = Field(default=3, ge=1, le=10)


class BrandingIdeaUpdate(BaseModel):
    title: Optional[str] = None
    status: Optional[BrandingStatus] = None
    content: Optional[str] = None
    platform: Optional[Literal["linkedin", "x", "discussion"]] = None


class DraftToneRequest(BaseModel):
    tone: Optional[Literal["technical", "conversational", "punchy", "question"]] = None


class ConversationToPostRequest(BaseModel):
    platform: Literal["linkedin", "x"] = "linkedin"


class SyncResponse(BaseModel):
    synced_conversations: int
    new_people: int
    new_drafts: int
    sources: dict[str, int] = Field(default_factory=dict)
    errors: list[str] = Field(default_factory=list)


class BriefingResponse(BaseModel):
    summary: str
    top_trends: list[dict[str, Any]] = Field(default_factory=list)
    stats: dict[str, Any] = Field(default_factory=dict)
    top_opportunities: list[ConversationResponse] = Field(default_factory=list)


class AgentStepResponse(BaseModel):
    id: int
    run_id: int
    agent_name: str
    role: str
    status: str
    output_count: int = 0
    summary: str = ""
    details: dict[str, Any] = Field(default_factory=dict)
    started_at: str
    finished_at: Optional[str] = None


class SwarmRunRequest(BaseModel):
    sync_sources: bool = True
    max_items: int = Field(default=12, ge=1, le=50)


class SwarmRunResponse(BaseModel):
    id: int
    status: str
    started_at: str
    finished_at: Optional[str] = None
    summary: str = ""
    steps: list[AgentStepResponse] = Field(default_factory=list)


class FeedbackMemoryItem(BaseModel):
    id: int
    draft_id: Optional[int] = None
    platform: str
    action: str
    was_edited: bool
    feedback_note: str = ""
    draft_content: str = ""
    topics: list[str] = Field(default_factory=list)
    created_at: str


class FeedbackMemorySummaryResponse(BaseModel):
    total_feedback: int
    approved_count: int
    edited_count: int
    dismissed_count: int
    recent_lessons: list[FeedbackMemoryItem] = Field(default_factory=list)


class KeySlotStatus(BaseModel):
    configured: bool
    hint: Optional[str] = None


class UserKeysStatusResponse(BaseModel):
    preferred_provider: str = "auto"
    preferred_model: Optional[str] = None
    providers: dict[str, KeySlotStatus] = Field(default_factory=dict)
    openrouter: KeySlotStatus
    gemini: KeySlotStatus
    openai: KeySlotStatus
    anthropic: KeySlotStatus
    gnews: KeySlotStatus
    openrouter_configured: bool = False
    openrouter_hint: Optional[str] = None
    gemini_configured: bool = False
    gemini_hint: Optional[str] = None
    openai_configured: bool = False
    openai_hint: Optional[str] = None
    anthropic_configured: bool = False
    anthropic_hint: Optional[str] = None
    gnews_configured: bool = False
    gnews_hint: Optional[str] = None
    updated_at: Optional[str] = None


class UserKeysUpdateRequest(BaseModel):
    preferred_provider: Optional[str] = None
    preferred_model: Optional[str] = None
    openrouter_api_key: Optional[str] = None
    gemini_api_key: Optional[str] = None
    openai_api_key: Optional[str] = None
    anthropic_api_key: Optional[str] = None
    gnews_api_key: Optional[str] = None


KeyProviderName = Literal["openrouter", "gemini", "openai", "anthropic", "gnews"]
