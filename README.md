# pagent — Private Agent (Personal Intelligence & Networking System)

pagent is a local-first, multi-user personal intelligence, conversation monitoring, and relationship-building system. Each user gets an isolated workspace powered by a 7-agent AI swarm that ingests live signals from Reddit, Hacker News, GitHub, RSS/Atom feeds, and manual LinkedIn/X captures, scores relevance against their profile, tracks people in a mini-CRM, and learns from draft feedback.

## Architecture

- **Backend (`backend/`)**: Python FastAPI + SQLite (`pagent.db`, auto-initialized with PBKDF2-HMAC-SHA256 + signed bearer token auth, strict per-user data isolation, and pre-created `user1` / `user2` demo accounts with zero dummy data). Supports **OpenRouter**, **local Ollama** (`qwen3:4b-instruct` / auto-detected fallback), **OpenAI**, **Gemini**, or **Anthropic**, plus a deterministic offline heuristic fallback.
- **Frontend (`frontend/`)**: React + Vite + TypeScript dashboard connecting to `http://127.0.0.1:8000/api`.

## Quick Start

### 1. Backend

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

Verify health:
```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/health
```

Run tests:
```powershell
cd backend
.\.venv\Scripts\pytest.exe -v
```

### 2. Frontend

```powershell
cd frontend
npm install
npm run dev
```

Open `http://127.0.0.1:5173` (or `http://localhost:5173`).

## API Endpoints

- `GET /api/health` — Server status, LLM configuration status, SQLite path
- `POST /api/auth/register`, `POST /api/auth/login`, `GET /api/auth/me`, `POST /api/auth/tutorial/complete` — Multi-user auth & onboarding tutorial state
- `GET /api/profile`, `PUT /api/profile` — User profile, projects, voice style, and monitored sources (per-user)
- `POST /api/ingest/sync` — Fetch Reddit, Hacker News, and RSS feeds, analyze relevance, create drafts & people
- `POST /api/ingest/manual` — Capture a LinkedIn/X/other post or URL and generate an instant reply draft
- `GET /api/briefing` — Daily intelligence summary, top trends, stats, and top opportunities
- `GET /api/conversations` — List conversations (filterable by `platform` and `status`)
- `POST /api/conversations/{id}/draft` — Generate a new reply draft for a conversation
- `GET /api/drafts`, `PATCH /api/drafts/{id}` — List, edit, approve, publish, or dismiss drafts (approving/publishing logs a person interaction)
- `GET /api/people`, `POST /api/people`, `PATCH /api/people/{id}` — Mini-CRM for discovered contacts and relationship stages
- `POST /api/people/{id}/interactions`, `POST /api/people/{id}/followup` — Log interactions and draft follow-up/connection notes
- `POST /api/profile/parse` — Domain Intelligence Agent extracts a structured profile from raw bio/resume/notes
- `POST /api/swarm/run`, `GET /api/swarm/runs` — Execute and inspect the 7-agent NEXUS swarm (`domain_intelligence`, `people_discovery`, `conversation_intelligence`, `context_research`, `communication`, `personal_branding`, `relationship_intelligence`)
- `POST /api/conversations/{id}/research`, `POST /api/people/{id}/research` — Context Research Agent builds `context_brief` and `shared_interests`
- `GET /api/memory/feedback` — Feedback & similarity memory summary (`approved_count`, `edited_count`, `dismissed_count`, `recent_lessons`)
- `GET /api/branding/ideas`, `POST /api/branding/generate`, `PATCH /api/branding/ideas/{id}` — Generate and manage LinkedIn/X/technical discussion post ideas
