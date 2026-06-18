# Project T

AI-first social media management platform — think Hootsuite with deeper AI built in.

## Architecture

```
Project-T/
├── app/                          # ★ The Application
│   ├── frontend/                 # Vanilla HTML/CSS/JS SPA
│   │   ├── index.html            # Entry point
│   │   ├── css/                  # base, layout, components, views
│   │   └── js/                   # utils, api, router, state, views/
│   ├── backend/                  # Python FastAPI server
│   │   └── app/
│   │       ├── main.py           # FastAPI entry, middleware, static serving
│   │       ├── config.py         # Frozen Settings from .env
│   │       ├── models.py         # Pydantic request/response models
│   │       ├── api/              # Auth, dashboard, inbox, composer, posts, shorts, media, settings
│   │       ├── services/         # AI provider, scheduler, shorts bridge
│   │       └── storage/          # SQLite database, media storage
│   └── tools/verify/             # Deterministic acceptance gate (Playwright)
│       └── run_checks.py         # Boots app, checks overflow/console/network + API
├── docs/                         # PRODUCT.md, build brief, screenshots/
└── .github/workflows/ci.yml      # Runs the acceptance gate on push/PR
```

> **Building with AI?** The repo ships a Claude Code + Codex harness: the
> `project-t-loop` skill drives a native build→verify→escalate loop using the
> `pt-builder` / `pt-verifier` agents (`.claude/`), with Codex as the independent
> second agent (`AGENTS.md`). See `CLAUDE.md`.

## Quick Start

### 1. Backend + Frontend

```bash
cd app/backend
pip install -r requirements.txt

# From project root:
PYTHONPATH=app/backend uvicorn app.main:app --reload --port 8100
```

Open http://127.0.0.1:8100 — the full SPA with real API backend.

### 2. Acceptance gate (verify the app)

```bash
cd app/tools/verify
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt -r ../../backend/requirements.txt
.venv/bin/playwright install chromium

# From project root:
app/tools/verify/.venv/bin/python app/tools/verify/run_checks.py
```

Boots the app, captures every view at desktop (1440×900) and mobile (390×844), and
checks per-element overflow, console/network errors, and API health. Exit `0` = PASS.
Same gate runs in CI (`.github/workflows/ci.yml`). See `app/tools/verify/README.md`.

### 3. Build with AI (Claude Code + Codex)

The build/fix/verify loop runs natively in Claude Code via the `project-t-loop` skill
(routes to the `pt-builder` / `pt-verifier` agents) with Codex as the independent
second agent. See `CLAUDE.md` and `AGENTS.md`.

## Configuration

Copy `.env.example` to `.env` and configure:

```env
PORT=8100                              # Backend port
AI_PROVIDER=mock                       # mock | openai | anthropic
AI_MOCK=true                           # true = no API cost during dev
OPENAI_API_KEY=sk-...                  # For real AI features
DATABASE_URL=sqlite:///app/data/app.db # SQLite path
```

## Features

| Feature | Status |
|---------|--------|
| Dashboard | Stats, trending, connected accounts from API |
| Unified Inbox | Cross-platform message stream with filtering |
| AI Composer | Multi-platform drafting with AI assistant |
| Shorts Maker | Video → 9:16 clips via viet-short-maker pipeline |
| Settings | Workspace preferences persisted to database |

## License

MIT — Nguyen Chuong (Steven) Le, 2026
