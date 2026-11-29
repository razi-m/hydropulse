import { demoActions, demoPublication, demoStations } from '../demo/data';
import { DemoOutlook } from '../demo/DemoOutlook';
import { useDemoMode } from '../demo/mode';
import { refreshPublicationState, reportPublicationState } from '../data/publicationState';
import { ActionPlanner } from './ActionPlanner';
import {parsePublication,type OfflinePublication} from '../data/offlinePublication';
import { createContext,useCallback,useContext,useEffect,useMemo,useState } from 'react';
import { ChartState, DepthHistory } from './DepthHistory';
import { StationDiscovery,type DiscoveryStation } from './StationDiscovery';
import { BorewellCheck } from './BorewellCheck';
import { coordinateLabel, evidence, statusLabel, watchVerificationNote } from '../data/stationStatus';

interface Station extends DiscoveryStation {
  station_id: string;
  display_name: string;
  coord_status: string;
  coord_note?: string | null;
  coord_source?: string | null;
  effective_status: string;
  status: string | null;
  station_stale: boolean;
  input_stale: boolean;
  published_at: string | null;
  measured_at: string | null;
  last_measured_at: string | null;
  outlook_unavailable_reason: string | null;
  outlook_available: boolean | null;
  outlook_active: boolean;
  observed_evidence: number | null;
  forecast_evidence: number | null;
  publication_id: string | number | null;
  is_rolled_back: boolean;
  has_newer_readings: boolean;
  observed_change_m?: number | null;
  observed_duration_days?: number | null;
  missing_days_28?: number | null;
  evidence_reason?: string | null;
  status_reason?: string | null;
}
interface Day { day: string; median_depth_m: number; n_readings: number; n_flagged: number }
type Result<T> = {loading:true} | {loading:false; data:T[]} | {loading:false; error:true};

const host = import.meta.env.VITE_SUPABASE_URL;
const key = import.meta.env.VITE_SUPABASE_PUBLISHABLE_KEY;
const onlineConfigured = Boolean(host && key);
const hasSnapshot = import.meta.env.VITE_HAS_OFFLINE_PUBLICATION === 'true';
export const publicReadsConfigured = onlineConfigured || hasSnapshot;
const Source = createContext<{snapshot:OfflinePublication|null; fallback?:()=>void; demo?:boolean}>({snapshot:null});

function useRows<T>(resource: keyof OfflinePublication['collections'], params: string, validate: (value: unknown) => value is T) {
  const {snapshot,fallback} = useContext(Source);
  const [result,setResult] = useState<Result<T>>({loading:true});
  const [attempt,setAttempt] = useState(0);
  useEffect(() => {
    const controller = new AbortController();
    setResult({loading:true});
    async function read() {
      if (snapshot) {
        const filter = new URLSearchParams(params).get('station_id')?.slice(3);
        const collection = snapshot.collections[resource];
        const rows = collection.filter(row=>!filter || row.station_id===filter);
        if (resource==='daily_levels') rows.sort((a,b)=>String(b.day).localeCompare(String(a.day)));
        const limit = Number(new URLSearchParams(params).get('limit')) || rows.length;
        const validated = (rows as unknown[]).filter(validate);
        if (validated.length !== rows.length) throw Error('Invalid offline records');
        setResult({loading:false,data:validated.slice(0,limit)});
        return;
      }
      const url = new URL('/rest/v1/'+resource,host);
      url.search = params;
      const response = await fetch(url, {
        signal:AbortSignal.any([controller.signal,AbortSignal.timeout(12000)]),
        headers:{apikey:key},
      });
      if (!response.ok) throw new Error('Public read failed');
      const rows: unknown = await response.json();
      if (!Array.isArray(rows) || !rows.every(validate)) throw new Error('Unexpected record');
      if (!controller.signal.aborted) setResult({loading:false,data:rows});
    }
    read().catch(() => { if (!controller.signal.aborted) { setResult({loading:false,error:true}); fallback?.(); } });
    return () => controller.abort();
  }, [resource,params,validate,attempt,snapshot,fallback]);
  return {result, retry:() => setAttempt(n=>n+1)};
}
const object = (value:unknown): value is Record<string,unknown> => typeof value === 'object' && value !== null;
function station(value:unknown): value is Station {
  if (!object(value)) return false;
  return (value.publication_id === null || typeof value.publication_id === 'string' ||
      (typeof value.publication_id === 'number' && Number.isSafeInteger(value.publication_id))) &&
    typeof value.is_rolled_back === 'boolean' && typeof value.has_newer_readings === 'boolean' &&
    typeof value.station_id === 'string' && /^st_[a-f0-9]{12}$/.test(value.station_id) &&
    typeof value.display_name === 'string' && typeof value.coord_status === 'string' &&
    typeof value.effective_status === 'string' && (value.status === null || typeof value.status === 'string') &&
    (typeof value.outlook_available === 'boolean' || value.outlook_available === null) && typeof value.outlook_active === 'boolean' &&
    (value.outlook_unavailable_reason === null || typeof value.outlook_unavailable_reason === 'string') &&
    [value.observed_evidence,value.forecast_evidence].every(n=> n === null || (Number.isInteger(n) && Number(n)>=0 && Number(n)<=100)) &&
    typeof value.station_stale === 'boolean' && typeof value.input_stale === 'boolean' &&
    ['latest_depth_m','observed_change_m','observed_duration_days','missing_days_28'].every(k =>
      value[k] === undefined || value[k] === null || (typeof value[k] === 'number' && Number.isFinite(value[k]))) &&
    ['evidence_reason','status_reason','coord_note','coord_source'].every(k => value[k] === undefined || value[k] === null || typeof value[k] === 'string') &&
    ['measured_at','last_measured_at','published_at'].every(k => value[k] === null ||
      (typeof value[k] === 'string' && Number.isFinite(Date.parse(value[k] as string))));
}
function day(value:unknown): value is Day {
  return object(value) && typeof value.day === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(value.day) &&
    Number.isFinite(Date.parse(value.day)) && new Date(value.day).toISOString().slice(0,10) === value.day &&
    typeof value.median_depth_m === 'number' && Number.isFinite(value.median_depth_m) &&
    Number.isInteger(value.n_readings) && Number(value.n_readings)>0 && Number.isInteger(value.n_flagged) && Number(value.n_flagged)>=0;
}
const rangeOptions = [['all','All available records'],['30','Last 30 calendar days'],
  ['90','Last 90 calendar days'],['365','Last 365 calendar days']];
const millisecondsPerDay = 24 * 60 * 60 * 1000;

function Days({id}: {id:string}) {
  const {demo} = useContext(Source);
  const [range,setRange] = useState('all');
  const {result,retry} = useRows('daily_levels',new URLSearchParams({
    station_id:'eq.'+id,select:'day,median_depth_m,n_readings,n_flagged',order:'day.desc',limit:'400'
  }).toString(),day);
  if (result.loading) return <ChartState state="loading">Loading daily levels…</ChartState>;
  if ('error' in result) return <ChartState state="unavailable" onRetry={retry}>Daily levels unavailable.</ChartState>;
  if (!result.data.length) return <ChartState state="unavailable">No recorded daily levels.</ChartState>;
  const latestDay = Date.parse(result.data[0].day);
  const cutoff = latestDay - (Number(range)-1)*millisecondsPerDay;
  const visible = range === 'all' ? result.data : result.data.filter(row=>Date.parse(row.day)>=cutoff);
  const calendarDays = 1 + (latestDay-Date.parse(visible[visible.length-1].day))/millisecondsPerDay;
  const missingDays = calendarDays-visible.length;
  return <>
    <label>History window <select value={range} onChange={event=>setRange(event.target.value)}>
      {rangeOptions.map(([value,label])=><option key={value} value={value}>{label}</option>)}
    </select></label>
    {missingDays>0 ? <ChartState state="partial">{visible.length} measured days · {missingDays} days without a published daily value between the first and last displayed dates.</ChartState> :
      <p>{demo ? visible.length+' simulated daily readings, with no gaps.' : visible.length+' measured days · '+missingDays+' days without a published daily value between the first and last displayed dates.'}</p>}
    <DepthHistory simulated={demo} rows={visible.map(day=>({day:day.day,depth:day.median_depth_m}))}/>
    <details><summary>Daily measurement table ({visible.length})</summary>
      <div className="tableScroll" tabIndex={0} role="region" aria-label="Daily measurement table"><table>
      <caption>{demo ? 'Simulated daily depths, newest first' : 'Published daily medians, newest first'}</caption>
      <thead><tr>{['IST date','Depth (m below ground)','Valid readings','Flagged readings'].map(heading=><th key={heading} scope="col">{heading}</th>)}</tr></thead>
      <tbody>{visible.map(day=><tr key={day.day}><td><time dateTime={day.day}>{day.day}</time></td>
        <td>{day.median_depth_m.toFixed(3)}</td><td>{day.n_readings}</td><td>{day.n_flagged}</td></tr>)}</tbody>
    </table></div></details>
  </>;
}
const columns = [
  'station_id','display_name','coord_status','coord_note','coord_source','effective_status','status','station_stale','input_stale',
  'published_at','publication_id','measured_at','last_measured_at','observed_evidence','forecast_evidence',
  'outlook_unavailable_reason','outlook_available','outlook_active','is_rolled_back','has_newer_readings',
  'district','severity_band','trigger','observed_state','forecast_state','latest_depth_m','l0_stress',
  'evidence_band','action_text','observed_change_m','observed_duration_days','missing_days_28','evidence_reason','status_reason'
].join(',');
function timestamp(value:string | null) {
  return value ? new Intl.DateTimeFormat('en-GB',{timeZone:'Asia/Kolkata',dateStyle:'medium',timeStyle:'short'}).format(new Date(value))+' IST' : 'Unavailable';
}
interface Card { outcome:string; outcome_reason:string; mae_xgb_m:number|null; mae_persistence_m:number|null; n_cutoffs_eval:number|null }
function card(value:unknown): value is Card {
  return object(value) && ['passed','failed','training_unavailable'].includes(String(value.outcome)) &&
    typeof value.outcome_reason === 'string' && [value.mae_xgb_m,value.mae_persistence_m,value.n_cutoffs_eval].every(
      n=>n===null || (typeof n==='number' && Number.isFinite(n)));
}
function Cards({id}: {id:string}) {
  const {demo} = useContext(Source);
  const {result,retry} = useRows('v_report_card','select=outcome,outcome_reason,mae_xgb_m,mae_persistence_m,n_cutoffs_eval&station_id=eq.'+id+'&order=id',card);
  if(result.loading) return <ChartState state="loading">Loading evaluations…</ChartState>;
  if('error' in result) return <ChartState state="unavailable" onRetry={retry}>Model evaluations unavailable.</ChartState>;
  if(!result.data.length) return <ChartState state="unavailable">No evaluation published for this station.</ChartState>;
  return <>{result.data.map((e,i)=><section key={i} className="evaluationCard"><h3>Evaluation · {e.outcome.replace('_',' ')}</h3>
    <p>{e.outcome_reason}</p><p>Scored cutoffs · {e.n_cutoffs_eval ?? 'Unavailable'}. Model MAE · {e.mae_xgb_m===null?'Unavailable':e.mae_xgb_m+' m'}.
    Persistence MAE · {e.mae_persistence_m===null?'Unavailable':e.mae_persistence_m+' m'}.</p>
    {demo && e.mae_xgb_m!==null && e.mae_persistence_m!==null && <div className="demoBars">
      {([['Persistence baseline',e.mae_persistence_m],['Forecast model',e.mae_xgb_m]] as const).map(([label,value])=><div key={label}>
        <span>{label}</span><meter min={0} max={e.mae_persistence_m! * 1.2} value={value}/><b>{value} m</b></div>)}
      <p><span className="demoTag">Simulated metrics</span> Lower error is better.</p></div>}</section>)}</>;
}
interface SnapshotRef {
  resource_id: string;
  md5: string;
  fetched_at: string | null;
  latest_measured_at: string | null;
}
function snapshotRef(value:unknown): value is SnapshotRef {
  return object(value) && typeof value.resource_id === 'string' &&
    typeof value.md5 === 'string' && /^[a-f0-9]{32}$/.test(value.md5) &&
    [value.fetched_at,value.latest_measured_at].every(v=>v===null || (typeof v==='string' && Number.isFinite(Date.parse(v))));
}
interface RefreshRecord {
  resource_id: string;
  last_attempt_at: string | null;
  last_success_at: string | null;
}
function refreshRecord(value:unknown): value is RefreshRecord {
  return object(value) && typeof value.resource_id==='string' &&
    [value.last_attempt_at,value.last_success_at].every(v=>v===null || (typeof v==='string' && Number.isFinite(Date.parse(v))));
}
function Provenance() {
  const snapshots = useRows('v_public_snapshots','select=resource_id,md5,fetched_at,latest_measured_at&order=fetched_at.desc&limit=20',snapshotRef);
  const refresh = useRows('public_refresh_status','select=resource_id,last_attempt_at,last_success_at&order=resource_id&limit=20',refreshRecord);
  const {snapshot} = useContext(Source);
  return <section aria-label="Source provenance">
    {snapshots.result.loading ? <p role="status">Loading source snapshots…</p> : 'error' in snapshots.result ?
      <p>Source snapshots unavailable. <button type="button" onClick={snapshots.retry}>Retry source snapshots</button></p> :
      snapshots.result.data.length ? <><p>{snapshot ? 'Sources included in this historical snapshot' : 'Most recent sources linked to public publications'}</p>
        <ul>{snapshots.result.data.map(source=><li key={source.resource_id+'-'+source.md5}>{source.resource_id} · MD5 {source.md5}
          <br/>Fetched {timestamp(source.fetched_at)} · Last measurement {timestamp(source.latest_measured_at)}</li>)}</ul></> :
      <p>No public source snapshots.</p>}
    {refresh.result.loading ? <p role="status">Loading refresh status…</p> : 'error' in refresh.result ?
      <p>Refresh status unavailable. <button type="button" onClick={refresh.retry}>Retry refresh status</button></p> :
      refresh.result.data.length ? <ul>{refresh.result.data.map(source=><li key={source.resource_id}>{source.resource_id}
        <br/>Last attempt {timestamp(source.last_attempt_at)} · Last success {timestamp(source.last_success_at)}</li>)}</ul> :
      <p>No public refresh records.</p>}
  </section>;
}
function ObservedAssessment({station}: {station: Station}) {
  const change = station.observed_change_m;
  const observedChange = change == null ? 'Unavailable' : change === 0 ? 'No change' :
    (change > 0 ? 'Fell ' : 'Rose ') + Math.abs(change).toFixed(3) + ' m';
  return <section aria-label="Observed groundwater and evidence" className="observedAssessment">
    <dl>
      <dt>Station depth at warning input</dt><dd>{station.latest_depth_m == null ? 'Unavailable' : station.latest_depth_m.toFixed(3)+' m below ground'}</dd>
      <dt>Observed water-level change</dt><dd>{observedChange}
        {change != null && station.observed_duration_days != null ? ' over '+station.observed_duration_days+' days' : ''}</dd>
      <dt>Days missing in the 28-day evidence window</dt><dd>{station.missing_days_28 ?? 'Unavailable'}</dd>
      <dt>Observed evidence quality at issue</dt><dd>{evidence(station.observed_evidence)}</dd>
      <dt>Forecast evidence quality at issue</dt><dd>{evidence(station.forecast_evidence)}</dd>
    </dl>
    <p>Evidence quality describes the readings and coverage behind a warning. It is separate from forecast probability.</p>
    {station.status_reason && <p>Issued assessment · {station.status_reason}</p>}
    {station.evidence_reason && <p>Evidence details · {station.evidence_reason}</p>}
    <p>{station.outlook_available ? (station.outlook_active ? 'Active outlook' : 'Outlook expired') :
      'Outlook unavailable · '+(station.outlook_unavailable_reason ?? 'No operational outlook published.')}</p>
  </section>;
}

function StationBrowser({path}: {path:string}) {
  const {result,retry} = useRows('v_current_status','select='+columns+'&order=display_name,station_id',station);
  const {snapshot,demo} = useContext(Source);
  const [selected,setSelected] = useState('');
  const [showSources,setShowSources] = useState(false);
  if (result.loading) return <ChartState state="loading">Loading published stations…</ChartState>;
  if ('error' in result) return <ChartState state="unavailable" onRetry={retry}>Published stations unavailable.</ChartState>;
  const publishedStations = result.data.filter(s=>s.publication_id !== null && s.published_at !== null);
  if (!publishedStations.length) {
    return <article className="record publishedHistory"><h2>Groundwater publication</h2>
      <p role="status">No groundwater publication is available yet. The historical evaluation below can still be viewed.</p>
      <button type="button" onClick={retry}>Check for publication</button></article>;
  }
  // Open on a usable record with the fewest missing days. Every station stays selectable.
  const usable = publishedStations.filter(s=>s.latest_depth_m != null && s.status != null && s.status !== 'insufficient_data')
    .sort((a,b)=>(a.missing_days_28 ?? 99)-(b.missing_days_28 ?? 99));
  const row = publishedStations.find(s=>s.station_id===selected) ?? (demo ? undefined : usable[0]) ?? publishedStations[0];
  const demoStation = demo ? demoStations().find(s=>s.id===row.station_id) : undefined;
  return <article className="record publishedHistory"><h2>{demo ? (path==='/report'?'Model evaluation':path==='/forecast'?'Station assessment':'Daily groundwater depth') : path==='/report'?'Published model evaluations':path==='/forecast'?'Published station assessment':'Published measurements'}</h2>
    {demo && <p><span className="demoTag">Demonstration data</span> Synthetic stations, readings and results.</p>}
    {snapshot && !demo && <p>Historical example from {timestamp(snapshot.publishedAt)} · Publication {snapshot.publicationId}.</p>}
    <StationDiscovery demo={demo} stations={publishedStations} selectedId={row.station_id} onSelect={setSelected}/>
    <p className="stationStatusLine" data-testid="station-status">{snapshot && !demo ? "Status using historical inputs today" : "Current status"} · {statusLabel(row.effective_status)}.</p>
    {(row.status==='watch' || row.effective_status==='watch') &&
      <p className="verificationNote" data-testid="watch-verification">{watchVerificationNote}</p>}
    <p className="stationDates">Issued status · {statusLabel(row.status)}. Published {timestamp(row.published_at)}.</p>
    <p className="stationDates">Last station measurement · {timestamp(row.last_measured_at)}{row.station_stale && ' · stale or missing'}.<br/>
      Warning input · {timestamp(row.measured_at)}{row.input_stale && ' · stale or missing'}.</p>
    {row.is_rolled_back && <p role="status">This publication was restored to an earlier version.</p>}
    {row.has_newer_readings && <p>Newer station readings are available than those used for this warning.</p>}
    {demo && path==='/forecast' && <DemoOutlook key={row.station_id} stationId={row.station_id}/>}
    {path==='/history' ? <Days key={row.station_id} id={row.station_id}/> : path==='/report' ?
      <Cards key={row.station_id} id={row.station_id}/> : <ObservedAssessment station={row}/>}
    <div className="stationPosition" data-testid="station-position">
      <p>Station position · {coordinateLabel(row.coord_status)}.</p>
      {row.coord_note && <p>{row.coord_note}</p>}
      {row.coord_source && <p>Position source · {row.coord_source}</p>}
      <p>Readings describe this monitoring station. They are not ward-wide conditions or a borewell level.</p>
    </div>
    <details onToggle={event=>setShowSources(event.currentTarget.open)}><summary>Data sources and refresh activity</summary>
      {showSources && demo && <p>Generated in your browser from the illustrative ward metrics with a fixed seed. Nothing is read from or written to a database.</p>}
      {showSources && !demo && <>{snapshot && <p>Source IDs in this snapshot · {snapshot.snapshots.map(s=>String(s.resource_id)).join(', ')}</p>}<Provenance/></>}</details>
    {path==='/forecast' && <details><summary>Action Planner</summary><ActionPlanner areaName={demoStation ? demoStation.ward.name : row.display_name} actions={demoStation ? demoActions(demoStation.ward) : undefined}/></details>}
    {path==='/forecast' && <details><summary>Borewell Check</summary>
      <BorewellCheck stationName={row.display_name}/></details>}
  </article>;
}

export function PublishedHistory({path,live=false}: {path:string; live?:boolean}) {
  const demo = useDemoMode();
  return demo && !live ? <DemoHistory path={path}/> : <LiveHistory path={path}/>;
}
function DemoHistory({path}: {path:string}) {
  const publication = useMemo(demoPublication,[]);
  return <Source.Provider value={{snapshot:publication,demo:true}}><StationBrowser path={path}/></Source.Provider>;
}
function LiveHistory({path}: {path:string}) {
  const [offline,setOffline] = useState(!onlineConfigured);
  const [snapshot,setSnapshot] = useState<OfflinePublication|null>(null);
  const [failed,setFailed] = useState(false);
  const [attempt,setAttempt] = useState(0);
  const switchToOffline = useCallback(()=>{reportPublicationState('offline');setOffline(true);},[]);
  useEffect(()=>{
    if (!offline) return;
    const controller = new AbortController();
    setFailed(false);
    fetch('/demo/snapshot.json',{signal:AbortSignal.any([controller.signal,AbortSignal.timeout(12000)])}).then(async response=>{
      if (!response.ok) throw Error('Historical snapshot unavailable');
      const data=parsePublication(await response.json());
      if (!controller.signal.aborted) setSnapshot(data);
    }).catch(()=>{if (!controller.signal.aborted) setFailed(true);});
    return ()=> controller.abort();
  },[offline,attempt]);
  if (offline && !snapshot) return failed ? <ChartState state="unavailable" onRetry={()=>setAttempt(a=>a+1)}>Historical snapshot unavailable.</ChartState> :
    <ChartState state="loading">Loading historical publication…</ChartState>;
  return <Source.Provider value={{snapshot,fallback: !offline && hasSnapshot ? switchToOffline : undefined}}>
    {snapshot && onlineConfigured && <button type="button" onClick={()=>{void refreshPublicationState();setSnapshot(null);setOffline(false);}}>Reconnect to live data</button>}
    <StationBrowser key={offline?'offline':'online'} path={path}/>
  </Source.Provider>;
}
