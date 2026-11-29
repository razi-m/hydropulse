import { demoWeather, demoReply } from './demo/data';
import { demoService, demoSession } from './demo/account';
import { useDemoMode } from './demo/mode';
import './demo/demo.css';
import { lazy, useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Check, Send, X } from 'lucide-react';
import { Personalization } from './components/Personalization';
import { Analytics } from './components/AtlasPages';
import './atlas.css';
import './hybrid-global.css';
import './hybrid-motion.css';
import { HybridNavigation, HydroWordmark } from './components/HybridNavigation';
import { HydroIntro, WaterCursor } from './components/HybridMotion';
import { RouteBoundary } from './components/RouteBoundary';
import { HybridHome, HybridProblem, HybridSolution, HybridWorkflow, HybridFeatures, HybridImpact, HybridClosing } from './components/HybridEditorial';
import { hybridHref, resolveHybridPath } from './data/hybridRoutes';
import { fetchHyderabadWeather, findWardByName } from './data/hyderabadEngine';
import type { WardMetric, WeatherSnapshot } from './types/water';

const MapExperience = lazy(() => import('./components/MapExperience').then(m => ({default:m.MapExperience})));
const ModulesSection = lazy(() => import('./components/ModulesSection').then(m => ({default:m.ModulesSection})));

const waitingWeather: WeatherSnapshot = {
  source:'Weather unavailable', fetchedAt:'Loading', recent30dRainMm:null,
  forecast16dRainMm:null, latestTempMaxC:null, dailySeries:[]
};
const introFile = (import.meta.env.VITE_AUTHORIZED_INTRO_ASSET as string | undefined) || '/intro.mp4';

function shouldPlayIntro() {
  // First entry of a browser session, on whichever page the visitor opens.
  if (matchMedia('(prefers-reduced-motion: reduce)').matches) return false;
  try { return sessionStorage.getItem('hydropulse:intro-seen') !== 'yes'; } catch { return false; }
}

export default function App() {
  const [selectedWard,setSelectedWard] = useState<WardMetric>(()=>findWardByName('Kondapur'));
  const [scenarioOpen,setScenarioOpen] = useState(false);
  const [rain,setRain] = useState(50);
  const [chatOpen,setChatOpen] = useState(false);
  const [chatDraft,setChatDraft] = useState('');
  const [chatMessages,setChatMessages] = useState<string[]>(['Ask about a Hyderabad ward. This demo has no AI service connected.']);
  const [toast,setToast] = useState('');
  const [path,setPath] = useState(()=>resolveHybridPath(window.location));
  const activePath = useRef(path);
  const [liveWeather,setWeather] = useState(waitingWeather);
  const demo = useDemoMode();
  const weather = useMemo(()=>demo ? demoWeather(liveWeather) : liveWeather,[demo,liveWeather]);
  const weatherRequest = useRef(0);
  const shell=useRef<HTMLDivElement>(null);
  const [intro,setIntro] = useState(shouldPlayIntro);
  const chatInput=useRef<HTMLInputElement>(null);
  const closeChat=useCallback(()=>{
    setChatOpen(false);
    document.getElementById('assistant-toggle')?.focus();
  },[]);
  useEffect(()=>{
    if(!chatOpen) return;
    chatInput.current?.focus({preventScroll:true});
    const escape=(event:KeyboardEvent)=>{if(event.key==='Escape'&&!event.defaultPrevented){event.preventDefault();closeChat();}};
    addEventListener('keydown',escape);
    return ()=>removeEventListener('keydown',escape);
  },[chatOpen,closeChat]);

  const closeIntro = useCallback(()=>{
    setIntro(false);
    try {sessionStorage.setItem('hydropulse:intro-seen','yes');} catch {}
    requestAnimationFrame(()=>document.getElementById('main-content')?.focus({preventScroll:true}));
  },[]);
  const setRoute = useCallback((target: string)=>{
    if (activePath.current === target) return;
    activePath.current=target;
    setPath(target);
    setChatOpen(false);
    setScenarioOpen(false);
    if (target !== '/') setIntro(false);
    scrollTo({top:0,behavior:'instant'});
    requestAnimationFrame(()=>document.getElementById('main-content')?.focus({preventScroll:true}));
  },[]);
  const go = useCallback((url: string)=>{
    const next=new URL(url==='forecast'?'/forecast':url,window.location.origin);
    const target=resolveHybridPath(next);
    const href=hybridHref(next.pathname+next.search+next.hash);
    if (href !== location.pathname+location.search+location.hash &&
        (activePath.current !== target || next.search !== location.search)) history.pushState(null,'',href);
    setRoute(target);
  },[setRoute]);

  useEffect(()=>{
    const sync=()=>setRoute(resolveHybridPath(window.location));
    window.addEventListener('popstate',sync);
    window.addEventListener('hashchange',sync);
    return ()=>{
      window.removeEventListener('popstate',sync);
      window.removeEventListener('hashchange',sync);
    };
  },[setRoute]);
  useEffect(()=>{document.title=(path==='/'?'Hyderabad groundwater atlas':path.slice(1))+' · HydroPulse';},[path]);
  useEffect(()=>{
    if(!intro) return;
    const node=shell.current;
    if(node)node.inert=true;
    document.body.classList.add('intro-is-open');
    return ()=>{if(node)node.inert=false;document.body.classList.remove('intro-is-open');};
  },[intro]);

  const retryWeather=useCallback(()=>{
    const id=++weatherRequest.current;
    setWeather(waitingWeather);
    void fetchHyderabadWeather().then(data=>{if(id===weatherRequest.current)setWeather(data);});
  },[]);
  useEffect(()=>{
    retryWeather();
    return ()=>{weatherRequest.current++;};
  },[retryWeather]);
  useEffect(()=>{
    if(!toast) return;
    const timer=window.setTimeout(()=>setToast(''),2600);
    return ()=>clearTimeout(timer);
  },[toast]);

  const exportWard = () => {
    const payload = { exportedAt: new Date().toISOString(), city: 'Hyderabad, Telangana, India', selectedWard: selectedWard.fullName, weatherSource: weather.source, note: demo ? 'Demo Mode export: illustrative ward metrics and weather that may include synthetic values.' : 'GHMC boundaries and illustrative ward metrics. Weather availability is recorded separately.', wardSummary: selectedWard };
    try {
      const url = URL.createObjectURL(new Blob([JSON.stringify(payload, null, 2)], { type: 'application/json' }));
      const link = document.createElement('a');
      link.href = url;
      link.download = `hydro-pulse-${selectedWard.name.toLowerCase().replace(/\s+/g, '-')}.json`;
      link.click();
      URL.revokeObjectURL(url);
      setToast(`Exported ${selectedWard.name} snapshot`);
    } catch { setToast('Export failed. Please try again.'); }
  };
  const sendChat = () => {
    const message = chatDraft.trim();
    if (!message) return;
    setChatMessages((items) => [...items, `You: ${message}`, demo ? demoReply(message, selectedWard) : 'Demo reply: connect an AI service to answer with live platform data.']);
    setChatDraft('');
  };

  const dark=['/','/solution','/features','/impact'].includes(path);
  return <>
    <div className="hybridApp" data-theme={dark?'dark':'light'} ref={shell}>
      <HybridNavigation path={path} navigate={go}
        assistant={{open:chatOpen, toggle:()=>setChatOpen(open=>!open)}}/>
      <main id="main-content" className="atlasMain" tabIndex={-1}>
        <div key={path+(demo?':demo':':live')} className="hybridRoute" data-path={path}>
          {path==='/' && <HybridHome navigate={go} weather={weather} onRetryWeather={retryWeather}/>}
          {path==='/about' && <HybridProblem navigate={go}/>}
          {path==='/solution' && <HybridSolution navigate={go}/>}
          {path==='/workflow' && <HybridWorkflow navigate={go}/>}
          {path==='/features' && <HybridFeatures navigate={go} weather={weather} ward={selectedWard}
            onSelectWard={setSelectedWard} onExport={exportWard} onRetryWeather={retryWeather}/>}
          {path==='/impact' && <HybridImpact navigate={go}/>}
          {path==='/map' && <RouteBoundary label="map">
            <MapExperience weather={weather} selectedWard={selectedWard} onSelectWard={setSelectedWard}
              onRetryWeather={retryWeather} onExport={exportWard} navigate={go}/>
          </RouteBoundary>}
          {['/forecast','/report','/history'].includes(path) && <section className="atlasStory"><Analytics path={path} navigate={go}/>
            {path==='/forecast' && <details className="scenarioDemo" onToggle={event=>setScenarioOpen(event.currentTarget.open)}>
              <summary>Explore illustrative ward scenarios</summary>
              <p>Development fixture · These curves use rainfall assumptions and local formulas.</p>
              <div className="forecastSection">{scenarioOpen && <RouteBoundary label="scenario charts">
                <ModulesSection selectedWard={selectedWard} onSelectWard={setSelectedWard} weather={weather} rain={rain} setRain={setRain} compact/>
              </RouteBoundary>}</div>
            </details>}
          </section>}
          {path==='/account' && (demo ? <Personalization simulated service={demoService} session={demoSession()}/> : <Personalization/>)}
          {!['/','/about','/solution','/features','/workflow','/map','/impact','/forecast','/history','/report','/account'].includes(path) &&
            <section className="atlasStory"><h1>Page unavailable</h1><a href="/">Return to the atlas</a></section>}
        </div>
      </main>
      {path==='/forecast' && <HybridClosing navigate={go} brand={<HydroWordmark/>}/>}
      <aside id="assistant-panel" aria-label="Hydro-Pulse assistant demo" hidden={!chatOpen} className={`chatPanel${chatOpen ? ' open' : ''}`} aria-hidden={!chatOpen}>
        <div className="chatHead"><div><small>Ward information · Demo</small><strong>Hydro-Pulse AI</strong></div><button type="button" onClick={closeChat} aria-label="Close assistant"><X size={17} /></button></div>
        <div className="chatMessages">{chatMessages.map((message, index) => <p key={`${index}-${message}`}>{message}</p>)}</div>
        <form className="chatInput" onSubmit={(event) => { event.preventDefault(); sendChat(); }}><input ref={chatInput} aria-label="Ask about a ward" value={chatDraft} onChange={(event) => setChatDraft(event.target.value)} placeholder="Ask about a ward" /><button type="submit" aria-label="Send message"><Send size={16} /></button></form>
        <small className="chatDemoNote">{demo ? 'Demo answers from illustrative ward data · no AI service connected' : 'Demo only · no AI service connected'}</small>
      </aside>
      <div role="status" aria-live="polite">{toast && <div className="hybridToast">{!toast.startsWith('Export failed') && <Check size={15} aria-hidden="true"/>}<span>{toast}</span></div>}</div>
    </div>
    {intro && <HydroIntro src={introFile} onExit={closeIntro}/>}
    <WaterCursor/>
  </>;
}
