export const borewellStorageKey = 'hydropulse:borewell-profile:v1';

export type DepthUnit = 'm' | 'ft';
const metresPerFoot = 0.3048;
export const borewellFields = {
  depthUnit: 'm' as DepthUnit,
  pumpDepth: '',
  drilledDepth: '',
  waterStruckDepths: '',
  restingLevel: '',
  restingDate: '',
  pumpingLevel: '',
  dailyNeed: '',
  pumpingHours: '',
  sumpSize: '',
  pastEpisodes: '',
};

export type BorewellDraft = typeof borewellFields;
export type BorewellField = Exclude<keyof BorewellDraft, 'depthUnit'>;
const depthFields = ['pumpDepth', 'drilledDepth', 'restingLevel', 'pumpingLevel'] as const;
type Errors = Partial<Record<BorewellField, string>>;

function decimal(value: string): number {
  const input = value.trim();
  if (!/^(?:\d+(?:\.\d*)?|\.\d+)$/.test(input)) return NaN;
  return Number(input);
}

export function toMetres(value: string, unit: DepthUnit): number {
  const depth = decimal(value);
  return unit === 'ft' ? depth * metresPerFoot : depth;
}

export function changeDepthUnit(draft: BorewellDraft, unit: DepthUnit): BorewellDraft | null {
  if (draft.depthUnit === unit) return draft;
  const next = { ...draft, depthUnit: unit };
  const format = new Intl.NumberFormat('en', { useGrouping: false, maximumSignificantDigits: 15 });
  function convert(input: string) {
    const metres = toMetres(input, draft.depthUnit);
    const result = unit === 'm' ? metres : metres / metresPerFoot;
    return Number.isFinite(result) ? format.format(result) : null;
  }

  for (const field of depthFields) {
    if (!draft[field].trim()) continue;
    const converted = convert(draft[field]);
    if (converted === null) return null;
    next[field] = converted;
  }

  if (draft.waterStruckDepths.trim()) {
    const rows = draft.waterStruckDepths.split(/[,\n]/).map(convert);
    if (rows.some(row => row === null)) return null;
    next.waterStruckDepths = rows.join(', ');
  }

  return next;
}

function observedDate(value: string, today: string): boolean {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(value) || value > today) return false;
  const day = new Date(value);
  return Number.isFinite(day.valueOf()) && day.toISOString().startsWith(value);
}

export function validateBorewell(draft: BorewellDraft, today: string): Errors {
  const errors: Errors = {};
  const positive: BorewellField[] = [...depthFields, 'dailyNeed', 'pumpingHours', 'sumpSize'];
  for (const key of positive) {
    if (!draft[key].trim()) continue;
    const value = decimal(draft[key]);
    const allowZero = key === 'restingLevel' || key === 'pumpingLevel';
    if (!Number.isFinite(value) || (allowZero ? value < 0 : value <= 0)) {
      errors[key] = allowZero ? 'Enter a nonnegative decimal number.' : 'Enter a positive decimal number.';
    }
  }

  const pump = decimal(draft.pumpDepth);
  const drilled = decimal(draft.drilledDepth);
  const resting = decimal(draft.restingLevel);
  const pumping = decimal(draft.pumpingLevel);
  if (!draft.pumpDepth.trim()) errors.pumpDepth = 'Enter the pump setting depth.';
  if (pump >= drilled) errors.pumpDepth = 'The pump must be shallower than the drilled depth.';
  if (resting > drilled) errors.restingLevel = 'The resting water level cannot be deeper than the well.';
  if (pumping > drilled) errors.pumpingLevel = 'The pumping water level cannot be deeper than the well.';
  if (pumping < resting) errors.pumpingLevel = 'Check the measurements. Pumping depth to water should be at least the resting depth to water.';
  if (decimal(draft.pumpingHours) > 24) errors.pumpingHours = 'Enter up to 24 hours per day.';

  if (draft.waterStruckDepths.trim()) {
    const levels = draft.waterStruckDepths.split(/[,\n]/).map(decimal);
    if (levels.some(value => !Number.isFinite(value) || value <= 0)) {
      errors.waterStruckDepths = 'Separate positive depths with commas.';
    } else if (levels.some(value => value > drilled)) {
      errors.waterStruckDepths = 'Each depth must be within the drilled well.';
    }
  }

  const date = draft.restingDate;
  if (date && !observedDate(date, today)) errors.restingDate = 'Enter a valid measurement date no later than today.';
  if (draft.restingLevel.trim() && !date) errors.restingDate = 'Enter the date of your resting measurement.';
  if (date && !draft.restingLevel.trim()) errors.restingLevel = 'Enter the resting water level for this date.';
  if (draft.pastEpisodes.trim()) {
    const days = draft.pastEpisodes.split(',').map(day => day.trim());
    if (days.some(day => !observedDate(day, today))) {
      errors.pastEpisodes = 'Separate past dates in YYYY-MM-DD format with commas.';
    } else if (new Set(days).size !== days.length) {
      errors.pastEpisodes = 'List each date only once.';
    }
  }
  return errors;
}

export function readBorewellDraft(value: string | null): BorewellDraft | null {
  if (value === null) return null;
  let data: unknown;
  try { data = JSON.parse(value); }
  catch { return null; }
  if (typeof data !== 'object' || data === null || Array.isArray(data)) return null;

  const saved = data as Record<string, unknown>;
  const draft = { ...borewellFields };
  if (saved.depthUnit !== undefined && saved.depthUnit !== 'ft' && saved.depthUnit !== 'm') return null;
  draft.depthUnit = saved.depthUnit ?? 'm';
  for (const field of Object.keys(draft).filter(key => key !== 'depthUnit') as BorewellField[]) {
    if (field === 'pastEpisodes' && saved[field] === undefined) continue;
    if (typeof saved[field] !== 'string') return null;
    draft[field] = saved[field];
  }
  return draft;
}
