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
