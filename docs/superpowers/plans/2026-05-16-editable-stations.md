# Editable Stations Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Let the user change the origin station and destination list in the UI. Choices persist in localStorage; defaults come from the server's `/api/config`. A subtle Reset link appears next to the origin when an override is active.

**Architecture:** Server gains an optional `?origin=` query parameter on the departures route and drops the destination-CRS allowlist. Client bundles a UK National Rail station list as JSON, adds a `useUserConfig` hook that owns `{origin, destinations}` with localStorage persistence, and adds a `StationPicker` typeahead used in the header and in a `+ Add destination` affordance. Existing `ServiceRow` and the API/data flow are unchanged otherwise.

**Tech Stack:** Python (FastAPI), React 18 + TypeScript, Vite, Vitest, @testing-library/react.

**Spec:** `docs/superpowers/specs/2026-05-16-editable-stations-design.md`

**Environment notes:** Bash compound commands (`&&`, `;`, `||`) are NOT allowed. Wrap chained commands inside `sh -c '...'` or use a helper script. Node is bootstrapped at `/tmp/claude-501/node-env/bin` — prepend to `PATH`.

---

## Task 1: Server — accept `?origin=` query param and drop the CRS allowlist

**Files:**
- Modify: `server/app/main.py` (the `departures` route)
- Modify: `server/tests/test_app.py`

The route currently uses `settings.origin_crs` as the origin and rejects
any `crs` not in `settings.destination_crs`. After this task:
- `origin` is read from a query parameter, defaulting to
  `settings.origin_crs`.
- Both `crs` (path) and `origin` (query) are upper-cased.
- The destination-CRS allowlist is removed; any CRS is forwarded to RTT.

- [ ] **Step 1: Update the failing test for the new query param**

Open `server/tests/test_app.py`. **Replace** the existing
`test_departures_returns_service_list` body and add two new tests so the
section reads:

```python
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


def test_departures_uses_origin_query_param(settings, fixture_text):
    rtt = StubRttClient(
        search_resp=json.loads(fixture_text("rtt_search_let_cbg.json")),
        service_resp=json.loads(fixture_text("rtt_service_detail_let_cbg.json")),
    )
    captured: dict[str, str] = {}

    original_search = rtt.search

    async def capture_search(origin, destination):
        captured["origin"] = origin
        captured["destination"] = destination
        return await original_search(origin, destination)

    rtt.search = capture_search  # type: ignore[assignment]
    client = make_client(settings, rtt)

    response = client.get("/api/departures/CBG?origin=stv")

    assert response.status_code == 200
    assert captured == {"origin": "STV", "destination": "CBG"}


def test_departures_accepts_non_default_crs(settings, fixture_text):
    """The destination-CRS allowlist has been removed."""
    rtt = StubRttClient(
        search_resp=json.loads(fixture_text("rtt_search_let_cbg.json")),
        service_resp=json.loads(fixture_text("rtt_service_detail_let_cbg.json")),
    )
    client = make_client(settings, rtt)

    response = client.get("/api/departures/ZZZ")

    assert response.status_code == 200
```

**Remove** the old `test_departures_unknown_crs_returns_404` test entirely.

- [ ] **Step 2: Run the tests to verify they fail**

Run: `cd server && uv run pytest tests/test_app.py -v`
Expected: the two new tests fail (origin not honoured / 404 still returned).

- [ ] **Step 3: Update the `departures` route in `server/app/main.py`**

Replace the existing `departures` function with:

```python
@app.get("/api/departures/{crs}", response_model=list[Service])
async def departures(
    crs: str,
    origin: str | None = None,
    limit: int = settings.departures_limit,
):
    crs = crs.upper()
    origin_crs = (origin or settings.origin_crs).upper()

    try:
        services = await departures_service.departures(
            origin_crs, crs, limit=limit
        )
    except RttUnavailable as exc:
        raise HTTPException(
            status_code=502,
            detail={"error": "rtt_unavailable", "detail": str(exc)},
        ) from exc

    if services and crs not in station_names:
        station_names[crs] = services[0].destination_name

    return services
```

Note the changes: new `origin` query param, no more allowlist check, upper-cased before forwarding.

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd server && uv run pytest tests/test_app.py -v`
Expected: 6 passed (health, config, returns_service_list, uses_origin_query_param, accepts_non_default_crs, 502_on_rtt_failure).

- [ ] **Step 5: Run full server suite**

Run: `cd server && uv run pytest -v`
Expected: 31 passed (30 previous − 1 removed unknown-crs test + 2 new tests).

- [ ] **Step 6: Commit**

```sh
git add server/app/main.py server/tests/test_app.py
git -c commit.gpgsign=false commit -m "feat(server): accept origin query param and drop destination allowlist"
```

---

## Task 2: Bundle UK station list

**Files:**
- Create: `client/src/data/stations.json`
- Create: `client/src/stations.ts`
- Create: `client/src/stations.test.ts`

The full UK National Rail CRS list is ~2,500 entries. Source from a
public dataset. Two suggested sources, in priority order:

1. `https://raw.githubusercontent.com/davwheat/uk-railway-stations/main/stations.json` — JSON list of UK stations with CRS, name, and lat/lon.
2. `https://wiki.openraildata.com/index.php?title=CRS` — wiki table (would need parsing).

If both fail or are inaccessible from your environment, use the starter
list below (≈40 popular UK stations) as a fallback. Note in the commit
message that the list is a starter set and can be expanded later.

- [ ] **Step 1: Fetch and convert the station list**

Try option 1 first. If the JSON has fields like
`{ crsCode, stationName, ... }`, transform to the simpler
`{ crs, name }` shape with one entry per station. Sort by `crs`.

If options 1 and 2 are inaccessible, use this fallback list and write
it directly to `client/src/data/stations.json`:

```json
[
  {"crs": "ABD", "name": "Aberdeen"},
  {"crs": "BHM", "name": "Birmingham New Street"},
  {"crs": "BMH", "name": "Bournemouth"},
  {"crs": "BRI", "name": "Bristol Temple Meads"},
  {"crs": "BTN", "name": "Brighton"},
  {"crs": "CBG", "name": "Cambridge"},
  {"crs": "CDF", "name": "Cardiff Central"},
  {"crs": "CHM", "name": "Chelmsford"},
  {"crs": "CHX", "name": "London Charing Cross"},
  {"crs": "CRE", "name": "Crewe"},
  {"crs": "DBY", "name": "Derby"},
  {"crs": "EDB", "name": "Edinburgh"},
  {"crs": "EUS", "name": "London Euston"},
  {"crs": "EXD", "name": "Exeter St Davids"},
  {"crs": "FPK", "name": "Finsbury Park"},
  {"crs": "GLC", "name": "Glasgow Central"},
  {"crs": "HHE", "name": "Haywards Heath"},
  {"crs": "IPS", "name": "Ipswich"},
  {"crs": "KGX", "name": "London Kings Cross"},
  {"crs": "LBG", "name": "London Bridge"},
  {"crs": "LDS", "name": "Leeds"},
  {"crs": "LET", "name": "Letchworth Garden City"},
  {"crs": "LIV", "name": "Liverpool Lime Street"},
  {"crs": "LST", "name": "London Liverpool Street"},
  {"crs": "MAN", "name": "Manchester Piccadilly"},
  {"crs": "MYB", "name": "London Marylebone"},
  {"crs": "NCL", "name": "Newcastle"},
  {"crs": "NRW", "name": "Norwich"},
  {"crs": "NWX", "name": "New Cross"},
  {"crs": "OXF", "name": "Oxford"},
  {"crs": "PAD", "name": "London Paddington"},
  {"crs": "PNZ", "name": "Penzance"},
  {"crs": "RDG", "name": "Reading"},
  {"crs": "SHF", "name": "Sheffield"},
  {"crs": "SOU", "name": "Southampton Central"},
  {"crs": "STP", "name": "London St Pancras International"},
  {"crs": "STV", "name": "Stevenage"},
  {"crs": "VIC", "name": "London Victoria"},
  {"crs": "WAT", "name": "London Waterloo"},
  {"crs": "YRK", "name": "York"}
]
```

Whatever path you take, the final file must:
- Be valid JSON, array of `{crs: string, name: string}` objects.
- Have `LET`, `CBG`, `KGX`, `STP` entries at minimum (the defaults).
- Be sorted by `crs` ascending.

- [ ] **Step 2: Write the failing test**

Create `client/src/stations.test.ts`:

```ts
import { describe, expect, it } from "vitest";

import { findByCrs, search, STATIONS } from "./stations";

describe("stations", () => {
  it("loads at least the defaults", () => {
    expect(STATIONS.length).toBeGreaterThan(0);
    expect(findByCrs("LET")?.name).toMatch(/Letchworth/);
    expect(findByCrs("CBG")?.name).toMatch(/Cambridge/);
  });

  it("findByCrs is case-insensitive", () => {
    expect(findByCrs("let")?.crs).toBe("LET");
  });

  it("findByCrs returns undefined for unknown", () => {
    expect(findByCrs("ZZZ")).toBeUndefined();
  });

  it("search matches by CRS prefix", () => {
    const results = search("let");
    expect(results.some((s) => s.crs === "LET")).toBe(true);
  });

  it("search matches by name substring", () => {
    const results = search("kings cross");
    expect(results.some((s) => s.crs === "KGX")).toBe(true);
  });

  it("search limits results", () => {
    const results = search("a", 5);
    expect(results.length).toBeLessThanOrEqual(5);
  });

  it("search returns empty for empty query", () => {
    expect(search("")).toEqual([]);
  });
});
```

- [ ] **Step 3: Run tests to verify they fail**

```sh
PATH="/tmp/claude-501/node-env/bin:$PATH" sh -c 'cd /Users/piers/Documents/Playground/Python/tetris/client && npm test'
```
Expected: stations.test.ts fails — `./stations` not found.

- [ ] **Step 4: Implement `client/src/stations.ts`**

```ts
import raw from "./data/stations.json";

export interface Station {
  crs: string;
  name: string;
}

export const STATIONS: Station[] = raw as Station[];

const BY_CRS: Map<string, Station> = new Map(
  STATIONS.map((s) => [s.crs.toUpperCase(), s]),
);

export function findByCrs(crs: string): Station | undefined {
  return BY_CRS.get(crs.toUpperCase());
}

export function search(query: string, limit = 20): Station[] {
  const q = query.trim().toLowerCase();
  if (q === "") return [];

  const exact: Station[] = [];
  const crsPrefix: Station[] = [];
  const nameMatch: Station[] = [];

  for (const station of STATIONS) {
    const crsLower = station.crs.toLowerCase();
    const nameLower = station.name.toLowerCase();
    if (crsLower === q) exact.push(station);
    else if (crsLower.startsWith(q)) crsPrefix.push(station);
    else if (nameLower.includes(q)) nameMatch.push(station);
  }

  return [...exact, ...crsPrefix, ...nameMatch].slice(0, limit);
}
```

- [ ] **Step 5: Run tests to verify they pass**

```sh
PATH="/tmp/claude-501/node-env/bin:$PATH" sh -c 'cd /Users/piers/Documents/Playground/Python/tetris/client && npm test'
```
Expected: stations + ServiceRow tests all pass (12 tests).

- [ ] **Step 6: Commit**

```sh
git add client/src/data/stations.json client/src/stations.ts client/src/stations.test.ts
git -c commit.gpgsign=false commit -m "feat(client): bundle UK station list with lookup helpers"
```

---

## Task 3: `useUserConfig` hook

**Files:**
- Create: `client/src/hooks/useUserConfig.ts`
- Create: `client/src/hooks/useUserConfig.test.ts`

Owns the user's `{origin, destinations}` and persistence to
`localStorage["train-times-config-v1"]`. Takes `defaults: UserConfig` as
argument; callers ensure defaults are loaded before mounting.

- [ ] **Step 1: Write the failing tests**

`client/src/hooks/useUserConfig.test.ts`:

```ts
import { act, renderHook } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it } from "vitest";

import { useUserConfig } from "./useUserConfig";

const DEFAULTS = {
  origin: "LET",
  destinations: ["CBG", "KGX", "STP"],
};

const STORAGE_KEY = "train-times-config-v1";

describe("useUserConfig", () => {
  beforeEach(() => {
    localStorage.clear();
  });

  afterEach(() => {
    localStorage.clear();
  });

  it("returns defaults when localStorage is empty", () => {
    const { result } = renderHook(() => useUserConfig(DEFAULTS));

    expect(result.current.config).toEqual(DEFAULTS);
    expect(result.current.isOverridden).toBe(false);
  });

  it("loads override from localStorage", () => {
    localStorage.setItem(
      STORAGE_KEY,
      JSON.stringify({ origin: "STV", destinations: ["CBG"] }),
    );

    const { result } = renderHook(() => useUserConfig(DEFAULTS));

    expect(result.current.config).toEqual({
      origin: "STV",
      destinations: ["CBG"],
    });
    expect(result.current.isOverridden).toBe(true);
  });

  it("setOrigin updates state and persists", () => {
    const { result } = renderHook(() => useUserConfig(DEFAULTS));

    act(() => result.current.setOrigin("STV"));

    expect(result.current.config.origin).toBe("STV");
    expect(result.current.isOverridden).toBe(true);
    expect(JSON.parse(localStorage.getItem(STORAGE_KEY)!)).toEqual({
      origin: "STV",
      destinations: DEFAULTS.destinations,
    });
  });

  it("addDestination appends and persists", () => {
    const { result } = renderHook(() => useUserConfig(DEFAULTS));

    act(() => result.current.addDestination("PAD"));

    expect(result.current.config.destinations).toEqual([
      "CBG",
      "KGX",
      "STP",
      "PAD",
    ]);
    expect(result.current.isOverridden).toBe(true);
  });

  it("addDestination does not duplicate", () => {
    const { result } = renderHook(() => useUserConfig(DEFAULTS));

    act(() => result.current.addDestination("CBG"));

    expect(result.current.config.destinations).toEqual(["CBG", "KGX", "STP"]);
  });

  it("removeDestination removes and persists", () => {
    const { result } = renderHook(() => useUserConfig(DEFAULTS));

    act(() => result.current.removeDestination("KGX"));

    expect(result.current.config.destinations).toEqual(["CBG", "STP"]);
    expect(result.current.isOverridden).toBe(true);
  });

  it("reset clears localStorage and returns to defaults", () => {
    localStorage.setItem(
      STORAGE_KEY,
      JSON.stringify({ origin: "STV", destinations: ["CBG"] }),
    );
    const { result } = renderHook(() => useUserConfig(DEFAULTS));

    act(() => result.current.reset());

    expect(result.current.config).toEqual(DEFAULTS);
    expect(result.current.isOverridden).toBe(false);
    expect(localStorage.getItem(STORAGE_KEY)).toBeNull();
  });

  it("falls back to defaults when localStorage is corrupt", () => {
    localStorage.setItem(STORAGE_KEY, "not json");

    const { result } = renderHook(() => useUserConfig(DEFAULTS));

    expect(result.current.config).toEqual(DEFAULTS);
    expect(result.current.isOverridden).toBe(false);
  });
});
```

- [ ] **Step 2: Run tests to verify they fail**

```sh
PATH="/tmp/claude-501/node-env/bin:$PATH" sh -c 'cd /Users/piers/Documents/Playground/Python/tetris/client && npm test'
```
Expected: useUserConfig.test.ts fails — module not found.

- [ ] **Step 3: Implement `client/src/hooks/useUserConfig.ts`**

```ts
import { useCallback, useState } from "react";

const STORAGE_KEY = "train-times-config-v1";

export interface UserConfig {
  origin: string;
  destinations: string[];
}

export interface UseUserConfigResult {
  config: UserConfig;
  defaults: UserConfig;
  isOverridden: boolean;
  setOrigin: (crs: string) => void;
  addDestination: (crs: string) => void;
  removeDestination: (crs: string) => void;
  reset: () => void;
}

interface StoredState {
  config: UserConfig;
  overridden: true;
}

function loadFromStorage(): UserConfig | null {
  const raw = localStorage.getItem(STORAGE_KEY);
  if (raw === null) return null;
  try {
    const parsed = JSON.parse(raw) as UserConfig;
    if (
      typeof parsed?.origin === "string" &&
      Array.isArray(parsed?.destinations) &&
      parsed.destinations.every((d) => typeof d === "string")
    ) {
      return parsed;
    }
  } catch (e) {
    console.warn("useUserConfig: localStorage parse failed", e);
  }
  return null;
}

function writeToStorage(config: UserConfig): void {
  localStorage.setItem(STORAGE_KEY, JSON.stringify(config));
}

export function useUserConfig(defaults: UserConfig): UseUserConfigResult {
  const [state, setState] = useState<StoredState | null>(() => {
    const stored = loadFromStorage();
    return stored ? { config: stored, overridden: true } : null;
  });

  const config = state?.config ?? defaults;
  const isOverridden = state !== null;

  const update = useCallback((next: UserConfig) => {
    writeToStorage(next);
    setState({ config: next, overridden: true });
  }, []);

  const setOrigin = useCallback(
    (crs: string) => update({ ...config, origin: crs.toUpperCase() }),
    [config, update],
  );

  const addDestination = useCallback(
    (crs: string) => {
      const upper = crs.toUpperCase();
      if (config.destinations.includes(upper)) return;
      update({ ...config, destinations: [...config.destinations, upper] });
    },
    [config, update],
  );

  const removeDestination = useCallback(
    (crs: string) => {
      const upper = crs.toUpperCase();
      update({
        ...config,
        destinations: config.destinations.filter((d) => d !== upper),
      });
    },
    [config, update],
  );

  const reset = useCallback(() => {
    localStorage.removeItem(STORAGE_KEY);
    setState(null);
  }, []);

  return {
    config,
    defaults,
    isOverridden,
    setOrigin,
    addDestination,
    removeDestination,
    reset,
  };
}
```

- [ ] **Step 4: Run tests to verify they pass**

```sh
PATH="/tmp/claude-501/node-env/bin:$PATH" sh -c 'cd /Users/piers/Documents/Playground/Python/tetris/client && npm test'
```
Expected: useUserConfig (8 tests) + stations (7) + ServiceRow (5) — 20 passing.

- [ ] **Step 5: Commit**

```sh
git add client/src/hooks/useUserConfig.ts client/src/hooks/useUserConfig.test.ts
git -c commit.gpgsign=false commit -m "feat(client): useUserConfig hook with localStorage persistence"
```

---

## Task 4: `StationPicker` typeahead component

**Files:**
- Create: `client/src/components/StationPicker.tsx`
- Create: `client/src/components/StationPicker.test.tsx`

A typeahead combobox over `STATIONS`. Renders the station's name when
not actively being typed in. Up/Down/Enter keyboard nav and Escape to
cancel.

- [ ] **Step 1: Write the failing tests**

`client/src/components/StationPicker.test.tsx`:

```tsx
import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { StationPicker } from "./StationPicker";

describe("StationPicker", () => {
  it("shows the current station's name", () => {
    render(
      <StationPicker value="LET" onChange={() => {}} />,
    );

    expect(screen.getByDisplayValue(/Letchworth/)).toBeInTheDocument();
  });

  it("shows the CRS code if value is unknown", () => {
    render(
      <StationPicker value="ZZZ" onChange={() => {}} />,
    );

    expect(screen.getByDisplayValue("ZZZ")).toBeInTheDocument();
  });

  it("typing filters the dropdown", () => {
    render(
      <StationPicker value="LET" onChange={() => {}} />,
    );

    const input = screen.getByRole("combobox");
    fireEvent.focus(input);
    fireEvent.change(input, { target: { value: "cam" } });

    expect(screen.getByText(/Cambridge/)).toBeInTheDocument();
  });

  it("Enter on a result calls onChange with the CRS", () => {
    const onChange = vi.fn();
    render(<StationPicker value="LET" onChange={onChange} />);

    const input = screen.getByRole("combobox");
    fireEvent.focus(input);
    fireEvent.change(input, { target: { value: "cam" } });
    fireEvent.keyDown(input, { key: "Enter" });

    expect(onChange).toHaveBeenCalledWith("CBG");
  });

  it("clicking a result calls onChange with the CRS", () => {
    const onChange = vi.fn();
    render(<StationPicker value="LET" onChange={onChange} />);

    const input = screen.getByRole("combobox");
    fireEvent.focus(input);
    fireEvent.change(input, { target: { value: "kings cross" } });

    fireEvent.click(screen.getByText(/London Kings Cross/));

    expect(onChange).toHaveBeenCalledWith("KGX");
  });

  it("excludeCrs hides those stations from results", () => {
    render(
      <StationPicker
        value="LET"
        onChange={() => {}}
        excludeCrs={["CBG"]}
      />,
    );

    const input = screen.getByRole("combobox");
    fireEvent.focus(input);
    fireEvent.change(input, { target: { value: "cam" } });

    expect(screen.queryByText(/Cambridge \(CBG\)/)).not.toBeInTheDocument();
  });
});
```

- [ ] **Step 2: Run tests to verify they fail**

```sh
PATH="/tmp/claude-501/node-env/bin:$PATH" sh -c 'cd /Users/piers/Documents/Playground/Python/tetris/client && npm test'
```
Expected: StationPicker.test.tsx fails — module not found.

- [ ] **Step 3: Implement `client/src/components/StationPicker.tsx`**

```tsx
import { useEffect, useMemo, useRef, useState } from "react";

import { findByCrs, search, Station } from "../stations";

interface Props {
  value: string;
  onChange: (crs: string) => void;
  placeholder?: string;
  excludeCrs?: string[];
  autoFocus?: boolean;
}

export function StationPicker({
  value,
  onChange,
  placeholder,
  excludeCrs = [],
  autoFocus = false,
}: Props) {
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  const [highlight, setHighlight] = useState(0);
  const containerRef = useRef<HTMLDivElement>(null);

  const display = useMemo(() => {
    const station = findByCrs(value);
    return station ? `${station.name} (${station.crs})` : value;
  }, [value]);

  const excludeSet = useMemo(
    () => new Set(excludeCrs.map((c) => c.toUpperCase())),
    [excludeCrs],
  );

  const results: Station[] = useMemo(() => {
    if (!open) return [];
    const q = query.trim();
    if (q === "") return [];
    return search(q).filter((s) => !excludeSet.has(s.crs));
  }, [open, query, excludeSet]);

  useEffect(() => {
    setHighlight(0);
  }, [query]);

  useEffect(() => {
    if (!open) return;
    const onDocClick = (e: MouseEvent) => {
      if (!containerRef.current?.contains(e.target as Node)) {
        setOpen(false);
        setQuery("");
      }
    };
    document.addEventListener("mousedown", onDocClick);
    return () => document.removeEventListener("mousedown", onDocClick);
  }, [open]);

  const pick = (station: Station) => {
    onChange(station.crs);
    setOpen(false);
    setQuery("");
  };

  const onKeyDown = (e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key === "ArrowDown") {
      e.preventDefault();
      setHighlight((h) => Math.min(h + 1, results.length - 1));
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      setHighlight((h) => Math.max(h - 1, 0));
    } else if (e.key === "Enter" && results[highlight]) {
      e.preventDefault();
      pick(results[highlight]);
    } else if (e.key === "Escape") {
      setOpen(false);
      setQuery("");
    }
  };

  return (
    <div className="station-picker" ref={containerRef}>
      <input
        role="combobox"
        aria-expanded={open && results.length > 0}
        aria-autocomplete="list"
        autoFocus={autoFocus}
        value={open ? query : display}
        placeholder={placeholder}
        onFocus={() => {
          setOpen(true);
          setQuery("");
        }}
        onChange={(e) => {
          setOpen(true);
          setQuery(e.target.value);
        }}
        onKeyDown={onKeyDown}
      />
      {open && results.length > 0 && (
        <ul className="results" role="listbox">
          {results.map((s, i) => (
            <li
              key={s.crs}
              role="option"
              aria-selected={i === highlight}
              className={`result ${i === highlight ? "selected" : ""}`}
              onMouseDown={(e) => {
                e.preventDefault();
                pick(s);
              }}
            >
              {s.name} ({s.crs})
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
```

- [ ] **Step 4: Run tests to verify they pass**

```sh
PATH="/tmp/claude-501/node-env/bin:$PATH" sh -c 'cd /Users/piers/Documents/Playground/Python/tetris/client && npm test'
```
Expected: StationPicker (6) + useUserConfig (8) + stations (7) + ServiceRow (5) — 26 passing.

- [ ] **Step 5: Commit**

```sh
git add client/src/components/StationPicker.tsx client/src/components/StationPicker.test.tsx
git -c commit.gpgsign=false commit -m "feat(client): StationPicker typeahead component"
```

---

## Task 5: `DestinationsRow` component

**Files:**
- Create: `client/src/components/DestinationsRow.tsx`

Chip row with one chip per destination plus a `+ Add destination`
button that toggles to a `StationPicker`. No separate test file — the
glue is exercised by Tasks 7 manual smoke. The chip and button behaviour
is mechanical.

- [ ] **Step 1: Implement `client/src/components/DestinationsRow.tsx`**

```tsx
import { useState } from "react";

import { findByCrs } from "../stations";
import { StationPicker } from "./StationPicker";

interface Props {
  origin: string;
  destinations: string[];
  onAdd: (crs: string) => void;
  onRemove: (crs: string) => void;
}

export function DestinationsRow({
  origin,
  destinations,
  onAdd,
  onRemove,
}: Props) {
  const [adding, setAdding] = useState(false);

  const handleAdd = (crs: string) => {
    onAdd(crs);
    setAdding(false);
  };

  return (
    <div className="chips">
      {destinations.map((crs) => {
        const station = findByCrs(crs);
        const label = station ? `${station.name} (${crs})` : crs;
        return (
          <span key={crs} className="chip">
            <span className="chip-label">{label}</span>
            <button
              type="button"
              className="chip-remove"
              aria-label={`Remove ${label}`}
              onClick={() => onRemove(crs)}
            >
              ×
            </button>
          </span>
        );
      })}
      {adding ? (
        <span className="chip-picker">
          <StationPicker
            value=""
            onChange={handleAdd}
            placeholder="Type to search…"
            excludeCrs={[origin, ...destinations]}
            autoFocus
          />
          <button
            type="button"
            className="chip-cancel"
            onClick={() => setAdding(false)}
          >
            Cancel
          </button>
        </span>
      ) : (
        <button
          type="button"
          className="chip-add"
          onClick={() => setAdding(true)}
        >
          + Add destination
        </button>
      )}
    </div>
  );
}
```

- [ ] **Step 2: Typecheck**

```sh
PATH="/tmp/claude-501/node-env/bin:$PATH" sh -c 'cd /Users/piers/Documents/Playground/Python/tetris/client && npx tsc -b --noEmit'
```
Expected: no errors.

- [ ] **Step 3: Commit**

```sh
git add client/src/components/DestinationsRow.tsx
git -c commit.gpgsign=false commit -m "feat(client): DestinationsRow chips with inline add picker"
```

---

## Task 6: Update `api.ts` and `DestinationColumn`

**Files:**
- Modify: `client/src/api.ts`
- Modify: `client/src/components/DestinationColumn.tsx`

- [ ] **Step 1: Update `client/src/api.ts`**

Replace `fetchDepartures` with this signature:

```ts
import type { AppConfig, Service } from "./types";

export async function fetchConfig(signal?: AbortSignal): Promise<AppConfig> {
  const res = await fetch("/api/config", { signal });
  if (!res.ok) throw new Error(`config: HTTP ${res.status}`);
  return res.json();
}

export async function fetchDepartures(
  origin: string,
  crs: string,
  signal?: AbortSignal,
): Promise<Service[]> {
  const params = new URLSearchParams({ origin });
  const res = await fetch(`/api/departures/${crs}?${params}`, { signal });
  if (!res.ok) throw new Error(`departures(${crs}): HTTP ${res.status}`);
  return res.json();
}
```

- [ ] **Step 2: Update `client/src/components/DestinationColumn.tsx`**

```tsx
import { useEffect, useState } from "react";

import { fetchDepartures } from "../api";
import type { DestinationConfig, Service } from "../types";
import { ServiceRow } from "./ServiceRow";

interface Props {
  origin: string;
  destination: DestinationConfig;
  refreshMs?: number;
}

export function DestinationColumn({
  origin,
  destination,
  refreshMs = 60_000,
}: Props) {
  const [services, setServices] = useState<Service[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [lastUpdated, setLastUpdated] = useState<Date | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    let cancelled = false;

    const load = async () => {
      try {
        const data = await fetchDepartures(
          origin,
          destination.crs,
          controller.signal,
        );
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
  }, [origin, destination.crs, refreshMs]);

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

- [ ] **Step 3: Typecheck**

```sh
PATH="/tmp/claude-501/node-env/bin:$PATH" sh -c 'cd /Users/piers/Documents/Playground/Python/tetris/client && npx tsc -b --noEmit'
```
Expected: no errors.

- [ ] **Step 4: Commit**

```sh
git add client/src/api.ts client/src/components/DestinationColumn.tsx
git -c commit.gpgsign=false commit -m "feat(client): plumb origin through API call and column"
```

---

## Task 7: Rewrite `App.tsx`

**Files:**
- Modify: `client/src/App.tsx`

Compose the header + DestinationsRow + columns using `useUserConfig`.

- [ ] **Step 1: Replace `client/src/App.tsx`**

```tsx
import { useEffect, useState } from "react";

import { fetchConfig } from "./api";
import { DestinationColumn } from "./components/DestinationColumn";
import { DestinationsRow } from "./components/DestinationsRow";
import { StationPicker } from "./components/StationPicker";
import { useUserConfig } from "./hooks/useUserConfig";
import { findByCrs } from "./stations";
import type { AppConfig } from "./types";

export default function App() {
  const [defaults, setDefaults] = useState<AppConfig | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    fetchConfig(controller.signal)
      .then(setDefaults)
      .catch((e: unknown) => {
        if (e instanceof DOMException && e.name === "AbortError") return;
        setError(e instanceof Error ? e.message : String(e));
      });
    return () => controller.abort();
  }, []);

  if (error) return <div className="fatal">Failed to load config: {error}</div>;
  if (!defaults) return <div>Loading…</div>;

  const defaultsConfig = {
    origin: defaults.origin.crs,
    destinations: defaults.destinations.map((d) => d.crs),
  };

  return <AppInner defaults={defaultsConfig} />;
}

function AppInner({
  defaults,
}: {
  defaults: { origin: string; destinations: string[] };
}) {
  const {
    config,
    isOverridden,
    setOrigin,
    addDestination,
    removeDestination,
    reset,
  } = useUserConfig(defaults);

  const originStation = findByCrs(config.origin);
  const originName = originStation?.name ?? config.origin;

  return (
    <main className="board">
      <header className="board-header">
        <h1>
          Departures from{" "}
          <StationPicker value={config.origin} onChange={setOrigin} />
        </h1>
        {isOverridden && (
          <button type="button" className="reset-link" onClick={reset}>
            Reset
          </button>
        )}
      </header>
      <DestinationsRow
        origin={config.origin}
        destinations={config.destinations}
        onAdd={addDestination}
        onRemove={removeDestination}
      />
      {config.destinations.length === 0 ? (
        <p className="empty">Add a destination above to see departures.</p>
      ) : (
        <div className="columns">
          {config.destinations.map((crs) => {
            const station = findByCrs(crs);
            return (
              <DestinationColumn
                key={crs}
                origin={config.origin}
                destination={{ crs, name: station?.name ?? crs }}
              />
            );
          })}
        </div>
      )}
      {!originStation && (
        <p className="empty">Origin {config.origin} — name unknown.</p>
      )}
    </main>
  );
}
```

- [ ] **Step 2: Typecheck and run tests**

```sh
PATH="/tmp/claude-501/node-env/bin:$PATH" sh -c 'cd /Users/piers/Documents/Playground/Python/tetris/client && npx tsc -b --noEmit'
PATH="/tmp/claude-501/node-env/bin:$PATH" sh -c 'cd /Users/piers/Documents/Playground/Python/tetris/client && npm test'
```
Expected: no type errors; 26 tests still passing.

- [ ] **Step 3: Commit**

```sh
git add client/src/App.tsx
git -c commit.gpgsign=false commit -m "feat(client): wire useUserConfig into App with editable origin"
```

---

## Task 8: Extend `styles.css`

**Files:**
- Modify: `client/src/styles.css`

Append styles for the new UI elements. Do not remove or change existing
rules.

- [ ] **Step 1: Append to `client/src/styles.css`**

```css
.board-header {
  display: flex;
  align-items: baseline;
  gap: 12px;
  margin-bottom: 16px;
}

.board-header h1 {
  margin: 0;
  display: flex;
  align-items: baseline;
  gap: 8px;
  flex-wrap: wrap;
}

.reset-link {
  background: none;
  border: 0;
  padding: 0;
  font-size: 0.85rem;
  color: var(--muted);
  cursor: pointer;
  text-decoration: underline;
}

.reset-link:hover {
  color: #1a1a1a;
}

.station-picker {
  position: relative;
  display: inline-block;
}

.station-picker input {
  font: inherit;
  font-weight: 600;
  padding: 4px 8px;
  border: 1px solid #d1d5db;
  border-radius: 4px;
  background: white;
  min-width: 220px;
}

.station-picker .results {
  position: absolute;
  top: 100%;
  left: 0;
  z-index: 10;
  margin: 4px 0 0;
  padding: 0;
  list-style: none;
  background: white;
  border: 1px solid #d1d5db;
  border-radius: 4px;
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.08);
  max-height: 280px;
  overflow-y: auto;
  min-width: 280px;
  font-weight: normal;
  font-size: 0.9rem;
}

.station-picker .result {
  padding: 6px 10px;
  cursor: pointer;
}

.station-picker .result.selected,
.station-picker .result:hover {
  background: #f3f4f6;
}

.chips {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 16px;
  align-items: center;
}

.chip {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  background: white;
  border: 1px solid #d1d5db;
  border-radius: 999px;
  padding: 4px 4px 4px 12px;
  font-size: 0.85rem;
}

.chip-label {
  white-space: nowrap;
}

.chip-remove {
  background: none;
  border: 0;
  color: var(--muted);
  font-size: 1rem;
  line-height: 1;
  width: 20px;
  height: 20px;
  border-radius: 50%;
  cursor: pointer;
}

.chip-remove:hover {
  background: #f3f4f6;
  color: #1a1a1a;
}

.chip-add {
  background: none;
  border: 1px dashed #9ca3af;
  border-radius: 999px;
  padding: 4px 12px;
  font-size: 0.85rem;
  color: var(--muted);
  cursor: pointer;
}

.chip-add:hover {
  border-color: #4b5563;
  color: #1a1a1a;
}

.chip-picker {
  display: inline-flex;
  align-items: center;
  gap: 4px;
}

.chip-cancel {
  background: none;
  border: 0;
  color: var(--muted);
  font-size: 0.85rem;
  cursor: pointer;
  padding: 2px 6px;
}

.empty {
  color: var(--muted);
  font-style: italic;
}
```

- [ ] **Step 2: Commit**

```sh
git add client/src/styles.css
git -c commit.gpgsign=false commit -m "feat(client): styles for header, chips, and station picker"
```

---

## Task 9: Final verification

- [ ] **Step 1: Server tests**

```sh
cd /Users/piers/Documents/Playground/Python/tetris/server
uv run pytest -v
```
Expected: 31 passed.

- [ ] **Step 2: Client tests**

```sh
PATH="/tmp/claude-501/node-env/bin:$PATH" sh -c 'cd /Users/piers/Documents/Playground/Python/tetris/client && npm test'
```
Expected: 26 passed (ServiceRow 5 + stations 7 + useUserConfig 8 + StationPicker 6).

- [ ] **Step 3: Client typecheck**

```sh
PATH="/tmp/claude-501/node-env/bin:$PATH" sh -c 'cd /Users/piers/Documents/Playground/Python/tetris/client && npx tsc -b --noEmit'
```
Expected: no errors.

- [ ] **Step 4: Smoke test against running stack**

If docker is available and `.env` has a valid `RTT_API_KEY`:
```sh
docker compose up --build -d
```

Open `http://localhost:8080` and verify:
- Default header reads "Departures from Letchworth Garden City (LET)".
- Default destination chips appear: Cambridge (CBG), London Kings Cross (KGX), London St Pancras International (STP).
- Each destination column populates with live data.
- Click the origin → type "stevenage" → press Enter → header updates to STV, columns re-poll and show services from Stevenage.
- A "Reset" link now appears beside the origin.
- Click a chip's `×` → that column disappears.
- Click `+ Add destination` → type a station → press Enter → a new column appears.
- Reload the page → custom config is restored from localStorage.
- Click Reset → page reverts to .env defaults; Reset link disappears.

If docker is unavailable, run the dev servers locally:
```sh
cd /Users/piers/Documents/Playground/Python/tetris/server
uv run uvicorn --factory app.main:create_app --reload
```
and in another shell:
```sh
PATH="/tmp/claude-501/node-env/bin:$PATH" sh -c 'cd /Users/piers/Documents/Playground/Python/tetris/client && npm run dev'
```
Open `http://localhost:5173` (Vite dev proxies `/api` to `localhost:8000`) and follow the same smoke checklist.
