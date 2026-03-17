# DualMind

DualMind is a web MVP where two LLM agents talk to each other around a user-defined topic. The backend orchestrates alternating turns over WebSocket, and each conversation is automatically stored in SQLite so it can be resumed later.

## Current capabilities

- configure Agent A and Agent B independently: provider, model, temperature, and system prompt
- start, pause, resume, and stop conversations from the UI
- receive live messages over WebSocket as each agent responds
- persist conversations locally in SQLite
- reload and resume previous conversations
- support multiple prompting modes: `insight`, `debate`, `collaborative`
- generate a final synthesis when the conversation ends

## Stack

- **Backend:** FastAPI, WebSocket, SQLite, Pydantic
- **Frontend:** Vue 3, Pinia, Vite
- **LLM providers:**
  - Gemini via CLI auth
  - OpenAI / Codex via CLI auth or `OPENAI_API_KEY`
  - Alibaba / Bailian-compatible models via `ALIBABA_API_KEY` (with fallback to `BAILIAN_API_KEY`)

## Project structure

```text
dualmind/
├── backend/
│   ├── config.yaml
│   ├── database.py
│   ├── llm_clients.py
│   ├── main.py
│   ├── models.py
│   ├── prompt_templates.py
│   ├── requirements.txt
│   ├── .env.example
│   └── data/
├── frontend/
│   ├── index.html
│   ├── package.json
│   ├── package-lock.json
│   ├── vite.config.js
│   └── src/
│       ├── App.vue
│       ├── main.js
│       ├── styles.css
│       ├── components/
│       └── stores/
├── .gitignore
├── LICENSE
└── README.md
```

## Requirements

- Python 3.11+
- Node.js 20+
- `gemini` CLI installed and authenticated if you want to use Gemini models
- valid credentials for whichever providers you want to use

## Environment setup

The application automatically loads environment variables from `backend/.env` at startup.

### 1. Create the local config file

```bash
cd backend
cp .env.example .env
```

### 2. Fill in only the providers you want to use

Example `backend/.env`:

```env
ALIBABA_API_KEY=your_alibaba_key
BAILIAN_API_KEY=your_legacy_bailian_key
OPENAI_API_KEY=your_openai_key
```

### Provider authentication

#### Gemini

Gemini uses **CLI authentication**, not a mandatory API key in `.env`.
If the `gemini` CLI is already authenticated locally, the backend can use the models defined in `backend/config.yaml`.

#### OpenAI / Codex

You can use either:
- `OPENAI_API_KEY` in `backend/.env`, or
- an existing local Codex CLI authentication session

#### Alibaba / Bailian-compatible models

The code looks for `ALIBABA_API_KEY` first, then falls back to `BAILIAN_API_KEY`.

## Running locally

### Backend

```bash
cd backend
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

### Frontend

```bash
cd frontend
npm install
npm run dev -- --host 0.0.0.0 --port 5173
```

## How the frontend talks to the backend

In development, the frontend uses a Vite proxy to forward requests to the backend:

- `http://localhost:5173/api/*` → `http://localhost:8000/api/*`
- `ws://localhost:5173/ws/*` → `ws://localhost:8000/ws/*`

## Local persistence

Conversations are stored locally in:

```text
backend/data/dualmind.db
```

The database file is **intentionally excluded from Git**. The repository only keeps the `backend/data/` directory structure.

## API and flow

### HTTP

- `GET /api/providers` — returns the available providers and models
- `GET /api/conversations` — returns conversation summaries
- `GET /api/conversations/{id}` — returns the topic, configuration, and messages for a conversation

### WebSocket

Endpoint:

```text
/ws/conversation
```

Accepted commands:

```json
{ "action": "start", "payload": { "topic": "...", "agent_a": {}, "agent_b": {} } }
{ "action": "pause", "payload": {} }
{ "action": "resume", "payload": { "conversation_id": "..." } }
{ "action": "stop", "payload": {} }
{ "action": "ping", "payload": {} }
```

On `start`, the backend begins with Agent A and then alternates automatically with Agent B until `max_turns` is reached or a `stop` command is received.
If the conversation contains messages, the backend also generates a final synthesis at the end.

## Development notes

- Provider configuration lives in `backend/config.yaml`.
- The backend currently allows open CORS by default for local development.
- At this stage, the project is an **MVP optimized for local development**, not a fully production-hardened deployment.
- Directories such as `backend/venv`, `frontend/node_modules`, `frontend/dist`, and the local SQLite database are excluded from Git.

## GitHub-ready setup

This repository is prepared for publishing without including:

- locally installed dependencies
- build artifacts
- `.env` files
- the local SQLite database

If you want to push the project to GitHub:

```bash
git init
git add .
git status
git commit -m "Prepare DualMind for GitHub"
```

Then add a remote and push as usual.
