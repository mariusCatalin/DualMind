# DualMind

DualMind este un MVP web în care doi agenți LLM conversează între ei pe un topic ales de utilizator. Backend-ul coordonează alternarea turnurilor prin WebSocket, iar fiecare conversație este salvată automat în SQLite pentru reluare și istoric.

## Ce face acum

- configurezi separat Agent A și Agent B: provider, model, temperatură și system prompt
- pornești, pui pe pauză, reiei și oprești conversații din UI
- primești mesaje live prin WebSocket pe măsură ce agenții răspund
- salvează local conversațiile în SQLite
- permite reluarea conversațiilor anterioare
- suportă moduri de prompting: `insight`, `debate`, `collaborative`
- generează o sinteză finală la încheierea conversației

## Stack

- **Backend:** FastAPI, WebSocket, SQLite, Pydantic
- **Frontend:** Vue 3, Pinia, Vite
- **LLM providers:**
  - Gemini via CLI auth
  - OpenAI / Codex via CLI auth sau `OPENAI_API_KEY`
  - Alibaba / Bailian-compatible via `ALIBABA_API_KEY` (cu fallback pe `BAILIAN_API_KEY`)

## Structură proiect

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

## Cerințe

- Python 3.11+
- Node.js 20+
- `gemini` CLI instalat și autentificat dacă vrei să folosești modelele Gemini
- credențiale valide pentru providerii pe care vrei să-i folosești

## Configurare mediu

Aplicația încarcă automat variabilele de mediu din `backend/.env` la pornire.

### 1. Creează fișierul de configurare locală

```bash
cd backend
cp .env.example .env
```

### 2. Completează doar providerii de care ai nevoie

Exemplu `backend/.env`:

```env
ALIBABA_API_KEY=your_alibaba_key
BAILIAN_API_KEY=your_legacy_bailian_key
OPENAI_API_KEY=your_openai_key
```

### Autentificare pe provideri

#### Gemini

Gemini folosește **CLI auth**, nu un API key obligatoriu în `.env`.
Dacă `gemini` CLI este deja autentificat local, backend-ul poate folosi modelele configurate în `backend/config.yaml`.

#### OpenAI / Codex

Poți folosi:
- `OPENAI_API_KEY` în `backend/.env`, sau
- autentificare existentă a Codex CLI pe mașina locală

#### Alibaba / Bailian-compatible

Codul caută în primul rând `ALIBABA_API_KEY`, apoi folosește fallback pe `BAILIAN_API_KEY`.

## Rulare locală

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

## Cum comunică frontend-ul cu backend-ul

În dezvoltare, frontend-ul folosește proxy Vite către backend:

- `http://localhost:5173/api/*` → `http://localhost:8000/api/*`
- `ws://localhost:5173/ws/*` → `ws://localhost:8000/ws/*`

## Persistență locală

Conversațiile sunt salvate local în:

```text
backend/data/dualmind.db
```

Fișierul bazei de date este **intenționat exclus din Git**. Repo-ul păstrează doar structura directorului `backend/data/`.

## API și flux

### HTTP

- `GET /api/providers` — întoarce providerii și modelele disponibile
- `GET /api/conversations` — întoarce sumarul conversațiilor
- `GET /api/conversations/{id}` — întoarce topicul, configurația și mesajele unei conversații

### WebSocket

Endpoint:

```text
/ws/conversation
```

Comenzi acceptate:

```json
{ "action": "start", "payload": { "topic": "...", "agent_a": {}, "agent_b": {} } }
{ "action": "pause", "payload": {} }
{ "action": "resume", "payload": { "conversation_id": "..." } }
{ "action": "stop", "payload": {} }
{ "action": "ping", "payload": {} }
```

La `start`, backend-ul pornește cu Agent A și alternează automat cu Agent B până la `max_turns` sau până la `stop`.
La final, dacă există mesaje, generează și o sinteză finală.

## Note de dezvoltare

- Configurația providerilor este definită în `backend/config.yaml`.
- Backend-ul permite CORS deschis implicit pentru dezvoltare locală.
- Proiectul este în acest moment un **MVP orientat spre development local**, nu un setup de producție complet hardenizat.
- Foldere precum `backend/venv`, `frontend/node_modules`, `frontend/dist` și baza SQLite locală sunt excluse din Git.

## Pregătire pentru GitHub

Repo-ul este pregătit să fie publicat fără a include:

- dependințe locale instalate
- build artifacts
- fișiere `.env`
- baza de date locală SQLite

Dacă vrei să urci proiectul pe GitHub:

```bash
git init
git add .
git status
git commit -m "Prepare DualMind for GitHub"
```

După asta poți conecta remote-ul și face push.
