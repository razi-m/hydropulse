import { demoWardRain, exploitation } from '../demo/data';
import { useDemoMode } from '../demo/mode';
import { useEffect, useMemo, useRef, useState } from 'react';
import { Download, Maximize2, Minimize2, Search } from 'lucide-react';
import { FEATURED_WARD_NAMES, findWardByName, getTierFromScore, HYDERABAD_WARDS } from '../data/hyderabadEngine';
import { describeRain, distanceKm, formatRainDay, GRID_SUPPORT_KM, rainfallForPeriod, rainKind, rainThresholds,
  supportedWardIds, wardLayerScore, wardScoreColor, type RainDay, type RainPeriod } from '../data/rainfallPresentation';
import { resolveHybridSearch } from '../data/hybridRoutes';
import type { ForecastHorizon, MapLayerMode, RiskTierFilter, WardMetric, WeatherSnapshot } from '../types/water';
import { HyderabadMap } from './HyderabadMap';
import { RainSparkline, RainTimeline } from './MapRainControls';
import '../hybrid-map.css';

interface MapExperienceProps {
  weather: WeatherSnapshot;
  selectedWard: WardMetric;
  onSelectWard: (ward: WardMetric) => void;
  onRetryWeather: () => void;
  onExport: () => void;
  navigate: (path: string) => void;
}
const layerOptions: [MapLayerMode, string][] = [['rainfall','Rainfall'],['availability','Availability'],
  ['wsi','Water stress'],['borewell','Borewell risk'],['recharge','Recharge']];
const horizonOptions: [ForecastHorizon, string][] = [['current','Now'],['7d','7 days'],['15d','15 days'],['30d','30 days']];
const metricLabels = { exploitation:'Exploitation category', availability:'Water availability', wsi:'Supply adequacy', borewell:'Borewell resilience',
  recharge:'Recharge potential', rainfall:'Rainfall' };
const noRainDays: RainDay[] = [];
const motionQuery = '(prefers-reduced-motion: reduce)';

function linkedWardName() {
  return resolveHybridSearch(window.location).get('ward')?.toLowerCase() ?? '';
}
function wardNamed(name: string) {
  return name ? HYDERABAD_WARDS.find(item => [item.id,item.name,item.fullName].some(key => key.toLowerCase() === name)) : undefined;
}

export function MapExperience({weather, selectedWard, onSelectWard, onRetryWeather, onExport, navigate}: MapExperienceProps) {
  // All view state below lives only while the map page is mounted, so a normal re-entry starts fresh.
  const [deepLinkWard, setDeepLinkWard] = useState(() => wardNamed(linkedWardName()));
  const ward = deepLinkWard ?? selectedWard;
  const demo = useDemoMode();
  const [layer, setLayer] = useState<MapLayerMode>(() =>
    demo && resolveHybridSearch(window.location).get('layer') === 'exploitation' ? 'exploitation' : 'rainfall');
  const [horizon, setHorizon] = useState<ForecastHorizon>('current');
  const [filter, setFilter] = useState<RiskTierFilter>('all');
  const [showBorewells, setShowBorewells] = useState(demo);
  const [showStations, setShowStations] = useState(demo);
  const [showZones, setShowZones] = useState(true);
  const [showPoint, setShowPoint] = useState(true);
  const [query, setQuery] = useState('');
  const [expanded, setExpanded] = useState(false);
  const [metric, setMetric] = useState<RainPeriod>('daily');
  const [date, setDate] = useState('');
  const [play, setPlay] = useState(false);
  const [reduce, setReduce] = useState(() => window.matchMedia(motionQuery).matches);
  const workspaceRef = useRef<HTMLDivElement>(null);
  const expandRef = useRef<HTMLButtonElement>(null);
  const closeRef = useRef<HTMLButtonElement>(null);
  const wasExpanded = useRef(false);
  const appliedLink = useRef<string | null>(null);
  const days = weather.rainDays ?? noRainDays;
  const loading = weather.fetchedAt === 'Loading';
  const todayIndex = days.findIndex(day => day.forecast);
  const selectedIndex = days.findIndex(day => day.date === date);
  // Demo Mode opens on the most recent wet day, so the map has something to show; dry days stay selectable.
  let opening = todayIndex < 0 ? days.length - 1 : todayIndex - 1;
  if (demo) for (let i = opening; i >= 0; i--) if ((days[i]?.value ?? 0) > 0) { opening = i; break; }
  const index = selectedIndex >= 0 ? selectedIndex : days.length ? Math.max(0, opening) : -1;
  const sample = useMemo(() => rainfallForPeriod(days,index,metric), [days,index,metric]);
  const thresholds = useMemo(() => rainThresholds(days,metric), [days,metric]);
  const grid = weather.grid;
  const supported = useMemo(() => supportedWardIds(grid), [grid]);

  useEffect(() => {
    const media = window.matchMedia(motionQuery);
    const update = () => { setReduce(media.matches); if (media.matches) setPlay(false); };
    media.addEventListener('change',update);
    return () => media.removeEventListener('change',update);
  }, []);
  useEffect(() => {
    // Apply a ward link once per change of the link, so unrelated hash changes keep the user's choice.
    const sync = () => {
      const name = linkedWardName();
      if (name === appliedLink.current) return;
      appliedLink.current = name;
      const wanted = wardNamed(name);
      setDeepLinkWard(wanted);
      if (wanted) onSelectWard(wanted);
    };
    sync();
    window.addEventListener('hashchange',sync);
    window.addEventListener('popstate',sync);
    return () => { window.removeEventListener('hashchange',sync); window.removeEventListener('popstate',sync); };
  }, [onSelectWard]);
  useEffect(() => {
    if (!play) return;
    if (layer !== 'rainfall' || reduce || index < 0) { setPlay(false); return; }
    const timer = window.setTimeout(() => {
      if (index >= days.length - 1) setPlay(false);
      else setDate(days[index+1].date);
    }, 720);
    return () => window.clearTimeout(timer);
  }, [play, layer, reduce, index, days]);
  useEffect(() => {
    if (!expanded) {
      if (wasExpanded.current) expandRef.current?.focus({preventScroll:true});
      wasExpanded.current = false;
      return;
    }
    wasExpanded.current = true;
    const frame = requestAnimationFrame(() => closeRef.current?.focus());
    const keydown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') { event.preventDefault(); setExpanded(false); }
      if (event.key !== 'Tab' || !workspaceRef.current) return;
      const controls = Array.from(workspaceRef.current.querySelectorAll<HTMLElement>('a[href],button,input,select,summary,[tabindex="0"]'))
        .filter(node => node.tabIndex >= 0 && !node.matches(':disabled') && node.getClientRects().length > 0 &&
          !node.closest('details:not([open]) > :not(summary)'));
      const first = controls[0], last = controls[controls.length - 1];
      if (event.target === (event.shiftKey ? first : last) || !workspaceRef.current.contains(document.activeElement)) {
        event.preventDefault(); (event.shiftKey ? last : first)?.focus();
      }
    };
    document.body.classList.add('map-is-expanded');
    window.addEventListener('keydown', keydown);
    return () => {
      cancelAnimationFrame(frame);
      document.body.classList.remove('map-is-expanded');
      window.removeEventListener('keydown', keydown);
    };
  }, [expanded]);

  const results = query.trim() ? HYDERABAD_WARDS.filter(item => [item.name,item.fullName,item.zone].some(name =>
    name.toLowerCase().includes(query.trim().toLowerCase()))).slice(0,6) : [];
  const groups = useMemo(() => HYDERABAD_WARDS.reduce((counts,item) => {
    const value = wardLayerScore(item,layer,horizon);
    if (value !== null) counts[getTierFromScore(value)]++;
    return counts;
  }, { critical:0, watch:0, healthy:0 }), [layer,horizon]);
  const rainfall = layer === 'rainfall';
  const score = wardLayerScore(ward,layer,horizon);
  const tier = score === null ? null : getTierFromScore(score);
  const depth = horizon === '30d' ? ward.proj30d : horizon === '15d' ? ward.proj15d : horizon === '7d' ? ward.proj7d : ward.depthM;
  const stress = horizon === '30d' ? ward.wsi30d : horizon === '15d' ? Number((ward.wsi + (ward.wsi30d - ward.wsi) * .55).toFixed(1)) :
    horizon === '7d' ? Number((ward.wsi + (ward.wsi30d - ward.wsi) * .25).toFixed(1)) : ward.wsi;
  const distance = grid ? distanceKm([ward.lat, ward.lng], grid) : null;
  const wardSupported = supported.has(ward.id);
  function selectWard(next: WardMetric) { setDeepLinkWard(undefined); onSelectWard(next); setQuery(''); }
  function jump(next: number) { if (days[next]) setDate(days[next].date); setPlay(false); }
  function togglePlay() {
    if (!play && index >= days.length-1) setDate(days[0].date);
    setPlay(!play);
  }
  const linkedHistory = (event: React.MouseEvent<HTMLAnchorElement>) => {
    if (event.button === 0 && !event.metaKey && !event.ctrlKey && !event.altKey && !event.shiftKey) {
      event.preventDefault(); navigate('/history');
    }
  };
  const scenarios = <>
    <div className="wardMetricList"><div><span>Groundwater depth</span><strong>{depth} m</strong></div>
      <div><span>Water stress index</span><strong>{stress}%</strong></div>
      <div><span>Borewell failure risk</span><strong>{ward.borewellRisk}%</strong></div>
      <div><span>Daily supply gap</span><strong>{ward.deficitMld} MLD</strong></div></div>
    <div className="supplySummary"><span>Supply vs demand</span><strong>{ward.supplyMld} / {ward.demandMld} MLD</strong>
      <div><i style={{width:Math.min(100,ward.supplyMld / ward.demandMld * 100)+'%'}}/></div>
      <small>Estimated population {ward.populationK}k · ~{ward.daysToCritical} days to critical</small></div>
    <details className="dataNote"><summary>About these numbers</summary><p>Ward boundaries represent real geometry. Water balance, depth and borewell risk are illustrative ward scenarios. Groundwater stations measure at individual locations.</p></details>
  </>;

  return <section className="mapSection mapExperience" id="groundwater">
    <div className="wrap">
      <div className="sectionHeader">
        <div><p className="eyebrow">Hyderabad · GHMC geography</p><h1>Where is it raining, and where is the pressure?</h1></div>
        <div><p>Switch between rainfall by day and the illustrative water indicators. Select a ward to inspect it.</p>
          <p><a href="/history" onClick={linkedHistory}>Measured station history</a></p>
          <button className="atlasExport" type="button" onClick={onExport}><Download size={16}/>Export selected ward</button></div>
      </div>
      <p className="mapHelp">Click the map to enable scroll zoom. With the map focused, + and − zoom and the arrow keys pan.</p>
      <div ref={workspaceRef} role={expanded ? 'dialog' : undefined} aria-modal={expanded || undefined}
        aria-label={expanded ? 'Fullscreen ward atlas' : undefined} className={'mapWorkspace' + (expanded ? ' mapExpanded' : '')}>
        {expanded && <div className="mapFullscreenBar"><strong>Ward atlas</strong><button type="button" ref={closeRef}
          onClick={() => setExpanded(false)}><Minimize2 size={16}/>Exit fullscreen</button></div>}
        <div className="mapPanel">
          <div className="mapToolbar">
            <div className="mapControlGroup" role="group" aria-label="Map layer">
              {(demo ? [...layerOptions, ['exploitation','Exploitation'] as [MapLayerMode,string]] : layerOptions).map(([id,label]) => <button type="button" key={id} aria-pressed={id===layer}
                className={id===layer ? 'selected' : ''} onClick={() => { setLayer(id); setPlay(false); }}>{label}</button>)}
            </div>
            <div className="mapUtilityControls"><div className="mapSearch">
              <Search size={15} aria-hidden="true"/><input value={query} onChange={event => setQuery(event.target.value)}
                onKeyDown={event => {
                  if (event.key === 'Escape' && query) { event.stopPropagation(); setQuery(''); }
                  if (event.key === 'Enter' && results[0]) { event.preventDefault(); selectWard(results[0]); }
                }}
                placeholder="Find a ward" aria-label="Find a ward"/>
              {query.trim() && <div className="searchResults">
                {results.length ? results.map(result => <button key={result.id} type="button" onClick={() => selectWard(result)}>{result.name}<small>{result.zone}</small></button>) :
                  <p>No wards match this search.</p>}
              </div>}
            </div></div>
          </div>
          <div className="wardShortcuts"><span>Quick select</span>{FEATURED_WARD_NAMES.map(name => {
            const item = findWardByName(name);
            return <button type="button" key={item.id} aria-pressed={item.id===ward.id} className={item.id===ward.id ? 'selected' : ''}
              onClick={() => selectWard(item)}>{item.name}</button>;
          })}</div>
          <div className="largeMap">
            <button ref={expandRef} type="button" className="expandMapButton" aria-expanded={expanded} aria-label={expanded ? 'Exit fullscreen' : 'Fullscreen map'}
              onClick={() => setExpanded(!expanded)}>{expanded ? <Minimize2 size={16}/> : <Maximize2 size={16}/>}</button>
            <HyderabadMap demo={demo} expanded={expanded} selectedWard={ward} onSelectWard={selectWard} initialWard={deepLinkWard}
              layer={layer} horizon={horizon} tierFilter={filter} showBorewells={showBorewells} showStations={showStations}
              showZones={showZones} showPoint={showPoint} grid={grid} supported={supported} sample={sample}
              thresholds={thresholds} period={metric}>
              {rainfall && !days.length && <div className="mapNotice mapRainNotice">
                {loading ? <strong>Loading rainfall…</strong> : <>
                  <strong>Rainfall data unavailable</strong>
                  <span>No rainfall values are shown or estimated. Water indicators and measured station history stay available.</span>
                  <button type="button" onClick={onRetryWeather}>Retry rainfall</button>
                </>}
              </div>}
            </HyderabadMap>
          </div>
          <fieldset className="atlasOverlays"><legend>Map overlays</legend>
            <label><input type="checkbox" checked={showZones} onChange={event => setShowZones(event.target.checked)}/>Zone boundaries</label>
            <label><input type="checkbox" checked={showPoint} disabled={!rainfall} onChange={event => setShowPoint(event.target.checked)}/>Rainfall grid point</label>
            <label><input type="checkbox" checked={showBorewells} onChange={event => setShowBorewells(event.target.checked)}/>Demo borewells</label>
            <label><input type="checkbox" checked={showStations} onChange={event => setShowStations(event.target.checked)}/>Demo stations</label>
          </fieldset>
          {rainfall ? <div className="rainPeriod">
            <RainTimeline days={days} index={index} todayIndex={todayIndex} sample={sample} metric={metric} playing={play}
              reduce={reduce} onMetric={setMetric} onJump={jump} onTogglePlay={togglePlay}/>
            {!days.length && <div className="mapRainUnavailable">
              <p role="status">{loading ? 'Loading Hyderabad rainfall…' : 'Rainfall unavailable · no verified provider sample.'}</p>
              {!loading && <button type="button" onClick={onRetryWeather}>Retry rainfall</button>}
            </div>}
          </div> : <div className="mapOptions">
            <div className="horizonControls" role="group" aria-label="Illustrative forecast horizon">{horizonOptions.map(([id,label]) =>
              <button type="button" key={id} className={id===horizon ? 'selected' : ''} aria-pressed={id===horizon} onClick={() => setHorizon(id)}>{label}</button>)}</div>
            <div className="tierControls" role="group" aria-label="Illustrative ward tier">
              {([['all','All '+HYDERABAD_WARDS.length],['critical','Critical '+groups.critical],['watch','Watch '+groups.watch],['healthy','Stable '+groups.healthy]] as [RiskTierFilter,string][])
                .map(([id,label]) => <button type="button" key={id} className={id===filter ? 'selected' : ''} aria-pressed={id===filter} onClick={() => setFilter(id)}>{label}</button>)}
            </div>
          </div>}
          <div className="mapCaption"><span>Ward boundaries · DataMeet / OpenStreetMap</span>
            <span>{rainfall ? 'Rainfall · Open-Meteo grid-model estimate at one returned point' : 'Water indicators · illustrative'}</span></div>
        </div>
        <aside className="wardDetails" aria-label="Ward inspector">
          <div className="wardDetailHeading"><div><span className="statusLabel">{ward.zone} · Ward {ward.wardNo}</span><h3>{ward.name}</h3></div>
            {!rainfall && layer !== 'exploitation' && tier && <span className={'riskLabel ' + tier}><i/>Illustrative {tier==='critical' ? 'Critical' : tier==='watch' ? 'Watch' : 'Stable'}</span>}</div>
          {rainfall ? <>
            <div className="mapRainInspector">
              <div className="mapBadges"><span>Open-Meteo · model estimate</span>
                {sample && <span className={sample.forecast ? 'forecast' : ''}>{rainKind(sample, metric)}</span>}</div>
              <p>{demo && !wardSupported && sample ? 'Demonstration estimate for this ward · synthetic' : wardSupported ? (metric==='week' ? '7-day total' : 'Daily total') + ' · grid estimate shared by ' + supported.size + ' wards' :
                sample ? 'Grid point value · not a value for this ward' : 'No rainfall sample'}</p>
              <strong className="mapRainValue">{sample?.value == null ? 'Unavailable' : <>{demo && !wardSupported ? demoWardRain(sample.value, ward) : sample.value} <small>mm</small></>}</strong>
              {demo && sample && weather.syntheticDates?.includes(sample.date) && <p><span className="demoTag">Synthetic day</span></p>}
              {sample && metric==='week' && sample.value===null && <p>{sample.readings ?? 0} of 7 days have readings. A partial total is not shown.</p>}
              {sample && grid && <dl>
                <div><dt>{metric==='week' ? 'Window ending' : 'Date'}</dt><dd>{formatRainDay(sample.date)} IST</dd></div>
                <div><dt>Grid point</dt><dd>{grid[0].toFixed(3)}°, {grid[1].toFixed(3)}°</dd></div>
                <div><dt>Distance from ward centre</dt><dd>{distance?.toFixed(1)} km</dd></div>
                <div><dt>Fetched</dt><dd>{new Date(weather.fetchedAt).toLocaleString('en-GB',{timeZone:'Asia/Kolkata',dateStyle:'medium',timeStyle:'short'})} IST</dd></div>
              </dl>}
              {grid && !demo && <p>{wardSupported ? 'The ward centre is within ' + GRID_SUPPORT_KM + ' km of the point.' :
                'The point is more than ' + GRID_SUPPORT_KM + ' km away, so this ward is left uncoloured.'} The response gives no cell size; global weather models here are about 9 km or coarser. Not a rain-gauge observation.</p>}
              {days.length>0 && <RainSparkline days={days} index={index} todayIndex={todayIndex} metric={metric} select={jump}/>}
              <p className="sr-only" aria-live="polite">{play ? '' : ward.name + '. ' + describeRain(sample,metric)}</p>
            </div>
            <details className="mapScenarioDetails"><summary>Illustrative ward scenarios</summary>{scenarios}</details>
          </> : <>
            <div className="primaryMetric"><span>{metricLabels[layer]} · illustrative</span>
              <strong>{score === null ? 'Unavailable' : <><i aria-hidden="true" style={{background:wardScoreColor(score)}}/>{layer === 'exploitation' ? exploitation(ward).name : <>{score}<small>/100</small></>}</>}</strong></div>
            {layer === 'exploitation' && <p>Stage of extraction {exploitation(ward).stage}% · demonstration category</p>}
            <small>Illustrative ward scenarios</small>
            {scenarios}
          </>}
          <a className="forecastLink" href="/history" onClick={linkedHistory}>Measured station history →</a>
          <button type="button" className="forecastLink" onClick={() => navigate('/forecast')}>Explore {ward.name} scenarios →</button>
          <button type="button" className="atlasExport" onClick={onExport}><Download size={15}/>Export ward JSON</button>
        </aside>
      </div>
    </div>
  </section>;
}
