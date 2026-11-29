import { useEffect, useRef, useState } from 'react';
import type { KeyboardEvent, ReactNode } from 'react';

interface DailyDepth { day: string; depth: number | null }

export function ChartState({state,children,onRetry,retryLabel='Retry'}: {
  state: 'loading' | 'unavailable' | 'partial'; children: ReactNode; onRetry?: () => void; retryLabel?: string;
}) {
  return <div className="chartState" data-testid="chart-state" data-state={state}
    role={state==='unavailable' && onRetry ? 'alert' : 'status'}>
    <span>{children}</span>
    {onRetry && <> <button type="button" onClick={onRetry}>{retryLabel}</button></>}
  </div>;
}

const dayMs = 86400000;
const height = 260;
const margin = {top:14, right:14, bottom:44, left:62};
const axisDate = new Intl.DateTimeFormat('en-GB',{day:'numeric',month:'short',year:'numeric',timeZone:'UTC'});

export function DepthHistory({rows,simulated=false}: {rows: DailyDepth[]; simulated?: boolean}) {
  const points = rows.filter((row): row is {day:string;depth:number} => row.depth !== null)
    .sort((a,b) => a.day.localeCompare(b.day));
  const frame = useRef<HTMLDivElement>(null);
  const [width,setWidth] = useState(640);
  const [active,setActive] = useState<string | null>(null);
  const hasPoints = points.length > 0;
  useEffect(()=>{
    const node = frame.current;
    if (!node || typeof ResizeObserver === 'undefined') return;
    const observer = new ResizeObserver(([entry]) => setWidth(Math.max(240,Math.round(entry.contentRect.width))));
    observer.observe(node);
    return () => observer.disconnect();
  },[hasPoints]);
  if (!hasPoints) return <ChartState state="unavailable">No measured depths available.</ChartState>;

  const first = points[0];
  const last = points[points.length-1];
  const start = Date.parse(first.day);
  const span = Date.parse(last.day) - start;
  const min = Math.min(...points.map(row => row.depth));
  const max = Math.max(...points.map(row => row.depth));
  const delta = last.depth - first.depth;
  const days = span / dayMs;
  const change = delta === 0 ? 'The endpoint depths were equal.' :
    'The water level ' + (delta > 0 ? 'fell ' : 'rose ') + Math.abs(delta).toFixed(3) + ' m.';
  const caption = days ? change + ' The endpoints are ' + days + ' days apart.' : 'One dated depth is available.';
  const withoutValue = rows.length - points.length;

  const plotRight = width - margin.right;
  const plotBottom = height - margin.bottom;
  const inset = 8;
  const x = (day: string) => span ? margin.left+inset+(plotRight-margin.left-2*inset)*(Date.parse(day)-start)/span :
    (margin.left+plotRight)/2;
  // The axis is inverted: greater depth below ground is drawn lower.
  const y = (depth: number) => max===min ? (margin.top+plotBottom)/2 :
    margin.top+inset+(plotBottom-margin.top-2*inset)*(depth-min)/(max-min);
  const yTicks = max===min ? [min] : [0,1,2,3].map(i => min+(max-min)*i/3);
  const middle = new Date(start+Math.round(days/2)*dayMs).toISOString().slice(0,10);
  const xTicks = !span ? [first.day] : width >= 520 && days > 1 ? [first.day,middle,last.day] : [first.day,last.day];
  // A line joins consecutive calendar days only, so every gap stays open.
  const path = points.map((row,i) => (i && Date.parse(row.day)-Date.parse(points[i-1].day) === dayMs ? 'L' : 'M') +
    x(row.day).toFixed(1)+' '+y(row.depth).toFixed(1)).join(' ');
  const radius = points.length > 120 ? 1.8 : 3.4;
  const selected = points.find(row => row.day === active);

  function nearest(clientX: number, left: number) {
    const at = clientX-left;
    setActive(points.reduce((best,row) => Math.abs(x(row.day)-at) < Math.abs(x(best.day)-at) ? row : best).day);
  }
  function keys(event: KeyboardEvent) {
    if (event.key === 'Escape') { setActive(null); return; }
    const index = selected ? points.indexOf(selected) : -1;
    const next = event.key === 'ArrowRight' ? Math.min(points.length-1,index+1) :
      event.key === 'ArrowLeft' ? (index < 0 ? points.length-1 : Math.max(0,index-1)) :
      event.key === 'Home' ? 0 : event.key === 'End' ? points.length-1 : null;
    if (next === null) return;
    event.preventDefault();
    setActive(points[next].day);
  }

  return <figure className="depthHistory" data-testid="depth-history"><figcaption>{caption}</figcaption>
    {withoutValue > 0 && <ChartState state="partial">{withoutValue} listed dates have no measured depth and are not plotted.</ChartState>}
    <ul className="chartKey" aria-label="Chart legend">
      <li><i className="chartKeyDot" aria-hidden="true"/>{simulated ? 'Simulated daily value' : 'Measured daily value'}</li>
      <li><i className="chartKeyLine" aria-hidden="true"/>Joins consecutive days only</li>
      {!simulated && <li><i className="chartKeyGap" aria-hidden="true"/>Break: no published value</li>}
    </ul>
    <div className="depthChartFrame" ref={frame} tabIndex={0} role="group"
      aria-label={(simulated ? 'Simulated' : 'Measured')+' depth chart. Use the left and right arrow keys to read each day.'}
      onKeyDown={keys} onBlur={()=>setActive(null)} onPointerLeave={()=>setActive(null)}>
      <svg viewBox={'0 0 '+width+' '+height} width={width} height={height} role="img"
        aria-label="Dated measurements in metres below ground. Greater depth appears lower. Exact readings follow in the table."
        onPointerMove={event=>nearest(event.clientX,event.currentTarget.getBoundingClientRect().left)}
        onPointerDown={event=>nearest(event.clientX,event.currentTarget.getBoundingClientRect().left)}>
        {yTicks.map(value => <g key={value}>
          <line className="chartGrid" x1={margin.left} x2={plotRight} y1={y(value)} y2={y(value)}/>
          <text x={margin.left-8} y={y(value)+4} textAnchor="end">{value.toFixed(3)}</text></g>)}
        <line className="chartAxis" x1={margin.left} x2={margin.left} y1={margin.top} y2={plotBottom}/>
        <line className="chartAxis" x1={margin.left} x2={plotRight} y1={plotBottom} y2={plotBottom}/>
        {xTicks.map((day,i) => <text key={day} x={x(day)} y={plotBottom+17}
          textAnchor={!span ? 'middle' : i===0 ? 'start' : i===xTicks.length-1 ? 'end' : 'middle'}>{axisDate.format(new Date(day))}</text>)}
        <text className="chartAxisTitle" x={(margin.left+plotRight)/2} y={height-6} textAnchor="middle">Date (IST day)</text>
        <text className="chartAxisTitle" transform={'translate(11 '+(margin.top+plotBottom)/2+') rotate(-90)'}
          textAnchor="middle">Depth, m below ground</text>
        <path className="chartLine" d={path}/>
        {points.map(row => <circle key={row.day} className="chartMarker" r={row.day===active ? 5 : radius}
          cx={x(row.day)} cy={y(row.depth)}>
          <title>{row.day} · {row.depth.toFixed(3)} m</title></circle>)}
      </svg>
      <div aria-live="polite">{selected && <div className="chartTooltip" data-testid="depth-tooltip"
        style={{left:Math.min(Math.max(x(selected.day),90),width-90), top:Math.max(y(selected.depth)-12,48)}}>
        <b>{axisDate.format(new Date(selected.day))}</b><span>{selected.depth.toFixed(3)} m below ground</span></div>}</div>
    </div></figure>;
}
