import { useState, type CSSProperties, type KeyboardEvent } from 'react';
import { Pause, Play, SkipBack, SkipForward } from 'lucide-react';
import { describeRain, formatRainDay, rainAmount, rainfallForPeriod, rainKind,
  type RainDay, type RainPeriod, type RainSample } from '../data/rainfallPresentation';

export function RainTimeline({days, index, todayIndex, sample, metric, playing, reduce, onMetric, onJump, onTogglePlay}: {
  days: RainDay[]; index: number; todayIndex: number; sample: RainSample | null; metric: RainPeriod;
  playing: boolean; reduce: boolean; onMetric: (period: RainPeriod) => void; onJump: (index: number) => void; onTogglePlay: () => void;
}) {
  const last = days.length - 1;
  const split = todayIndex >= 0 && last > 0 ? todayIndex / last : 1;
  return <>
    <div className="mapRainToolbar">
      <div className="mapControlGroup" role="group" aria-label="Rainfall accumulation">
        <button type="button" aria-pressed={metric==='daily'} onClick={() => onMetric('daily')}>Daily</button>
        <button type="button" aria-pressed={metric==='week'} onClick={() => onMetric('week')}>7-day total</button>
      </div>
      <button type="button" aria-label="Previous rainfall day" disabled={index<=0} onClick={() => onJump(index-1)}><SkipBack size={15}/></button>
      <button type="button" aria-label={playing ? 'Pause rainfall timeline' : 'Play rainfall timeline'}
        title={reduce ? 'Playback is off because reduced motion is requested' : undefined}
        disabled={reduce || index<0 || days.length<2} onClick={onTogglePlay}>{playing ? <Pause size={15}/> : <Play size={15}/>}</button>
      <button type="button" aria-label="Next rainfall day" disabled={index<0 || index>=last} onClick={() => onJump(index+1)}><SkipForward size={15}/></button>
      <button type="button" disabled={todayIndex<0 || index===todayIndex} onClick={() => onJump(todayIndex)}>Today</button>
      {sample && <output className="mapTimelineCurrent">{formatRainDay(sample.date)}<span className={sample.forecast ? 'forecast' : ''}>{rainKind(sample, metric)}</span></output>}
    </div>
    {reduce && days.length>0 && <small>Playback is off because reduced motion is requested. Use previous, next or the slider.</small>}
    {days.length>0 && <>
      <div className="mapScrub" style={{'--split':split} as CSSProperties}>
        {todayIndex>=0 && <span className="mapTodayMarker" aria-hidden="true"><b>Today</b></span>}
        <input type="range" aria-label="Rainfall timeline" aria-valuetext={describeRain(sample,metric)}
          min="0" max={last} value={Math.max(0,index)} onChange={event => onJump(Number(event.target.value))}/>
      </div>
      <div className="mapTimelineDates"><span>{formatRainDay(days[0].date)} · past model estimates</span>
        <span>Dashed: forecast to {formatRainDay(days[last].date)}</span></div>
      <select aria-label="Rainfall date" value={days[index]?.date ?? ''} onChange={event => onJump(days.findIndex(day => day.date===event.target.value))}>
        {days.map((day,i) => <option key={day.date} value={day.date}>{day.date}{i===todayIndex ? ' (today)' : ''} · {day.forecast ? 'forecast' : 'model estimate'}</option>)}
      </select>
    </>}
  </>;
}

export function RainSparkline({days, index, todayIndex, metric, select}: {
  days: RainDay[]; index: number; todayIndex: number; metric: RainPeriod; select: (index: number) => void;
}) {
  const [hover, setHover] = useState<number | null>(null);
  const values = days.map((_, i) => rainfallForPeriod(days,i,metric));
  const maximum = Math.max(1, ...values.map(day => day?.value ?? 0));
  const shown = values[hover ?? index] ?? null;
  function keys(event: KeyboardEvent) {
    const next = event.key === 'ArrowLeft' || event.key === 'ArrowDown' ? index - 1 :
      event.key === 'ArrowRight' || event.key === 'ArrowUp' ? index + 1 :
      event.key === 'Home' ? 0 : event.key === 'End' ? days.length - 1 : null;
    if (next === null) return;
    event.preventDefault();
    setHover(null);
    select(Math.min(days.length - 1, Math.max(0, next)));
  }
  return <div className="mapRainSparkline">
    <div className="mapSparkSlider" role="slider" tabIndex={0} aria-label="Rainfall chart day" aria-valuemin={0}
      aria-valuemax={days.length - 1} aria-valuenow={Math.max(0,index)} aria-valuetext={describeRain(values[index] ?? null, metric)}
      onKeyDown={keys}>
      <svg viewBox={'0 0 ' + days.length * 5 + ' 45'} aria-hidden="true" className="mapRainBars" onPointerLeave={() => setHover(null)}>
        <defs><pattern id="rain-forecast-hatch" width="2" height="2" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
          <rect width="2" height="2" fill="#dbe3e6"/><line y2="2" stroke="#3f6178" strokeWidth="1.6"/></pattern></defs>
        {todayIndex >= 0 && <line className="mapSparkSplit" x1={todayIndex * 5 - .5} x2={todayIndex * 5 - .5} y1={0} y2={43}/>}
        {values.map((day,i) => {
          const value = day?.value ?? null;
          const height = value === null ? 0 : Math.max(.8, value / maximum * 35);
          return <g key={days[i].date} onClick={() => select(i)} onPointerEnter={() => setHover(i)}>
            <rect x={i * 5} y={0} width={5} height={45} fill="transparent"/>
            {i === index && <rect x={i * 5 - .5} y={1} width={5} height={42} fill="#14282c14"/>}
            {value !== null && <rect x={i * 5} y={39 - height} width={4} height={height}
              fill={day?.forecast ? 'url(#rain-forecast-hatch)' : '#5c7994'} stroke={i===index ? '#14282c' : 'none'} strokeWidth=".7"/>}
            {value === null && <path d={'M' + i * 5 + ' 42h4'} stroke="#5f6763" strokeWidth="2" strokeDasharray="1.5 1"/>}
          </g>;
        })}
      </svg>
    </div>
    <p className="mapSparkReadout">{shown ? formatRainDay(shown.date) + ' · ' + rainAmount(shown, metric) + ' · ' + rainKind(shown, metric) : 'Unavailable'}</p>
    <small>Grid point {metric === 'week' ? '7-day totals' : 'daily values'}. Solid: past model estimate. Hatched: forecast.{values.some(day => day?.value == null) ? ' Dashed baseline: unavailable.' : ''} Dashed vertical line: today. Arrow keys move by day.</small>
    <details className="mapRainTable"><summary>Rainfall values as text</summary>
      <div tabIndex={0} role="region" aria-label="Rainfall values table">
        <table><thead><tr><th scope="col">Date (IST)</th><th scope="col">Amount</th><th scope="col">Type</th></tr></thead>
          <tbody>{values.map((day,i) => day && <tr key={day.date} aria-current={i===index ? 'date' : undefined}>
            <th scope="row">{formatRainDay(day.date)}</th><td>{rainAmount(day, metric)}</td><td>{day.forecast ? (metric==='week' ? 'Includes forecast' : 'Forecast') : 'Past'}</td>
          </tr>)}</tbody></table>
      </div>
    </details>
  </div>;
}
