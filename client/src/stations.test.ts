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
