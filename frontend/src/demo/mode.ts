import { useSyncExternalStore } from 'react';

/**
 * The one switch between Live Mode (published data and its limits) and Demo Mode (real data where it
 * exists, synthetic elsewhere). Demo Mode runs entirely in the browser and writes to no service.
 */
export type DataMode = 'demo' | 'live';
export const modeStorageKey = 'hydropulse:data-mode';
const fallback: DataMode = import.meta.env.VITE_DEFAULT_MODE === 'live' ? 'live' : 'demo';

function stored(): DataMode {
  try {
    const value = localStorage.getItem(modeStorageKey);
    return value === 'demo' || value === 'live' ? value : fallback;
  } catch { return fallback; }
}
let mode = stored();
const listeners = new Set<() => void>();

export function setDataMode(next: DataMode) {
  if (next === mode) return;
  mode = next;
  try { localStorage.setItem(modeStorageKey, next); } catch { /* The choice then lasts until reload. */ }
  listeners.forEach(listener => listener());
}
function subscribe(listener: () => void) {
  listeners.add(listener);
  return () => { listeners.delete(listener); };
}
export function useDemoMode() {
  return useSyncExternalStore(subscribe, () => mode) === 'demo';
}
