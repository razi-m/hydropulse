type Row = Record<string,unknown>;
const record = (x:unknown): x is Row => typeof x === 'object' && x !== null && !Array.isArray(x);
const id = (x:unknown): x is string => typeof x === 'string' && /^[1-9]\d*$/.test(x);
const time = (x:unknown): x is string => typeof x==='string' && /(?:Z|[+-]\d{2}:\d{2})$/.test(x) && Number.isFinite(Date.parse(x));
function istDay(value:string) { return Math.floor((Date.parse(value)+19800000)/86400000); }

export function parsePublication(value:unknown,now=new Date()) {
  if (!record(value) || value.schema_version !== 'offline-1' || value.is_historical_example !== true ||
      !time(value.generated_at) || !record(value.publication)) throw Error('Unknown historical snapshot');
  const pub = value.publication;
  if (!id(pub.id) || !time(pub.published_at) || typeof pub.processing_fingerprint!=='string' ||
      !(pub.note===null || typeof pub.note==='string')) throw Error('Invalid publication');
  function rows(name:string) {
    const items = (value as Row)[name];
    if (!Array.isArray(items) || !items.every(record)) throw Error('Missing '+name);
    return items as Row[];
  }
  const today=istDay(now.toISOString());
  function stale(x:unknown) { return !time(x) || today-istDay(x)>7; }
  const stations=rows('current_status').map(s=>{
    if (s.publication_id!==pub.id || !time(s.published_at) || Date.parse(s.published_at)!==Date.parse(pub.published_at as string) || typeof s.station_id!=='string' ||
        (s.measured_at!==null && !time(s.measured_at)) || (s.last_measured_at!==null && !time(s.last_measured_at)) ||
        (!['confirmed','plausible'].includes(String(s.coord_status)) && (s.display_latitude!==null || s.display_longitude!==null))) throw Error('Invalid station record');
    const station_stale=stale(s.last_measured_at), input_stale=stale(s.measured_at);
    return {...s,station_stale,input_stale,is_rolled_back:false,
      has_newer_readings:time(s.last_measured_at) && time(s.measured_at) && Date.parse(s.last_measured_at)>Date.parse(s.measured_at),
      effective_status:station_stale || input_stale ? 'insufficient_data' : s.status,
      outlook_active:s.outlook_available===true && !input_stale && typeof s.target_day==='string' && today<=Date.parse(s.target_day)/86400000};
  });
  const ids=new Set(stations.map(s=>(s as Row).station_id));
  const levels=rows('daily_levels'), cards=rows('report_card'), snapshots=rows('snapshots');
  if (!snapshots.length || !snapshots.every(s=>typeof s.resource_id==='string' && typeof s.md5==='string' && /^[a-f0-9]{32}$/.test(s.md5)) ||
      !levels.every(d=>ids.has(d.station_id)) || !cards.every(c=>ids.has(c.station_id) && c.publication_id===pub.id && id(c.id))) throw Error('Invalid snapshot provenance');
  const refresh = rows('refresh_status');
  return {publishedAt:pub.published_at,generatedAt:value.generated_at,publicationId:pub.id,snapshots,collections:{
    v_current_status:stations as Row[], daily_levels:levels, v_report_card:cards,
    v_public_snapshots:[...snapshots].sort((a,b)=>String(b.fetched_at).localeCompare(String(a.fetched_at))),
    public_refresh_status:refresh
  }};
}
export type OfflinePublication = ReturnType<typeof parsePublication>;
