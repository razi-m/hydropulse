/**
 * Synthetic demonstration data. Everything here is derived from the bundled illustrative ward metrics
 * and a fixed seed, so a reload gives the same values and every page agrees with every other.
 * Demo stations are named as such and never reuse a real monitoring station's identity.
 * Nothing in this folder reads or writes a database or provider.
 */
import { FEATURED_WARD_NAMES, findWardByName, HYDERABAD_WARDS } from '../data/hyderabadEngine';
import type { OfflinePublication } from '../data/offlinePublication';
import type { IssuedActionCard } from '../components/ActionPlanner';
import type { MonitoringStation, WardMetric, WeatherSnapshot } from '../types/water';

const dayMs = 86400000;
/** Today's calendar day in Hyderabad. Dates move with the calendar; values do not. */
export function demoToday() {
  return Math.floor((Date.now() + 19800000) / dayMs) * dayMs;
}
export const isoDay = (time: number) => new Date(time).toISOString().slice(0, 10);
const round = (value: number, places = 3) => Number(value.toFixed(places));
/** Repeatable noise in 0..1 for a text key. */
export function seeded(key: string) {
  let hash = 2166136261;
  for (let i = 0; i < key.length; i++) hash = Math.imul(hash ^ key.charCodeAt(i), 16777619);
  hash = Math.imul(hash ^ (hash >>> 13), 1274126177);
  return ((hash ^ (hash >>> 16)) >>> 0) / 4294967295;
}

export type Scenario = 'critical' | 'moderate' | 'normal';
export const scenarioLabels: Record<Scenario, string> = { critical: 'Critical', moderate: 'Moderate', normal: 'Normal' };
export function wardScenario(ward: WardMetric): Scenario {
  return ward.waterHealth < 43 ? 'critical' : ward.waterHealth <= 65 ? 'moderate' : 'normal';
}

/* ---------- groundwater exploitation ---------- */
export type Exploitation = 'Safe' | 'Semi-critical' | 'Critical' | 'Over-exploited';
export const exploitationClasses: { name: Exploitation; range: string; score: number }[] = [
  { name: 'Safe', range: 'up to 70%', score: 88 }, { name: 'Semi-critical', range: '70 to 90%', score: 55 },
  { name: 'Critical', range: '90 to 100%', score: 30 }, { name: 'Over-exploited', range: 'above 100%', score: 6 },
];
export function exploitation(ward: WardMetric) {
  const stage = Math.max(35, Math.min(128, Math.round(150 - 1.35 * ward.waterHealth)));
  const index = stage <= 70 ? 0 : stage <= 90 ? 1 : stage <= 100 ? 2 : 3;
  return { stage, ...exploitationClasses[index] };
}
export function exploitationCounts() {
  return exploitationClasses.map(item => ({ ...item, wards: HYDERABAD_WARDS.filter(w => exploitation(w).name === item.name).length }));
}

/* ---------- monitoring stations ---------- */
export interface DemoStation {
  id: string; ward: WardMetric; name: string; scenario: Scenario;
  days: { day: string; depth: number }[];
  depth: number; change14: number; evidence: number;
}
const historyDays = 365;
/** Seasonal depth swing: deepest before the monsoon, shallowest after it. */
function season(time: number) {
  const date = new Date(time);
  const dayOfYear = (time - Date.UTC(date.getUTCFullYear(), 0, 1)) / dayMs;
  return 1.5 * Math.cos(2 * Math.PI * (dayOfYear - 135) / 365);
}
function buildStation(name: string, index: number): DemoStation {
  const ward = findWardByName(name);
  const scenario = wardScenario(ward);
  const end = demoToday() - dayMs;
  const recent = scenario === 'critical' ? .55 : scenario === 'moderate' ? .22 : -.06;
  const days = Array.from({ length: historyDays }, (_, i) => {
    const time = end - (historyDays - 1 - i) * dayMs, ago = historyDays - 1 - i;
    // The last reading equals the ward's illustrative depth, which every other page shows.
    const noise = ago ? (seeded(name + isoDay(time)) - .5) * .07 : 0;
    const acceleration = ago < 28 ? -recent * ago / 28 : -recent;
    const value = ward.depthM - ward.declineVel * ago / 365 * .55 + (season(time) - season(end)) * .6 + acceleration + noise;
    return { day: isoDay(time), depth: round(Math.max(1, value)) };
  });
  const depth = days[days.length - 1].depth;
  return { id: 'st_de' + String(index + 1).padStart(10, '0'), ward, name: ward.name + ' · Demo station', scenario, days, depth,
    change14: round(depth - days[days.length - 15].depth), evidence: 78 + Math.round(seeded('evidence' + name) * 20) };
}
let stationCache: { day: number; stations: DemoStation[] } | undefined;
export function demoStations() {
  const today = demoToday();
  if (stationCache?.day !== today) stationCache = { day: today, stations: FEATURED_WARD_NAMES.map(buildStation) };
  return stationCache.stations;
}
export function demoMapStations(): MonitoringStation[] {
  return demoStations().map(s => ({ id: s.id, name: s.name, agency: 'Synthetic demonstration station', lat: s.ward.lat, lng: s.ward.lng,
    latestDepthM: s.depth, trend: s.scenario === 'normal' ? 'Stable' : 'Declining' }));
}

/* ---------- forecasts ---------- */
export interface ForecastPoint { day: string; depth: number; low: number; high: number }
/** Rainfall scenario: 0 is a dry season, 50 is typical, 100 is wet. Day 15 and 30 match the ward scenarios. */
export function forecast(station: DemoStation, horizonDays: number, rainfall = 50): ForecastPoint[] {
  const end = Date.parse(station.days[station.days.length - 1].day);
  const { ward, depth } = station;
  const wet = (rainfall - 50) / 50;
  return Array.from({ length: horizonDays }, (_, i) => {
    const ahead = i + 1, time = end + ahead * dayMs;
    const trend = ahead <= 15 ? (ward.proj15d - ward.depthM) * ahead / 15 :
      ahead <= 30 ? ward.proj15d - ward.depthM + (ward.proj30d - ward.proj15d) * (ahead - 15) / 15 :
      ward.proj30d - ward.depthM + ward.declineVel * .55 * (ahead - 30) / 365 + (season(time) - season(end + 30 * dayMs)) * .6;
    const value = depth + trend - wet * .9 * Math.min(1, ahead / 120) - wet * .12 * Math.min(1, ahead / 14);
    const spread = .08 + .09 * Math.sqrt(ahead / 7);
    return { day: isoDay(time), depth: round(value), low: round(value - spread), high: round(value + spread) };
  });
}

/* ---------- publication in the offline-1 shape the analytics views already read ---------- */
export function demoPublication(): OfflinePublication {
  const today = demoToday();
  const issued = new Date(today - 19800000 + 6 * 3600000).toISOString();
  const rows = demoStations().map(s => {
    const watch = s.scenario === 'critical' || (s.scenario === 'moderate' && s.change14 > .15);
    const measured = new Date(Date.parse(s.days[s.days.length - 1].day) - 19800000).toISOString();
    const target = forecast(s, 14)[13];
    return {
      station_id: s.id, publication_id: '1', display_name: s.name, district: s.ward.zone,
      coord_status: 'demo', coord_note: 'Synthetic station placed at the ward centre for demonstration.', coord_source: null,
      display_latitude: null, display_longitude: null,
      status: watch ? 'watch' : 'no_unusual_decline', effective_status: watch ? 'watch' : 'no_unusual_decline',
      severity_band: watch ? (s.scenario === 'critical' ? 3 : 1) : null, trigger: watch ? 'observed' : null,
      station_stale: false, input_stale: false, is_rolled_back: false, has_newer_readings: false,
      published_at: issued, measured_at: measured, last_measured_at: measured,
      observed_evidence: s.evidence, forecast_evidence: s.evidence - 14, evidence_band: s.evidence >= 75 ? 'high' : 'medium',
      latest_depth_m: s.depth, observed_change_m: s.change14, observed_duration_days: 14, missing_days_28: 0,
      observed_state: watch ? 'unusual' : 'normal', forecast_state: watch ? 'unusual' : 'normal',
      l0_stress: exploitation(s.ward).name.toLowerCase().replace('-', '_'),
      status_reason: 'Demonstration scenario: ' + (watch ? 'the 14-day decline is faster than this station’s seasonal pattern.' :
        'the 14-day change is within this station’s seasonal pattern.'),
      evidence_reason: 'Demonstration inputs are complete for the last 28 days.',
      outlook_available: true, outlook_active: true, outlook_unavailable_reason: null,
      target_day: target.day, action_text: demoActions(s.ward)[0].title,
    };
  });
  const cards = demoStations().map((s, i) => {
    const persistence = round(.38 + seeded('p' + s.name) * .16), model = round(persistence * (.68 + seeded('m' + s.name) * .12));
    return { id: String(i + 1), publication_id: '1', station_id: s.id, outcome: 'passed',
      outcome_reason: 'Demonstration metrics, not validated research results: simulated error ratio ' + round(model / persistence, 2) + ' against a 0.95 gate.',
      mae_xgb_m: model, mae_persistence_m: persistence, n_cutoffs_eval: 48 + Math.round(seeded('n' + s.name) * 8) };
  });
  return { publishedAt: issued, generatedAt: issued, publicationId: '1', snapshots: [], collections: {
    v_current_status: rows, v_report_card: cards, v_public_snapshots: [], public_refresh_status: [],
    daily_levels: demoStations().flatMap(s => s.days.map(d => ({ station_id: s.id, day: d.day, median_depth_m: d.depth,
      n_readings: 4, n_flagged: 0 }))),
  } };
}

/* ---------- actions ---------- */
export function demoActions(ward: WardMetric): IssuedActionCard[] {
  const scenario = wardScenario(ward);
  const timing = scenario === 'critical' ? 'Start this week' : scenario === 'moderate' ? 'Within 30 days' : 'Before the next monsoon';
  const card = (n: number, audience: IssuedActionCard['audience'], title: string, reason: string, steps: string[]): IssuedActionCard =>
    ({ id: ward.id + '-' + n, audience, rank: n, title, reason, timing, steps, sources: [] });
  const reason = 'Demonstration plan for a ' + scenario + ' scenario: illustrative depth ' + ward.depthM + ' m, water stress ' + ward.wsi + '%.';
  if (scenario === 'critical') return [
    card(1, 'community', 'Cut daily borewell pumping by about 30%', reason, ['Stagger pump hours across blocks', 'Move gardening and washing to treated water']),
    card(2, 'community', 'Restore rooftop rainwater recharge', 'Existing pits lose capacity when silted.', ['Desilt pits and filters', 'Photograph and date each pit']),
    card(3, 'community', 'Log resting water depth every week', 'A short record shows whether the changes help.', ['Measure after the pump has rested']),
    card(1, 'water_board', 'Prioritise piped supply for this ward', reason, ['Review tanker dependence', 'Inspect leaks on trunk lines']),
  ];
  if (scenario === 'moderate') return [
    card(1, 'community', 'Fix leaks and meter each block', reason, ['Check overnight flow', 'Repair dripping overhead tanks']),
    card(2, 'community', 'Add one recharge pit per building', 'Recharge before the monsoon supports recovery.', ['Choose a point away from sewage lines']),
    card(1, 'water_board', 'Watch this ward’s monitoring trend monthly', reason, ['Compare with the same weeks last year']),
  ];
  return [
    card(1, 'community', 'Keep recharge structures clean', reason, ['Clear filters before the monsoon']),
    card(2, 'community', 'Record borewell depth each season', 'A baseline makes later change visible.', ['Note the date and pump state']),
    card(1, 'water_board', 'Protect tank and lake catchments', reason, ['Prevent encroachment on inlets']),
  ];
}

/* ---------- rainfall ---------- */
function syntheticRain(day: string) {
  const roll = seeded('rain' + day);
  return roll < .5 ? 0 : round(.4 + Math.pow((roll - .5) * 2, 2) * 21, 1);
}
/** Real modelled values are kept, including measured zeros. Only missing days are filled. */
export function demoWeather(real: WeatherSnapshot): WeatherSnapshot {
  const today = demoToday();
  const source = real.rainDays?.length ? real.rainDays :
    Array.from({ length: 46 }, (_, i) => ({ date: isoDay(today + (i - 30) * dayMs), value: null, forecast: i >= 30 }));
  const synthetic: string[] = [];
  const rainDays = source.map(day => {
    if (day.value !== null) return day;
    synthetic.push(day.date);
    return { ...day, value: syntheticRain(day.date) };
  });
  const total = (rows: typeof rainDays) => round(rows.reduce((sum, row) => sum + (row.value ?? 0), 0), 1);
  const temperatures = new Map(real.dailySeries.map(row => [row.date, row.tempMaxC]));
  const temperature = (date: string) => temperatures.get(date) ?? round(27 + seeded('temp' + date) * 4, 1);
  return {
    grid: real.grid ?? [17.399, 78.457], rainDays, syntheticDates: synthetic,
    source: synthetic.length === rainDays.length ? 'Demonstration weather' : 'Open-Meteo Live (Hyderabad)',
    fetchedAt: real.rainDays?.length ? real.fetchedAt : new Date(today).toISOString(),
    recent30dRainMm: total(rainDays.filter(d => !d.forecast)), forecast16dRainMm: total(rainDays.filter(d => d.forecast)),
    latestTempMaxC: temperature(rainDays.filter(d => !d.forecast).slice(-1)[0]?.date ?? isoDay(today)),
    dailySeries: rainDays.map(row => ({ date: row.date, rainMm: row.value, tempMaxC: temperature(row.date), isForecast: row.forecast })),
  };
}
/** Smooth illustrative spread of a point value across wards farther from the grid point. */
export function demoWardRain(value: number, ward: WardMetric) {
  if (value === 0) return 0;
  const factor = 1 + .45 * Math.sin(ward.lat * 55) + .3 * Math.cos(ward.lng * 48);
  return round(Math.max(.1, value * factor), 1);
}

/* ---------- assistant ---------- */
export function demoReply(message: string, selected: WardMetric) {
  const text = message.toLowerCase();
  const ward = [...HYDERABAD_WARDS].sort((a, b) => b.name.length - a.name.length)
    .find(w => text.includes(w.name.toLowerCase())) ?? selected;
  const scenario = wardScenario(ward);
  return 'Demo answer for ' + ward.name + ': ' + scenarioLabels[scenario].toLowerCase() + ' scenario. Illustrative depth ' + ward.depthM +
    ' m below ground, 30-day scenario ' + ward.proj30d + ' m, water stress ' + ward.wsi + '%. Suggested first step: ' + demoActions(ward)[0].title.toLowerCase() + '.';
}
