import type {
  AuthResponse,
  AuthUser,
  BrandingIdea,
  BriefingData,
  Conversation,
  Draft,
  FeedbackMemorySummary,
  HealthStatus,
  Interaction,
  ManualCapturePayload,
  Person,
  Profile,
  ReplyTone,
  SwarmRun,
  SyncResult,
  UserKeysStatus,
  UserKeysUpdate,
} from '../types'

const ENCORE_GW = import.meta.env.VITE_ENCORE_GATEWAY_URL_API
const BASE_URL = (
  ENCORE_GW ? `${String(ENCORE_GW).replace(/\/+$/, '')}/api` : import.meta.env.VITE_API_URL || '/api'
).replace(/\/+$/, '')
const TOKEN_KEY = 'pagent_auth_token'

let onUnauthorizedHandler: (() => void) | null = null

export function setOnUnauthorized(handler: (() => void) | null) {
  onUnauthorizedHandler = handler
}

export function getAuthToken(): string | null {
  try {
    return localStorage.getItem(TOKEN_KEY)
  } catch {
    return null
  }
}

export function setAuthToken(token: string | null) {
  try {
    if (token) localStorage.setItem(TOKEN_KEY, token)
    else localStorage.removeItem(TOKEN_KEY)
  } catch {
    // ignore storage errors
  }
}

async function request<T>(path: string, options: RequestInit = {}, skipAuth = false): Promise<T> {
  const url = `${BASE_URL}${path.startsWith('/') ? path : `/${path}`}`
  const token = skipAuth ? null : getAuthToken()
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
    ...(options.headers as Record<string, string> | undefined),
  }

  let res: Response
  try {
    res = await fetch(url, { ...options, headers })
  } catch {
    throw new Error(
      'Unable to reach the pagent API server. Check that the backend is running or your network connection is active.'
    )
  }

  if (res.status === 401 && !skipAuth) {
    setAuthToken(null)
    if (onUnauthorizedHandler) onUnauthorizedHandler()
  }
  if (!res.ok) {
    let detail = `${res.status} ${res.statusText}`
    try {
      const body = await res.json()
      detail = body.detail || body.message || JSON.stringify(body)
    } catch {
      // ignore non-json error body
    }
    throw new Error(detail)
  }
  if (res.status === 204) return undefined as T
  return res.json() as Promise<T>
}

function unwrapList<T>(data: T[] | Record<string, unknown>, key: string): T[] {
  if (Array.isArray(data)) return data
  if (data && Array.isArray(data[key])) return data[key] as T[]
  if (data && Array.isArray(data.items)) return data.items as T[]
  return []
}

export const api = {
  health: () => request<HealthStatus>('/health', {}, true),

  login: (username: string, password: string) =>
    request<AuthResponse>(
      '/auth/login',
      {
        method: 'POST',
        body: JSON.stringify({ username, password }),
      },
      true
    ),

  register: (username: string, password: string, display_name?: string) =>
    request<AuthResponse>(
      '/auth/register',
      {
        method: 'POST',
        body: JSON.stringify({ username, password, display_name }),
      },
      true
    ),

  me: () => request<AuthUser>('/auth/me'),

  completeTutorial: () =>
    request<AuthUser | { status: string }>('/auth/tutorial/complete', {
      method: 'POST',
    }),

  getProfile: () => request<Profile>('/profile'),
  updateProfile: (profile: Profile) =>
    request<Profile>('/profile', {
      method: 'PUT',
      body: JSON.stringify(profile),
    }),

  getKeys: () => request<UserKeysStatus>('/keys'),
  updateKeys: (payload: UserKeysUpdate) =>
    request<UserKeysStatus>('/keys', {
      method: 'PUT',
      body: JSON.stringify(payload),
    }),
  deleteKey: (provider: string) =>
    request<UserKeysStatus>(`/keys/${encodeURIComponent(provider)}`, {
      method: 'DELETE',
    }),
  parseProfile: async (rawText: string): Promise<Profile> => {
    const res = await request<{ parsed_profile?: Profile } | Profile>('/profile/parse', {
      method: 'POST',
      body: JSON.stringify({ raw_text: rawText }),
    })
    return 'parsed_profile' in res && res.parsed_profile ? res.parsed_profile : (res as Profile)
  },

  syncSources: () =>
    request<SyncResult>('/ingest/sync', {
      method: 'POST',
    }),

  captureManual: (payload: ManualCapturePayload) =>
    request<{ conversation?: Conversation; draft?: Draft; person?: Person }>('/ingest/manual', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  getBriefing: () => request<BriefingData>('/briefing'),

  runSwarm: async (payload: { sync_sources?: boolean; max_items?: number } = {}): Promise<SwarmRun> => {
    const res = await request<{ run?: SwarmRun } | SwarmRun>('/swarm/run', {
      method: 'POST',
      body: JSON.stringify(payload),
    })
    return 'run' in res && res.run ? res.run : (res as SwarmRun)
  },

  getSwarmRuns: async (): Promise<SwarmRun[]> => {
    const data = await request<SwarmRun[] | Record<string, unknown>>('/swarm/runs')
    return unwrapList<SwarmRun>(data, 'runs')
  },

  getConversations: async (platform?: string, status?: string): Promise<Conversation[]> => {
    const params = new URLSearchParams()
    if (platform && platform !== 'all') params.set('platform', platform)
    if (status && status !== 'all') params.set('status', status)
    const qs = params.toString()
    const data = await request<Conversation[] | Record<string, unknown>>(
      `/conversations${qs ? `?${qs}` : ''}`
    )
    return unwrapList<Conversation>(data, 'conversations')
  },

  researchConversation: async (conversationId: number): Promise<Conversation> => {
    const res = await request<{ conversation?: Conversation; context_brief?: string } | Conversation>(
      `/conversations/${conversationId}/research`,
      { method: 'POST' }
    )
    if ('conversation' in res && res.conversation) return res.conversation
    return res as Conversation
  },

  generateConversationDraft: (conversationId: number, tone?: ReplyTone) =>
    request<Draft>(`/conversations/${conversationId}/draft`, {
      method: 'POST',
      body: tone ? JSON.stringify({ tone }) : undefined,
    }),

  turnConversationIntoPost: async (
    conversationId: number,
    platform: 'linkedin' | 'x' = 'linkedin'
  ): Promise<BrandingIdea> => {
    const res = await request<{ idea?: BrandingIdea } | BrandingIdea>(
      `/conversations/${conversationId}/to-post`,
      {
        method: 'POST',
        body: JSON.stringify({ platform }),
      }
    )
    return 'idea' in res && res.idea ? res.idea : (res as BrandingIdea)
  },

  getDrafts: async (status?: string): Promise<Draft[]> => {
    const qs = status ? `?status=${encodeURIComponent(status)}` : ''
    const data = await request<Draft[] | Record<string, unknown>>(`/drafts${qs}`)
    return unwrapList<Draft>(data, 'drafts')
  },

  updateDraft: (
    draftId: number,
    payload: {
      status?: string
      content?: string
      feedback_note?: string
      was_edited?: boolean
    }
  ) =>
    request<Draft>(`/drafts/${draftId}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),

  getFeedbackMemory: () => request<FeedbackMemorySummary>('/memory/feedback'),

  getPeople: async (): Promise<Person[]> => {
    const data = await request<Person[] | Record<string, unknown>>('/people')
    return unwrapList<Person>(data, 'people')
  },

  researchPerson: async (personId: number): Promise<Person> => {
    const res = await request<{ person?: Person } | Person>(`/people/${personId}/research`, {
      method: 'POST',
    })
    if ('person' in res && res.person) return res.person
    return res as Person
  },

  updatePerson: (personId: number, payload: Partial<Person>) =>
    request<Person>(`/people/${personId}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),

  addPersonInteraction: (
    personId: number,
    payload: { kind?: string; platform?: string; summary: string }
  ) =>
    request<Interaction>(`/people/${personId}/interactions`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  generateFollowup: (personId: number) =>
    request<{ note?: string; content?: string; message?: string; draft?: Draft }>(
      `/people/${personId}/followup`,
      {
        method: 'POST',
      }
    ),

  getBrandingIdeas: async (): Promise<BrandingIdea[]> => {
    const data = await request<BrandingIdea[] | Record<string, unknown>>('/branding/ideas')
    return unwrapList<BrandingIdea>(data, 'ideas')
  },

  generateBrandingIdeas: async (): Promise<BrandingIdea[]> => {
    const data = await request<BrandingIdea[] | Record<string, unknown>>('/branding/generate', {
      method: 'POST',
    })
    return unwrapList<BrandingIdea>(data, 'ideas')
  },

  updateBrandingIdea: async (
    ideaId: number,
    payload: {
      title?: string
      content?: string
      status?: string
      platform?: string
    }
  ): Promise<BrandingIdea> => {
    const res = await request<{ idea?: BrandingIdea } | BrandingIdea>(`/branding/ideas/${ideaId}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    })
    return 'idea' in res && res.idea ? res.idea : (res as BrandingIdea)
  },
}
