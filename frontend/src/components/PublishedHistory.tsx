import {parsePublication,type OfflinePublication} from '../data/offlinePublication';
import { createContext,useContext,useEffect,useState } from 'react';
import { DepthHistory } from './DepthHistory';

interface Station {
  station_id: string;
  display_name: string;
  coord_status: string;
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
}
interface Day { day: string; median_depth_m: number; n_readings: number; n_flagged: number }
type Result<T> = {loading:true} | {loading:false; data:T[]} | {loading:false; error:true};

const host = import.meta.env.VITE_SUPABASE_URL;
const key = import.meta.env.VITE_SUPABASE_PUBLISHABLE_KEY;
const onlineConfigured = Boolean(host && key);
const hasSnapshot = import.meta.env.VITE_HAS_OFFLINE_PUBLICATION === 'true';
export const publicReadsConfigured = onlineConfigured || hasSnapshot;
const Source = createContext<{snapshot:OfflinePublication|null; fallback?:()=>void}>({snapshot:null});

function useRows<T>(resource: string, params: string, validate: (value: unknown) => value is T) {
  const {snapshot,fallback} = useContext(Source);
  const [result,setResult] = useState<Result<T>>({loading:true});
  const [attempt,setAttempt] = useState(0);
  useEffect(() => {
    const controller = new AbortController();
    setResult({loading:true});
    async function read() {
      if (snapshot) {
        const filter = new URLSearchParams(params).get('station_id')?.slice(3);
        const collection = snapshot.collections[resource as keyof typeof snapshot.collections];
        const rows = collection.filter(row=>!filter || row.station_id===filter);
        if (resource==='daily_levels') rows.sort((a,b)=>String(b.day).localeCompare(String(a.day)));
        const validated = (rows as unknown[]).filter(validate);
        if (validated.length !== rows.length) throw Error('Invalid offline records');
        setResult({loading:false,data:validated});
        return;
      }
      const url = new URL('/rest/v1/'+resource,host);
      url.search = params;
      const response = await fetch(url, {signal:controller.signal,headers:{apikey:key}});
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
  return typeof value.station_id === 'string' && /^st_[a-f0-9]{12}$/.test(value.station_id) &&
    typeof value.display_name === 'string' && typeof value.coord_status === 'string' &&
    typeof value.effective_status === 'string' && (value.status === null || typeof value.status === 'string') &&
    (typeof value.outlook_available === 'boolean' || value.outlook_available === null) && typeof value.outlook_active === 'boolean' &&
    (value.outlook_unavailable_reason === null || typeof value.outlook_unavailable_reason === 'string') &&
    [value.observed_evidence,value.forecast_evidence].every(n=> n === null || (Number.isInteger(n) && Number(n)>=0 && Number(n)<=100)) &&
    typeof value.station_stale === 'boolean' && typeof value.input_stale === 'boolean' &&
    ['measured_at','last_measured_at','published_at'].every(k => value[k] === null ||
      (typeof value[k] === 'string' && Number.isFinite(Date.parse(value[k] as string))));
}
function day(value:unknown): value is Day {
  return object(value) && typeof value.day === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(value.day) &&
    typeof value.median_depth_m === 'number' && Number.isFinite(value.median_depth_m) &&
    Number.isInteger(value.n_readings) && Number(value.n_readings)>0 && Number.isInteger(value.n_flagged) && Number(value.n_flagged)>=0;
}
function Days({id}: {id:string}) {
  const {result,retry} = useRows('daily_levels',new URLSearchParams({
    station_id:'eq.'+id,select:'day,median_depth_m,n_readings,n_flagged',order:'day.desc',limit:'400'
  }).toString(),day);
  if (result.loading) return <p role="status">Loading daily levels…</p>;
  if ('error' in result) return <p role="alert">Daily levels unavailable. <button onClick={retry}>Retry</button></p>;
  if (!result.data.length) return <p>No recorded daily levels.</p>;
  return <><DepthHistory rows={result.data.map(d=>({day:d.day,depth:d.median_depth_m}))}/>
    <details><summary>Daily measurement table ({result.data.length})</summary><table>
      <caption>Latest 400 recorded days, newest first</caption><thead><tr>{['IST date','Depth (m)','Valid','Flagged'].map(h=><th key={h} scope="col">{h}</th>)}</tr></thead>
      <tbody>{result.data.map(d=><tr key={d.day}><td>{d.day}</td><td>{d.median_depth_m.toFixed(3)}</td><td>{d.n_readings}</td><td>{d.n_flagged}</td></tr>)}</tbody></table></details></>;
}
const columns = 'station_id,display_name,coord_status,effective_status,status,station_stale,input_stale,published_at,measured_at,last_measured_at,observed_evidence,forecast_evidence,outlook_unavailable_reason,outlook_available,outlook_active';
const labels: Record<string,string> = {watch:'Watch',insufficient_data:'Insufficient data',no_unusual_decline:'No unusual decline'};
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
  const {result,retry} = useRows('v_report_card','select=outcome,outcome_reason,mae_xgb_m,mae_persistence_m,n_cutoffs_eval&station_id=eq.'+id+'&order=id',card);
  if(result.loading) return <p role="status">Loading evaluations…</p>;
  if('error' in result) return <p role="alert">Model evaluations unavailable. <button onClick={retry}>Retry</button></p>;
  if(!result.data.length) return <p>No evaluation published for this station.</p>;
  return <>{result.data.map((e,i)=><section key={i}><h3>Evaluation · {e.outcome.replace('_',' ')}</h3>
    <p>{e.outcome_reason}</p><p>Scored cutoffs · {e.n_cutoffs_eval ?? 'Unavailable'}. Model MAE · {e.mae_xgb_m===null?'Unavailable':e.mae_xgb_m+' m'}.
    Persistence MAE · {e.mae_persistence_m===null?'Unavailable':e.mae_persistence_m+' m'}.</p></section>)}</>;
}
function StationBrowser({path}: {path:string}) {
  const {result,retry} = useRows('v_current_status','select='+columns+'&order=display_name,station_id',station);
  const {snapshot} = useContext(Source);
  const [selected,setSelected] = useState('');
  if (result.loading) return <p role="status">Loading published stations…</p>;
  if ('error' in result) return <p role="alert">Published stations unavailable. <button onClick={retry}>Retry</button></p>;
  if (!result.data.length) return <p>No published station records.</p>;
  const row = result.data.find(s=>s.station_id===selected) ?? result.data[0];
  return <article className="record publishedHistory"><h2>{path==='/report'?'Published model evaluations':path==='/forecast'?'Published station assessment':'Published measurements'}</h2>
    {snapshot && <p>Historical example from {timestamp(snapshot.publishedAt)} · Publication {snapshot.publicationId}. Sources: {snapshot.snapshots.map(s=>String(s.resource_id)).join(', ')}.</p>}
    <label>Monitoring station <select value={row.station_id} onChange={e=>setSelected(e.target.value)}>
      {result.data.map(s=><option key={s.station_id} value={s.station_id}>{s.display_name} · {s.station_id}</option>)}</select></label>
    <p>Coordinate status · {row.coord_status}. {snapshot ? "Status using historical inputs today" : "Current status"} · {labels[row.effective_status] ?? 'Unavailable'}.</p>
    {row.status==='watch' && <p>This measured Watch is provisional pending individual station quality review.</p>}
    <p>Issued status · {labels[row.status ?? ''] ?? 'Unavailable'}. Published {timestamp(row.published_at)}.</p>
    <p>Last station measurement · {timestamp(row.last_measured_at)}{row.station_stale && ' · stale or missing'}.<br/>
      Warning input · {timestamp(row.measured_at)}{row.input_stale && ' · stale or missing'}.</p>
    {path==='/history' ? <Days key={row.station_id} id={row.station_id}/> : path==='/report' ?
      <Cards key={row.station_id} id={row.station_id}/> : <><p>Evidence at issue · observed {row.observed_evidence ?? 'Unavailable'}, forecast {row.forecast_evidence ?? 'Unavailable'} (scale 0–100).</p>
        <p>{row.outlook_available ? (row.outlook_active ? 'Active outlook' : 'Outlook expired') : 'Outlook unavailable · '+(row.outlook_unavailable_reason ?? 'No operational outlook published.')}</p></>}</article>;
}

export function PublishedHistory({path}: {path:string}) {
  const [offline,setOffline] = useState(!onlineConfigured);
  const [snapshot,setSnapshot] = useState<OfflinePublication|null>(null);
  const [failed,setFailed] = useState(false);
  const [attempt,setAttempt] = useState(0);
  useEffect(()=>{
    if (!offline) return;
    const controller = new AbortController();
    setFailed(false);
    fetch('/demo/snapshot.json',{signal:controller.signal}).then(async response=>{
      if (!response.ok) throw Error('Historical snapshot unavailable');
      const data=parsePublication(await response.json());
      if (!controller.signal.aborted) setSnapshot(data);
    }).catch(()=>{if (!controller.signal.aborted) setFailed(true);});
    return ()=> controller.abort();
  },[offline,attempt]);
  if (offline && !snapshot) return failed ? <p role="alert">Historical snapshot unavailable. <button onClick={()=>setAttempt(a=>a+1)}>Retry</button></p> :
    <p role="status">Loading historical publication…</p>;
  return <Source.Provider value={{snapshot,fallback: !offline && hasSnapshot ? switchToOffline : undefined}}>
    <StationBrowser key={offline?'offline':'online'} path={path}/>
  </Source.Provider>;
  function switchToOffline() { setOffline(true); }
}
