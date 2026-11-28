import { useMemo, useState } from 'react';
import {
  Area,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ComposedChart,
  Line,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import {
  AlertTriangle,
  CloudRain,
  Droplets,
  Gauge,
  ShieldAlert,
  Sparkles,
  ThermometerSun,
} from 'lucide-react';
import {
  BOREWELL_SAMPLES,
  buildAnnualTrajectory,
  buildShortTermForecast,
  HYDERABAD_WARDS,
} from '../data/hyderabadEngine';
import { WardMetric, WeatherSnapshot } from '../types/water';
import { RevealBlock, TiltCard, WordReveal } from './MotionPrimitives';

interface ModulesSectionProps {
  selectedWard: WardMetric;
  onSelectWard: (ward: WardMetric) => void;
  weather: WeatherSnapshot;
  rain: number;
  setRain: (v: number) => void;
  compact?: boolean;
}

export function ModulesSection({
  selectedWard,
  onSelectWard,
  weather,
  rain,
  setRain,
  compact = false,
}: ModulesSectionProps) {
  const [forecastMode, setForecastMode] = useState<'short' | 'annual'>('short');
  const [selectedBwId, setSelectedBwId] = useState(BOREWELL_SAMPLES[0].id);

  const scenario = rain < 34 ? 'dry' : rain > 66 ? 'wet' : 'normal';
  const scenarioName =
    scenario === 'dry'
      ? 'Dry monsoon'
      : scenario === 'wet'
      ? 'Wet monsoon'
      : 'Normal monsoon';
  const scenarioColor =
    scenario === 'dry' ? '#1c393f' : scenario === 'wet' ? '#687c72' : '#8e824c';

  const shortTermData = useMemo(
    () => buildShortTermForecast(selectedWard, rain),
    [selectedWard, rain]
  );

  const annualData = useMemo(
    () => buildAnnualTrajectory(selectedWard, rain),
    [selectedWard, rain]
  );

  const selectedBw =
    BOREWELL_SAMPLES.find((b) => b.id === selectedBwId) || BOREWELL_SAMPLES[0];

  // Top stressed wards for Module C ranking
  const topStressedWards = useMemo(
    () =>
      [...HYDERABAD_WARDS]
        .sort((a, b) => b.wsi - a.wsi || a.waterHealth - b.waterHealth)
        .slice(0, 6),
    []
  );

  const supplyBreakdown = [
    { name: 'Municipal', value: selectedWard.municipalMld, color: '#1c393f' },
    { name: 'Borewell', value: selectedWard.borewellMld, color: '#b8a85d' },
    { name: 'Tanker', value: selectedWard.tankerMld, color: '#8e824c' },
    { name: 'Recycled', value: selectedWard.recycledMld, color: '#687c72' },
  ];

  const supplyRatio =
    selectedWard.demandMld > 0
      ? Math.round((selectedWard.supplyMld / selectedWard.demandMld) * 100)
      : 100;

  return (
    <>
      {/* SECTION 04: MODULE A — GROUNDWATER FORECASTING & LIVE RAINFALL */}
      <section className="section wrap" id="ward-scenarios">
        <div className="sectionTitle">
          <div>
            <label>Groundwater forecast</label>
            <h2>7, 15 &amp; 30-day groundwater outlook</h2>
          </div>
          <p>
            Illustrative groundwater depth projections for <strong>{selectedWard.name}</strong>, {selectedWard.zone}.
          </p>
        </div>

        {/* Live Hyderabad Weather Strip */}
        {!compact && <RevealBlock>
          <div className="weatherStrip panel">
            <div className="weatherBadge">
              <span className="dotLive" />
              <span>{weather.source}</span>
              <small>Updated {weather.fetchedAt}</small>
            </div>
            <div className="weatherStats">
              <div>
                <CloudRain size={15} />
                <span>Past 30 days · modeled rain</span>
                <b>{weather.recent30dRainMm === null ? 'Unavailable' : weather.recent30dRainMm + ' mm'}</b>
              </div>
              <div>
                <Sparkles size={15} />
                <span>16d Forecast Rain:</span>
                <b>{weather.forecast16dRainMm === null ? 'Unavailable' : weather.forecast16dRainMm + ' mm'}</b>
              </div>
              <div>
                <ThermometerSun size={15} />
                <span>Hyderabad Max Temp:</span>
                <b>{weather.latestTempMaxC === null ? 'Unavailable' : weather.latestTempMaxC + ' °C'}</b>
              </div>
            </div>
          </div>
        </RevealBlock>}

        <div className="forecastLayout">
          <RevealBlock className="panel chartPanel">
            <div className="panelHead">
              <div>
                <small>{selectedWard.fullName} · depth below ground</small>
                <h3>
                  {forecastMode === 'short'
                    ? 'Groundwater depth projection'
                    : '12-Month Seasonal Aquifer Trajectory'}
                </h3>
              </div>
              <div className="tabs inlineTabs">
                <button
                  type="button"
                  className={forecastMode === 'short' ? 'active' : ''}
                  onClick={() => setForecastMode('short')}
                >
                  7 / 15 / 30-Day
                </button>
                <button
                  type="button"
                  className={forecastMode === 'annual' ? 'active' : ''}
                  onClick={() => setForecastMode('annual')}
                >
                  12-Month
                </button>
              </div>
            </div>

            <div className="chartLegend">
              <span>— Illustrative history (m bgl)</span>
              {forecastMode === 'short' && (
                <span style={{ color: '#94a3b8' }}>- - Linear Baseline</span>
              )}
              <span style={{ color: scenarioColor }}>
                — Scenario / {scenarioName}
              </span>
              <span>▰ Illustrative range</span>
            </div>

            <div className="chart">
              <ResponsiveContainer width="100%" height="100%">
                {forecastMode === 'short' ? (
                  <ComposedChart
                    data={shortTermData}
                    margin={{ top: 12, right: 16, left: -14, bottom: 0 }}
                  >
                    <defs>
                      <linearGradient id="sarimaFill" x1="0" y1="0" x2="0" y2="1">
                        <stop
                          offset="0%"
                          stopColor={scenarioColor}
                          stopOpacity={0.12}
                        />
                        <stop
                          offset="100%"
                          stopColor={scenarioColor}
                          stopOpacity={0.02}
                        />
                      </linearGradient>
                    </defs>
                    <CartesianGrid
                      stroke="#353537"
                      strokeDasharray="3 5"
                      vertical={false}
                    />
                    <XAxis
                      dataKey="day"
                      tick={{ fill: '#969193', fontSize: 10 }}
                      axisLine={false}
                      tickLine={false}
                    />
                    <YAxis
                      domain={[
                        (dataMin: number) => Math.floor(dataMin - 1.5),
                        (dataMax: number) => Math.ceil(dataMax + 1.5),
                      ]}
                      tick={{ fill: '#969193', fontSize: 10 }}
                      axisLine={false}
                      tickLine={false}
                    />
                    <Tooltip
                      contentStyle={{
                        background: '#202022',
                        border: '1px solid #454447',
                        borderRadius: 9,
                        color: '#f0eeee',
                        fontSize: 12,
                      }}
                    />
                    <ReferenceLine
                      x="Today"
                      stroke="#c0bbbc"
                      strokeDasharray="4 4"
                    />
                    <Area
                      dataKey="upper"
                      type="monotone"
                      stroke="transparent"
                      fill={scenarioColor}
                      fillOpacity={0.07}
                      isAnimationActive={false}
                      connectNulls
                    />
                    <Area
                      dataKey="sarima"
                      type="monotone"
                      stroke={scenarioColor}
                      strokeWidth={3}
                      fill="url(#sarimaFill)"
                      isAnimationActive={false}
                      connectNulls
                    />
                    <Line
                      dataKey="linear"
                      type="monotone"
                      stroke="#cbd5e1"
                      strokeWidth={2}
                      strokeDasharray="6 4"
                      dot={{ r: 2.5, fill: '#cbd5e1' }}
                      isAnimationActive={false}
                      connectNulls
                    />
                    <Line
                      dataKey="actual"
                      type="monotone"
                      stroke="#f0eeee"
                      strokeWidth={2.5}
                      dot={{ r: 3.5, fill: '#f0eeee' }}
                      isAnimationActive={false}
                      connectNulls
                    />
                  </ComposedChart>
                ) : (
                  <ComposedChart
                    data={annualData}
                    margin={{ top: 12, right: 16, left: -14, bottom: 0 }}
                  >
                    <defs>
                      <linearGradient id="annFill" x1="0" y1="0" x2="0" y2="1">
                        <stop
                          offset="0%"
                          stopColor={scenarioColor}
                          stopOpacity={0.12}
                        />
                        <stop
                          offset="100%"
                          stopColor={scenarioColor}
                          stopOpacity={0}
                        />
                      </linearGradient>
                    </defs>
                    <CartesianGrid
                      stroke="#353537"
                      strokeDasharray="3 5"
                      vertical={false}
                    />
                    <XAxis
                      dataKey="m"
                      tick={{ fill: '#969193', fontSize: 10 }}
                      axisLine={false}
                      tickLine={false}
                    />
                    <YAxis
                      domain={[
                        (dataMin: number) => Math.floor(dataMin - 1.5),
                        (dataMax: number) => Math.ceil(dataMax + 1.5),
                      ]}
                      tick={{ fill: '#969193', fontSize: 10 }}
                      axisLine={false}
                      tickLine={false}
                    />
                    <Tooltip
                      contentStyle={{
                        background: '#202022',
                        border: '1px solid #454447',
                        borderRadius: 9,
                        color: '#f0eeee',
                        fontSize: 12,
                      }}
                    />
                    <ReferenceLine
                      x="Oct"
                      stroke="#c0bbbc"
                      strokeDasharray="4 4"
                    />
                    <Area
                      dataKey="projected"
                      type="monotone"
                      stroke={scenarioColor}
                      strokeWidth={3}
                      fill="url(#annFill)"
                    />
                    <Line
                      dataKey="actual"
                      type="monotone"
                      stroke="#f0eeee"
                      strokeWidth={2.2}
                      dot={false}
                      isAnimationActive={false}
                      connectNulls
                    />
                  </ComposedChart>
                )}
              </ResponsiveContainer>
            </div>

            <div className="horizonSummary">
              <div>
                <small>CURRENT DEPTH</small>
                <b>{selectedWard.depthM} m</b>
              </div>
              <div>
                <small>+7 DAY EST.</small>
                <b>{shortTermData[4].sarima} m</b>
              </div>
              <div>
                <small>+15 DAY EST.</small>
                <b>{shortTermData[5].sarima} m</b>
              </div>
              <div>
                <small>+30 DAY EST.</small>
                <b>{shortTermData[6].sarima} m</b>
              </div>
            </div>
          </RevealBlock>

          <RevealBlock delay={0.1}>
            <TiltCard className="panel scenario">
              <small>Rainfall assumption</small>
              <h3>
                Monsoon outlook for <em>{selectedWard.name}</em>
              </h3>
              <p>
                Change the assumed rainfall to see how the scenario curve changes.
              </p>

              <div className="rain">
                <CloudRain size={25} />
                <div>
                  <b>{rain}%</b>
                  <small>of normal Hyderabad monsoon rainfall</small>
                </div>
              </div>

              <input
                type="range"
                min="10"
                max="90"
                value={rain}
                onChange={(e) => setRain(+e.target.value)}
                style={
                  {
                    '--fill': `${((rain - 10) / 80) * 100}%`,
                  } as React.CSSProperties
                }
              />
              <div className="rangeLabels">
                <span>10% · Severe Dry</span>
                <span>50% · Normal</span>
                <span>90% · Surplus Wet</span>
              </div>

              <div className="result">
                <small>ACTIVE SCENARIO</small>
                <b style={{ color: scenarioColor }}>{scenarioName}</b>
                <div>
                  <span>+30d projected depth</span>
                  <strong>{shortTermData[6].sarima} m bgl</strong>
                </div>
                <div>
                  <span>Decline velocity</span>
                  <strong>−{selectedWard.declineVel} m/yr</strong>
                </div>
                <div>
                  <span>Risk trajectory</span>
                  <strong>
                    {scenario === 'dry'
                      ? 'Accelerating Red'
                      : scenario === 'wet'
                      ? 'Recovering Green'
                      : selectedWard.waterHealth < 45
                      ? 'Elevated Stress'
                      : 'Moderate'}
                  </strong>
                </div>
              </div>

              <p className="disclaimer">
                ⓘ Illustrative baseline-calibrated model. Forecast intervals widen with
                distance from piezometers.
              </p>
            </TiltCard>
          </RevealBlock>
        </div>
      </section>

      {!compact && <>
      {/* SECTION 05: MODULE B (BOREWELL RISK) & MODULE C (COMMUNITY WATER STRESS) */}
      <section className="section ground" id="modules">
        <div className="wrap">
          <div className="sectionTitle">
            <div>
              <label>05 / MODULES B & C · BOREWELLS & COMMUNITY WATER BALANCE</label>
              <h2>
                <WordReveal
                  text="From individual borewells to neighbourhood deficits."
                  accentWord="neighbourhood"
                />
              </h2>
            </div>
            <p>
              Module B flags vulnerable borewells with transparent risk factors; Module C
              computes exact community Water Deficit and Water Stress Index (WSI).
            </p>
          </div>

          <div className="dualModuleGrid">
            {/* MODULE B: BOREWELL FAILURE RISK */}
            <RevealBlock>
              <TiltCard className="panel moduleCard">
                <div className="panelHead">
                  <div>
                    <small>MODULE B · BOREWELL RISK INTELLIGENCE</small>
                    <h3>Transparent indicator risk scoring</h3>
                  </div>
                  <span className="pill amber">RULE-BASED TRANSPARENT SCORING</span>
                </div>

                <div className="bwSelector">
                  {BOREWELL_SAMPLES.map((bw) => (
                    <button
                      key={bw.id}
                      type="button"
                      onClick={() => setSelectedBwId(bw.id)}
                      className={`bwChip ${selectedBwId === bw.id ? 'active' : ''} ${bw.tier.toLowerCase()}`}
                    >
                      <span className="bwDot" />
                      <span>{bw.wardName}</span>
                      <b>{bw.riskScore}%</b>
                    </button>
                  ))}
                </div>

                <div className="bwMainBox">
                  <div className="bwTopRow">
                    <div>
                      <small>
                        {selectedBw.code} · {selectedBw.zone}
                      </small>
                      <h4>
                        {selectedBw.wardName} Borewell ({selectedBw.boreDepthM}m depth)
                      </h4>
                    </div>
                    <span
                      className={`pill ${
                        selectedBw.tier === 'High'
                          ? 'red'
                          : selectedBw.tier === 'Medium'
                          ? 'amber'
                          : 'green'
                      }`}
                    >
                      {selectedBw.tier.toUpperCase()} RISK · {selectedBw.riskScore}%
                    </span>
                  </div>

                  <div className="bwKpis">
                    <div>
                      <small>Current vs Rated Yield</small>
                      <b>
                        {selectedBw.yieldLpm} / {selectedBw.expectedYieldLpm} LPM
                      </b>
                    </div>
                    <div>
                      <small>Water Level</small>
                      <b>{selectedBw.waterDepthM} m bgl</b>
                    </div>
                    <div>
                      <small>Pumping Load</small>
                      <b>{selectedBw.pumpingHoursPerDay} hrs/day</b>
                    </div>
                  </div>

                  <div className="factorList">
                    <small>CONTRIBUTING RISK FACTORS</small>
                    {selectedBw.factors.map((f) => (
                      <div key={f.name} className="factorRow">
                        <div className="factorHead">
                          <span>{f.name}</span>
                          <b>{f.impact}</b>
                        </div>
                        <div className="factorBar">
                          <div style={{ width: `${Math.min(100, f.weight * 2.3)}%` }} />
                        </div>
                      </div>
                    ))}
                  </div>

                  <div className="bwAction">
                    <ShieldAlert size={15} />
                    <span>
                      <strong>Preventive action:</strong> {selectedBw.action}
                    </span>
                  </div>
                  <p className="disclaimer">
                    ⓘ Per project guidelines: labeled failure records are unavailable in
                    this frontend demo, so Module B uses transparent measurable
                    indicators rather than fabricated ML labels.
                  </p>
                </div>
              </TiltCard>
            </RevealBlock>

            {/* MODULE C: COMMUNITY WATER STRESS */}
            <RevealBlock delay={0.1}>
              <TiltCard className="panel moduleCard">
                <div className="panelHead">
                  <div>
                    <small>MODULE C · COMMUNITY WATER BALANCE</small>
                    <h3>{selectedWard.name} Water Stress Index</h3>
                  </div>
                  <span
                    className={`pill ${
                      selectedWard.wsi >= 22
                        ? 'red'
                        : selectedWard.wsi >= 10
                        ? 'amber'
                        : 'green'
                    }`}
                  >
                    WSI: {selectedWard.wsi}%
                  </span>
                </div>

                <div className="wsiFormulaBox">
                  <code>
                    WSI = [max(0, Demand {selectedWard.demandMld} MLD − Supply{' '}
                    {selectedWard.supplyMld} MLD) / {selectedWard.demandMld}] × 100 ={' '}
                    <b>{selectedWard.wsi}%</b>
                  </code>
                </div>

                <div className="balanceSummary">
                  <div>
                    <small>DAILY DEMAND</small>
                    <b>{selectedWard.demandMld} MLD</b>
                    <span>~{selectedWard.populationK}k residents</span>
                  </div>
                  <div>
                    <small>TOTAL SUPPLY</small>
                    <b>{selectedWard.supplyMld} MLD</b>
                    <span>{supplyRatio}% of requirement</span>
                  </div>
                  <div>
                    <small>WATER DEFICIT</small>
                    <b style={{ color: selectedWard.deficitMld > 0 ? '#f87171' : '#34d399' }}>
                      {selectedWard.deficitMld} MLD
                    </b>
                    <span>+30d WSI est: {selectedWard.wsi30d}%</span>
                  </div>
                </div>

                <div className="miniBarChart">
                  <ResponsiveContainer width="100%" height={145}>
                    <BarChart
                      data={supplyBreakdown}
                      layout="vertical"
                      margin={{ top: 4, right: 20, left: 10, bottom: 4 }}
                    >
                      <XAxis type="number" hide />
                      <YAxis
                        type="category"
                        dataKey="name"
                        width={72}
                        tick={{ fill: '#b8d1f3', fontSize: 11 }}
                        axisLine={false}
                        tickLine={false}
                      />
                      <Tooltip
                        formatter={(v: number) => [`${v} MLD`, 'Supply']}
                        contentStyle={{
                          background: '#06183c',
                          border: '1px solid #28519a',
                          borderRadius: 8,
                          color: '#eaf5ff',
                          fontSize: 12,
                        }}
                      />
                      <Bar dataKey="value" radius={[0, 6, 6, 0]} barSize={16}>
                        {supplyBreakdown.map((entry) => (
                          <Cell key={entry.name} fill={entry.color} />
                        ))}
                      </Bar>
                    </BarChart>
                  </ResponsiveContainer>
                </div>

                <div className="priorityTable">
                  <small>PRIORITY VULNERABLE WARDS (CLICK TO INSPECT ON MAP)</small>
                  <div className="priorityList">
                    {topStressedWards.map((w) => (
                      <button
                        key={w.id}
                        type="button"
                        onClick={() => {
                          onSelectWard(w);
                          document
                            .getElementById('groundwater')
                            ?.scrollIntoView({ behavior: 'smooth' });
                        }}
                        className={`priorityRow ${
                          w.id === selectedWard.id ? 'selected' : ''
                        }`}
                      >
                        <span className="pName">
                          <AlertTriangle size={12} color="#f87171" />
                          {w.name}
                          <small>{w.zone}</small>
                        </span>
                        <span className="pMetrics">
                          <b>WSI {w.wsi}%</b>
                          <small>{w.deficitMld} MLD gap</small>
                        </span>
                      </button>
                    ))}
                  </div>
                </div>
              </TiltCard>
            </RevealBlock>
          </div>
        </div>
      </section>
      </>}
    </>
  );
}
