import wardSummariesRaw from './wardSummaries.json';
import {
  BorewellSample,
  ForecastHorizon,
  MapLayerMode,
  MonitoringStation,
  WardMetric,
  WeatherSnapshot,
} from '../types/water';

export const HYDERABAD_WARDS: WardMetric[] = wardSummariesRaw as WardMetric[];

export const FEATURED_WARD_NAMES = [
  'Kondapur',
  'Gachibowli',
  'Madhapur',
  'Miyapur',
  'Kukatpally',
  'Jubilee Hills',
  'Rajendra Nagar',
  'Kapra',
  'Khairatabad',
  'Uppal',
  'Alwal',
];

export function findWardByName(name: string): WardMetric {
  return (
    HYDERABAD_WARDS.find((w) => w.name.toLowerCase() === name.toLowerCase()) ||
    HYDERABAD_WARDS.find((w) => w.name.toLowerCase().includes(name.toLowerCase())) ||
    HYDERABAD_WARDS[0]
  );
}

/**
 * Computes the effective 0-100 "health/abundance" score (0 = severe red scarcity, 100 = green surplus)
 * for a ward given the active map layer and forecast horizon.
 */
export function getWardScoreForLayer(
  ward: WardMetric,
  layer: MapLayerMode,
  horizon: ForecastHorizon
): number {
  const horizonDrop = horizon === 'current' ? 0 : horizon === '7d' ? 2.5 : horizon === '15d' ? 5.2 : 9.5;
  const stressFactor = ward.waterHealth < 45 ? 1.35 : ward.waterHealth < 65 ? 1.0 : 0.65;

  if (layer === 'availability') {
    return Math.max(8, Math.min(96, Math.round(ward.waterHealth - horizonDrop * stressFactor)));
  }
  if (layer === 'wsi') {
    const wsiVal =
      horizon === 'current'
        ? ward.wsi
        : horizon === '7d'
        ? ward.wsi + (ward.wsi30d - ward.wsi) * 0.25
        : horizon === '15d'
        ? ward.wsi + (ward.wsi30d - ward.wsi) * 0.55
        : ward.wsi30d;
    // Invert WSI (0% deficit -> 95 green, >=45% deficit -> 10 red)
    return Math.max(8, Math.min(96, Math.round(95 - wsiVal * 1.85)));
  }
  if (layer === 'borewell') {
    const riskVal = Math.min(96, ward.borewellRisk + horizonDrop * 0.7 * stressFactor);
    return Math.max(8, Math.min(96, Math.round(100 - riskVal)));
  }
  // recharge potential
  return Math.max(12, Math.min(95, ward.rechargeScore));
}

export function getTierFromScore(score: number): 'critical' | 'watch' | 'healthy' {
  if (score < 42) return 'critical';
  if (score <= 64) return 'watch';
  return 'healthy';
}

export function getColorForScore(score: number, layer: MapLayerMode): string {
  if (layer === 'recharge') {
    if (score >= 70) return '#687c72';
    if (score >= 50) return '#b8a85d';
    return '#1c393f';
  }
  if (score < 32) return '#1c393f';
  if (score < 42) return '#385257';
  if (score < 53) return '#8e824c';
  if (score <= 64) return '#b8a85d';
  if (score < 76) return '#d0be7f';
  return '#e4d4a7';
}

export const MONITORING_STATIONS: MonitoringStation[] = [
  { id: 'CGWB-HYD-01', name: 'Kondapur Piezometer (Demo Ref)', agency: 'CGWB / TGWD Grid', lat: 17.4622, lng: 78.3638, latestDepthM: 22.4, trend: 'Declining' },
  { id: 'CGWB-HYD-02', name: 'Gachibowli Observation Well', agency: 'CGWB / TGWD Grid', lat: 17.4401, lng: 78.3489, latestDepthM: 23.8, trend: 'Declining' },
  { id: 'CGWB-HYD-03', name: 'Khairatabad Basin Station', agency: 'CGWB / TGWD Grid', lat: 17.4126, lng: 78.4609, latestDepthM: 12.1, trend: 'Stable' },
  { id: 'CGWB-HYD-04', name: 'Rajendra Nagar Tank Fringe', agency: 'CGWB / TGWD Grid', lat: 17.3292, lng: 78.4018, latestDepthM: 10.6, trend: 'Recovering' },
  { id: 'CGWB-HYD-05', name: 'Kapra / AS Rao Nagar Station', agency: 'CGWB / TGWD Grid', lat: 17.4938, lng: 78.5562, latestDepthM: 11.4, trend: 'Recovering' },
  { id: 'CGWB-HYD-06', name: 'Uppal Musi Corridor Well', agency: 'CGWB / TGWD Grid', lat: 17.4018, lng: 78.5592, latestDepthM: 16.9, trend: 'Declining' },
  { id: 'CGWB-HYD-07', name: 'Alwal North Aquifer Node', agency: 'CGWB / TGWD Grid', lat: 17.5005, lng: 78.4985, latestDepthM: 11.8, trend: 'Stable' },
  { id: 'CGWB-HYD-08', name: 'Charminar Old City Well', agency: 'CGWB / TGWD Grid', lat: 17.3616, lng: 78.4747, latestDepthM: 18.7, trend: 'Declining' },
];

export const BOREWELL_SAMPLES: BorewellSample[] = [
  {
    id: 'bw-1',
    code: 'BW-W105-A',
    wardName: 'Gachibowli',
    zone: 'West Zone',
    lat: 17.4425,
    lng: 78.3522,
    boreDepthM: 95,
    waterDepthM: 23.8,
    yieldLpm: 18,
    expectedYieldLpm: 42,
    pumpingHoursPerDay: 9.5,
    riskScore: 81,
    tier: 'High',
    factors: [
      { name: 'Aquifer depletion rate', weight: 34, impact: '−3.1 m/yr sustained drop' },
      { name: 'Extraction intensity', weight: 28, impact: '9.5 hrs/day continuous pumping' },
      { name: 'Yield drop vs baseline', weight: 24, impact: '−57% below rated 42 LPM' },
      { name: 'Impervious surface runoff', weight: 14, impact: 'Low local infiltration' },
    ],
    action: 'Shift 30% demand to municipal/recycled supply; install recharge shaft within 150m.',
  },
  {
    id: 'bw-2',
    code: 'BW-W104-C',
    wardName: 'Kondapur',
    zone: 'West Zone',
    lat: 17.4648,
    lng: 78.3665,
    boreDepthM: 88,
    waterDepthM: 22.4,
    yieldLpm: 22,
    expectedYieldLpm: 40,
    pumpingHoursPerDay: 8.2,
    riskScore: 74,
    tier: 'High',
    factors: [
      { name: 'Aquifer depletion rate', weight: 32, impact: '−2.9 m/yr multi-season trend' },
      { name: 'Yield drop vs baseline', weight: 27, impact: '−45% yield contraction' },
      { name: 'Pumping duration', weight: 23, impact: '8.2 hrs/day peak apartment draw' },
      { name: 'Rainfall deficit lag', weight: 18, impact: 'Delayed post-monsoon recovery' },
    ],
    action: 'Enforce staggered pumping schedule & audit apartment rooftop RWH pits.',
  },
  {
    id: 'bw-3',
    code: 'BW-W121-B',
    wardName: 'Kukatpally',
    zone: 'West Zone',
    lat: 17.4922,
    lng: 78.4012,
    boreDepthM: 82,
    waterDepthM: 17.6,
    yieldLpm: 31,
    expectedYieldLpm: 40,
    pumpingHoursPerDay: 6.0,
    riskScore: 54,
    tier: 'Medium',
    factors: [
      { name: 'Moderate pumping load', weight: 30, impact: '6.0 hrs/day residential draw' },
      { name: 'Seasonal drawdown', weight: 28, impact: '−1.9 m/yr pre-monsoon dip' },
      { name: 'Yield variance', weight: 22, impact: '−22% seasonal fluctuation' },
      { name: 'Tanker dependency spillover', weight: 20, impact: 'Moderate stress buffer' },
    ],
    action: 'Monitor bi-weekly static water level; clear silt from nearby percolation trench.',
  },
  {
    id: 'bw-4',
    code: 'BW-W060-G',
    wardName: 'Rajendra Nagar',
    zone: 'South Zone',
    lat: 17.3318,
    lng: 78.4045,
    boreDepthM: 70,
    waterDepthM: 11.4,
    yieldLpm: 48,
    expectedYieldLpm: 50,
    pumpingHoursPerDay: 3.5,
    riskScore: 22,
    tier: 'Low',
    factors: [
      { name: 'Himayat Sagar recharge buffer', weight: 40, impact: 'Strong subsurface baseflow' },
      { name: 'Healthy yield retention', weight: 30, impact: '96% of rated capacity' },
      { name: 'Low pumping duty cycle', weight: 20, impact: '3.5 hrs/day sustainable draw' },
      { name: 'Vegetated catchment', weight: 10, impact: 'High natural percolation' },
    ],
    action: 'Maintain baseline telemetry; protect open catchment buffers from encroachment.',
  },
  {
    id: 'bw-5',
    code: 'BW-W001-K',
    wardName: 'Kapra',
    zone: 'East Zone',
    lat: 17.4961,
    lng: 78.5542,
    boreDepthM: 74,
    waterDepthM: 12.1,
    yieldLpm: 45,
    expectedYieldLpm: 48,
    pumpingHoursPerDay: 4.0,
    riskScore: 26,
    tier: 'Low',
    factors: [
      { name: 'Lake-chain recharge support', weight: 38, impact: 'Kapra Cheruvu proximity' },
      { name: 'Stable static level', weight: 32, impact: '−0.7 m/yr low variability' },
      { name: 'Balanced supply mix', weight: 20, impact: 'Steady HMWSSB trunk feed' },
      { name: 'Moderate extraction', weight: 10, impact: '4.0 hrs/day' },
    ],
    action: 'Continue community lake desilting & rooftop rainwater harvesting upkeep.',
  },
];

const unavailableWeather: WeatherSnapshot = {
  source: 'Weather unavailable', fetchedAt: 'Unavailable', recent30dRainMm: null,
  forecast16dRainMm: null, latestTempMaxC: null, dailySeries: [],
};

export async function fetchHyderabadWeather(): Promise<WeatherSnapshot> {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 5000);
  try {
    const url = 'https://api.open-meteo.com/v1/forecast?latitude=17.3850&longitude=78.4867&daily=temperature_2m_max,precipitation_sum&past_days=30&forecast_days=16&timezone=Asia%2FKolkata';
    const res = await fetch(url, { signal: controller.signal });
    if (!res.ok) return unavailableWeather;
    const data = await res.json();
    const dates = data.daily?.time;
    const amounts = data.daily?.precipitation_sum;
    if (!Array.isArray(dates) || dates.length !== 46 || !Array.isArray(amounts) || amounts.length !== dates.length ||
        !dates.every(day => typeof day === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(day)) ||
        !Number.isFinite(data.latitude) || !Number.isFinite(data.longitude) || data.daily_units?.precipitation_sum !== 'mm') return unavailableWeather;
    const rainDays = dates.map((date: string, i: number) => ({
      date, value: Number.isFinite(amounts[i]) && amounts[i] >= 0 ? Number(amounts[i]) : null,
      forecast: i >= 30,
    }));
    const total = (rows: typeof rainDays) => rows.some(row => row.value === null) ? null :
      Number(rows.reduce((sum,row) => sum + (row.value ?? 0), 0).toFixed(1));
    const temperature = (i: number) => Number.isFinite(data.daily.temperature_2m_max?.[i]) ? Number(data.daily.temperature_2m_max[i]) : null;
    return { source: 'Open-Meteo Live (Hyderabad)', grid:[data.latitude,data.longitude], rainDays,
      fetchedAt:new Date().toISOString(), recent30dRainMm:total(rainDays.slice(0,30)), forecast16dRainMm:total(rainDays.slice(30)),
      latestTempMaxC:temperature(29), dailySeries:rainDays.map((row,i)=>({date:row.date,rainMm:row.value,tempMaxC:temperature(i),isForecast:row.forecast})) };
  } catch { return unavailableWeather; }
  finally { clearTimeout(timeout); }
}

/**
 * Module A: Generates 7-day, 15-day, 30-day short-term forecast + 12-month scenario curve
 * with uncertainty bands, comparing Linear Regression baseline vs Rainfall-Coupled SARIMA/Prophet trajectory.
 */
export function buildShortTermForecast(ward: WardMetric, rainfallPct: number) {
  const rainFactor = (rainfallPct - 50) / 50; // -0.8 (dry) to +0.8 (wet)
  const base = ward.depthM;
  const dailyDrift = ward.declineVel / 365;

  const points = [
    {
      day: 'Day -30',
      actual: Number((base - dailyDrift * 30 - 0.35).toFixed(2)),
      linear: null,
      sarima: null,
      upper: null,
      lower: null,
    },
    {
      day: 'Day -15',
      actual: Number((base - dailyDrift * 15 - 0.12).toFixed(2)),
      linear: null,
      sarima: null,
      upper: null,
      lower: null,
    },
    {
      day: 'Day -7',
      actual: Number((base - dailyDrift * 7 + 0.08).toFixed(2)),
      linear: null,
      sarima: null,
      upper: null,
      lower: null,
    },
    { day: 'Today', actual: base, linear: base, sarima: base, upper: base, lower: base },
    {
      day: '+7 Days',
      actual: null,
      linear: Number((base + dailyDrift * 7).toFixed(2)),
      sarima: Number((ward.proj7d - rainFactor * 0.45).toFixed(2)),
      upper: Number((ward.proj7d - rainFactor * 0.45 + 0.55).toFixed(2)),
      lower: Number((ward.proj7d - rainFactor * 0.45 - 0.55).toFixed(2)),
    },
    {
      day: '+15 Days',
      actual: null,
      linear: Number((base + dailyDrift * 15).toFixed(2)),
      sarima: Number((ward.proj15d - rainFactor * 1.1).toFixed(2)),
      upper: Number((ward.proj15d - rainFactor * 1.1 + 1.05).toFixed(2)),
      lower: Number((ward.proj15d - rainFactor * 1.1 - 1.05).toFixed(2)),
    },
    {
      day: '+30 Days',
      actual: null,
      linear: Number((base + dailyDrift * 30).toFixed(2)),
      sarima: Number((ward.proj30d - rainFactor * 2.3).toFixed(2)),
      upper: Number((ward.proj30d - rainFactor * 2.3 + 1.85).toFixed(2)),
      lower: Number((ward.proj30d - rainFactor * 2.3 - 1.85).toFixed(2)),
    },
  ];
  return points;
}

export function buildAnnualTrajectory(ward: WardMetric, rainfallPct: number) {
  const months = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  const seasonalOffset = [-2.2, -1.7, -1.0, 0.2, 1.4, 2.0, 1.1, 0.2, -0.5, 0.0, 0.7, 1.3];
  const rainShift = ((50 - rainfallPct) / 40) * 2.8;

  return months.map((m, idx) => {
    const base = ward.depthM + seasonalOffset[idx];
    const observed = idx <= 9 ? Number(base.toFixed(1)) : null;
    const projected = Number(Math.max(4, base + (idx >= 7 ? rainShift * ((idx - 6) / 5) : 0)).toFixed(1));
    const upper = Number((projected + 1.1 + idx * 0.08).toFixed(1));
    const lower = Number(Math.max(3, projected - (1.1 + idx * 0.08)).toFixed(1));
    return {
      m,
      actual: observed,
      projected,
      band: [lower, upper] as [number, number],
    };
  });
}
