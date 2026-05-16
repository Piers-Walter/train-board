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
