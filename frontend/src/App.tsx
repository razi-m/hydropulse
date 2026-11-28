import { useEffect, useMemo, useRef, useState } from 'react';
import { Activity, ArrowDown, Check, Download, Droplets, Maximize2, Minimize2, Search, Send, Waves, X, Map, LineChart } from 'lucide-react';
import { FEATURED_WARD_NAMES, fetchHyderabadWeather, findWardByName, getColorForScore, getTierFromScore, getWardScoreForLayer, HYDERABAD_WARDS } from './data/hyderabadEngine';
import { ForecastHorizon, MapLayerMode, RiskTierFilter, WardMetric, WeatherSnapshot } from './types/water';
import { HyderabadMap } from './components/HyderabadMap';
import { ModulesSection } from './components/ModulesSection';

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
  const [rain, setRain] = useState(50);
  const [mapExpanded, setMapExpanded] = useState(false);
  const [chatOpen, setChatOpen] = useState(false);
  const [chatDraft, setChatDraft] = useState('');
  const [chatMessages, setChatMessages] = useState<string[]>(['Ask about a Hyderabad ward. This demo has no AI service connected.']);
  const [toast, setToast] = useState('');
  const [introReady, setIntroReady] = useState(false);
  const [activeSection, setActiveSection] = useState('story');
  const cursorGlow = useRef<HTMLDivElement>(null);
  const particleField = useRef<HTMLDivElement>(null);
  const [weather, setWeather] = useState<WeatherSnapshot>({ source: 'Cached Baseline (Offline Fallback)', fetchedAt: 'Loading', recent30dRainMm: 42.6, forecast16dRainMm: 14.2, latestTempMaxC: 30.8, dailySeries: [] });

  useEffect(() => { fetchHyderabadWeather().then(setWeather); }, []);
  useEffect(() => { const timer = window.setTimeout(() => setIntroReady(true), 420); return () => window.clearTimeout(timer); }, []);
  useEffect(() => {
    const motionPreference = window.matchMedia('(prefers-reduced-motion: reduce)');
    let observer: IntersectionObserver | undefined;
    const observe = () => {
      observer?.disconnect();
      const elements = Array.from(document.querySelectorAll<HTMLElement>('.hpHero, .hpSection, .mapSection, .forecastSection, .hpClose, .siteFooter'));
      if (motionPreference.matches) {
        document.documentElement.classList.remove('motion-ready');
        elements.forEach((element) => element.classList.remove('motion-reveal', 'is-inview'));
        return;
      }
      elements.forEach((element) => element.classList.add('motion-reveal'));
      document.documentElement.classList.add('motion-ready');
      observer = new IntersectionObserver((entries) => entries.forEach((entry) => {
        entry.target.classList.toggle('is-inview', entry.isIntersecting);
        if (entry.isIntersecting && ['story', 'groundwater', 'forecast'].includes((entry.target as HTMLElement).id)) setActiveSection((entry.target as HTMLElement).id);
      }), { threshold: 0.13, rootMargin: '0px 0px -7% 0px' });
      elements.forEach((element) => observer?.observe(element));
    };
    observe();
    motionPreference.addEventListener('change', observe);
    return () => { observer?.disconnect(); motionPreference.removeEventListener('change', observe); document.documentElement.classList.remove('motion-ready'); };
  }, []);
  useEffect(() => {
    const finePointer = window.matchMedia('(hover: hover) and (pointer: fine)');
    if (!finePointer.matches || window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;
    let lastParticle = 0;
    let frame = 0;
    let x = 0;
    let y = 0;
    const move = (event: PointerEvent) => {
      if (event.pointerType !== 'mouse') return;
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
    const closeOnEscape = (event: KeyboardEvent) => { if (event.key === 'Escape') setMapExpanded(false); };
    window.addEventListener('keydown', closeOnEscape);
    document.body.classList.add('map-is-expanded');
    return () => { window.removeEventListener('keydown', closeOnEscape); document.body.classList.remove('map-is-expanded'); };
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

  const go = (id: string) => { document.getElementById(id)?.scrollIntoView({ behavior: 'smooth' }); };
  const exportWard = () => {
    const payload = { exportedAt: new Date().toISOString(), city: 'Hyderabad, Telangana, India', selectedWard: selectedWard.fullName, weatherSource: weather.source, note: 'Real GHMC boundaries and weather with illustrative ward water metrics.', wardSummary: selectedWard };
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
      <header className="siteHeader">
        <a className="skipToContent" href="#main-content">Skip to content</a>
        <div className="siteHeaderInner">
          <a href="#story" aria-label="Hydro-Pulse home"><Logo /></a>
          <nav className="siteNav" aria-label="Main navigation">
            <button aria-label="Overview" className={activeSection === 'story' ? 'active' : ''} type="button" onClick={() => go('story')}><Droplets size={17}/><span>Overview</span></button>
            <button aria-label="Ward map" className={activeSection === 'groundwater' ? 'active' : ''} type="button" onClick={() => go('groundwater')}><Map size={17}/><span>Ward map</span></button>
            <button aria-label="Forecast" className={activeSection === 'forecast' ? 'active' : ''} type="button" onClick={() => go('forecast')}><LineChart size={17}/><span>Forecast</span></button>
          </nav>
          <div className="headerMeta"><span><i />Hyderabad · 145 wards</span><button className="exportButton" type="button" onClick={exportWard}><Download size={15} />Export ward</button></div>
        </div>
      </header>

      {!introReady && <div className="introLoader" aria-label="Loading Hydro-Pulse"><Logo /><span /></div>}

      <main className="productPage" id="main-content">
        <section className="hpHero" id="story">
          <div className="wrap hpHeroInner">
            <div className="hpHeroCopy"><p className="eyebrow">Urban water intelligence · Hyderabad</p><h1>See water stress<br/><em>before it spreads.</em></h1><p className="introCopy">Hydro-Pulse brings ward boundaries, groundwater outlook and water balance into one clear view of the city.</p><button className="hpPrimary" type="button" onClick={() => go('groundwater')}>Explore the ward map <ArrowDown size={16}/></button></div>
            <div className="hpHeroVisual" aria-label="A schematic view of Hyderabad ward boundaries"><div className="hpMapGrid"/><div className="hpContour hpContourOne"/><div className="hpContour hpContourTwo"/><div className="hpMapPin"><span/><b>HYDERABAD</b><small>17.4° N · 78.5° E</small></div><div className="hpHeroIndex"><span>WARD VIEW</span><strong>145</strong><small>GHMC boundaries</small></div></div>
            <div className="hpHeroFoot"><span>01 / 09</span><span>Water, observed across the city</span><span>Scroll to explore ↓</span></div>
          </div>
        </section>

        <section className="hpSection hpProblem wrap" id="problem"><div className="hpSectionTop"><span>02 / THE CHALLENGE</span><span>Hyderabad · ward scale</span></div><div className="hpProblemGrid"><h2>Water does not<br/>follow ward lines.</h2><div><p>Rainfall, supply and groundwater are measured in different ways. Without a shared geographic view, local pressure is harder to compare.</p><p>Hydro-Pulse places those signals alongside GHMC ward boundaries so a user can inspect a location and understand what the current demo can—and cannot—say.</p></div></div></section>

        <section className="hpSection hpSolution" id="solution"><div className="wrap"><div className="hpSectionTop"><span>03 / THE APPROACH</span><span>One place to inspect the signal</span></div><div className="hpSolutionGrid"><div><p className="eyebrow">Hydro-Pulse</p><h2>From citywide context<br/>to a single ward.</h2></div><div className="hpSolutionGraphic"><div className="hpSolutionLine"><i/><i/><i/><i/></div><div className="hpSolutionLabels"><span>Boundaries</span><span>Indicators</span><span>Outlook</span><span>Inspection</span></div><small>Geography anchors the analysis</small></div></div></div></section>

        <section className="hpSection hpWorkflow wrap" id="workflow"><div className="hpSectionTop"><span>04 / HOW IT WORKS</span><span>Transparent inputs, separate indicators</span></div><h2>Follow the data to the ward.</h2><div className="hpWorkflowSteps"><article><span>01</span><h3>Locate</h3><p>GHMC ward boundaries provide the geographic frame.</p></article><article><span>02</span><h3>Compare</h3><p>Switch between availability, water stress, borewell risk and recharge indicators.</p></article><article><span>03</span><h3>Inspect</h3><p>Open a ward to review its demo metrics and forecast outlook.</p></article></div></section>

        <section className="hpSection hpCapabilities" id="capabilities"><div className="wrap"><div className="hpSectionTop"><span>05 / WHAT YOU CAN EXPLORE</span><span>Built around the ward</span></div><div className="hpCapabilityGrid"><h2>Four views.<br/>One geography.</h2><div className="hpCapabilityRows"><div><Activity/><span>Water availability</span><small>Ward indicator</small></div><div><Waves/><span>Water stress</span><small>Supply adequacy indicator</small></div><div><Droplets/><span>Borewell risk</span><small>Illustrative assessment</small></div><div><ArrowDown/><span>Recharge</span><small>Ward indicator</small></div></div></div></div></section>

        <section className="mapSection" id="groundwater">
          <div className="wrap">
            <div className="sectionHeader">
              <div><p className="eyebrow">06 / INTERACTIVE WARD MAP · GHMC</p><h2>Inspect water stress by ward</h2></div>
              <p>Click a ward to inspect its water outlook</p>
            </div>
            <div className={`mapWorkspace${mapExpanded ? ' mapExpanded' : ''}`}>
              <div className="mapPanel">
                <div className="mapToolbar">
                  <div className="mapControlGroup" aria-label="Map layer">
                    {([{ id: 'availability', label: 'Availability' }, { id: 'wsi', label: 'Water stress' }, { id: 'borewell', label: 'Borewell risk' }, { id: 'recharge', label: 'Recharge' }] as { id: MapLayerMode; label: string }[]).map((option) => <button type="button" key={option.id} className={layer === option.id ? 'selected' : ''} onClick={() => setLayer(option.id)}>{option.label}</button>)}
                  </div>
                  <div className="mapUtilityControls">
                    <label className="mapSearch"><Search size={15} /><input value={searchQuery} onChange={(event) => setSearchQuery(event.target.value)} placeholder="Find a ward" aria-label="Find a ward" />{searchResults.length > 0 && <div className="searchResults">{searchResults.map((ward) => <button key={ward.id} type="button" onClick={() => { setSelectedWard(ward); setSearchQuery(''); }}>{ward.name}<small>{ward.zone}</small></button>)}</div>}</label>
                    <button className="expandMapButton" type="button" onClick={() => setMapExpanded(!mapExpanded)}>{mapExpanded ? <Minimize2 size={15} /> : <Maximize2 size={15} />}{mapExpanded ? 'Exit map' : 'Expand map'}</button>
                  </div>
                </div>
                <div className="mapOptions">
                  <div className="horizonControls" aria-label="Forecast horizon">{([{ id: 'current', label: 'Now' }, { id: '7d', label: '7 days' }, { id: '15d', label: '15 days' }, { id: '30d', label: '30 days' }] as { id: ForecastHorizon; label: string }[]).map((option) => <button type="button" key={option.id} className={horizon === option.id ? 'selected' : ''} onClick={() => setHorizon(option.id)}>{option.label}</button>)}</div>
                  <details className="moreMapControls"><summary>Filters and overlays</summary><div className="filterContent"><div className="tierControls">{([{ id: 'all', label: `All ${cityStats.n}` }, { id: 'critical', label: `Critical ${cityStats.criticalCount}` }, { id: 'watch', label: `Watch ${cityStats.watchCount}` }, { id: 'healthy', label: `Stable ${cityStats.healthyCount}` }] as { id: RiskTierFilter; label: string }[]).map((option) => <button key={option.id} className={tierFilter === option.id ? 'selected' : ''} type="button" onClick={() => setTierFilter(option.id)}>{option.label}</button>)}</div><label><input type="checkbox" checked={showBorewells} onChange={(event) => setShowBorewells(event.target.checked)} />Borewells</label><label><input type="checkbox" checked={showStations} onChange={(event) => setShowStations(event.target.checked)} />Stations</label><label><input type="checkbox" checked={showZones} onChange={(event) => setShowZones(event.target.checked)} />Zone boundaries</label></div></details>
                </div>
                <div className="wardShortcuts"><span>Quick select</span>{FEATURED_WARD_NAMES.map((name) => { const ward = findWardByName(name); return <button key={ward.id} className={selectedWard.id === ward.id ? 'selected' : ''} type="button" onClick={() => setSelectedWard(ward)}>{ward.name}</button>; })}</div>
                <div className="largeMap"><HyderabadMap selectedWard={selectedWard} onSelectWard={setSelectedWard} layer={layer} horizon={horizon} tierFilter={tierFilter} showBorewells={showBorewells} showStations={showStations} showZones={showZones} /></div>
                <div className="mapCaption"><span>Ward boundaries: GHMC via DataMeet / OpenStreetMap</span><span>Water metrics: illustrative demo estimates</span></div>
              </div>

              <aside className="wardDetails">
                <div className="wardDetailHeading"><div><span className="statusLabel">{selectedWard.zone} · Ward {selectedWard.wardNo}</span><h3>{selectedWard.name}</h3></div><span className={`riskLabel ${activeTier}`}><i />{activeTier === 'critical' ? 'Critical' : activeTier === 'watch' ? 'Watch' : 'Stable'}</span></div>
                <div className="primaryMetric"><span>{layer === 'availability' ? 'Water availability' : layer === 'wsi' ? 'Supply adequacy' : layer === 'borewell' ? 'Borewell resilience' : 'Recharge potential'}</span><strong style={{ color: activeColor }}>{activeScore}<small>/100</small></strong></div>
                <div className="wardMetricList"><div><span>Groundwater depth</span><strong>{displayedDepth} m</strong></div><div><span>Water stress index</span><strong>{displayedWsi}%</strong></div><div><span>Borewell failure risk</span><strong>{selectedWard.borewellRisk}%</strong></div><div><span>Daily supply gap</span><strong>{selectedWard.deficitMld} MLD</strong></div></div>
                <div className="supplySummary"><span>Supply vs demand</span><strong>{selectedWard.supplyMld} / {selectedWard.demandMld} MLD</strong><div><i style={{ width: `${Math.min(100, selectedWard.supplyMld / selectedWard.demandMld * 100)}%` }} /></div><small>Estimated population {selectedWard.populationK}k · ~{selectedWard.daysToCritical} days to critical</small></div>
                <details className="dataNote"><summary>About these numbers</summary><p>GHMC ward geometry is real. Depth, borewell risk, water balance and forecasts are illustrative estimates pending agency data integration.</p></details>
                <button className="forecastLink" type="button" onClick={() => go('forecast')}>View {selectedWard.name} forecast <span>→</span></button>
              </aside>
            </div>
          </div>
        </section>

        <section className="forecastSection" id="forecast">
          <ModulesSection selectedWard={selectedWard} onSelectWard={setSelectedWard} weather={weather} rain={rain} setRain={setRain} compact />
        </section>

        <section className="hpSection hpImpact wrap" id="impact"><div className="hpSectionTop"><span>08 / WHY WARD-SCALE</span><span>Clear provenance over false precision</span></div><div className="hpImpactGrid"><h2>Geography first.<br/><em>Claims, checked.</em></h2><div><p>Real GHMC boundary geometry meets weather context and explicitly labelled illustrative water metrics.</p><p>Spatial rainfall observations are not connected yet, so this version does not present a rainfall heatmap.</p><button className="hpTextLink" type="button" onClick={() => go('groundwater')}>Inspect a ward <span>↗</span></button></div></div></section>

        <section className="hpClose" id="next"><div className="wrap hpCloseInner"><p className="eyebrow">09 / EXPLORE HYDERABAD</p><h2>Start with a ward.<br/>Follow the water.</h2><button className="hpPrimary" type="button" onClick={() => go('groundwater')}>Open the ward map <ArrowDown size={16}/></button></div></section>
      </main>

      <footer className="siteFooter"><div className="wrap"><Logo /><p>Ward geometry from DataMeet / OpenStreetMap · Weather from {weather.source} · Ward water metrics are illustrative estimates</p></div></footer>

      <aside className={`chatPanel${chatOpen ? ' open' : ''}`} aria-hidden={!chatOpen}>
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
