# DualMind

DualMind is a web MVP where two LLM agents hold a live, turn-based conversation around a topic chosen by the user.

The backend orchestrates the exchange over WebSocket, stores conversations in SQLite, and can generate a final synthesis once the discussion ends.

## Features

- configure Agent A and Agent B independently
- choose provider, model, temperature, and system prompt for each agent
- start, pause, resume, and stop conversations from the UI
- stream replies live over WebSocket
- persist conversations locally in SQLite
- reload previous conversations and continue where they left off
- switch between `insight`, `debate`, and `collaborative` prompting modes
- generate a final synthesis at the end of a run

## Stack

- **Backend:** FastAPI, WebSocket, SQLite, Pydantic
- **Frontend:** Vue 3, Pinia, Vite
- **Providers:**
  - Gemini via CLI auth
  - OpenAI / Codex via CLI auth or `OPENAI_API_KEY`
  - Alibaba / Bailian-compatible models via `ALIBABA_API_KEY` with fallback to `BAILIAN_API_KEY`

## Requirements

- Python 3.11+
- Node.js 20+
- `gemini` CLI installed and authenticated if you want to use Gemini models
- valid credentials for whichever providers you want to enable

## Environment setup

The backend automatically loads environment variables from `backend/.env`.

Create the local config file:

```bash
cd backend
cp .env.example .env
```

Example:

```env
ALIBABA_API_KEY=your_alibaba_key
BAILIAN_API_KEY=your_legacy_bailian_key
OPENAI_API_KEY=your_openai_key
```

### Provider notes

**Gemini**
- uses CLI authentication
- does not require a mandatory API key in `.env` if the local `gemini` CLI is already authenticated

**OpenAI / Codex**
- works with `OPENAI_API_KEY`, or
- an existing local Codex CLI authentication session

**Alibaba / Bailian-compatible models**
- the code looks for `ALIBABA_API_KEY` first
- if missing, it falls back to `BAILIAN_API_KEY`

## Run locally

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

In development, the frontend proxies requests to the backend:

- `http://localhost:5173/api/*` → `http://localhost:8000/api/*`
- `ws://localhost:5173/ws/*` → `ws://localhost:8000/ws/*`

## Architecture notes

- provider definitions live in `backend/config.yaml`
- conversations are stored locally in `backend/data/dualmind.db`
- the SQLite database is excluded from Git
- this project is currently an MVP optimized for local development, not a production-ready deployment
