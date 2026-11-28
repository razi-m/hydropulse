interface DailyDepth { day: string; depth: number | null }

export function DepthHistory({rows}: {rows: DailyDepth[]}) {
  const points = rows.filter((row): row is {day:string;depth:number} => row.depth !== null)
    .sort((a,b) => a.day.localeCompare(b.day));
  if (!points.length) return <p>No measured depths available.</p>;

  const first = points[0];
  const last = points[points.length-1];
  const span = Date.parse(last.day) - Date.parse(first.day);
  const min = Math.min(...points.map(row => row.depth));
  const max = Math.max(...points.map(row => row.depth));
  const delta = last.depth - first.depth;
  const days = span / 86400000;
  const change = delta === 0 ? 'The endpoint depths were equal.' :
    'The water level ' + (delta > 0 ? 'fell ' : 'rose ') + Math.abs(delta).toFixed(3) + ' m.';
  const caption = days ? change + ' The endpoints are ' + days + ' days apart.' : 'One dated depth is available.';

  return <figure className="depthHistory"><figcaption>{caption}</figcaption>
    <svg viewBox="0 0 400 110" role="img" aria-label="Dated measurements in metres below ground. Greater depth appears lower. Exact readings follow in the table.">
      {[min,max].filter((v,i,a) => i===0 || v!==a[i-1]).map(value => {
        const y = max===min ? 50 : 15 + 70*(value-min)/(max-min);
        return <g key={value}><text x="0" y={y+4}>{value.toFixed(3)}</text>
          <line x1="60" x2="389" y1={y} y2={y} stroke="currentColor" opacity=".2"/></g>;
      })}
      {points.map(row => <circle key={row.day} r="4" fill="currentColor"
        cx={span ? 72+305*(Date.parse(row.day)-Date.parse(first.day))/span : 224}
        cy={max===min ? 50 : 15+70*(row.depth-min)/(max-min)}>
        <title>{row.day} · {row.depth.toFixed(3)} m</title></circle>)}
    </svg></figure>;
}
