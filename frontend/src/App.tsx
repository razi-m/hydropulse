import { Personalization } from './components/Personalization';
import { Navigation, EditorialPage, Home, Analytics, Workflow } from './components/AtlasPages';
import './atlas.css';
import { lazy, Suspense, useEffect, useMemo, useRef, useState } from 'react';
import { Check, Download, Droplets, Maximize2, Minimize2, Search, Send, Waves, X } from 'lucide-react';
import { FEATURED_WARD_NAMES, fetchHyderabadWeather, findWardByName, getColorForScore, getTierFromScore, getWardScoreForLayer, HYDERABAD_WARDS } from './data/hyderabadEngine';
import { ForecastHorizon, MapLayerMode, RiskTierFilter, WardMetric, WeatherSnapshot } from './types/water';
const HyderabadMap = lazy(() => import('./components/HyderabadMap').then(m => ({default:m.HyderabadMap})));
const ModulesSection = lazy(() => import('./components/ModulesSection').then(m => ({default:m.ModulesSection})));

function Logo() {
  return <span className="logo"><span className="logoicon"><Droplets size={17} strokeWidth={1.6} /></span><span>HYDRO-PULSE</span></span>;
}

export default function App() {
  const [selectedWard, setSelectedWard] = useState<WardMetric>(() => findWardByName('Kondapur'));
  const [layer, setLayer] = useState<MapLayerMode>('availability');
  const [horizon, setHorizon] = useState<ForecastHorizon>('current');
  const [tierFilter, setTierFilter] = useState<RiskTierFilter>('all');
  const [showBorewells, setShowBorewells] = useState(true);
  const [showStations, setShowStations] = useState(true);
  const [showZones, setShowZones] = useState(true);
  const [searchQuery, setSearchQuery] = useState('');
  const [scenarioOpen, setScenarioOpen] = useState(false);
  const [rain, setRain] = useState(50);
  const [mapExpanded, setMapExpanded] = useState(false);
  const [chatOpen, setChatOpen] = useState(false);
  const [chatDraft, setChatDraft] = useState('');
  const [chatMessages, setChatMessages] = useState<string[]>(['Ask about a Hyderabad ward. This demo has no AI service connected.']);
  const [toast, setToast] = useState('');
  const [path, setPath] = useState(window.location.pathname);
  const [mapVisited, setMapVisited] = useState(path === '/map');
  const go = (url: string) => {
    const target = url === 'forecast' ? '/forecast' : url;
    if (window.location.pathname !== target) window.history.pushState(null, '', target);
    setPath(target);
    setMapExpanded(false);
    setChatOpen(false);
    window.scrollTo({ top: 0, behavior: 'instant' });
    requestAnimationFrame(() => document.getElementById('main-content')?.focus({preventScroll:true}));
  };
  useEffect(() => {
    const change = () => { setPath(window.location.pathname); setMapExpanded(false); setChatOpen(false); };
    window.addEventListener('popstate', change);
    return () => window.removeEventListener('popstate', change);
  }, []);
  useEffect(() => {
    if (path === '/map') setMapVisited(true);
    document.title = (path === '/' ? 'Hyderabad groundwater atlas' : path.slice(1)) + ' · Hydro-Pulse';
  }, [path]);
  const cursorGlow = useRef<HTMLDivElement>(null);
  const particleField = useRef<HTMLDivElement>(null);
  const [weather, setWeather] = useState<WeatherSnapshot>({ source: 'Weather unavailable', fetchedAt: 'Loading', recent30dRainMm: null, forecast16dRainMm: null, latestTempMaxC: null, dailySeries: [] });

  useEffect(() => { fetchHyderabadWeather().then(setWeather); }, []);
  useEffect(() => {
    const finePointer = window.matchMedia('(hover: hover) and (pointer: fine)');
    if (!finePointer.matches || window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;
    let lastParticle = 0;
    let frame = 0;
    let x = 0;
    let y = 0;
    const move = (event: PointerEvent) => {
      if (event.pointerType !== 'mouse' || (event.target instanceof Element && !!event.target.closest('.largeMap,.chart,input'))) return;
      x = event.clientX;
      y = event.clientY;
      cancelAnimationFrame(frame);
      frame = requestAnimationFrame(() => { if (cursorGlow.current) cursorGlow.current.style.transform = `translate3d(${x - 120}px, ${y - 120}px, 0)`; });
      const now = performance.now();
      if (now - lastParticle < 100 || !particleField.current) return;
      lastParticle = now;
      const dot = document.createElement('i');
      dot.className = 'cursorParticle';
      dot.style.left = `${x}px`;
      dot.style.top = `${y}px`;
      particleField.current.appendChild(dot);
      while (particleField.current.childElementCount > 8) particleField.current.firstElementChild?.remove();
      window.setTimeout(() => dot.remove(), 760);
    };
    window.addEventListener('pointermove', move, { passive: true });
    return () => { window.removeEventListener('pointermove', move); cancelAnimationFrame(frame); };
  }, []);
  useEffect(() => {
    if (!mapExpanded) return;
    const panel = document.querySelector<HTMLElement>('.mapExpanded');
    const trigger = panel?.querySelector<HTMLButtonElement>('.expandMapButton');
    trigger?.focus({preventScroll:true});
    const closeOnEscape = (event: KeyboardEvent) => {
      if (event.key === 'Escape') setMapExpanded(false);
      if (event.key !== 'Tab' || !panel) return;
      const controls = [...panel.querySelectorAll<HTMLElement>('button,a[href],input,select,summary,[tabindex="0"]')].filter(node => node.getClientRects().length);
      const edge = event.shiftKey ? controls[0] : controls[controls.length-1];
      if (edge && document.activeElement === edge) {
        event.preventDefault();
        (event.shiftKey ? controls[controls.length-1] : controls[0])?.focus();
      }
    };
    window.addEventListener('keydown', closeOnEscape);
    document.body.classList.add('map-is-expanded');
    return () => { window.removeEventListener('keydown', closeOnEscape); document.body.classList.remove('map-is-expanded'); trigger?.focus({preventScroll:true}); };
  }, [mapExpanded]);
  useEffect(() => {
    if (!toast) return;
    const timer = window.setTimeout(() => setToast(''), 2600);
    return () => window.clearTimeout(timer);
  }, [toast]);

  const cityStats = useMemo(() => {
    const n = HYDERABAD_WARDS.length;
    const criticalCount = HYDERABAD_WARDS.filter((ward) => getTierFromScore(getWardScoreForLayer(ward, layer, horizon)) === 'critical').length;
    const watchCount = HYDERABAD_WARDS.filter((ward) => getTierFromScore(getWardScoreForLayer(ward, layer, horizon)) === 'watch').length;
    return { n, criticalCount, watchCount, healthyCount: n - criticalCount - watchCount };
  }, [layer, horizon]);
  const searchResults = useMemo(() => {
    const query = searchQuery.trim().toLowerCase();
    if (!query) return [];
    return HYDERABAD_WARDS.filter((ward) => ward.name.toLowerCase().includes(query) || ward.fullName.toLowerCase().includes(query) || ward.zone.toLowerCase().includes(query)).slice(0, 6);
  }, [searchQuery]);
  const activeScore = getWardScoreForLayer(selectedWard, layer, horizon);
  const activeTier = getTierFromScore(activeScore);
  const activeColor = getColorForScore(activeScore, layer);
  const displayedDepth = horizon === '30d' ? selectedWard.proj30d : horizon === '15d' ? selectedWard.proj15d : horizon === '7d' ? selectedWard.proj7d : selectedWard.depthM;
  const displayedWsi = horizon === '30d' ? selectedWard.wsi30d : horizon === '15d' ? Number((selectedWard.wsi + (selectedWard.wsi30d - selectedWard.wsi) * 0.55).toFixed(1)) : horizon === '7d' ? Number((selectedWard.wsi + (selectedWard.wsi30d - selectedWard.wsi) * 0.25).toFixed(1)) : selectedWard.wsi;

  const exportWard = () => {
    const payload = { exportedAt: new Date().toISOString(), city: 'Hyderabad, Telangana, India', selectedWard: selectedWard.fullName, weatherSource: weather.source, note: 'GHMC boundaries and illustrative ward metrics. Weather availability is recorded separately.', wardSummary: selectedWard };
    const url = URL.createObjectURL(new Blob([JSON.stringify(payload, null, 2)], { type: 'application/json' }));
    const link = document.createElement('a');
    link.href = url;
    link.download = `hydro-pulse-${selectedWard.name.toLowerCase().replace(/\s+/g, '-')}.json`;
    link.click();
    URL.revokeObjectURL(url);
    setToast(`Exported ${selectedWard.name} snapshot`);
  };
  const sendChat = () => {
    const message = chatDraft.trim();
    if (!message) return;
    setChatMessages((items) => [...items, `You: ${message}`, 'Demo reply: connect an AI service to answer with live platform data.']);
    setChatDraft('');
  };

  return (
    <>
      <Navigation path={path} navigate={go}/>
      <main id="main-content" tabIndex={-1} className="atlasMain">
        {path === '/' && <Home navigate={go}/>}
        {(path === '/about' || path === '/features' || path === '/impact') && <EditorialPage path={path} navigate={go}/>}
        {path === '/workflow' && <section className="atlasStory"><p className="kicker">Processing sequence</p><h1>From well to warning</h1><p className="lead">Follow a reading through the local pilot and its planned publication step.</p><Workflow/></section>}
        {(mapVisited || path === '/map') && <div hidden={path !== '/map'}>
        <section className="mapSection" id="groundwater">
          <div className="wrap">
            <div className="sectionHeader">
              <div><p className="eyebrow">Hyderabad · GHMC geography</p><h1>Ward atlas</h1></div>
              <div><p>Ward indicators are illustrative. <a href="/history" onClick={event => {
                if (event.button === 0 && !event.ctrlKey && !event.metaKey && !event.shiftKey && !event.altKey) {
                  event.preventDefault();
                  go('/history');
                }
              }}>Measured station history</a></p><button className="atlasExport" onClick={exportWard}><Download size={16}/>Export selected ward</button></div>
            </div>
            <div role={mapExpanded ? "dialog" : undefined} aria-modal={mapExpanded || undefined} aria-label={mapExpanded ? "Fullscreen ward atlas" : undefined} className={`mapWorkspace${mapExpanded ? ' mapExpanded' : ''}`}>
              <div className="mapPanel">
                <div className="mapToolbar">
                  <div className="mapControlGroup" aria-label="Map layer">
                    {([{ id: 'availability', label: 'Availability' }, { id: 'wsi', label: 'Water stress' }, { id: 'borewell', label: 'Borewell risk' }, { id: 'recharge', label: 'Recharge' }, { id: 'rainfall', label: 'Rainfall' }] as { id: MapLayerMode; label: string }[]).map((option) => <button type="button" key={option.id} className={layer === option.id ? 'selected' : ''} onClick={() => setLayer(option.id)}>{option.label}</button>)}
                  </div>
                  <div className="mapUtilityControls">
                    <label className="mapSearch"><Search size={15} /><input value={searchQuery} onChange={(event) => setSearchQuery(event.target.value)} placeholder="Find a ward" aria-label="Find a ward" />{searchResults.length > 0 && <div className="searchResults">{searchResults.map((ward) => <button key={ward.id} type="button" onClick={() => { setSelectedWard(ward); setSearchQuery(''); }}>{ward.name}<small>{ward.zone}</small></button>)}</div>}</label>

                  </div>
                </div>
                <div className="wardShortcuts"><span>Quick select</span>{FEATURED_WARD_NAMES.map((name) => { const ward = findWardByName(name); return <button key={ward.id} className={selectedWard.id === ward.id ? 'selected' : ''} type="button" onClick={() => setSelectedWard(ward)}>{ward.name}</button>; })}</div>
                <div className="largeMap"><button className="expandMapButton" type="button" aria-expanded={mapExpanded} aria-label={mapExpanded ? "Exit fullscreen" : "Fullscreen map"} onClick={() => setMapExpanded(!mapExpanded)}>{mapExpanded ? <Minimize2 size={15} /> : <Maximize2 size={15} />}{mapExpanded ? 'Exit map' : 'Expand map'}</button><Suspense fallback={<p role="status">Loading map…</p>}><HyderabadMap weather={weather} expanded={mapExpanded} active={path === "/map"} selectedWard={selectedWard} onSelectWard={setSelectedWard} layer={layer} horizon={horizon} tierFilter={tierFilter} showBorewells={showBorewells} showStations={showStations} showZones={showZones} /></Suspense></div>
                <fieldset className="atlasOverlays"><legend>Map overlays</legend><label><input type="checkbox" checked={showBorewells} onChange={(event) => setShowBorewells(event.target.checked)} />Demo borewells</label><label><input type="checkbox" checked={showStations} onChange={(event) => setShowStations(event.target.checked)} />Demo stations</label><label><input type="checkbox" checked={showZones} onChange={(event) => setShowZones(event.target.checked)} />Zone boundaries</label></fieldset>
                {layer !== "rainfall" && <div className="mapOptions">
                  <div className="horizonControls" aria-label="Forecast horizon">{([{ id: 'current', label: 'Now' }, { id: '7d', label: '7 days' }, { id: '15d', label: '15 days' }, { id: '30d', label: '30 days' }] as { id: ForecastHorizon; label: string }[]).map((option) => <button type="button" key={option.id} className={horizon === option.id ? 'selected' : ''} onClick={() => setHorizon(option.id)}>{option.label}</button>)}</div>
                  <div className="tierControls">{([{ id: 'all', label: `All ${cityStats.n}` }, { id: 'critical', label: `Critical ${cityStats.criticalCount}` }, { id: 'watch', label: `Watch ${cityStats.watchCount}` }, { id: 'healthy', label: `Stable ${cityStats.healthyCount}` }] as { id: RiskTierFilter; label: string }[]).map((option) => <button key={option.id} className={tierFilter === option.id ? 'selected' : ''} type="button" onClick={() => setTierFilter(option.id)}>{option.label}</button>)}</div>
                </div>
                }<div className="mapCaption"><span>Ward boundaries: GHMC via DataMeet / OpenStreetMap</span><span>Water metrics: illustrative demo estimates</span></div>
              </div>

              <aside className="wardDetails">
                <div className="wardDetailHeading"><div><span className="statusLabel">{selectedWard.zone} · Ward {selectedWard.wardNo}</span><h3>{selectedWard.name}</h3></div>{layer !== "rainfall" && <span className={`riskLabel ${activeTier}`}><i />{activeTier === 'critical' ? 'Critical' : activeTier === 'watch' ? 'Watch' : 'Stable'}</span>}</div>
                {layer === "rainfall" ? <p>Rainfall covers a single weather grid point when available.</p> : <div className="primaryMetric"><span>{layer === 'availability' ? 'Water availability' : layer === 'wsi' ? 'Supply adequacy' : layer === 'borewell' ? 'Borewell resilience' : 'Recharge potential'}</span><strong style={{ color: activeColor }}>{activeScore}<small>/100</small></strong></div>}
                <small>Illustrative ward scenarios</small><div className="wardMetricList"><div><span>Groundwater depth</span><strong>{displayedDepth} m</strong></div><div><span>Water stress index</span><strong>{displayedWsi}%</strong></div><div><span>Borewell failure risk</span><strong>{selectedWard.borewellRisk}%</strong></div><div><span>Daily supply gap</span><strong>{selectedWard.deficitMld} MLD</strong></div></div>
                <div className="supplySummary"><span>Supply vs demand</span><strong>{selectedWard.supplyMld} / {selectedWard.demandMld} MLD</strong><div><i style={{ width: `${Math.min(100, selectedWard.supplyMld / selectedWard.demandMld * 100)}%` }} /></div><small>Estimated population {selectedWard.populationK}k · ~{selectedWard.daysToCritical} days to critical</small></div>
                <details className="dataNote"><summary>About these numbers</summary><p>GHMC ward geometry is real. Depth, borewell risk, water balance and forecasts are illustrative estimates pending agency data integration.</p></details>
                <button className="forecastLink" type="button" onClick={() => go('forecast')}>View {selectedWard.name} forecast <span>→</span></button>
              </aside>
            </div>
          </div>
        </section>

        </div>}
        {['/forecast','/report','/history'].includes(path) && <section className="atlasStory"><Analytics path={path} navigate={go}/>
          {path === '/forecast' && <details className="scenarioDemo" onToggle={e => setScenarioOpen(e.currentTarget.open)}><summary>Explore illustrative ward scenarios</summary><p>Development fixture · These curves use a rainfall slider and local formulas.</p><div className="forecastSection">{scenarioOpen && <Suspense fallback={<p role="status">Loading scenario charts…</p>}><ModulesSection selectedWard={selectedWard} onSelectWard={setSelectedWard} weather={weather} rain={rain} setRain={setRain} compact/></Suspense>}</div></details>}</section>}
        {path === '/account' && <Personalization/>}
        {!['/account','/','/about','/features','/workflow','/map','/impact','/forecast','/history','/report'].includes(path) && <section className="atlasStory"><h1>Page unavailable</h1><a href="/">Return to the atlas</a></section>}
      </main>
      <footer className="atlasFooter"><Logo/><span>Hyderabad, Telangana</span><a href="/map" onClick={e=>{e.preventDefault();go('/map')}}>Open the ward atlas →</a></footer>
      <aside hidden={!chatOpen} className={`chatPanel${chatOpen ? ' open' : ''}`} aria-hidden={!chatOpen}>
        <div className="chatHead"><div><small>Ward information · Demo</small><strong>Hydro-Pulse AI</strong></div><button type="button" onClick={() => setChatOpen(false)} aria-label="Close assistant"><X size={17} /></button></div>
        <div className="chatMessages">{chatMessages.map((message, index) => <p key={`${index}-${message}`}>{message}</p>)}</div>
        <form className="chatInput" onSubmit={(event) => { event.preventDefault(); sendChat(); }}><input value={chatDraft} onChange={(event) => setChatDraft(event.target.value)} placeholder="Ask about a ward" /><button type="submit" aria-label="Send message"><Send size={16} /></button></form>
        <small className="chatDemoNote">Demo only · no AI service connected</small>
      </aside>
      <button className="chatLauncher" type="button" onClick={() => setChatOpen(!chatOpen)} aria-label={chatOpen ? 'Close assistant' : 'Open Hydro-Pulse AI'}><Waves size={18} /><span>{chatOpen ? 'Close' : 'Ask Hydro-Pulse'}</span></button>
      {toast && <div className="toast"><Check size={15} /><span>{toast}</span></div>}
      <div className="cursorGlow" ref={cursorGlow} aria-hidden="true"/><div className="particleField" ref={particleField} aria-hidden="true"/>
    </>
  );
}
