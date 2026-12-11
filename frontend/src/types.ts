export type Platform = 'all' | 'reddit' | 'hn' | 'rss' | 'github' | 'linkedin' | 'x' | string

export type NavView = 'today' | 'radar' | 'studio' | 'network' | 'settings'

export type ReplyTone = 'technical' | 'conversational' | 'punchy' | 'question'

export function asList(v: unknown): string[] {
  if (Array.isArray(v)) {
    return v.map((item) => String(item).trim()).filter(Boolean)
  }
  if (typeof v === 'string') {
    const trimmed = v.trim()
    if (!trimmed) return []
    if (trimmed.startsWith('[')) {
      try {
        const parsed = JSON.parse(trimmed)
        if (Array.isArray(parsed)) {
          return parsed.map((item) => String(item).trim()).filter(Boolean)
        }
      } catch {
        // fall through to delimiter split
      }
    }
    return trimmed
      .split(/[\n,]/)
      .map((s) => s.trim())
      .filter(Boolean)
  }
  return []
}

export interface AuthUser {
  id: number
  username: string
  display_name?: string
  tutorial_completed: boolean
  created_at?: string
}

export interface AuthResponse {
  token: string
  user: AuthUser
}

export interface HealthStatus {
  status: string
  app_name?: string
  llm_configured: boolean
  llm_provider?: string
  llm_model?: string
  storage_backend?: 'supabase-postgres' | 'sqlite' | string
  gnews_configured?: boolean
  db_path?: string
}

export interface Profile {
  id?: number
  name: string
  headline?: string
  background: string
  skills: string[]
  interests: string[]
  projects: string[]
  voice_style: string
  subreddits: string[]
  hn_queries: string[]
  rss_feeds: string[]
  github_queries?: string[]
  updated_at?: string
}

export interface TrendItem {
  topic: string
  count?: number
  summary?: string
  platforms?: string[]
}

export interface OpportunityItem {
  conversation_id: number
  title?: string
  platform: string
  author?: string
  relevance_score?: number
  relevance_reason?: string
  url?: string
}

export interface BriefingData {
  summary: string
  top_trends: (TrendItem | string)[]
  stats: {
    total_conversations?: number
    pending_drafts?: number
    approved_drafts?: number
    total_people?: number
    branding_ideas?: number
    [key: string]: unknown
  }
  top_opportunities?: OpportunityItem[]
}

export interface Draft {
  id: number
  conversation_id: number
  content: string
  status: 'pending' | 'approved' | 'dismissed' | 'published' | string
  tone?: string
  feedback_note?: string
  was_edited?: boolean
  created_at?: string
  updated_at?: string
}

export interface Conversation {
  id: number
  platform: string
  external_id?: string
  url?: string
  title?: string
  content: string
  author_name?: string
  author_handle?: string
  person_id?: number
  relevance_score?: number
  relevance_reason?: string
  context_brief?: string
  topics?: string[]
  status?: string
  created_at?: string
  drafts?: Draft[]
  latest_draft?: Draft | null
}

export interface Interaction {
  id: number
  person_id: number
  kind?: string
  platform?: string
  summary: string
  created_at?: string
}

export type RelationshipStage = 'discovered' | 'engaged' | 'connected' | 'collaborating'

export interface Person {
  id: number
  name: string
  handle?: string
  platform?: string
  profile_url?: string
  role?: string
  company?: string
  relevance_reason?: string
  context_brief?: string
  shared_interests?: string[]
  stage: RelationshipStage | string
  notes?: string
  created_at?: string
  updated_at?: string
  interactions?: Interaction[]
}

export interface BrandingIdea {
  id: number
  platform: 'linkedin' | 'x' | 'discussion' | string
  title?: string
  hook?: string
  content: string
  grounded_in?: string[]
  status?: 'idea' | 'draft' | 'ready' | 'approved' | 'posted' | 'pending' | string
  created_at?: string
}

export interface SyncResult {
  synced?: number
  conversations_created?: number
  drafts_created?: number
  people_created?: number
  message?: string
  errors?: string[]
}

export interface ManualCapturePayload {
  platform: 'linkedin' | 'x' | 'reddit' | string
  url?: string
  author_name?: string
  author_handle?: string
  title?: string
  content: string
}

export interface AgentStep {
  id?: number
  agent_name: string
  role?: string
  status: string
  output_count?: number
  summary?: string
  started_at?: string
  finished_at?: string
}

export interface SwarmRun {
  id: number
  status: string
  started_at?: string
  finished_at?: string
  summary?: string
  steps: AgentStep[]
}

export interface FeedbackLesson {
  id?: number
  action?: string
  feedback_note?: string
  was_edited?: boolean
  created_at?: string
  lesson?: string
}

export interface FeedbackMemorySummary {
  total_feedback: number
  approved_count: number
  edited_count: number
  dismissed_count: number
  recent_lessons: (FeedbackLesson | string)[]
}

export type KeyProvider = 'openrouter' | 'gemini' | 'openai' | 'anthropic' | 'gnews'

export interface KeySlotStatus {
  configured: boolean
  hint?: string | null
}

export interface UserKeysStatus {
  preferred_provider?: string
  preferred_model?: string | null
  openrouter?: KeySlotStatus
  gemini?: KeySlotStatus
  openai?: KeySlotStatus
  anthropic?: KeySlotStatus
  gnews?: KeySlotStatus
  openrouter_configured?: boolean
  openrouter_hint?: string | null
  gemini_configured?: boolean
  gemini_hint?: string | null
  openai_configured?: boolean
  openai_hint?: string | null
  anthropic_configured?: boolean
  anthropic_hint?: string | null
  gnews_configured?: boolean
  gnews_hint?: string | null
}

export interface UserKeysUpdate {
  preferred_provider?: string
  preferred_model?: string | null
  openrouter_api_key?: string
  gemini_api_key?: string
  openai_api_key?: string
  anthropic_api_key?: string
  gnews_api_key?: string
}
