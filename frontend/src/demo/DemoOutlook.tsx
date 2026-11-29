import { useState } from 'react';
import { demoStations, forecast, type DemoStation } from './data';

const dateText = new Intl.DateTimeFormat('en-GB', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' });
const horizons = [[14, '14 days'], [30, '30 days'], [365, '12 months']] as const;
const rainfallChoices = [[10, 'Dry season'], [50, 'Typical'], [90, 'Wet season']] as const;

/** Simulated depth outlook. Depth is drawn downward: lower on the chart means deeper water. */
export function DemoOutlook({ stationId }: { stationId: string }) {
  const [horizon, setHorizon] = useState<number>(14);
  const [rainfall, setRainfall] = useState<number>(50);
  const station: DemoStation | undefined = demoStations().find(s => s.id === stationId);
  if (!station) return null;
  const ahead = forecast(station, horizon, rainfall);
  const past = station.days.slice(-(horizon === 365 ? 180 : horizon === 30 ? 60 : 42));
  const values = [...past.map(d => d.depth), ...ahead.flatMap(p => [p.low, p.high])];
  const min = Math.min(...values), max = Math.max(...values), total = past.length + ahead.length - 1;
  const x = (i: number) => 56 + i / total * 628;
  const y = (depth: number) => 16 + (depth - min) / (max - min || 1) * 208;
  const line = (points: [number, number][]) => points.map(([i, d], n) => (n ? 'L' : 'M') + x(i).toFixed(1) + ' ' + y(d).toFixed(1)).join(' ');
  const start = past.length - 1;
  const band = line([[start, station.depth], ...ahead.map((p, i) => [start + i + 1, p.low] as [number, number])]) + ' ' +
    [...ahead].reverse().map((p, i) => 'L' + x(start + ahead.length - i).toFixed(1) + ' ' + y(p.high).toFixed(1)).join(' ') + ' Z';
  const end = ahead[ahead.length - 1];
  const change = end.depth - station.depth;
  return <section className="demoOutlook" aria-label="Demonstration groundwater forecast" data-testid="demo-outlook">
    <div className="demoOutlookHead"><h3>Groundwater forecast</h3><span className="demoTag">Simulated</span></div>
    <div className="demoControls">
      <div role="group" aria-label="Forecast horizon">{horizons.map(([value, label]) =>
        <button key={value} type="button" aria-pressed={horizon === value} onClick={() => setHorizon(value)}>{label}</button>)}</div>
      <div role="group" aria-label="Rainfall scenario">{rainfallChoices.map(([value, label]) =>
        <button key={value} type="button" aria-pressed={rainfall === value} onClick={() => setRainfall(value)}>{label}</button>)}</div>
    </div>
    <p className="demoHeadline"><strong>{end.depth.toFixed(2)} m</strong> below ground by {dateText.format(new Date(end.day))}: the water level
      {Math.abs(change) < .005 ? ' holds steady' : change > 0 ? ' falls ' + change.toFixed(2) + ' m' : ' rises ' + Math.abs(change).toFixed(2) + ' m'}.
      Range {end.low.toFixed(2)} to {end.high.toFixed(2)} m.</p>
    <svg viewBox="0 0 700 260" role="img" aria-label={'Recent depths and a simulated ' + horizon + '-day forecast with its range'}>
      {[0, 1, 2, 3].map(i => { const v = min + (max - min) * i / 3; return <g key={i}>
        <line className="demoGrid" x1={56} x2={684} y1={y(v)} y2={y(v)}/><text x={48} y={y(v) + 4} textAnchor="end">{v.toFixed(1)}</text></g>; })}
      <path className="demoBand" d={band}/>
      <path className="demoPast" d={line(past.map((d, i) => [i, d.depth]))}/>
      <path className="demoAhead" d={line([[start, station.depth], ...ahead.map((p, i) => [start + i + 1, p.depth] as [number, number])])}/>
      <line className="demoNow" x1={x(start)} x2={x(start)} y1={10} y2={230}/>
      <text x={56} y={250}>{dateText.format(new Date(past[0].day))}</text>
      <text x={x(start)} y={250} textAnchor="middle">Latest</text>
      <text x={684} y={250} textAnchor="end">{dateText.format(new Date(end.day))}</text>
    </svg>
    <p className="demoKey"><span><i className="past"/>Recent depth</span><span><i className="ahead"/>Forecast</span><span><i className="band"/>Likely range</span>
      <span>Depth in metres; deeper is lower.</span></p>
  </section>;
}
