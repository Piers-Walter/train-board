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
