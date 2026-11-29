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
  const tooltipProps = {
    contentStyle: { background: '#f4ead3', border: '1px solid #827769', borderRadius: 4, color: '#14282c', fontSize: 12 },
    labelStyle: { color: '#14282c', fontWeight: 700 },
    itemStyle: { color: '#14282c' },
    formatter: (value: number, name: string) => [`${value} m below ground`, name] as [string, string],
  };

  const shortTermData = useMemo(
    () => buildShortTermForecast(selectedWard, rain),
    [selectedWard, rain]
  );

  const annualData = useMemo(
    () => buildAnnualTrajectory(selectedWard, rain),
    [selectedWard, rain]
  );

  const startDepth=selectedWard.depthM;
  const endDepth=(forecastMode==='short' ? shortTermData[shortTermData.length-1]?.sarima : annualData[annualData.length-1]?.projected) ?? null;
  const depthChange=endDepth===null ? null : endDepth-startDepth;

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
            <label>Illustrative scenario</label>
            <h2>7, 15 &amp; 30-day illustrative depth curves</h2>
          </div>
          <p>
            Illustrative groundwater depth curves for <strong>{selectedWard.name}</strong>, {selectedWard.zone}. Not a forecast or a measurement.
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

        <div className="scenarioHeadline" data-testid="scenario-headline" aria-live="polite">
          <small>Illustrative scenario, not a forecast · {scenarioName} · {forecastMode==='short'?'today to +30 days':'October reference to December'}</small>
          {endDepth!==null && depthChange!==null && <strong key={endDepth} className="waterMeasure">
            {startDepth.toFixed(2)} m → {endDepth.toFixed(2)} m below ground
          </strong>}
          {depthChange!==null && <p>{Math.abs(depthChange)<.005?'Depth stays about the same in this scenario.':
            'In this scenario, water is about '+Math.abs(depthChange).toFixed(2)+' m '+(depthChange>0?'deeper.':'shallower.')}</p>}
        </div>

        <div className="forecastLayout">
          <RevealBlock className="panel chartPanel">
            <div className="panelHead">
              <div>
                <small>{selectedWard.fullName} · depth below ground</small>
                <h3>
                  {forecastMode === 'short'
                    ? 'Illustrative groundwater depth curve'
                    : '12-month illustrative seasonal curve'}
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
              <span><i className="legendMark" style={{ color: '#193d45' }} aria-hidden="true" />Illustrative history</span>
              {forecastMode === 'short' && (
                <span><i className="legendMark dashed" style={{ color: '#68737a' }} aria-hidden="true" />Linear baseline</span>
              )}
              <span><i className="legendMark" style={{ color: scenarioColor }} aria-hidden="true" />Scenario · {scenarioName}</span>
              {forecastMode === 'short' && (
                <span><i className="legendMark band" style={{ color: scenarioColor }} aria-hidden="true" />Illustrative range edge</span>
              )}
            </div>
            <p className="chartAxisNote">Depth in metres below ground. The axis is inverted: deeper water is drawn lower.</p>

            <div className="chart">
              <ResponsiveContainer width="100%" height="100%">
                {forecastMode === 'short' ? (
                  <ComposedChart
                    data={shortTermData}
                    margin={{ top: 12, right: 16, left: -8, bottom: 0 }}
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
                      stroke="#b9b5a7"
                      strokeDasharray="2 5"
                      vertical={false}
                    />
                    <XAxis
                      dataKey="day"
                      tick={{ fill: '#544e43', fontSize: 10 }}
                      axisLine={false}
                      tickLine={false}
                    />
                    <YAxis reversed unit=" m"
                      domain={[
                        (dataMin: number) => Math.floor(dataMin - 1.5),
                        (dataMax: number) => Math.ceil(dataMax + 1.5),
                      ]}
                      tick={{ fill: '#544e43', fontSize: 10 }}
                      axisLine={false}
                      tickLine={false}
                    />
                    <Tooltip {...tooltipProps} />
                    <ReferenceLine
                      x="Today"
                      stroke="#c0bbbc"
                      strokeDasharray="4 4"
                    />
                    <Area
                      dataKey="upper"
                      name="Illustrative range edge"
                      type="monotone"
                      stroke="transparent"
                      fill={scenarioColor}
                      fillOpacity={0.07}
                      isAnimationActive={false}
                      connectNulls
                    />
                    <Area
                      dataKey="sarima"
                      name="Scenario depth"
                      type="monotone"
                      stroke={scenarioColor}
                      strokeWidth={2.5}
                      dot={{ r: 3.5, fill: '#f4ead3', stroke: scenarioColor, strokeWidth: 2 }}
                      fill="url(#sarimaFill)"
                      isAnimationActive={false}
                      connectNulls
                    />
                    <Line
                      dataKey="linear"
                      name="Linear baseline"
                      type="monotone"
                      stroke="#68737a"
                      strokeWidth={2}
                      strokeDasharray="6 4"
                      dot={{ r: 2.5, fill: '#68737a' }}
                      isAnimationActive={false}
                      connectNulls
                    />
                    <Line
                      dataKey="actual"
                      name="Illustrative history"
                      type="monotone"
                      stroke="#193d45"
                      strokeWidth={2.5}
                      dot={{ r: 3.5, fill: '#193d45' }}
                      isAnimationActive={false}
                      connectNulls
                    />
                  </ComposedChart>
                ) : (
                  <ComposedChart
                    data={annualData}
                    margin={{ top: 12, right: 16, left: -8, bottom: 0 }}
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
                      stroke="#b9b5a7"
                      strokeDasharray="2 5"
                      vertical={false}
                    />
                    <XAxis
                      dataKey="m"
                      tick={{ fill: '#544e43', fontSize: 10 }}
                      axisLine={false}
                      tickLine={false}
                    />
                    <YAxis reversed unit=" m"
                      domain={[
                        (dataMin: number) => Math.floor(dataMin - 1.5),
                        (dataMax: number) => Math.ceil(dataMax + 1.5),
                      ]}
                      tick={{ fill: '#544e43', fontSize: 10 }}
                      axisLine={false}
                      tickLine={false}
                    />
                    <Tooltip {...tooltipProps} />
                    <ReferenceLine
                      x="Oct"
                      stroke="#c0bbbc"
                      strokeDasharray="4 4"
                    />
                    <Area
                      dataKey="projected"
                      name="Scenario depth"
                      type="monotone"
                      stroke={scenarioColor}
                      strokeWidth={2.5}
                      dot={{ r: 3, fill: '#f4ead3', stroke: scenarioColor, strokeWidth: 2 }}
                      fill="url(#annFill)"
                      isAnimationActive={false}
                    />
                    <Line
                      dataKey="actual"
                      name="Illustrative history"
                      type="monotone"
                      stroke="#193d45"
                      strokeWidth={2.5}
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
                <small>ILLUSTRATIVE START</small>
                <b>{selectedWard.depthM} m</b>
              </div>
              <div>
                <small>+7 DAY SCENARIO</small>
                <b>{shortTermData[4].sarima} m</b>
              </div>
              <div>
                <small>+15 DAY SCENARIO</small>
                <b>{shortTermData[5].sarima} m</b>
              </div>
              <div>
                <small>+30 DAY SCENARIO</small>
                <b>{shortTermData[6].sarima} m</b>
              </div>
            </div>
          </RevealBlock>

          <RevealBlock delay={0.1}>
            <TiltCard className="panel scenario">
              <small>Rainfall assumption</small>
              <h3>
                Monsoon scenario for <em>{selectedWard.name}</em>
              </h3>
              <p>
                Change the assumed rainfall to see how the illustrative curve changes.
              </p>

              <div className="scenarioPresets" role="group" aria-label="Illustrative rainfall presets">
                {([[20,'Dry'],[50,'Normal'],[80,'Wet']] as const).map(([value,label])=><button key={value}
                  type="button" aria-pressed={rain===value} onClick={()=>setRain(value)}>{label}</button>)}
              </div>
              <div className="rain">
                <CloudRain size={25} />
                <div>
                  <b>{rain}%</b>
                  <small>of normal Hyderabad monsoon rainfall</small>
                </div>
              </div>

              <input
                aria-label="Illustrative rainfall assumption"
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
                  <span>+30d scenario depth</span>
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
                ⓘ Illustrative formula, not a forecast. The range edge shows no
                measured or statistical uncertainty.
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
