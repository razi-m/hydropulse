import { ChartState, DepthHistory } from './DepthHistory';
import { useEffect, useState } from 'react';
import { loadReport, type HistoricalStation } from '../data/reportArchive';
import { evidence, rankStations, warningLabel, gateTitle } from '../data/stationStatus';

type Loaded = Awaited<ReturnType<typeof loadReport>>;
type State = { kind: 'loading' | 'error' } | { kind: 'loaded'; result: Loaded };
function useArchive() {
  const [state, setState] = useState<State>({kind:'loading'});
  const [attempt, setAttempt] = useState(0);
  useEffect(() => {
    const controller = new AbortController();
    setState({kind:'loading'});
    loadReport(controller.signal).then(result => {
      if (!controller.signal.aborted) setState({kind:'loaded',result});
    }).catch(() => {
      if (!controller.signal.aborted) setState({kind:'error'});
    });
    return () => controller.abort();
  }, [attempt]);
  return { state, retry: () => setAttempt(n => n + 1) };
}

function dateLabel(value: string) {
  return new Intl.DateTimeFormat('en-GB', {day:'numeric',month:'short',year:'numeric',timeZone:'UTC'}).format(new Date(value));
}

function History({station}: {station: HistoricalStation}) {
  return <><h2>Daily median depth</h2><DepthHistory rows={station.history}/><div className="tableScroll"><table><caption>Measurements included in the historical report</caption>
    <thead><tr><th scope="col">Date (IST)</th><th scope="col">Metres below ground</th></tr></thead>
    <tbody>{station.history.map(row => <tr key={row.day}><td><time dateTime={row.day}>{dateLabel(row.day)}</time></td>
      <td>{row.depth?.toFixed(3) ?? 'Unavailable'}</td></tr>)}</tbody></table></div>
    <p>Dates between reported measurements have no published readings here.</p></>;
}

function Report({station}: {station: HistoricalStation}) {
  const e = station.evaluation;
  return <><h2>{gateTitle(e.outcome)}</h2><p>{e.reason}.</p>
    <p>Across {e.cutoffs} scored cutoffs, XGBoost mean absolute error was {e.modelMae === null ? 'unavailable' : e.modelMae+' m'}.
    Persistence scored {e.baselineMae === null ? 'unavailable' : e.baselineMae+' m'}. {e.windows} windows were non-overlapping.</p>
    <p>{e.calibration} calibration errors were available. The interval requires {e.minimum}.</p>
    <p>The 90% bootstrap interval for the error ratio was {e.ratioInterval[0]}–{e.ratioInterval[1]}. It includes 1, where the two models have equal error.</p>
    <p>The measured warning identified {e.observedEvents} historical decline events. Forecast lead time was unavailable.</p>
    <small>Model {e.model}</small></>;
}

export function StationRecords({path}: {path: string}) {
  const {state,retry} = useArchive();
  const [query,setQuery] = useState('');
  const [verifiedOnly,setVerifiedOnly] = useState(false);
  const [selected,setSelected] = useState('');
  if (state.kind === 'loading') return <ChartState state="loading">Loading historical station report…</ChartState>;
  if (state.kind !== 'loaded') return <ChartState state="unavailable" onRetry={retry}>Historical report unavailable.</ChartState>;
  const {archive, offline} = state.result;
  const stations = [...archive.stations].sort(rankStations);
  const station = stations.find(s => s.id === selected) ?? stations[0];
  if (!station) return <ChartState state="unavailable">No station records available.</ChartState>;
  const results = stations.filter(s => (!verifiedOnly || s.coordinateStatus === "confirmed") && s.name.toLocaleLowerCase().includes(query.trim().toLocaleLowerCase()));
  if (path === '/impact') {
    const e = station.evaluation;
    return <figure className="evaluationFigure"><figcaption>{station.name} evaluation error</figcaption><dl>
      {([['Persistence',e.baselineMae],['XGBoost',e.modelMae]] as const).map(([label,value]) =>
        <div key={label}><dt>{label}</dt><dd>{value === null ? 'Unavailable' : <><meter min={0} max={Math.max(e.modelMae ?? 0,e.baselineMae ?? 0,0.6)} value={value}/> {value} m</>}</dd></div>)}
      </dl><small>Mean absolute error · {e.cutoffs} weekly cutoffs · Historical M1B evaluation</small></figure>;
  }
  return <article className="record"><p>{offline ? 'Offline copy of historical report' : 'Historical report'} · {station.name} · {dateLabel(station.day)}</p>
    <details><summary>Find a station in the report</summary><label>Station name <input type="search" value={query} onChange={e=>setQuery(e.target.value)}/></label>
      <label><input type="checkbox" checked={verifiedOnly} onChange={e=>setVerifiedOnly(e.target.checked)}/> Verified coordinates only</label>
      <ol aria-label="Stations ranked by warning and evidence">{results.map(s=><li key={s.id}>
        <button type="button" aria-pressed={station.id===s.id} onClick={()=>setSelected(s.id)}>{s.name}</button> · {warningLabel(s)}</li>)}</ol>
      {!results.length && <p role="status">{verifiedOnly ? "No verified stations match this search." : "No matching stations."}</p>}</details>
    {path === '/history' ? <History station={station}/> : path === '/report' ? <Report station={station}/> :
      <><h2>{warningLabel(station)}</h2><p>Observed evidence at issue · {evidence(station.observedEvidence)}. Forecast evidence · {evidence(station.forecastEvidence)}.</p>
        <p>Days missing in the preceding 28 · {station.missingDays ?? 'Unavailable'}. A plateau of unknown cause limits interpretation.</p>
        <h3>Outlook unavailable</h3><p>{station.evaluation.reason}.</p></>}
    <p className="recordSource">Last measurement in this report · <time dateTime={station.day}>{dateLabel(station.day)}</time> (IST day). The source provides no time of day for this daily median. Current freshness awaits a published feed. Station coordinates are unverified.</p>
    <details><summary>Source and provenance</summary><p>{archive.source} · {station.id}</p>
      <p>Evaluation report SHA-256 (UTF-8, LF) · <code>{archive.reportSha256}</code></p><ul>{archive.snapshots.map(s=><li key={s.md5}>{s.file} · MD5 <code>{s.md5}</code></li>)}</ul></details>
  </article>;
}
