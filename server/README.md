# tumugi server

## Run

```bash
poetry install
poetry run uvicorn app.main:app --reload --port 8000
```

Dependencies are managed by Poetry (`pyproject.toml`).

## API

- `GET /api/health`
- `GET /api/items`
- `POST /api/items`
- `GET /api/tasks`
- `POST /api/tasks`
- `GET /api/tasks/{task_id}`
- `GET /api/detections?task_id=...`
- `POST /api/tasks/{task_id}/mock-detect`
- `POST /api/tasks/{task_id}/agent-report`

Admin:

- `GET /api/admin/divisions?parent_code=...&level=...`
- `GET /api/admin/chiefs/page?page=...&page_size=...&q=...&division_code=...&chief_level=...`
- `PUT /api/admin/chiefs/{user_id}/assign-division`
- `POST /api/admin/notifications/broadcast`
- `POST /api/admin/dispatch-task`

Chief:

- `GET /api/chief/tasks`
- `GET /api/chief/notifications`
- `POST /api/chief/notifications/broadcast` (broadcast to subordinates within division scope)
- `POST /api/chief/tasks/{task_id}/delegate` (delegate to village chief)
- `GET /api/chief/villages?q=...` (search villages within your scope)

## Static files

Local files under storage root are served at:

- `GET /static/...`

## Environment

Copy `.env.example` to `.env` and edit values.

- `TUMUGI_DB_PATH` (optional): sqlite db file path
- `TUMUGI_CORS_ORIGIN` (optional): frontend origin, default `http://localhost:5173`
- `TUMUGI_STORAGE_ROOT` (optional): local storage folder, default `./storage`
- `TUMUGI_MCP_SERVERS_JSON` (optional): JSON array of MCP stdio servers to launch and expose as Agent tools
- `TUMUGI_LLM_BASE_URL` (optional): OpenAI-compatible base url (e.g. `https://api.openai.com`)
- `TUMUGI_LLM_MODEL` (optional): model name
- `TUMUGI_LLM_API_KEY` (optional): api key (if required by provider)
- `TUMUGI_AMAP_KEY` (optional): AMap(WebService) key for reverse geocoding (lon/lat -> division)
