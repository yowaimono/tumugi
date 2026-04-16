# tumugi

Graduation project starter.

## Stack

- server: FastAPI + SQLite
- web: Vite + Vue 3

## Run (dev)

### Server

```bash
cd server
python -m venv .venv
. .venv/Scripts/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

### Web

```bash
cd web
npm install
npm run dev
```

Open: http://localhost:5173

Notes:

- Web dev server proxies `/api` to `http://localhost:8000`.
