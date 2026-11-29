export type MapLayerMode = 'availability' | 'wsi' | 'borewell' | 'recharge' | 'rainfall' | 'exploitation';
export type ForecastHorizon = 'current' | '7d' | '15d' | '30d';
export type RiskTierFilter = 'all' | 'critical' | 'watch' | 'healthy';

export interface WardMetric {
  id: string;
  wardNo: string;
  fullName: string;
  name: string;
  zone: string;
  lat: number;
  lng: number;
  waterHealth: number; // 0-100 (higher = greener / more water available)
  depthM: number; // metres below ground level
  declineVel: number; // m/year
  borewellRisk: number; // 0-100%
  daysToCritical: number;
  wsi: number; // Water Stress Index % = max(0, Demand - Supply)/Demand * 100
  wsi30d: number;
  demandMld: number;
  supplyMld: number;
  deficitMld: number;
  municipalMld: number;
  borewellMld: number;
  tankerMld: number;
  recycledMld: number;
  populationK: number;
  rechargeScore: number;
  proj7d: number;
  proj15d: number;
  proj30d: number;
}

export interface WeatherSnapshot {
  grid?: [number, number];
  rainDays?: {date:string; value:number | null; forecast:boolean}[];
  source: 'Open-Meteo Live (Hyderabad)' | 'Weather unavailable' | 'Demonstration weather';
  /** Demo Mode only: days whose rainfall is synthetic. */
  syntheticDates?: string[];
  fetchedAt: string;
  recent30dRainMm: number | null;
  forecast16dRainMm: number | null;
  latestTempMaxC: number | null;
  dailySeries: Array<{
    date: string;
    rainMm: number | null;
    tempMaxC: number | null;
    isForecast: boolean;
  }>;
}

export interface BorewellSample {
  id: string;
  code: string;
  wardName: string;
  zone: string;
  lat: number;
  lng: number;
  boreDepthM: number;
  waterDepthM: number;
  yieldLpm: number;
  expectedYieldLpm: number;
  pumpingHoursPerDay: number;
  riskScore: number;
  tier: 'High' | 'Medium' | 'Low';
  factors: Array<{ name: string; weight: number; impact: string }>;
  action: string;
}

export interface MonitoringStation {
  id: string;
  name: string;
  agency: string;
  lat: number;
  lng: number;
  latestDepthM: number;
  trend: 'Declining' | 'Stable' | 'Recovering';
}
