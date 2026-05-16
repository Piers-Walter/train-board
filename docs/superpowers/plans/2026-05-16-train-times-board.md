# Train Times Board Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a configurable web app that shows the next 5 departures from an origin station (default Letchworth Garden City, `LET`) to a list of destinations (default `CBG,KGX,STP`), in side-by-side columns, refreshed every 60s. Data comes from the Realtime Trains (RTT) JSON API. Server endpoints are reusable JSON.

**Architecture:** FastAPI server (Python, `uv`-managed) wraps the RTT API with a 60s cache for the search endpoint and a 15-minute cache for service detail. Pure parsers compute delay, journey time, and stop count from typed responses. A React + Vite + TypeScript SPA polls the server every 60s and renders one column per destination. Docker Compose runs the server in one container and the built client behind nginx in another, with nginx reverse-proxying `/api` to the server.

**Tech Stack:** Python 3.12, FastAPI, httpx, pydantic, pydantic-settings, pytest, pytest-asyncio, respx, uv. React 18, TypeScript, Vite, Vitest, React Testing Library. nginx, Docker Compose.

**Spec:** `docs/superpowers/specs/2026-05-16-train-times-board-design.md`

---

## File Structure

```
.
├── docker-compose.yml
├── .env.example                              # Sample env file (committed)
├── .gitignore
├── README.md
├── server/
│   ├── Dockerfile
│   ├── pyproject.toml
│   ├── uv.lock                                # Created by uv sync
│   ├── app/
│   │   ├── __init__.py
│   │   ├── config.py                          # Settings (pydantic-settings)
│   │   ├── models.py                          # Public pydantic models
│   │   ├── rtt_client.py                      # httpx wrapper
│   │   ├── parser.py                          # Pure parsers
│   │   ├── cache.py                           # Async TTL cache with coalescing
│   │   ├── departures.py                      # Orchestration
│   │   └── main.py                            # FastAPI app + routes
│   └── tests/
│       ├── __init__.py
│       ├── conftest.py
│       ├── fixtures/
│       │   ├── rtt_search_let_cbg.json
│       │   ├── rtt_search_cancelled.json
│       │   └── rtt_service_detail_let_cbg.json
│       ├── test_parser.py
│       ├── test_cache.py
│       ├── test_rtt_client.py
│       ├── test_departures.py
│       └── test_app.py
└── client/
    ├── Dockerfile
    ├── nginx.conf
    ├── package.json
    ├── tsconfig.json
    ├── vite.config.ts
    ├── index.html
    └── src/
        ├── main.tsx
        ├── App.tsx
        ├── api.ts
        ├── types.ts
        ├── components/
        │   ├── DestinationColumn.tsx
        │   ├── ServiceRow.tsx
        │   └── ServiceRow.test.tsx
        └── styles.css
```

**Decomposition rationale:**
- Server: each module has one responsibility (config, I/O, parsing, caching, orchestration, HTTP). Pure modules (parser, cache) are easiest to TDD, so they come first.
- Client: small enough that components live in one directory. `api.ts` isolates network calls so `App.tsx` and `DestinationColumn.tsx` stay focused on UI.

---

## Task 1: Repo scaffolding

**Files:**
- Create: `.gitignore`
- Create: `.env.example`
- Create: `README.md`

- [ ] **Step 1: Write `.gitignore`**

```
# Python
__pycache__/
*.py[cod]
.venv/
.pytest_cache/
.ruff_cache/

# Node
node_modules/
dist/

# uv
.uv/

# Env
.env
.env.local

# OS
.DS_Store
```

- [ ] **Step 2: Write `.env.example`**

```
# Realtime Trains API credentials (https://api.rtt.io/)
RTT_USERNAME=
RTT_PASSWORD=

# Origin station (3-letter CRS code)
ORIGIN_CRS=LET

# Destinations: comma-separated CRS codes, in display order
DESTINATION_CRS=CBG,KGX,STP

# Optional cache TTLs (seconds)
CACHE_TTL_SECONDS=60
SERVICE_DETAIL_TTL_SECONDS=900

# Max trains per destination
DEPARTURES_LIMIT=5
```

- [ ] **Step 3: Write `README.md`**

````markdown
# Train Times Board

Live train departures from a configurable origin to a list of destinations,
sourced from the Realtime Trains API.

## Setup

1. Copy `.env.example` to `.env` and fill in your RTT credentials.
2. Run with Docker Compose:
   ```bash
   docker compose up --build
   ```
3. Open `http://localhost:8080`.

## Development

### Server
```bash
cd server
uv sync
uv run uvicorn --factory app.main:create_app --reload
```

### Client
```bash
cd client
npm install
npm run dev
```
````

- [ ] **Step 4: Commit**

```bash
git add .gitignore .env.example README.md
git commit -m "chore: add gitignore, env example, and readme"
```

---

## Task 2: Server project setup

**Files:**
- Create: `server/pyproject.toml`
- Create: `server/app/__init__.py`
- Create: `server/tests/__init__.py`
- Create: `server/tests/conftest.py`

- [ ] **Step 1: Create `server/pyproject.toml`**

```toml
[project]
name = "train-times-server"
version = "0.1.0"
requires-python = ">=3.12"
dependencies = [
    "fastapi>=0.115",
    "uvicorn[standard]>=0.32",
    "httpx>=0.27",
    "pydantic>=2.9",
    "pydantic-settings>=2.6",
]

[dependency-groups]
dev = [
    "pytest>=8.3",
    "pytest-asyncio>=0.24",
    "respx>=0.21",
]

[tool.pytest.ini_options]
asyncio_mode = "auto"
testpaths = ["tests"]
```

- [ ] **Step 2: Create empty package files**

`server/app/__init__.py`:
```python
```

`server/tests/__init__.py`:
```python
```

- [ ] **Step 3: Create `server/tests/conftest.py`**

```python
from pathlib import Path

import pytest

FIXTURES_DIR = Path(__file__).parent / "fixtures"


@pytest.fixture
def fixture_text():
    def _load(name: str) -> str:
        return (FIXTURES_DIR / name).read_text()

    return _load
```

- [ ] **Step 4: Install dependencies**

Run: `cd server && uv sync`
Expected: creates `.venv/` and `uv.lock`. No errors.

- [ ] **Step 5: Commit**

```bash
git add server/pyproject.toml server/uv.lock server/app/__init__.py server/tests/__init__.py server/tests/conftest.py
git commit -m "feat(server): scaffold python project with uv"
```

---

## Task 3: Config module (Settings)

**Files:**
- Create: `server/app/config.py`
- Create: `server/tests/test_config.py`

- [ ] **Step 1: Write the failing test**

`server/tests/test_config.py`:
```python
import pytest

from app.config import Settings


def test_settings_load_required_fields(monkeypatch):
    monkeypatch.setenv("RTT_USERNAME", "user")
    monkeypatch.setenv("RTT_PASSWORD", "pass")
    monkeypatch.delenv("ORIGIN_CRS", raising=False)
    monkeypatch.delenv("DESTINATION_CRS", raising=False)

    settings = Settings(_env_file=None)

    assert settings.rtt_username == "user"
    assert settings.rtt_password == "pass"
    assert settings.origin_crs == "LET"
    assert settings.destination_crs == ["CBG", "KGX", "STP"]
    assert settings.cache_ttl_seconds == 60
    assert settings.service_detail_ttl_seconds == 900
    assert settings.departures_limit == 5


def test_destination_crs_parsed_from_csv(monkeypatch):
    monkeypatch.setenv("RTT_USERNAME", "u")
    monkeypatch.setenv("RTT_PASSWORD", "p")
    monkeypatch.setenv("DESTINATION_CRS", "CBG, KGX ,STP")

    settings = Settings(_env_file=None)

    assert settings.destination_crs == ["CBG", "KGX", "STP"]


def test_missing_credentials_raises(monkeypatch):
    monkeypatch.delenv("RTT_USERNAME", raising=False)
    monkeypatch.delenv("RTT_PASSWORD", raising=False)

    with pytest.raises(Exception):
        Settings(_env_file=None)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd server && uv run pytest tests/test_config.py -v`
Expected: FAIL — `app.config` does not exist.

- [ ] **Step 3: Implement `server/app/config.py`**

```python
from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    rtt_username: str
    rtt_password: str
    origin_crs: str = "LET"
    destination_crs: list[str] = ["CBG", "KGX", "STP"]
    cache_ttl_seconds: int = 60
    service_detail_ttl_seconds: int = 900
    departures_limit: int = 5

    @field_validator("destination_crs", mode="before")
    @classmethod
    def _split_csv(cls, value):
        if isinstance(value, str):
            return [item.strip().upper() for item in value.split(",") if item.strip()]
        return value

    @field_validator("origin_crs")
    @classmethod
    def _upper_origin(cls, value: str) -> str:
        return value.upper()
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd server && uv run pytest tests/test_config.py -v`
Expected: 3 passed.

- [ ] **Step 5: Commit**

```bash
git add server/app/config.py server/tests/test_config.py
git commit -m "feat(server): load settings from env with pydantic-settings"
```

---

## Task 4: Public models

**Files:**
- Create: `server/app/models.py`
- Create: `server/tests/test_models.py`

- [ ] **Step 1: Write the failing test**

`server/tests/test_models.py`:
```python
from app.models import AppConfig, DestinationConfig, Service


def test_service_serialises_to_expected_shape():
    service = Service(
        service_id="W12345",
        scheduled="09:14",
        expected="09:17",
        delay_minutes=3,
        destination_name="Cambridge",
        destination_crs="CBG",
        platform="3",
        is_cancelled=False,
        cancel_reason=None,
        journey_minutes=38,
        calling_points_count=5,
    )

    dumped = service.model_dump()
    assert dumped["scheduled"] == "09:14"
    assert dumped["expected"] == "09:17"
    assert dumped["delay_minutes"] == 3
    assert dumped["destination_crs"] == "CBG"


def test_app_config_serialises():
    config = AppConfig(
        origin=DestinationConfig(crs="LET", name="Letchworth Garden City"),
        destinations=[DestinationConfig(crs="CBG", name="Cambridge")],
    )

    assert config.origin.crs == "LET"
    assert config.destinations[0].name == "Cambridge"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd server && uv run pytest tests/test_models.py -v`
Expected: FAIL — `app.models` does not exist.

- [ ] **Step 3: Implement `server/app/models.py`**

```python
from pydantic import BaseModel


class Service(BaseModel):
    service_id: str
    scheduled: str            # "HH:MM"
    expected: str             # "HH:MM"; equal to scheduled if on-time
    delay_minutes: int        # 0 if on-time; negative if early
    destination_name: str
    destination_crs: str
    platform: str | None
    is_cancelled: bool
    cancel_reason: str | None
    journey_minutes: int | None
    calling_points_count: int | None


class DestinationConfig(BaseModel):
    crs: str
    name: str


class AppConfig(BaseModel):
    origin: DestinationConfig
    destinations: list[DestinationConfig]
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd server && uv run pytest tests/test_models.py -v`
Expected: 2 passed.

- [ ] **Step 5: Commit**

```bash
git add server/app/models.py server/tests/test_models.py
git commit -m "feat(server): public pydantic models"
```

---

## Task 5: Test fixtures — captured RTT responses

**Files:**
- Create: `server/tests/fixtures/rtt_search_let_cbg.json`
- Create: `server/tests/fixtures/rtt_search_cancelled.json`
- Create: `server/tests/fixtures/rtt_service_detail_let_cbg.json`

These fixtures mirror the real RTT response shape, simplified to the fields
the parser uses. They are committed so tests are deterministic and offline.

- [ ] **Step 1: Create `server/tests/fixtures/rtt_search_let_cbg.json`**

```json
{
  "location": {"name": "Letchworth Garden City", "crs": "LET"},
  "services": [
    {
      "serviceUid": "W12345",
      "runDate": "2026-05-16",
      "locationDetail": {
        "gbttBookedDeparture": "0914",
        "realtimeDeparture": "0917",
        "platform": "3",
        "platformConfirmed": true,
        "destination": [{"description": "Cambridge", "crs": "CBG"}],
        "isCall": true,
        "displayAs": "CALL"
      }
    },
    {
      "serviceUid": "W12346",
      "runDate": "2026-05-16",
      "locationDetail": {
        "gbttBookedDeparture": "0944",
        "realtimeDeparture": "0944",
        "platform": "3",
        "platformConfirmed": true,
        "destination": [{"description": "Cambridge", "crs": "CBG"}],
        "isCall": true,
        "displayAs": "CALL"
      }
    }
  ]
}
```

- [ ] **Step 2: Create `server/tests/fixtures/rtt_search_cancelled.json`**

```json
{
  "location": {"name": "Letchworth Garden City", "crs": "LET"},
  "services": [
    {
      "serviceUid": "W99999",
      "runDate": "2026-05-16",
      "locationDetail": {
        "gbttBookedDeparture": "1014",
        "platform": null,
        "platformConfirmed": false,
        "destination": [{"description": "Cambridge", "crs": "CBG"}],
        "isCall": true,
        "displayAs": "CANCELLED_CALL",
        "cancelReasonShortText": "Signalling failure"
      }
    }
  ]
}
```

- [ ] **Step 3: Create `server/tests/fixtures/rtt_service_detail_let_cbg.json`**

```json
{
  "serviceUid": "W12345",
  "runDate": "2026-05-16",
  "locations": [
    {"crs": "LET", "description": "Letchworth Garden City",
     "gbttBookedDeparture": "0914"},
    {"crs": "BAL", "description": "Baldock",
     "gbttBookedArrival": "0918", "gbttBookedDeparture": "0919"},
    {"crs": "ASF", "description": "Ashwell & Morden",
     "gbttBookedArrival": "0924", "gbttBookedDeparture": "0925"},
    {"crs": "ROY", "description": "Royston",
     "gbttBookedArrival": "0931", "gbttBookedDeparture": "0932"},
    {"crs": "MEL", "description": "Meldreth",
     "gbttBookedArrival": "0937", "gbttBookedDeparture": "0938"},
    {"crs": "SED", "description": "Shepreth",
     "gbttBookedArrival": "0941", "gbttBookedDeparture": "0942"},
    {"crs": "FOX", "description": "Foxton",
     "gbttBookedArrival": "0945", "gbttBookedDeparture": "0946"},
    {"crs": "CBG", "description": "Cambridge",
     "gbttBookedArrival": "0952"}
  ]
}
```

- [ ] **Step 4: Commit**

```bash
git add server/tests/fixtures/
git commit -m "test(server): captured RTT response fixtures"
```

---

## Task 6: Parser — search response

**Files:**
- Create: `server/app/parser.py`
- Create: `server/tests/test_parser.py`

We define a `ServiceSummary` dataclass-style pydantic model that the parser
returns; the orchestration layer combines this with service-detail data to
produce the public `Service`.

- [ ] **Step 1: Write the failing test**

`server/tests/test_parser.py`:
```python
import json

from app.parser import parse_search


def test_parse_search_on_time_service(fixture_text):
    raw = json.loads(fixture_text("rtt_search_let_cbg.json"))

    summaries = parse_search(raw, dest_crs="CBG")

    assert len(summaries) == 2
    first = summaries[0]
    assert first.service_id == "W12345"
    assert first.run_date == "2026-05-16"
    assert first.scheduled == "09:14"
    assert first.expected == "09:17"
    assert first.delay_minutes == 3
    assert first.destination_name == "Cambridge"
    assert first.destination_crs == "CBG"
    assert first.platform == "3"
    assert first.is_cancelled is False
    assert first.cancel_reason is None


def test_parse_search_on_time_no_realtime_data(fixture_text):
    raw = json.loads(fixture_text("rtt_search_let_cbg.json"))

    summaries = parse_search(raw, dest_crs="CBG")

    second = summaries[1]
    assert second.scheduled == "09:44"
    assert second.expected == "09:44"
    assert second.delay_minutes == 0


def test_parse_search_cancelled(fixture_text):
    raw = json.loads(fixture_text("rtt_search_cancelled.json"))

    summaries = parse_search(raw, dest_crs="CBG")

    assert len(summaries) == 1
    cancelled = summaries[0]
    assert cancelled.is_cancelled is True
    assert cancelled.cancel_reason == "Signalling failure"
    assert cancelled.platform is None


def test_parse_search_empty_when_no_services():
    summaries = parse_search({"services": None}, dest_crs="CBG")

    assert summaries == []
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd server && uv run pytest tests/test_parser.py -v`
Expected: FAIL — `app.parser` not found.

- [ ] **Step 3: Implement search parsing in `server/app/parser.py`**

```python
from pydantic import BaseModel


class ServiceSummary(BaseModel):
    service_id: str
    run_date: str             # "YYYY-MM-DD"
    scheduled: str            # "HH:MM"
    expected: str             # "HH:MM"
    delay_minutes: int
    destination_name: str
    destination_crs: str
    platform: str | None
    is_cancelled: bool
    cancel_reason: str | None


def _format_hhmm(value: str) -> str:
    # RTT returns "HHMM" with no separator.
    return f"{value[:2]}:{value[2:]}"


def _delay_minutes(scheduled_hhmm: str, expected_hhmm: str) -> int:
    s_h, s_m = int(scheduled_hhmm[:2]), int(scheduled_hhmm[2:])
    e_h, e_m = int(expected_hhmm[:2]), int(expected_hhmm[2:])
    delta = (e_h * 60 + e_m) - (s_h * 60 + s_m)
    # Wrap-around past midnight: if difference exceeds 12h either way,
    # assume it crossed midnight and correct.
    if delta > 12 * 60:
        delta -= 24 * 60
    elif delta < -12 * 60:
        delta += 24 * 60
    return delta


def parse_search(raw: dict, dest_crs: str) -> list[ServiceSummary]:
    services = raw.get("services") or []
    out: list[ServiceSummary] = []
    for svc in services:
        detail = svc.get("locationDetail") or {}
        scheduled_raw = detail.get("gbttBookedDeparture")
        if not scheduled_raw:
            continue
        expected_raw = detail.get("realtimeDeparture") or scheduled_raw

        destinations = detail.get("destination") or []
        dest_name = destinations[0].get("description") if destinations else dest_crs

        display_as = detail.get("displayAs") or "CALL"
        is_cancelled = display_as.startswith("CANCELLED")

        out.append(
            ServiceSummary(
                service_id=svc["serviceUid"],
                run_date=svc["runDate"],
                scheduled=_format_hhmm(scheduled_raw),
                expected=_format_hhmm(expected_raw),
                delay_minutes=_delay_minutes(scheduled_raw, expected_raw),
                destination_name=dest_name,
                destination_crs=dest_crs,
                platform=detail.get("platform"),
                is_cancelled=is_cancelled,
                cancel_reason=detail.get("cancelReasonShortText"),
            )
        )
    return out
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd server && uv run pytest tests/test_parser.py -v`
Expected: 4 passed.

- [ ] **Step 5: Commit**

```bash
git add server/app/parser.py server/tests/test_parser.py
git commit -m "feat(server): parse RTT search responses into typed summaries"
```

---

## Task 7: Parser — service detail (journey time + stop count)

**Files:**
- Modify: `server/app/parser.py`
- Modify: `server/tests/test_parser.py`

`calling_points_count` is the number of intermediate stops between origin
and destination, **exclusive of both** (i.e. if a service goes
LET → BAL → ROY → CBG, the count is 2). `journey_minutes` is computed from
scheduled times only — see spec, section "Cache freshness vs. delays".

- [ ] **Step 1: Add the failing tests**

Append to `server/tests/test_parser.py`:
```python
from app.parser import parse_service_detail


def test_parse_service_detail_journey_time_and_stops(fixture_text):
    raw = json.loads(fixture_text("rtt_service_detail_let_cbg.json"))

    journey, stops = parse_service_detail(raw, origin_crs="LET", dest_crs="CBG")

    # 09:14 LET -> 09:52 CBG = 38 minutes
    assert journey == 38
    # LET -> BAL, ASF, ROY, MEL, SED, FOX -> CBG : 6 intermediate stops
    assert stops == 6


def test_parse_service_detail_missing_origin_returns_none(fixture_text):
    raw = json.loads(fixture_text("rtt_service_detail_let_cbg.json"))

    journey, stops = parse_service_detail(raw, origin_crs="ZZZ", dest_crs="CBG")

    assert journey is None
    assert stops is None


def test_parse_service_detail_handles_overnight():
    raw = {
        "locations": [
            {"crs": "LET", "gbttBookedDeparture": "2350"},
            {"crs": "STV", "gbttBookedArrival": "2355",
             "gbttBookedDeparture": "2356"},
            {"crs": "FPK", "gbttBookedArrival": "0010"},
        ]
    }

    journey, stops = parse_service_detail(raw, origin_crs="LET", dest_crs="FPK")

    assert journey == 20
    assert stops == 1
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd server && uv run pytest tests/test_parser.py -v`
Expected: FAIL — `parse_service_detail` is not defined.

- [ ] **Step 3: Extend `server/app/parser.py`**

Append:
```python
def _minutes_between(start_hhmm: str, end_hhmm: str) -> int:
    s = int(start_hhmm[:2]) * 60 + int(start_hhmm[2:])
    e = int(end_hhmm[:2]) * 60 + int(end_hhmm[2:])
    delta = e - s
    if delta < 0:
        delta += 24 * 60
    return delta


def parse_service_detail(
    raw: dict, origin_crs: str, dest_crs: str
) -> tuple[int | None, int | None]:
    locations = raw.get("locations") or []
    origin_idx = next(
        (i for i, loc in enumerate(locations) if loc.get("crs") == origin_crs),
        None,
    )
    dest_idx = next(
        (i for i, loc in enumerate(locations) if loc.get("crs") == dest_crs),
        None,
    )
    if origin_idx is None or dest_idx is None or dest_idx <= origin_idx:
        return None, None

    origin_loc = locations[origin_idx]
    dest_loc = locations[dest_idx]

    origin_time = origin_loc.get("gbttBookedDeparture")
    dest_time = dest_loc.get("gbttBookedArrival") or dest_loc.get(
        "gbttBookedDeparture"
    )
    if not origin_time or not dest_time:
        return None, None

    journey = _minutes_between(origin_time, dest_time)
    stops = dest_idx - origin_idx - 1
    return journey, stops
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd server && uv run pytest tests/test_parser.py -v`
Expected: 7 passed.

- [ ] **Step 5: Commit**

```bash
git add server/app/parser.py server/tests/test_parser.py
git commit -m "feat(server): parse service detail for journey time and stops"
```

---

## Task 8: Async TTL cache with coalescing

**Files:**
- Create: `server/app/cache.py`
- Create: `server/tests/test_cache.py`

- [ ] **Step 1: Write the failing tests**

`server/tests/test_cache.py`:
```python
import asyncio

import pytest

from app.cache import TTLCache


@pytest.fixture
def clock():
    state = {"now": 0.0}

    def reader() -> float:
        return state["now"]

    reader.set = lambda v: state.__setitem__("now", v)
    return reader


async def test_cold_miss_calls_loader_once(clock):
    cache = TTLCache(now=clock)
    calls = 0

    async def loader():
        nonlocal calls
        calls += 1
        return "value"

    result = await cache.get_or_fetch("k", loader, ttl=10)

    assert result == "value"
    assert calls == 1


async def test_warm_hit_does_not_call_loader(clock):
    cache = TTLCache(now=clock)
    calls = 0

    async def loader():
        nonlocal calls
        calls += 1
        return calls

    await cache.get_or_fetch("k", loader, ttl=10)
    clock.set(5)
    second = await cache.get_or_fetch("k", loader, ttl=10)

    assert second == 1
    assert calls == 1


async def test_expired_entry_refetches(clock):
    cache = TTLCache(now=clock)
    calls = 0

    async def loader():
        nonlocal calls
        calls += 1
        return calls

    await cache.get_or_fetch("k", loader, ttl=10)
    clock.set(11)
    second = await cache.get_or_fetch("k", loader, ttl=10)

    assert second == 2
    assert calls == 2


async def test_concurrent_misses_coalesce(clock):
    cache = TTLCache(now=clock)
    calls = 0
    release = asyncio.Event()

    async def loader():
        nonlocal calls
        calls += 1
        await release.wait()
        return calls

    task_a = asyncio.create_task(cache.get_or_fetch("k", loader, ttl=10))
    task_b = asyncio.create_task(cache.get_or_fetch("k", loader, ttl=10))
    await asyncio.sleep(0)
    release.set()

    a, b = await asyncio.gather(task_a, task_b)

    assert a == b == 1
    assert calls == 1
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd server && uv run pytest tests/test_cache.py -v`
Expected: FAIL — `app.cache` not found.

- [ ] **Step 3: Implement `server/app/cache.py`**

```python
import asyncio
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any


@dataclass
class _Entry:
    value: Any
    stored_at: float


class TTLCache:
    def __init__(self, now: Callable[[], float] = time.monotonic) -> None:
        self._now = now
        self._entries: dict[str, _Entry] = {}
        self._inflight: dict[str, asyncio.Future] = {}

    async def get_or_fetch(
        self,
        key: str,
        loader: Callable[[], Awaitable[Any]],
        ttl: float,
    ) -> Any:
        entry = self._entries.get(key)
        if entry is not None and (self._now() - entry.stored_at) < ttl:
            return entry.value

        existing = self._inflight.get(key)
        if existing is not None:
            return await existing

        loop = asyncio.get_running_loop()
        future: asyncio.Future = loop.create_future()
        self._inflight[key] = future

        try:
            value = await loader()
            self._entries[key] = _Entry(value=value, stored_at=self._now())
            future.set_result(value)
            return value
        except Exception as exc:
            future.set_exception(exc)
            raise
        finally:
            self._inflight.pop(key, None)
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd server && uv run pytest tests/test_cache.py -v`
Expected: 4 passed.

- [ ] **Step 5: Commit**

```bash
git add server/app/cache.py server/tests/test_cache.py
git commit -m "feat(server): async TTL cache with request coalescing"
```

---

## Task 9: RTT HTTP client

**Files:**
- Create: `server/app/rtt_client.py`
- Create: `server/tests/test_rtt_client.py`

- [ ] **Step 1: Write the failing tests**

`server/tests/test_rtt_client.py`:
```python
from datetime import date

import httpx
import pytest
import respx

from app.rtt_client import RttClient, RttUnavailable


@pytest.fixture
def client():
    return RttClient(username="u", password="p")


@respx.mock
async def test_search_calls_expected_url_with_basic_auth(client):
    route = respx.get("https://api.rtt.io/api/v1/json/search/LET/to/CBG").mock(
        return_value=httpx.Response(200, json={"services": []})
    )

    result = await client.search("LET", "CBG")

    assert result == {"services": []}
    assert route.called
    sent = route.calls.last.request
    assert sent.headers["authorization"].startswith("Basic ")


@respx.mock
async def test_service_calls_expected_url(client):
    respx.get(
        "https://api.rtt.io/api/v1/json/service/W12345/2026/05/16"
    ).mock(return_value=httpx.Response(200, json={"locations": []}))

    result = await client.service("W12345", date(2026, 5, 16))

    assert result == {"locations": []}


@respx.mock
async def test_search_raises_rtt_unavailable_on_5xx(client):
    respx.get("https://api.rtt.io/api/v1/json/search/LET/to/CBG").mock(
        return_value=httpx.Response(503)
    )

    with pytest.raises(RttUnavailable):
        await client.search("LET", "CBG")


@respx.mock
async def test_search_raises_rtt_unavailable_on_network_error(client):
    respx.get("https://api.rtt.io/api/v1/json/search/LET/to/CBG").mock(
        side_effect=httpx.ConnectError("boom")
    )

    with pytest.raises(RttUnavailable):
        await client.search("LET", "CBG")
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd server && uv run pytest tests/test_rtt_client.py -v`
Expected: FAIL — `app.rtt_client` not found.

- [ ] **Step 3: Implement `server/app/rtt_client.py`**

```python
from datetime import date
from typing import Any

import httpx

BASE_URL = "https://api.rtt.io/api/v1/json"


class RttUnavailable(Exception):
    """Raised when the RTT API cannot be reached or returns an error."""


class RttClient:
    def __init__(
        self,
        username: str,
        password: str,
        timeout_seconds: float = 10.0,
    ) -> None:
        self._auth = (username, password)
        self._timeout = timeout_seconds

    async def search(self, origin_crs: str, destination_crs: str) -> dict[str, Any]:
        url = f"{BASE_URL}/search/{origin_crs}/to/{destination_crs}"
        return await self._get(url)

    async def service(self, service_uid: str, run_date: date) -> dict[str, Any]:
        url = (
            f"{BASE_URL}/service/{service_uid}/"
            f"{run_date.year:04d}/{run_date.month:02d}/{run_date.day:02d}"
        )
        return await self._get(url)

    async def _get(self, url: str) -> dict[str, Any]:
        try:
            async with httpx.AsyncClient(
                auth=self._auth, timeout=self._timeout
            ) as client:
                response = await client.get(url)
        except httpx.HTTPError as exc:
            raise RttUnavailable(str(exc)) from exc

        if response.status_code >= 500 or response.status_code in (401, 403):
            raise RttUnavailable(
                f"RTT returned HTTP {response.status_code}"
            )
        response.raise_for_status()
        return response.json()
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd server && uv run pytest tests/test_rtt_client.py -v`
Expected: 4 passed.

- [ ] **Step 5: Commit**

```bash
git add server/app/rtt_client.py server/tests/test_rtt_client.py
git commit -m "feat(server): RTT API client with basic auth and error mapping"
```

---

## Task 10: Departures orchestration

**Files:**
- Create: `server/app/departures.py`
- Create: `server/tests/test_departures.py`

The orchestrator owns: search cache (60s), service-detail cache (15 min),
the per-service fan-out, and assembly of public `Service` objects. It is
constructed with an `RttClient` (or test stub) and the two caches.

- [ ] **Step 1: Write the failing tests**

`server/tests/test_departures.py`:
```python
import json
from datetime import date

import pytest

from app.cache import TTLCache
from app.departures import DeparturesService
from app.models import Service


class StubRttClient:
    def __init__(self, search_resp, service_resp):
        self.search_resp = search_resp
        self.service_resp = service_resp
        self.search_calls = 0
        self.service_calls = 0

    async def search(self, origin, destination):
        self.search_calls += 1
        return self.search_resp

    async def service(self, service_uid, run_date):
        self.service_calls += 1
        assert isinstance(run_date, date)
        return self.service_resp


@pytest.fixture
def stub(fixture_text):
    return StubRttClient(
        search_resp=json.loads(fixture_text("rtt_search_let_cbg.json")),
        service_resp=json.loads(fixture_text("rtt_service_detail_let_cbg.json")),
    )


@pytest.fixture
def service(stub):
    return DeparturesService(
        rtt=stub,
        search_cache=TTLCache(),
        service_cache=TTLCache(),
        search_ttl=60,
        service_ttl=900,
    )


async def test_departures_returns_merged_services(service, stub):
    result = await service.departures("LET", "CBG", limit=5)

    assert len(result) == 2
    first = result[0]
    assert isinstance(first, Service)
    assert first.scheduled == "09:14"
    assert first.expected == "09:17"
    assert first.delay_minutes == 3
    assert first.platform == "3"
    assert first.destination_name == "Cambridge"
    assert first.journey_minutes == 38
    assert first.calling_points_count == 6


async def test_departures_respects_limit(service):
    result = await service.departures("LET", "CBG", limit=1)

    assert len(result) == 1


async def test_departures_caches_search(service, stub):
    await service.departures("LET", "CBG", limit=5)
    await service.departures("LET", "CBG", limit=5)

    assert stub.search_calls == 1


async def test_departures_caches_service_detail(service, stub):
    await service.departures("LET", "CBG", limit=5)
    await service.departures("LET", "CBG", limit=5)

    # 2 unique services in fixture; each fetched once even across two calls.
    assert stub.service_calls == 2
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd server && uv run pytest tests/test_departures.py -v`
Expected: FAIL — `app.departures` not found.

- [ ] **Step 3: Implement `server/app/departures.py`**

```python
import asyncio
from datetime import date
from typing import Protocol

from app.cache import TTLCache
from app.models import Service
from app.parser import (
    ServiceSummary,
    parse_search,
    parse_service_detail,
)


class RttClientProtocol(Protocol):
    async def search(self, origin_crs: str, destination_crs: str) -> dict: ...
    async def service(self, service_uid: str, run_date: date) -> dict: ...


class DeparturesService:
    def __init__(
        self,
        rtt: RttClientProtocol,
        search_cache: TTLCache,
        service_cache: TTLCache,
        search_ttl: float,
        service_ttl: float,
    ) -> None:
        self._rtt = rtt
        self._search_cache = search_cache
        self._service_cache = service_cache
        self._search_ttl = search_ttl
        self._service_ttl = service_ttl

    async def departures(
        self, origin_crs: str, destination_crs: str, limit: int
    ) -> list[Service]:
        summaries = await self._fetch_summaries(origin_crs, destination_crs)
        summaries = summaries[:limit]

        details = await asyncio.gather(
            *(
                self._fetch_service_detail(s.service_id, s.run_date)
                for s in summaries
            )
        )

        return [
            self._build_service(summary, detail, origin_crs, destination_crs)
            for summary, detail in zip(summaries, details, strict=True)
        ]

    async def _fetch_summaries(
        self, origin_crs: str, destination_crs: str
    ) -> list[ServiceSummary]:
        key = f"search:{origin_crs}:{destination_crs}"

        async def loader():
            return await self._rtt.search(origin_crs, destination_crs)

        raw = await self._search_cache.get_or_fetch(
            key, loader, ttl=self._search_ttl
        )
        return parse_search(raw, dest_crs=destination_crs)

    async def _fetch_service_detail(
        self, service_uid: str, run_date_str: str
    ) -> dict:
        key = f"service:{service_uid}:{run_date_str}"

        async def loader():
            run_date = date.fromisoformat(run_date_str)
            return await self._rtt.service(service_uid, run_date)

        return await self._service_cache.get_or_fetch(
            key, loader, ttl=self._service_ttl
        )

    def _build_service(
        self,
        summary: ServiceSummary,
        detail: dict,
        origin_crs: str,
        destination_crs: str,
    ) -> Service:
        journey, stops = parse_service_detail(
            detail, origin_crs=origin_crs, dest_crs=destination_crs
        )
        return Service(
            service_id=summary.service_id,
            scheduled=summary.scheduled,
            expected=summary.expected,
            delay_minutes=summary.delay_minutes,
            destination_name=summary.destination_name,
            destination_crs=summary.destination_crs,
            platform=summary.platform,
            is_cancelled=summary.is_cancelled,
            cancel_reason=summary.cancel_reason,
            journey_minutes=journey,
            calling_points_count=stops,
        )
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd server && uv run pytest tests/test_departures.py -v`
Expected: 4 passed.

- [ ] **Step 5: Commit**

```bash
git add server/app/departures.py server/tests/test_departures.py
git commit -m "feat(server): departures orchestration with two-tier caching"
```

---

## Task 11: FastAPI app and routes

**Files:**
- Create: `server/app/main.py`
- Create: `server/tests/test_app.py`

The app exposes `/api/health`, `/api/config`, `/api/departures/{crs}`.
Destination names are resolved lazily: on each `/api/config` call we look
up cached search responses; if a destination has been seen, we use its
location name, otherwise we fall back to the CRS code.

- [ ] **Step 1: Write the failing tests**

`server/tests/test_app.py`:
```python
import json

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.rtt_client import RttUnavailable


class StubRttClient:
    def __init__(self, *, search_resp=None, service_resp=None, raise_exc=None):
        self.search_resp = search_resp
        self.service_resp = service_resp
        self.raise_exc = raise_exc

    async def search(self, origin, destination):
        if self.raise_exc:
            raise self.raise_exc
        return self.search_resp

    async def service(self, service_uid, run_date):
        return self.service_resp


@pytest.fixture
def settings(monkeypatch):
    monkeypatch.setenv("RTT_USERNAME", "u")
    monkeypatch.setenv("RTT_PASSWORD", "p")
    monkeypatch.setenv("ORIGIN_CRS", "LET")
    monkeypatch.setenv("DESTINATION_CRS", "CBG")
    return Settings(_env_file=None)


def make_client(settings, rtt):
    app = create_app(settings=settings, rtt_client=rtt)
    return TestClient(app)


def test_health(settings):
    client = make_client(settings, StubRttClient())

    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_config_returns_origin_and_destinations(settings):
    client = make_client(settings, StubRttClient())

    response = client.get("/api/config")

    assert response.status_code == 200
    body = response.json()
    assert body["origin"]["crs"] == "LET"
    assert [d["crs"] for d in body["destinations"]] == ["CBG"]


def test_departures_returns_service_list(settings, fixture_text):
    rtt = StubRttClient(
        search_resp=json.loads(fixture_text("rtt_search_let_cbg.json")),
        service_resp=json.loads(fixture_text("rtt_service_detail_let_cbg.json")),
    )
    client = make_client(settings, rtt)

    response = client.get("/api/departures/CBG")

    assert response.status_code == 200
    body = response.json()
    assert len(body) == 2
    assert body[0]["scheduled"] == "09:14"
    assert body[0]["delay_minutes"] == 3
    assert body[0]["journey_minutes"] == 38


def test_departures_returns_502_on_rtt_failure(settings):
    rtt = StubRttClient(raise_exc=RttUnavailable("upstream down"))
    client = make_client(settings, rtt)

    response = client.get("/api/departures/CBG")

    assert response.status_code == 502
    body = response.json()
    assert body["detail"]["error"] == "rtt_unavailable"


def test_departures_unknown_crs_returns_404(settings):
    client = make_client(settings, StubRttClient())

    response = client.get("/api/departures/ZZZ")

    assert response.status_code == 404
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd server && uv run pytest tests/test_app.py -v`
Expected: FAIL — `app.main` not found.

- [ ] **Step 3: Implement `server/app/main.py`**

```python
from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from app.cache import TTLCache
from app.config import Settings
from app.departures import DeparturesService
from app.models import AppConfig, DestinationConfig, Service
from app.rtt_client import RttClient, RttUnavailable


def create_app(
    settings: Settings | None = None,
    rtt_client=None,
) -> FastAPI:
    settings = settings or Settings()
    rtt = rtt_client or RttClient(
        username=settings.rtt_username,
        password=settings.rtt_password,
    )
    departures_service = DeparturesService(
        rtt=rtt,
        search_cache=TTLCache(),
        service_cache=TTLCache(),
        search_ttl=settings.cache_ttl_seconds,
        service_ttl=settings.service_detail_ttl_seconds,
    )

    # Cache of CRS -> human name, populated lazily from successful searches.
    station_names: dict[str, str] = {}

    app = FastAPI(title="Train Times Board")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["GET"],
        allow_headers=["*"],
    )

    def get_destinations() -> list[DestinationConfig]:
        return [
            DestinationConfig(crs=crs, name=station_names.get(crs, crs))
            for crs in settings.destination_crs
        ]

    @app.get("/api/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/api/config", response_model=AppConfig)
    def config() -> AppConfig:
        origin_name = station_names.get(settings.origin_crs, settings.origin_crs)
        return AppConfig(
            origin=DestinationConfig(crs=settings.origin_crs, name=origin_name),
            destinations=get_destinations(),
        )

    @app.get("/api/departures/{crs}", response_model=list[Service])
    async def departures(crs: str, limit: int = settings.departures_limit):
        crs = crs.upper()
        if crs not in settings.destination_crs:
            raise HTTPException(status_code=404, detail="Unknown destination")

        try:
            services = await departures_service.departures(
                settings.origin_crs, crs, limit=limit
            )
        except RttUnavailable as exc:
            raise HTTPException(
                status_code=502,
                detail={"error": "rtt_unavailable", "detail": str(exc)},
            ) from exc

        # Update station name cache from the first response we see.
        if services and crs not in station_names:
            station_names[crs] = services[0].destination_name

        return services

    return app
```

Note: there is intentionally no module-level `app = create_app()` here. We
use uvicorn's `--factory` flag so the app is only constructed when a server
process starts (i.e. not at import time during tests). See Task 12.

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd server && uv run pytest tests/test_app.py -v`
Expected: 5 passed.

- [ ] **Step 5: Run the full server test suite**

Run: `cd server && uv run pytest -v`
Expected: all tests pass (config, models, parser, cache, rtt_client, departures, app).

- [ ] **Step 6: Commit**

```bash
git add server/app/main.py server/tests/test_app.py
git commit -m "feat(server): FastAPI app with health, config, departures routes"
```

---

## Task 12: Server Dockerfile

**Files:**
- Create: `server/Dockerfile`
- Create: `server/.dockerignore`

- [ ] **Step 1: Create `server/.dockerignore`**

```
.venv
tests
__pycache__
*.pyc
.pytest_cache
.ruff_cache
```

- [ ] **Step 2: Create `server/Dockerfile`**

```dockerfile
FROM python:3.12-slim

# Install uv
COPY --from=ghcr.io/astral-sh/uv:0.5 /uv /usr/local/bin/uv

WORKDIR /app

# Install deps first for better layer caching
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

# Copy the application
COPY app ./app

ENV PATH="/app/.venv/bin:$PATH"
EXPOSE 8000

CMD ["uvicorn", "--factory", "app.main:create_app", "--host", "0.0.0.0", "--port", "8000"]
```

- [ ] **Step 3: Verify the image builds**

Run: `docker build -t train-times-server ./server`
Expected: image builds without error.

- [ ] **Step 4: Commit**

```bash
git add server/Dockerfile server/.dockerignore
git commit -m "feat(server): production Dockerfile"
```

---

## Task 13: Client project scaffolding

**Files:**
- Create: `client/package.json`
- Create: `client/tsconfig.json`
- Create: `client/vite.config.ts`
- Create: `client/index.html`
- Create: `client/src/main.tsx`
- Create: `client/src/App.tsx`
- Create: `client/src/styles.css`

- [ ] **Step 1: Create `client/package.json`**

```json
{
  "name": "train-times-client",
  "version": "0.1.0",
  "type": "module",
  "scripts": {
    "dev": "vite",
    "build": "tsc -b && vite build",
    "preview": "vite preview",
    "test": "vitest run"
  },
  "dependencies": {
    "react": "^18.3.0",
    "react-dom": "^18.3.0"
  },
  "devDependencies": {
    "@testing-library/jest-dom": "^6.5.0",
    "@testing-library/react": "^16.0.0",
    "@types/react": "^18.3.0",
    "@types/react-dom": "^18.3.0",
    "@vitejs/plugin-react": "^4.3.0",
    "jsdom": "^25.0.0",
    "typescript": "^5.6.0",
    "vite": "^5.4.0",
    "vitest": "^2.1.0"
  }
}
```

- [ ] **Step 2: Create `client/tsconfig.json`**

```json
{
  "compilerOptions": {
    "target": "ES2022",
    "lib": ["ES2022", "DOM", "DOM.Iterable"],
    "module": "ESNext",
    "moduleResolution": "Bundler",
    "jsx": "react-jsx",
    "strict": true,
    "noUnusedLocals": true,
    "noUnusedParameters": true,
    "esModuleInterop": true,
    "skipLibCheck": true,
    "resolveJsonModule": true,
    "isolatedModules": true,
    "types": ["vitest/globals", "@testing-library/jest-dom"]
  },
  "include": ["src"]
}
```

- [ ] **Step 3: Create `client/vite.config.ts`**

```ts
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      "/api": "http://localhost:8000",
    },
  },
  test: {
    environment: "jsdom",
    globals: true,
    setupFiles: ["./src/test-setup.ts"],
  },
});
```

- [ ] **Step 4: Create `client/src/test-setup.ts`**

```ts
import "@testing-library/jest-dom/vitest";
```

- [ ] **Step 5: Create `client/index.html`**

```html
<!doctype html>
<html lang="en">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0" />
    <title>Train Times</title>
  </head>
  <body>
    <div id="root"></div>
    <script type="module" src="/src/main.tsx"></script>
  </body>
</html>
```

- [ ] **Step 6: Create `client/src/main.tsx`**

```tsx
import React from "react";
import ReactDOM from "react-dom/client";

import App from "./App";
import "./styles.css";

ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>,
);
```

- [ ] **Step 7: Create a placeholder `client/src/App.tsx`** (filled in by Task 16)

```tsx
export default function App() {
  return <div>Loading…</div>;
}
```

- [ ] **Step 8: Create `client/src/styles.css`** (filled in by Task 17)

```css
/* Filled in by Task 17 */
```

- [ ] **Step 9: Install and verify**

Run: `cd client && npm install`
Expected: dependencies install without error.

Run: `cd client && npx tsc -b --noEmit`
Expected: no type errors.

- [ ] **Step 10: Commit**

```bash
git add client/package.json client/package-lock.json client/tsconfig.json \
        client/vite.config.ts client/index.html client/src/main.tsx \
        client/src/App.tsx client/src/styles.css client/src/test-setup.ts
git commit -m "feat(client): scaffold vite + react + ts project"
```

---

## Task 14: Client types and API layer

**Files:**
- Create: `client/src/types.ts`
- Create: `client/src/api.ts`

- [ ] **Step 1: Create `client/src/types.ts`**

```ts
export interface Service {
  service_id: string;
  scheduled: string;
  expected: string;
  delay_minutes: number;
  destination_name: string;
  destination_crs: string;
  platform: string | null;
  is_cancelled: boolean;
  cancel_reason: string | null;
  journey_minutes: number | null;
  calling_points_count: number | null;
}

export interface DestinationConfig {
  crs: string;
  name: string;
}

export interface AppConfig {
  origin: DestinationConfig;
  destinations: DestinationConfig[];
}
```

- [ ] **Step 2: Create `client/src/api.ts`**

```ts
import type { AppConfig, Service } from "./types";

export async function fetchConfig(signal?: AbortSignal): Promise<AppConfig> {
  const res = await fetch("/api/config", { signal });
  if (!res.ok) throw new Error(`config: HTTP ${res.status}`);
  return res.json();
}

export async function fetchDepartures(
  crs: string,
  signal?: AbortSignal,
): Promise<Service[]> {
  const res = await fetch(`/api/departures/${crs}`, { signal });
  if (!res.ok) throw new Error(`departures(${crs}): HTTP ${res.status}`);
  return res.json();
}
```

- [ ] **Step 3: Verify types compile**

Run: `cd client && npx tsc -b --noEmit`
Expected: no type errors.

- [ ] **Step 4: Commit**

```bash
git add client/src/types.ts client/src/api.ts
git commit -m "feat(client): typed API layer for server endpoints"
```

---

## Task 15: ServiceRow component (TDD)

**Files:**
- Create: `client/src/components/ServiceRow.tsx`
- Create: `client/src/components/ServiceRow.test.tsx`

- [ ] **Step 1: Write the failing test**

`client/src/components/ServiceRow.test.tsx`:
```tsx
import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import type { Service } from "../types";
import { ServiceRow } from "./ServiceRow";

const base: Service = {
  service_id: "W1",
  scheduled: "09:14",
  expected: "09:14",
  delay_minutes: 0,
  destination_name: "Cambridge",
  destination_crs: "CBG",
  platform: "3",
  is_cancelled: false,
  cancel_reason: null,
  journey_minutes: 38,
  calling_points_count: 6,
};

describe("ServiceRow", () => {
  it("shows scheduled time and 'On time' status when not delayed", () => {
    render(<ServiceRow service={base} />);

    expect(screen.getByText("09:14")).toBeInTheDocument();
    expect(screen.getByText(/on time/i)).toBeInTheDocument();
  });

  it("shows '+N min' delay when delayed", () => {
    render(<ServiceRow service={{ ...base, expected: "09:17", delay_minutes: 3 }} />);

    expect(screen.getByText("+3 min")).toBeInTheDocument();
  });

  it("shows journey time and stop count", () => {
    render(<ServiceRow service={base} />);

    expect(screen.getByText(/38 min/)).toBeInTheDocument();
    expect(screen.getByText(/6 stops/)).toBeInTheDocument();
  });

  it("renders platform when present", () => {
    render(<ServiceRow service={base} />);

    expect(screen.getByText(/plat 3/i)).toBeInTheDocument();
  });

  it("shows 'Cancelled' and cancel reason when cancelled", () => {
    render(
      <ServiceRow
        service={{
          ...base,
          is_cancelled: true,
          cancel_reason: "Signalling failure",
        }}
      />,
    );

    expect(screen.getByText(/cancelled/i)).toBeInTheDocument();
    expect(screen.getByText(/signalling failure/i)).toBeInTheDocument();
  });
});
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd client && npm test`
Expected: FAIL — `ServiceRow` does not exist.

- [ ] **Step 3: Implement `client/src/components/ServiceRow.tsx`**

```tsx
import type { Service } from "../types";

interface Props {
  service: Service;
}

function statusLabel(service: Service): { text: string; tone: string } {
  if (service.is_cancelled) return { text: "Cancelled", tone: "cancelled" };
  if (service.delay_minutes === 0) return { text: "On time", tone: "on-time" };
  if (service.delay_minutes < 0) {
    return { text: `${service.delay_minutes} min`, tone: "early" };
  }
  if (service.delay_minutes <= 5) {
    return { text: `+${service.delay_minutes} min`, tone: "delayed-minor" };
  }
  return { text: `+${service.delay_minutes} min`, tone: "delayed-major" };
}

export function ServiceRow({ service }: Props) {
  const status = statusLabel(service);
  const journey = service.journey_minutes;
  const stops = service.calling_points_count;

  return (
    <div className={`service-row ${service.is_cancelled ? "cancelled" : ""}`}>
      <div className="row-main">
        <span className="scheduled">{service.scheduled}</span>
        <span className={`status status-${status.tone}`}>{status.text}</span>
        <span className="destination">{service.destination_name}</span>
        {service.platform && (
          <span className="platform">Plat {service.platform}</span>
        )}
      </div>
      <div className="row-sub">
        {journey != null && <span>{journey} min</span>}
        {journey != null && stops != null && <span> · </span>}
        {stops != null && <span>{stops} stops</span>}
        {service.is_cancelled && service.cancel_reason && (
          <span className="cancel-reason"> · {service.cancel_reason}</span>
        )}
      </div>
    </div>
  );
}
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd client && npm test`
Expected: 5 tests pass.

- [ ] **Step 5: Commit**

```bash
git add client/src/components/ServiceRow.tsx client/src/components/ServiceRow.test.tsx
git commit -m "feat(client): ServiceRow with status, journey, platform, cancellations"
```

---

## Task 16: DestinationColumn and App composition

**Files:**
- Create: `client/src/components/DestinationColumn.tsx`
- Modify: `client/src/App.tsx`

For this task we wire UI to the API without a dedicated unit test — coverage
is provided by the manual smoke step at the end (and by the server tests
guaranteeing the API contract).

- [ ] **Step 1: Create `client/src/components/DestinationColumn.tsx`**

```tsx
import { useEffect, useState } from "react";

import { fetchDepartures } from "../api";
import type { DestinationConfig, Service } from "../types";
import { ServiceRow } from "./ServiceRow";

interface Props {
  destination: DestinationConfig;
  refreshMs?: number;
}

export function DestinationColumn({ destination, refreshMs = 60_000 }: Props) {
  const [services, setServices] = useState<Service[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [lastUpdated, setLastUpdated] = useState<Date | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    let cancelled = false;

    const load = async () => {
      try {
        const data = await fetchDepartures(destination.crs, controller.signal);
        if (cancelled) return;
        setServices(data);
        setError(null);
        setLastUpdated(new Date());
      } catch (e: unknown) {
        if (cancelled) return;
        if (e instanceof DOMException && e.name === "AbortError") return;
        setError(e instanceof Error ? e.message : String(e));
      }
    };

    load();
    const id = window.setInterval(load, refreshMs);

    return () => {
      cancelled = true;
      controller.abort();
      window.clearInterval(id);
    };
  }, [destination.crs, refreshMs]);

  return (
    <section className="column">
      <header className="column-header">
        <h2>{destination.name}</h2>
        {lastUpdated && (
          <span className="last-updated">
            Updated {lastUpdated.toLocaleTimeString()}
          </span>
        )}
      </header>
      {error && <div className="error">Unavailable — {error}</div>}
      <div className={error ? "stale" : ""}>
        {services.length === 0 && !error && <div>No services.</div>}
        {services.map((s) => (
          <ServiceRow key={s.service_id} service={s} />
        ))}
      </div>
    </section>
  );
}
```

- [ ] **Step 2: Replace `client/src/App.tsx`**

```tsx
import { useEffect, useState } from "react";

import { fetchConfig } from "./api";
import { DestinationColumn } from "./components/DestinationColumn";
import type { AppConfig } from "./types";

export default function App() {
  const [config, setConfig] = useState<AppConfig | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    fetchConfig(controller.signal)
      .then(setConfig)
      .catch((e: unknown) => {
        if (e instanceof DOMException && e.name === "AbortError") return;
        setError(e instanceof Error ? e.message : String(e));
      });
    return () => controller.abort();
  }, []);

  if (error) return <div className="fatal">Failed to load config: {error}</div>;
  if (!config) return <div>Loading…</div>;

  return (
    <main className="board">
      <h1>
        Departures from {config.origin.name}
      </h1>
      <div className="columns">
        {config.destinations.map((d) => (
          <DestinationColumn key={d.crs} destination={d} />
        ))}
      </div>
    </main>
  );
}
```

- [ ] **Step 3: Verify it compiles and tests still pass**

Run: `cd client && npx tsc -b --noEmit && npm test`
Expected: no type errors; ServiceRow tests still pass.

- [ ] **Step 4: Commit**

```bash
git add client/src/App.tsx client/src/components/DestinationColumn.tsx
git commit -m "feat(client): DestinationColumn polling and App composition"
```

---

## Task 17: Styles

**Files:**
- Modify: `client/src/styles.css`

- [ ] **Step 1: Replace `client/src/styles.css`**

```css
:root {
  font-family: system-ui, -apple-system, "Segoe UI", Roboto, sans-serif;
  color: #1a1a1a;
  background: #f6f7f9;
  --on-time: #1f7a3a;
  --delayed-minor: #b97000;
  --delayed-major: #c0392b;
  --cancelled: #c0392b;
  --muted: #6b7280;
}

body {
  margin: 0;
}

.board {
  max-width: 1200px;
  margin: 0 auto;
  padding: 24px;
}

.board h1 {
  font-size: 1.4rem;
  margin: 0 0 16px;
}

.columns {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(280px, 1fr));
  gap: 16px;
}

.column {
  background: white;
  border-radius: 8px;
  padding: 16px;
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.05);
}

.column-header {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  margin-bottom: 12px;
}

.column-header h2 {
  font-size: 1.1rem;
  margin: 0;
}

.last-updated {
  font-size: 0.75rem;
  color: var(--muted);
}

.service-row {
  padding: 8px 0;
  border-bottom: 1px solid #eef0f3;
}

.service-row:last-child {
  border-bottom: 0;
}

.row-main {
  display: flex;
  align-items: baseline;
  gap: 12px;
  font-variant-numeric: tabular-nums;
}

.scheduled {
  font-weight: 600;
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
}

.status {
  font-size: 0.85rem;
  font-weight: 600;
}

.status-on-time { color: var(--on-time); }
.status-delayed-minor { color: var(--delayed-minor); }
.status-delayed-major { color: var(--delayed-major); }
.status-cancelled { color: var(--cancelled); }
.status-early { color: var(--on-time); }

.destination {
  flex: 1;
}

.platform {
  font-size: 0.85rem;
  color: var(--muted);
}

.row-sub {
  font-size: 0.8rem;
  color: var(--muted);
  margin-top: 2px;
}

.cancelled .scheduled {
  text-decoration: line-through;
}

.error {
  background: #fff4ed;
  color: #b04500;
  padding: 8px 12px;
  border-radius: 6px;
  font-size: 0.85rem;
  margin-bottom: 8px;
}

.stale {
  opacity: 0.55;
}

.fatal {
  padding: 24px;
  color: var(--cancelled);
}
```

- [ ] **Step 2: Manually smoke-test**

In one terminal: `cd server && uv run uvicorn --factory app.main:create_app --reload`
In another: `cd client && npm run dev`
Open `http://localhost:5173`.
Expected: columns render, populated with live RTT data, refresh every 60s.

- [ ] **Step 3: Commit**

```bash
git add client/src/styles.css
git commit -m "feat(client): styles for board, columns, and service rows"
```

---

## Task 18: Client Dockerfile and nginx config

**Files:**
- Create: `client/Dockerfile`
- Create: `client/nginx.conf`
- Create: `client/.dockerignore`

- [ ] **Step 1: Create `client/.dockerignore`**

```
node_modules
dist
```

- [ ] **Step 2: Create `client/nginx.conf`**

```nginx
server {
    listen 80;
    server_name _;

    root /usr/share/nginx/html;
    index index.html;

    # SPA fallback
    location / {
        try_files $uri $uri/ /index.html;
    }

    # Reverse-proxy API to the server container
    location /api/ {
        proxy_pass http://server:8000/api/;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

- [ ] **Step 3: Create `client/Dockerfile`**

```dockerfile
# Stage 1: build
FROM node:20-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npm run build

# Stage 2: serve
FROM nginx:alpine
COPY --from=build /app/dist /usr/share/nginx/html
COPY nginx.conf /etc/nginx/conf.d/default.conf
EXPOSE 80
```

- [ ] **Step 4: Verify the image builds**

Run: `docker build -t train-times-client ./client`
Expected: image builds without error.

- [ ] **Step 5: Commit**

```bash
git add client/Dockerfile client/.dockerignore client/nginx.conf
git commit -m "feat(client): production Dockerfile with nginx reverse-proxy"
```

---

## Task 19: docker-compose

**Files:**
- Create: `docker-compose.yml`

- [ ] **Step 1: Create `docker-compose.yml`**

```yaml
services:
  server:
    build: ./server
    env_file: .env
    expose:
      - "8000"
    restart: unless-stopped

  client:
    build: ./client
    ports:
      - "8080:80"
    depends_on:
      - server
    restart: unless-stopped
```

- [ ] **Step 2: Verify the stack starts**

Ensure `.env` exists with valid RTT credentials.
Run: `docker compose up --build -d`
Run: `curl http://localhost:8080/api/health`
Expected: `{"status":"ok"}`
Open `http://localhost:8080` in a browser.
Expected: the board renders.
Run: `docker compose down`

- [ ] **Step 3: Commit**

```bash
git add docker-compose.yml
git commit -m "feat: docker-compose for server + nginx-fronted client"
```

---

## Task 20: Final verification

- [ ] **Step 1: Run the full server test suite**

Run: `cd server && uv run pytest -v`
Expected: all tests pass.

- [ ] **Step 2: Run the client test suite**

Run: `cd client && npm test`
Expected: all tests pass.

- [ ] **Step 3: Run the client typecheck**

Run: `cd client && npx tsc -b --noEmit`
Expected: no errors.

- [ ] **Step 4: End-to-end smoke against real RTT API**

With valid `.env`:
Run: `docker compose up --build`
Visit `http://localhost:8080`.
Verify:
- One column per configured destination, with station names.
- Each column shows up to 5 services with scheduled time and delay badge.
- Journey time and stop count visible.
- Wait ~60s and confirm columns refresh (look for the "Updated HH:MM:SS" timestamp changing).
- Stop the server container (`docker compose stop server`) and confirm columns show "Unavailable" while keeping the previous data greyed out.

- [ ] **Step 5: Tag the release**

```bash
git tag v0.1.0
```
