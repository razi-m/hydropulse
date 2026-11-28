import { useMemo, useState } from 'react';
import { evidence } from '../data/stationStatus';

export interface DiscoveryStation {
  station_id: string;
  display_name: string;
  coord_status: string;
  effective_status: string;
  station_stale: boolean;
  last_measured_at: string | null;
  district?: string | null;
  severity_band?: number | null;
  observed_evidence?: number | null;
  forecast_evidence?: number | null;
  trigger?: string | null;
  latest_depth_m?: number | null;
  l0_stress?: string | null;
  evidence_band?: string | null;
  measured_at?: string | null;
}

const groups: Record<string, number> = {watch:0, insufficient_data:1, no_unusual_decline:2};
const labels: Record<string, string> = {watch:'Provisional Watch', insufficient_data:'Insufficient data', no_unusual_decline:'No unusual decline'};
export function coordinateLabel(status: string) {
  switch (status) {
    case 'confirmed': return 'Independently confirmed';
    case 'plausible': return 'Plausible · not independently confirmed';
    case 'conflict': return 'Coordinates conflict';
    case 'unverified': return 'Coordinates unverified';
    default: return 'Coordinate status unavailable';
  }
}
function scores(row: DiscoveryStation) {
  const observed = row.observed_evidence ?? -1, forecast = row.forecast_evidence ?? -1;
  if (row.trigger === 'forecast') return [forecast, observed];
  if (row.trigger === 'both') {
    const isHeadline = (score: number) => score >= 0 && (score >= 75 ? 'high' : score >= 50 ? 'medium' : 'low') === row.evidence_band;
    if (isHeadline(observed) !== isHeadline(forecast)) return isHeadline(observed) ? [observed, forecast] : [forecast, observed];
    // The public band can leave the severity-setting score ambiguous. Avoid a false tie-break.
    return observed === forecast ? [observed, forecast] : [-1, -1];
  }
  return observed >= 0 ? [observed, forecast] : [forecast, observed];
}
function compare(a: DiscoveryStation, b: DiscoveryStation) {
  const ae = scores(a), be = scores(b);
  return (groups[a.effective_status] ?? 3) - (groups[b.effective_status] ?? 3)
    || (b.effective_status === 'watch' ? b.severity_band ?? 0 : 0) - (a.effective_status === 'watch' ? a.severity_band ?? 0 : 0)
    || be[0] - ae[0] || be[1] - ae[1]
    || a.display_name.localeCompare(b.display_name,'en') || a.station_id.localeCompare(b.station_id,'en');
}
const measurementDay = new Intl.DateTimeFormat('en-GB',{timeZone:'Asia/Kolkata',dateStyle:'medium'});
function dateLabel(date?: string | null) {
  return date && Number.isFinite(Date.parse(date)) ? measurementDay.format(new Date(date)) : 'Unavailable';
}
export function StationDiscovery({stations,selectedId,onSelect}: {
  stations: DiscoveryStation[]; selectedId: string; onSelect: (id: string) => void;
}) {
  const [query,setQuery] = useState('');
  const [status,setStatus] = useState('');
  const [confirmed,setConfirmed] = useState(false);
  const [comparison,setComparison] = useState<string[]>([]);
  const ranked = useMemo(()=>[...stations].sort(compare),[stations]);
  const term=query.trim().toLowerCase();
  const results=ranked.filter(s=>(!term || [s.display_name,s.district,s.station_id].some(x=>x?.toLowerCase().includes(term))) &&
    (!status || s.effective_status===status) && (!confirmed || s.coord_status==='confirmed'));
  const compared=stations.filter(s=>comparison.includes(s.station_id));

  return <section className="stationDiscovery" aria-label="Station directory">
    <label>Monitoring station <select value={selectedId} onChange={event=>onSelect(event.target.value)}>
      {ranked.map(s=><option key={s.station_id} value={s.station_id}>{s.display_name} · {s.district || s.station_id}</option>)}
    </select></label>
    <details>
      <summary>Search, rank and compare stations</summary>
      <div className="stationFilters">
        <label>Station or district <input type="search" value={query} onChange={event=>setQuery(event.target.value)}/></label>
        <label>Current status <select value={status} onChange={event=>setStatus(event.target.value)}>
          <option value="">All statuses</option>
          {Object.entries(labels).map(([value,label])=><option key={value} value={value}>{label}</option>)}
        </select></label>
        <label><input type="checkbox" checked={confirmed} onChange={event=>setConfirmed(event.target.checked)}/> Confirmed coordinates only</label>
      </div>
      <p role="status">{results.length} of {stations.length} stations</p>
      <p>Watch entries are provisional pending individual station checks. Evidence quality describes the supporting data.</p>
      <ol className="stationRanked">
        {results.map(row=><li key={row.station_id}>
          <button type="button" aria-pressed={selectedId===row.station_id} onClick={()=>onSelect(row.station_id)}>{row.display_name}</button>
          <span>{labels[row.effective_status] ?? 'Unavailable'} · {coordinateLabel(row.coord_status)}</span>
          <label><input type="checkbox" checked={comparison.includes(row.station_id)}
            disabled={comparison.length>=2 && !comparison.includes(row.station_id)}
            onChange={event=>setComparison(current=>event.target.checked ? [...current,row.station_id].slice(0,2) : current.filter(id=>id!==row.station_id))}/>
            Compare <span className="sr-only">{row.display_name}</span></label>
        </li>)}
      </ol>
      {compared.length>0 && <div className="stationComparison"><h3>Station comparison</h3>
        <p>Depths refer to each warning’s measurement day. Greater depth means a lower water level.</p>
        {compared.map(row=><article key={row.station_id}><h4>{row.display_name}</h4><dl>
          <dt>Depth below ground</dt><dd>{row.latest_depth_m == null ? 'Unavailable' : row.latest_depth_m+' m'}</dd>
          <dt>Measurement day</dt><dd>{dateLabel(row.measured_at)}</dd>
          <dt>Observed evidence at issue</dt><dd>{evidence(row.observed_evidence ?? null)}</dd>
          <dt>Station freshness</dt><dd>{!row.last_measured_at ? 'No valid reading' : row.station_stale ? 'Stale' : 'Recent'}</dd>
          <dt>Area borewell stress</dt><dd>{row.l0_stress?.replace('_',' ') ?? 'Unavailable'}</dd>
        </dl><button type="button" onClick={()=>setComparison(ids=>ids.filter(id=>id!==row.station_id))}>Remove {row.display_name}</button></article>)}
      </div>}
    </details>
  </section>;
}
