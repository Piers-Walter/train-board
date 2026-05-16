# Editable Origin & Destinations — Design

Lets the user change the origin station and destination list directly in
the UI. Choices persist in the browser via `localStorage`. Defaults come
from the server's `/api/config` (driven by `.env`). A small `Reset` link
appears next to the origin only when the user's saved config differs
from the defaults.

## Goals

- Inline-editable origin in the header.
- Add/remove destinations from a chip row, with a `+ Add destination`
  picker.
- Autocomplete over the full National Rail station list (CRS + name).
- Persist across page reloads on this browser; sync between tabs is not
  required but should not crash.
- Clear path back to the `.env` defaults via a `Reset` link.

## Non-goals

- Reordering destinations.
- Searching beyond simple substring/prefix match on CRS or name.
- Authenticating users or syncing across devices.

## Server changes

The public `Service` model and `/api/config` are unchanged. One route
changes and one validation is removed.

### `GET /api/departures/{crs}`

Add an optional `origin` query parameter. Default: `settings.origin_crs`.

```
GET /api/departures/CBG?origin=STV&limit=5
```

Remove the destination-CRS allowlist (currently returns 404 if
`crs not in settings.destination_crs`). Any 3-letter CRS is accepted; if
RTT rejects the lookup, the existing `RttUnavailable → 502` path
surfaces the error in the existing "Unavailable" column UI.

CRS values passed to the route are upper-cased server-side before being
forwarded to the RTT client.

### `GET /api/config`

Unchanged. Continues to return the configured defaults — which are now
*defaults the client may override*, not the only allowed values.

### Tests

- `test_departures_returns_service_list_with_explicit_origin` — passing
  `?origin=STV` results in the orchestrator being called with that
  origin.
- `test_departures_unknown_crs_no_longer_404` — the previous
  `test_departures_unknown_crs_returns_404` is replaced. A non-default
  CRS is now accepted; the test asserts the call reaches the orchestrator
  (or the existing 502 path on `RttUnavailable`).

## Client changes

### Bundled station data

`client/src/data/stations.json` — full National Rail CRS+name list,
sourced from a public CRS dataset (e.g. the openrailwaymap or
nationalrail-stations community list). Shape:

```json
[
  {"crs": "ABW", "name": "Abbey Wood"},
  {"crs": "LET", "name": "Letchworth Garden City"},
  ...
]
```

~2,500 entries. Approximately 25–30 KB gzipped. Committed as a static
asset; not regenerated at build time.

`client/src/stations.ts` — typed import + lookup helpers:

```ts
import raw from "./data/stations.json";

export interface Station { crs: string; name: string; }
export const STATIONS: Station[] = raw;
export function findByCrs(crs: string): Station | undefined { ... }
export function search(query: string, limit = 20): Station[] { ... }
```

`search` does case-insensitive matching against both `crs` and `name`,
preferring CRS prefix matches in the ranking.

### `useUserConfig` hook

`client/src/hooks/useUserConfig.ts`. Owns the user's current
`{ origin, destinations }` and persistence. Loaded from
`localStorage["train-times-config-v1"]`; falls back to `/api/config`
defaults. If localStorage JSON is malformed, log a warning and treat
as no override.

```ts
interface UserConfig { origin: string; destinations: string[]; }

interface UseUserConfigResult {
  config: UserConfig;
  defaults: UserConfig;
  isOverridden: boolean;
  setOrigin(crs: string): void;
  addDestination(crs: string): void;
  removeDestination(crs: string): void;
  reset(): void;
}

function useUserConfig(defaults: UserConfig): UseUserConfigResult;
```

The hook takes `defaults` as an argument so the caller (`App.tsx`) can
defer mounting it until `/api/config` resolves. `App.tsx` keeps its
existing "Loading…" gate; once defaults are known, it renders a child
that calls `useUserConfig(defaults)`.

Behaviour:
- Every mutating call updates state AND writes the override to
  localStorage.
- `reset()` removes the localStorage entry and returns to defaults.
- `isOverridden` is true iff localStorage has any value (even if it
  happens to equal the defaults — keeps the Reset link visible until the
  user explicitly hits it).

### `StationPicker` component

`client/src/components/StationPicker.tsx`. A small typeahead combobox.

Props:

```ts
interface StationPickerProps {
  value: string;          // CRS code
  onChange(crs: string): void;
  placeholder?: string;
  excludeCrs?: string[];  // for the destinations picker, to hide the origin and existing dests
  autoFocus?: boolean;
}
```

Behaviour:
- Renders a text input. The visible string is the station's full name
  (e.g. `"Letchworth Garden City"`); when focused, the field clears so
  the user can type freely.
- As the user types, shows a dropdown of up to 20 matches from
  `stations.search(query)`. Up/Down/Enter keyboard navigation; Escape
  closes.
- Picking a station fires `onChange(crs)` and collapses the dropdown.

Tests:

- Renders the station name for the current `value`.
- Typing filters the list to matches.
- Pressing Enter on a result calls `onChange` with the CRS.

### `DestinationsRow` component

`client/src/components/DestinationsRow.tsx`. Renders the chip row above
the columns:

- One chip per destination CRS: `[CBG · Cambridge ×]`. Clicking `×`
  calls `onRemove(crs)`.
- Trailing button `+ Add destination`. When clicked, replaces itself
  with an inline `StationPicker`; on selection, calls `onAdd(crs)` and
  collapses back to the button.
- The row always shows the `+ Add destination` button, regardless of
  how many chips there are. When the destinations list is empty, only
  the button is rendered, and `App.tsx` shows an additional empty-state
  message below.

### `DestinationColumn` (modified)

Gains a required `origin` prop. Passes it to the updated
`fetchDepartures(origin, crs)` call. Effect dependency array now
includes `[origin, destination.crs, refreshMs]` so changing the origin
re-polls.

### `api.ts` (modified)

```ts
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

### `App.tsx` (rewrite)

```
<main class="board">
  <header class="board-header">
    <h1>Departures from <StationPicker value={origin} onChange={setOrigin}/></h1>
    {isOverridden && <button class="reset-link" onClick={reset}>Reset</button>}
  </header>
  <DestinationsRow
    destinations={config.destinations}
    onAdd={addDestination}
    onRemove={removeDestination}
  />
  {config.destinations.length === 0 && (
    <p class="empty">Add a destination above to see departures.</p>
  )}
  <div class="columns">
    {config.destinations.map(crs => (
      <DestinationColumn key={crs} origin={config.origin} destination={resolve(crs)} />
    ))}
  </div>
</main>
```

`resolve(crs)` returns a `DestinationConfig` for the column header. We
use the bundled station name as the primary source (so the column shows
"Cambridge" immediately rather than just "CBG"), falling back to the
CRS code if the station isn't in the bundle.

### Styles

Extend `styles.css` with:
- `.board-header` (flex row for h1 + reset link).
- `.station-picker` (combobox styling).
- `.station-picker .results` (dropdown).
- `.station-picker .result` (item; `.selected` for keyboard focus).
- `.chips` (destinations row).
- `.chip` and `.chip .remove` (× button).
- `.chip-add` (the trailing `+ Add destination` button).
- `.reset-link` (subtle text-button beside the origin).
- `.empty` (empty-state paragraph).

## State flow

```
[server] /api/config (defaults) ─┐
                                 ├─→ useUserConfig
[localStorage] override ─────────┘       │
                                         ├─→ App renders origin + chips
                                         └─→ each DestinationColumn
                                                fetchDepartures(origin, crs)

  user edits ─→ setOrigin / addDestination / removeDestination
                  └─→ state + localStorage

  Reset link ─→ reset()
                  └─→ remove localStorage → defaults
```

## Edge cases

- **Empty destinations**: render the empty-state copy; no columns.
- **Origin equals a destination**: allowed.
- **CRS not in bundled list**: still works (`findByCrs` returns
  undefined; we show the bare CRS as the name). User picks via typing
  the code directly.
- **Corrupt localStorage**: parse error caught; fallback to defaults;
  a warning is logged.
- **Multiple tabs**: each tab maintains its own state. Edits made in
  one tab don't propagate until the other reloads. No effort to sync
  via `storage` events.

## Testing

### Server

- `tests/test_app.py` — add test for `?origin=` param plumbing; replace
  the unknown-CRS-404 test with one that asserts a non-default CRS is
  no longer rejected up front (and surfaces RTT errors as 502 as
  before).

### Client

- `useUserConfig.test.ts` — defaults are used when localStorage empty;
  override is loaded when localStorage has a value; `setOrigin` updates
  state and localStorage; `reset` clears localStorage.
- `StationPicker.test.tsx` — shows the current station's name; typing
  filters; Enter on a result fires `onChange` with the CRS.

The existing `ServiceRow` tests remain unchanged.

## Out of scope

- Drag-to-reorder destinations.
- Showing the origin's CRS in the destination picker for filtering.
- Server-side persistence or sharing configs across devices.
- Migrating older localStorage keys (this is the first version).
