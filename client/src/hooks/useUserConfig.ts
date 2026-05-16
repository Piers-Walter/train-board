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
