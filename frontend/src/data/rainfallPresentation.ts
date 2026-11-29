import { exploitation } from '../demo/data';
import { getWardScoreForLayer, HYDERABAD_WARDS } from './hyderabadEngine';
import type { ForecastHorizon, MapLayerMode, WardMetric } from '../types/water';

export type RainDay = { date: string; value: number | null; forecast: boolean };
export type RainPeriod = 'daily' | 'week';
/** A displayed value. readings counts the days with a value inside a seven-day window. */
export type RainSample = RainDay & { readings?: number };
export const rainColors = ['#c4402f','#e8833a','#f2cc4d','#a9d05a','#5fb760','#2e9a55','#157a46'] as const;
export const missingRainColor = '#89908c';
/** Wards with no returned grid point close enough. Pale and distinct from a missing reading. */
export const unsupportedWardColor = '#dfd9c9';
const dayMs = 86400000;
const isReading = (value: number | null) => value !== null && Number.isFinite(value) && value >= 0;

export function rainfallForPeriod(days: RainDay[], index: number, period: RainPeriod): RainSample | null {
  const selected = days[index];
  if (!selected) return null;
  if (period === 'daily') return selected;
  const end = Date.parse(selected.date);
  const window = days.slice(Math.max(0, index - 6), index + 1).filter(day => Date.parse(day.date) >= end - 6 * dayMs);
  const readings = window.filter(day => isReading(day.value)).length;
  const complete = window.length === 7 && readings === 7 &&
    window.every((day, i) => Date.parse(day.date) === end - (6 - i) * dayMs);
  return {
    ...selected,
    value: complete ? Number(window.reduce((sum, day) => sum + (day.value ?? 0), 0).toFixed(2)) : null,
    forecast: window.some(day => day.forecast),
    readings,
  };
}

export function rainThresholds(days: RainDay[], period: RainPeriod) {
  const wet = days.map((_, index) => rainfallForPeriod(days,index,period)).flatMap(day =>
    day && !day.forecast && day.value !== null && day.value > 0 ? [day.value] : []).sort((a,b)=>a-b);
  // Add the octiles at each end of the existing quartile thresholds. Ties can
  // leave a bin empty, but the scale remains anchored to recent modeled values.
  return wet.length ? [.125,.25,.50,.75,.875].map(q => wet[Math.ceil(wet.length * q) - 1]) : [];
}
export function rainfallColor(value: number | null, thresholds: number[]) {
  if (value === 0) return rainColors[0];
  if (value === null || value < 0 || !Number.isFinite(value) || !thresholds.length) return missingRainColor;
  return rainColors[1 + thresholds.filter(cut => value > cut).length];
}
/** One label per colour, in the same order as rainColors. */
export function rainClassLabels(thresholds: number[]) {
  if (!thresholds.length) return ['0 mm'];
  return ['0 mm', 'Above 0 to ' + thresholds[0] + ' mm',
    ...thresholds.slice(1).map((cut, i) => cut === thresholds[i] ?
      'Empty class (tied at ' + cut + ' mm)' : 'Above ' + thresholds[i] + ' to ' + cut + ' mm'),
    'Above ' + thresholds[thresholds.length - 1] + ' mm'];
}
/** Rainfall is classed, so its preview uses hard stops, not a continuous ramp. */
export const rainClassPreview = 'linear-gradient(to right,' + rainColors.map((color, i) =>
  color + ' ' + (i / rainColors.length * 100).toFixed(2) + '% ' + ((i + 1) / rainColors.length * 100).toFixed(2) + '%').join(',') + ')';

/**
 * Display rule for colouring a ward from a returned grid point. The response carries the point
 * (the grid-cell centre) but no cell size. Open-Meteo documents global models for this region at
 * about 9 km or coarser, so only ward centres within half of 9 km are treated as supported.
 */
export const GRID_SUPPORT_KM = 4.5;
export function distanceKm(from: [number, number], to: [number, number]) {
  const north = (from[0] - to[0]) * 111.2;
  const east = (from[1] - to[1]) * 111.2 * Math.cos((from[0] + to[0]) / 2 * Math.PI / 180);
  return Math.hypot(north, east);
}
export function supportedWardIds(grid: [number, number] | undefined): ReadonlySet<string> {
  return new Set(grid ? HYDERABAD_WARDS.filter(ward => distanceKm([ward.lat, ward.lng], grid) <= GRID_SUPPORT_KM)
    .map(ward => ward.id) : []);
}

/** Illustrative score, or null when the ward lacks the fields it is derived from. */
export function wardLayerScore(ward: WardMetric, layer: MapLayerMode, horizon: ForecastHorizon): number | null {
  if (layer === 'exploitation') return exploitation(ward).score;
  const needed = layer === 'availability' ? [ward.waterHealth] : layer === 'wsi' ? [ward.wsi, ward.wsi30d] :
    layer === 'borewell' ? [ward.borewellRisk, ward.waterHealth] : layer === 'recharge' ? [ward.rechargeScore] : [];
  return needed.length && needed.every(value => Number.isFinite(value)) ? getWardScoreForLayer(ward, layer, horizon) : null;
}

const scoreStops = [
  { at: 0, rgb: [196,64,47] },
  { at: 30, rgb: [232,131,58] },
  { at: 55, rgb: [242,204,77] },
  { at: 80, rgb: [143,199,90] },
  { at: 100, rgb: [46,154,85] },
];
export function wardScoreColor(score: number | null) {
  if (score === null || !Number.isFinite(score)) return missingRainColor;
  const clamped = Math.min(100, Math.max(0, score));
  const next = Math.max(1, scoreStops.findIndex(stop => clamped <= stop.at));
  const low = scoreStops[next - 1], high = scoreStops[next];
  const progress = (clamped - low.at) / (high.at - low.at);
  return 'rgb(' + low.rgb.map((value, i) => Math.round(value + (high.rgb[i] - value) * progress)).join(', ') + ')';
}
export const wardScoreGradient = 'linear-gradient(to right, ' +
  scoreStops.map(stop => 'rgb(' + stop.rgb.join(', ') + ') ' + stop.at + '%').join(', ') + ')';

const dayFormat = new Intl.DateTimeFormat('en-GB', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' });
export function formatRainDay(date: string) {
  const time = Date.parse(date);
  return Number.isFinite(time) ? dayFormat.format(time) : date;
}
export function rainKind(day: RainSample, period: RainPeriod) {
  if (!day.forecast) return 'Past · model estimate';
  return period === 'week' ? 'Includes forecast · weather model' : 'Forecast · weather model';
}
export function rainAmount(day: RainSample | null, period: RainPeriod) {
  if (!day) return 'Unavailable';
  if (day.value !== null) return day.value + ' mm';
  return period === 'week' ? 'Total unavailable · ' + (day.readings ?? 0) + ' of 7 days have readings' : 'No reading';
}
export function describeRain(day: RainSample | null, period: RainPeriod) {
  if (!day) return 'Rainfall unavailable';
  return formatRainDay(day.date) + ' IST · ' + (period === 'week' ? '7-day total · ' : '') +
    rainAmount(day, period) + ' · ' + rainKind(day, period);
}
