export type TriggerState = 'normal' | 'unusual' | 'unavailable';

export interface Assessment {
  observed: TriggerState;
  forecast: TriggerState;
  observedEvidence: number | null;
  forecastEvidence: number | null;
  severity: number | null;
  // When both triggers are unusual the producer identifies the severity-setting score.
  headlineEvidence?: number | null;
}

// D-09: presentation only. Issued status, severity and evidence stay as published.
export const statusLabels: Record<string,string> = {
  watch:'Watch · needs verification', insufficient_data:'Insufficient data', no_unusual_decline:'No unusual decline'
};
export function statusLabel(status: string | null | undefined) {
  return statusLabels[status ?? ''] ?? 'Unavailable';
}
export const watchVerificationNote =
  'Every current Watch needs verification and is not an alert. Its issued status, severity and evidence are unchanged.';

// D-08: a plausible position is the source's report, not a confirmed one.
export function coordinateLabel(status: string) {
  switch (status) {
    case 'demo': return 'Demonstration station · simulated position';
    case 'confirmed': return 'Independently confirmed';
    case 'plausible': return 'Position as reported by the source · not independently verified';
    case 'conflict': return 'Coordinates conflict · not mapped';
    case 'unverified': return 'Location not verified · not mapped';
    default: return 'Coordinate status unavailable';
  }
}

export function warningLabel(row: Assessment, staleDay?: string) {
  if (staleDay) return 'Insufficient data: no new readings since ' + staleDay;
  if (row.observed === 'unusual' && row.forecast === 'unusual') return 'Watch: observed and forecast decline';
  if (row.observed === 'unusual') return 'Watch: observed decline';
  if (row.forecast === 'unusual') return 'Watch: forecast decline';
  if (row.observed === 'normal' && row.forecast === 'normal') return 'No unusual decline detected (measured or forecast)';
  if (row.observed === 'normal') return 'No unusual measured decline · Outlook unavailable';
  if (row.forecast === 'normal') return 'No unusual decline in the forecast · Measured evidence unavailable';
  return 'Insufficient data';
}

export function headline(row: Assessment) {
  if (row.observed === 'unusual' && row.forecast === 'unusual') return row.headlineEvidence ?? null;
  if (row.forecast === 'unusual') return row.forecastEvidence;
  if (row.observed === 'unusual') return row.observedEvidence;
  return row.observedEvidence ?? row.forecastEvidence;
}

export function evidence(score: number | null) {
  if (score === null) return 'Unavailable';
  return score + '/100 · ' + (score >= 75 ? 'High' : score >= 50 ? 'Medium' : 'Low');
}

interface Ranked extends Assessment { id: string; name: string; stale?: boolean }
function group(row: Ranked) {
  if (row.stale) return 1;
  if (row.observed === 'unusual' || row.forecast === 'unusual') return 0;
  return row.observed === 'unavailable' && row.forecast === 'unavailable' ? 1 : 2;
}

function otherEvidence(row: Ranked) {
  if (row.observed === 'unusual' && row.forecast === 'unusual') {
    return headline(row) === row.observedEvidence ? row.forecastEvidence : row.observedEvidence;
  }
  return row.forecast === 'unusual' || row.observedEvidence === null ? row.observedEvidence : row.forecastEvidence;
}

export function rankStations(a: Ranked, b: Ranked) {
  return group(a) - group(b)
    || (b.severity ?? 0) - (a.severity ?? 0)
    || (headline(b) ?? -1) - (headline(a) ?? -1)
    || (otherEvidence(b) ?? -1) - (otherEvidence(a) ?? -1)
    || a.name.localeCompare(b.name, 'en') || a.id.localeCompare(b.id, 'en');
}

export function gateTitle(outcome: 'passed' | 'failed' | 'training_unavailable') {
  return {
    passed: 'Forecast release gate passed',
    failed: 'Forecast release gate failed',
    training_unavailable: 'Model training unavailable'
  }[outcome];
}
