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
