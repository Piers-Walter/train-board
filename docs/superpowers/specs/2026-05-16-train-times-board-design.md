# Train Times Board — Design

A small web app that displays live train departures from a configurable origin
station (default: Letchworth Garden City, `LET`) to a configurable list of
destinations. Each destination renders as its own column. Data comes from the
[Realtime Trains v2 API](https://data.rtt.io/).

## Goals

- Show the next 5 departures from the origin towards each configured destination.
- Per train: scheduled time, expected time / delay (`+3 min`), platform,
  destination name, journey time to that terminus, calling-point count,
  cancellation status and reason.
- Reusable JSON API on the server so the same endpoints can be consumed by
  other clients later.
- Configurable via `.env` (RTT credentials, origin CRS, destination CRS list).
- Auto-refresh the board every 60s.
- Deployable via Docker Compose.

## Non-goals

- Journey planning, ticket pricing, or multi-leg routing.
- Historic data or analytics.
- User accounts / per-user preferences.
- Push / websocket updates — simple polling is enough at this cadence.

## Architecture

Monorepo with two top-level packages:

```
.
├── server/          # FastAPI app (Python, uv-managed)
├── client/          # React + Vite + TypeScript SPA
├── docker-compose.yml
└── .env             # RTT creds + origin/destinations (gitignored)
```

In dev: run `uvicorn` and `vite dev` separately; Vite proxies `/api` to the
server.

In production (docker-compose): two services — a Python container for the
server and an nginx container that serves the built client and reverse-proxies
`/api` to the server.

## Configuration

Loaded by the server via `pydantic-settings` from `.env`:

| Key | Required | Default | Description |
|---|---|---|---|
| `RTT_API_KEY` | yes | — | Realtime Trains v2 long-life API key (used to exchange for a short-life access token) |
| `ORIGIN_CRS` | no | `LET` | 3-letter CRS code for the origin station |
| `DESTINATION_CRS` | no | `CBG,KGX,STP` | Comma-separated CRS list, in display order |
| `CACHE_TTL_SECONDS` | no | `60` | TTL for the `/search` response cache |
| `SERVICE_DETAIL_TTL_SECONDS` | no | `900` | TTL for the per-service detail cache (15 min) |
| `DEPARTURES_LIMIT` | no | `5` | Max trains returned per destination |

Invalid CRS codes log a warning at startup and are skipped from `/api/config`.

## Server (`server/`)

### Modules

- **`config.py`** — `Settings` (pydantic-settings) loaded from `.env`.
- **`rtt_client.py`** — Async wrapper around the RTT v2 REST API using
  `httpx.AsyncClient`. Base URL: `https://data.rtt.io`.

  **Two-step auth**: The client takes a long-life `api_key` (from `RTT_API_KEY`).
  Before any data call it exchanges that key for a short-life access token via
  `GET /api/get_access_token` (Bearer: api_key). The returned `token` and
  `validUntil` are cached; the access token is reused until within 60 s of
  `validUntil`, then refreshed automatically. An `asyncio.Lock` prevents
  concurrent refreshes during cold start. If a data call returns 401 with a
  token we believed was valid, the cached token is invalidated and a fresh
  exchange is attempted once before raising `RttUnavailable`.

  Two data methods:
  - `search(origin: str, destination: str) -> RawSearchResponse` — calls
    `GET /rtt/location?code=gb-nr:{origin}&filterTo=gb-nr:{destination}`.
    Returns the list of departures with summary info only (times, destination,
    platform, cancellation).
  - `service(unique_identity: str) -> RawServiceResponse` — calls
    `GET /rtt/service?uniqueIdentity={unique_identity}` where `unique_identity`
    is the namespaced form e.g. `gb-nr:W12345:2026-05-16`. Returns full
    per-service detail including `service.locations[]` (the calling pattern),
    needed to compute journey time and stop count.

  No business logic beyond auth; just I/O + JSON decode.
- **`models.py`** — Public pydantic models the API returns. See below.
- **`parser.py`** — Pure functions:
  - `parse_search(raw, dest_crs) -> list[ServiceSummary]` — turns the search
    response into typed summaries (times, delay, platform, cancellation,
    `service_id` as the full namespaced uniqueIdentity). Times are full ISO 8601
    strings in the v2 API; the parser extracts `"HH:MM"` using `fromisoformat`.
  - `parse_service_detail(raw, origin_crs, dest_crs) -> tuple[int | None, int | None]` —
    returns `(journey_minutes, calling_points_count)` from the per-service
    detail's `service.locations[]`. Each location's CRS is `location.shortCodes[0]`.
    **Computed from scheduled times only** (`temporalData.departure/arrival.scheduleAdvertised`),
    never realtime times, so that the result is an immutable property of the
    service run and a cached service-detail response stays correct as delays accrue.
    Journey minutes are computed via `datetime.fromisoformat` subtraction (handles
    overnight correctly without hand-rolled midnight-wrap logic).

  Pure, easy to unit-test from captured fixtures.

- **`departures.py`** — Orchestrates the two RTT calls: fetch the search
  response, then for each of the top N services fetch its detail (in
  parallel via `asyncio.gather`), then merge into the public `Service`
  model. Service detail responses are cached separately with a longer TTL
  (15 minutes) since the calling pattern of a given run rarely changes after
  the service is created.
- **`cache.py`** — Async TTL cache keyed by `(origin, destination)`. Coalesces
  concurrent waiters so only one upstream call per key per TTL window.
- **`app.py`** — FastAPI app wiring it all together.

### Public models

```python
class Service(BaseModel):
    service_id: str          # RTT uniqueIdentity (e.g. "gb-nr:W12345:2026-05-16")
    scheduled: str           # "HH:MM"
    expected: str            # "HH:MM" (== scheduled if on-time)
    delay_minutes: int       # 0 if on-time, negative if early
    destination_name: str    # e.g. "Cambridge"
    destination_crs: str
    platform: str | None
    is_cancelled: bool
    cancel_reason: str | None
    journey_minutes: int | None       # origin → terminus, when known
    calling_points_count: int | None  # stops between origin and terminus

class DestinationConfig(BaseModel):
    crs: str
    name: str

class AppConfig(BaseModel):
    origin: DestinationConfig
    destinations: list[DestinationConfig]
```

### Endpoints

| Method | Path | Returns |
|---|---|---|
| `GET` | `/api/health` | `{"status": "ok"}` |
| `GET` | `/api/config` | `AppConfig` — origin + destinations in display order |
| `GET` | `/api/departures/{crs}?limit=5` | `list[Service]` |

- `GET /api/config` is also used to resolve the human-readable station names
  for each CRS code (populated lazily from the first RTT response seen for
  that destination, then cached for the lifetime of the process).
- Errors from RTT (auth fail, 5xx, network/timeout) → `502 Bad Gateway` with
  `{"error": "rtt_unavailable", "detail": "<message>"}`.
- Unknown CRS in path → `404`.

### Caching

`cache.py` exposes `async def get_or_fetch(key, loader, ttl)`:

- If a fresh entry exists, return it.
- If a fetch is already in-flight for that key, await its result rather than
  starting a second one.
- Otherwise call `loader()`, store with timestamp, return.

Test coverage: cold miss → loader called once; warm hit → loader not called;
expiry → loader called again; concurrent cold misses → loader called once.

### Testing (TDD)

Per the global TDD instruction, every server module gets red/green tests:

- `tests/test_parser.py` — feed captured RTT JSON fixtures (one search
  response and one service-detail response), assert: delay computation,
  cancellation handling, journey-time and calling-points extraction from
  `locations[]`, and graceful handling when fields are missing.
- `tests/test_cache.py` — TTL behaviour and request coalescing using a
  controllable fake loader and a monkeypatched clock.
- `tests/test_app.py` — FastAPI `TestClient` against a stubbed `rtt_client`,
  asserts endpoint shapes, 502 mapping on upstream failure, 404 on unknown CRS.

A small captured RTT response is committed under
`server/tests/fixtures/rtt_let_cbg.json` etc. so tests are deterministic and
offline.

## Client (`client/`)

React + Vite + TypeScript SPA.

### Components

- `App.tsx` — Fetches `/api/config` on mount. Renders one `<DestinationColumn>`
  per configured destination, in order.
- `DestinationColumn.tsx` — Owns its own polling loop:
  - On mount: `fetch('/api/departures/{crs}?limit=5')`.
  - `setInterval(fetch, 60_000)` — cleared on unmount.
  - Aborts in-flight requests on refresh / unmount via `AbortController`.
  - Renders header (destination name) + a list of `<ServiceRow>`s.
- `ServiceRow.tsx` — One train. Layout:
  ```
  09:14   +3 min        Cambridge        Plat 3
                        38 min · 5 stops
  ```
  Cancelled trains render with the status pill as `Cancelled` and the reason
  (if any) under the row in a smaller font, and the time struck through.

### State

- Each column manages: `services`, `lastUpdated`, `error`, `loading`.
- On fetch error, the column shows an "Unavailable — last updated HH:MM"
  banner above the previous data, kept greyed-out, so transient API failures
  don't blank the board.

### Styling

Plain CSS modules. No design-system dependency. Keep it readable: monospace
for times, clear delay colour-coding (green = on time, amber = `+1..5 min`,
red = `>5 min` or cancelled).

### Dev server

Vite config sets:

```ts
server: { proxy: { '/api': 'http://localhost:8000' } }
```

## Data flow

```
Browser ── GET /api/departures/CBG ─▶ FastAPI ─ cache hit? ──▶ Service[]
                                         │ miss
                                         └─ httpx ─▶ RTT v2 API (Bearer token)
                                                       │
                                                       └─ parse, cache, return
```

## Deployment

### Server image (`server/Dockerfile`)

- Base: `python:3.12-slim`.
- Use `uv sync --frozen` to install deps.
- `CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000"]`.

### Client image (`client/Dockerfile`)

Multi-stage:

1. `node:20-alpine` — `npm ci && npm run build` → `dist/`.
2. `nginx:alpine` — copy `dist/` to `/usr/share/nginx/html`, install an
   `nginx.conf` that serves the SPA (with HTML5 fallback to `index.html`)
   and reverse-proxies `/api/` to `http://server:8000`.

### `docker-compose.yml`

Two services, `server` and `client`, sharing the same `.env` file (server
reads it for credentials; client image doesn't need it at runtime). Expose
the client on port 80 (or a host port of choice). Internal network only for
the server.

## Open considerations

- **Cache freshness vs. delays**: All time-sensitive fields shown to the
  user (delay at LET, expected time, cancellation, platform) come from the
  `/search` response, cached for 60s — so a newly-incurred delay appears
  within a minute. The 15-minute service-detail cache only feeds
  `journey_minutes` and `calling_points_count`, both derived from the
  scheduled timetable and therefore unaffected by delays.

- **Rate limits**: With the 60s search cache plus the 15-minute
  service-detail cache, a steady-state board of N destinations costs roughly
  N upstream calls per minute (search) plus a one-off burst of N×5 service
  detail calls per refresh of new services. Well inside RTT's documented
  limits for a small number of viewers. Request coalescing means concurrent
  viewers share calls. If we ever serve many clients, a persistent shared
  cache would extend this, but that is out of scope.
- **Time zone**: The v2 RTT API returns full ISO 8601 timestamps with timezone
  offset (e.g. `"2026-05-16T09:14:00+01:00"`). We extract `"HH:MM"` using
  `datetime.fromisoformat` which respects the embedded offset — no manual
  timezone math needed. The client trusts the server's strings.
- **Station name lookup**: We rely on the RTT response's `destination[].location.description`
  field for the destination's human name. If a destination has no response
  yet (cold start), `/api/config` returns the CRS as the name; it'll fill in
  on the first successful fetch.
