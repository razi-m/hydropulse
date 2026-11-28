import type { Assessment } from './stationStatus';
import archiveUrl from './retrospective.json?url&no-inline';

interface Reading { day: string; depth: number | null }
interface Evaluation {
  model: string; outcome: 'failed'; reason: string; ratio: number | null; threshold: number;
  modelMae: number | null; baselineMae: number | null; cutoffs: number; windows: number;
  calibration: number; minimum: number; ratioInterval: [number, number]; observedEvents: number;
}
export interface HistoricalStation extends Assessment {
  id: string; name: string; day: string; coordinateStatus: 'unverified' | 'confirmed' | 'plausible' | 'conflict';
  history: Reading[]; missingDays: number | null; evaluation: Evaluation;
}
interface Archive {
  kind: 'historical-report'; reportSha256: string; source: string; stations: HistoricalStation[];
  snapshots: { file: string; md5: string }[];
}

function object(value: unknown): value is Record<string, unknown> {
  return value !== null && typeof value === 'object';
}
function numeric(value: unknown) { return typeof value === 'number' && Number.isFinite(value); }
function count(value: unknown) { return typeof value === 'number' && Number.isInteger(value) && value >= 0; }
function date(value: unknown) {
  return typeof value === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(value) &&
    Number.isFinite(Date.parse(value)) && new Date(value).toISOString().startsWith(value+'T');
}
function station(value: unknown) {
  if (!object(value) || !object(value.evaluation)) return false;
  const e = value.evaluation;
  // This importer accepts only the retrospective, observed-only failed gate exhibit.
  return typeof value.id === 'string' && /^st_[a-f0-9]{12}$/.test(value.id) &&
    typeof value.name === 'string' && value.name.length > 0 && date(value.day) &&
    value.coordinateStatus === 'unverified' && value.forecast === 'unavailable' &&
    value.observed === 'normal' && value.severity === null && value.forecastEvidence === null &&
    (value.observedEvidence === null || (count(value.observedEvidence) && Number(value.observedEvidence) <= 100)) &&
    (value.missingDays === null || (count(value.missingDays) && Number(value.missingDays) <= 28)) &&
    Array.isArray(value.history) && value.history.every(r => object(r) && date(r.day) && (r.depth === null || numeric(r.depth))) &&
    new Set(value.history.map(row => row.day)).size === value.history.length &&
    value.history.every(row => row.day <= String(value.day)) &&
    Array.isArray(e.ratioInterval) && e.ratioInterval.length === 2 && e.ratioInterval.every(numeric) &&
    e.ratioInterval[0] <= e.ratioInterval[1] && count(e.observedEvents) && e.outcome === 'failed' && typeof e.reason === 'string' && typeof e.model === 'string' &&
    numeric(e.threshold) && [e.modelMae,e.baselineMae,e.ratio].every(n => n === null || numeric(n)) &&
    [e.cutoffs,e.windows,e.calibration,e.minimum].every(count);
}
function valid(value: unknown): value is Archive {
  return object(value) && value.kind === 'historical-report' && typeof value.reportSha256 === 'string' && /^[a-f0-9]{64}$/.test(value.reportSha256) && typeof value.source === 'string' &&
    Array.isArray(value.stations) && value.stations.every(station) &&
    new Set(value.stations.map(s => s.id)).size === value.stations.length &&
    Array.isArray(value.snapshots) && value.snapshots.every(s => object(s) && typeof s.file === 'string' &&
      typeof s.md5 === 'string' && /^[a-f0-9]{32}$/.test(s.md5));
}

export async function loadReport(signal: AbortSignal) {
  const key = 'hydropulse:m1b-report:' + archiveUrl;
  let response: Response;
  try {
    response = await fetch(archiveUrl, { signal });
  } catch (error) {
    if (signal.aborted) throw error;
    try {
      const cached: unknown = JSON.parse(localStorage.getItem(key) ?? 'null');
      if (valid(cached)) return {archive:cached, offline:true};
    } catch { /* Restricted browsers may disable local storage. */ }
    throw error;
  }
  if (!response.ok) throw new Error('Historical report unavailable');
  const data: unknown = await response.json();
  if (!valid(data)) throw new Error('Historical report could not be validated');
  try { localStorage.setItem(key, JSON.stringify(data)); } catch { /* Storage is optional. */ }
  return {archive:data, offline:false};
}
