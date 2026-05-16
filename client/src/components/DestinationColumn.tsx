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
