import { useSyncExternalStore } from 'react';

/**
 * Publication state behind the header badge. "current" means a recent periodic publication
 * with a recent newest reading. It never describes a real-time sensor feed.
 */
export type PublicationState = 'connecting' | 'current' | 'historical' | 'offline' | 'unavailable';

const publicUrl = import.meta.env.VITE_SUPABASE_URL;
const publishableKey = import.meta.env.VITE_SUPABASE_PUBLISHABLE_KEY;
const hasSnapshot = import.meta.env.VITE_HAS_OFFLINE_PUBLICATION === 'true';
const configured = Boolean(publicUrl && publishableKey);
const recheckAfterMs = 10 * 60 * 1000;
// Same seven IST calendar day limit as the offline publication parser.
const staleAfterDays = 7;

let state: PublicationState = configured ? 'connecting' : 'historical';
let checkedAt = 0;
let request: AbortController | undefined;
const listeners = new Set<() => void>();

/** Lets a data reader report what it actually received, for example after falling back to the snapshot. */
export function reportPublicationState(next: PublicationState) {
  if (next === state) return;
  state = next;
  listeners.forEach(listener => listener());
}

function istDay(time: number) { return Math.floor((time + 19800000) / 86400000); }

function isRecent(value: unknown) {
  if (typeof value !== 'string') return false;
  const time = Date.parse(value);
  return Number.isFinite(time) && istDay(Date.now()) - istDay(time) <= staleAfterDays;
}

function isCurrent(row: unknown) {
  if (!row || typeof row !== 'object') return false;
  const entry = row as Record<string, unknown>;
  return entry.publication_id != null && entry.is_rolled_back !== true && entry.station_stale === false &&
    isRecent(entry.published_at) && isRecent(entry.last_measured_at);
}

function unreachable() { reportPublicationState(hasSnapshot ? 'offline' : 'unavailable'); }

/** One single-row read of the newest published reading. */
export async function refreshPublicationState() {
  if (!configured) return;
  request?.abort();
  request = undefined;
  if (!navigator.onLine) { unreachable(); return; }
  const controller = new AbortController();
  request = controller;
  if (state !== 'current') reportPublicationState('connecting');
  try {
    const url = new URL('/rest/v1/v_current_status', publicUrl);
    url.search = new URLSearchParams({
      select: 'publication_id,published_at,station_stale,last_measured_at,is_rolled_back',
      publication_id: 'not.is.null',
      order: 'last_measured_at.desc.nullslast',
      limit: '1',
    }).toString();
    const response = await fetch(url, {
      headers: { apikey: publishableKey },
      signal: AbortSignal.any([controller.signal, AbortSignal.timeout(8000)]),
    });
    if (!response.ok) throw Error('Publication status unavailable');
    const rows: unknown = await response.json();
    if (!Array.isArray(rows)) throw Error('Publication status response unavailable');
    if (controller.signal.aborted) return;
    checkedAt = Date.now();
    reportPublicationState(isCurrent(rows[0]) ? 'current' : 'historical');
  } catch {
    if (!controller.signal.aborted) unreachable();
  }
}

function reconnected() { void refreshPublicationState(); }
function disconnected() {
  if (!configured) return;
  request?.abort();
  unreachable();
}
function revisited() {
  if (document.visibilityState === 'visible' && Date.now() - checkedAt > recheckAfterMs) reconnected();
}

function subscribe(listener: () => void) {
  listeners.add(listener);
  if (listeners.size === 1) {
    window.addEventListener('online', reconnected);
    window.addEventListener('offline', disconnected);
    document.addEventListener('visibilitychange', revisited);
    reconnected();
  }
  return () => {
    listeners.delete(listener);
    if (listeners.size) return;
    request?.abort();
    window.removeEventListener('online', reconnected);
    window.removeEventListener('offline', disconnected);
    document.removeEventListener('visibilitychange', revisited);
  };
}

export function usePublicationState() {
  return useSyncExternalStore(subscribe, () => state);
}
