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
