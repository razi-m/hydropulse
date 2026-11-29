import { exploitationCounts } from '../demo/data';
import { useDemoMode } from '../demo/mode';
import { useCallback, useEffect, useRef, useState, type CSSProperties, type ReactNode } from 'react';
import { ArrowRight, ArrowUp, Download, Droplet, MapPin } from 'lucide-react';
import { FEATURED_WARD_NAMES, findWardByName, getWardScoreForLayer } from '../data/hyderabadEngine';
import { hybridHref } from '../data/hybridRoutes';
import { wardScoreColor, wardScoreGradient } from '../data/rainfallPresentation';
import type { WardMetric, WeatherSnapshot } from '../types/water';
import { ActionPlanner } from './ActionPlanner';
import { BorewellCheck } from './BorewellCheck';
import { StationRecords } from './StationRecords';
import '../hybrid-editorial.css';

type Navigate = (url: string) => void;
type EditorialProps = { navigate: Navigate };
type AtlasPath = { key: string; name: string; path: string; score?: number };
type AtlasData = { width: number; height: number; wards: AtlasPath[]; zones: AtlasPath[];
  meridians: { label: string; x: number }[]; parallels: { label: string; y: number }[]; scale: number };
let atlasRequest: Promise<AtlasData> | undefined;

/** Staggered entrance contract: [data-enter] names the element's role, --enter-order its position. */
function enter(kind: 'hero' | 'label' | 'heading' | 'graphic' | 'card' | 'map' | 'stat' | 'closing', order = 0) {
  return { 'data-enter': kind, style: { '--enter-order': order } as CSSProperties };
}

function coordinateRings(geometry: GeoJSON.Geometry): GeoJSON.Position[][] {
  if (geometry.type === 'Polygon') return geometry.coordinates;
  if (geometry.type === 'MultiPolygon') return geometry.coordinates.flat();
  return [];
}

function loadEditorialAtlas() {
  if (atlasRequest) return atlasRequest;
  const read = async (file: string): Promise<GeoJSON.FeatureCollection> => {
    const response = await fetch('/data/' + file);
    if (!response.ok) throw new Error('Could not load atlas geometry');
    return response.json();
  };
  atlasRequest = Promise.all([read('hyderabad-wards.geojson'), read('hyderabad-zones.geojson')]).then(([wards, zones]) => {
    const all = [...wards.features, ...zones.features].flatMap(f => coordinateRings(f.geometry)).flat();
    const west = Math.min(...all.map(p => p[0])), east = Math.max(...all.map(p => p[0]));
    const south = Math.min(...all.map(p => p[1])), north = Math.max(...all.map(p => p[1]));
    const ratio = Math.cos((south + north) * Math.PI / 360);
    const width = 1000;
    const scale = width / ((east - west) * ratio);
    const height = Math.round((north - south) * scale);
    const project = (lng: number, lat: number) => [(lng - west) * ratio * scale, (north - lat) * scale];
    const path = (geom: GeoJSON.Geometry) => coordinateRings(geom).map(ring => ring.map(([lng, lat], i) =>
      (i ? 'L' : 'M') + project(lng, lat).map(n => n.toFixed(1)).join(' ')).join('') + 'Z').join('');
    const meridians = [], parallels = [];
    for (let i = Math.ceil(west * 10); i < east * 10; i++)
      meridians.push({label: (i / 10).toFixed(1) + '°E', x: project(i / 10, north)[0]});
    for (let i = Math.ceil(south * 10); i < north * 10; i++)
      parallels.push({label: (i / 10).toFixed(1) + '°N', y: project(west, i / 10)[1]});
    return {
      // 111.2 km is approximately one degree of latitude.
      width, height, meridians, parallels, scale: 5 * scale / 111.2,
      wards: wards.features.map(f => {
        const ward = f.properties as WardMetric;
        return {key: ward.id, name: ward.name, path: path(f.geometry),
          score: getWardScoreForLayer(ward, 'availability', 'current')};
      }),
      zones: zones.features.map((f, i) => ({key: String(i), name: String(f.properties?.name ?? ''), path: path(f.geometry)}))
    };
  });
  void atlasRequest.catch(() => { atlasRequest = undefined; });
  return atlasRequest;
}

function useEditorialAtlas() {
  const [atlas,setAtlas] = useState<AtlasData>();
  const [failed,setFailed] = useState(false);
  const [attempt,setAttempt] = useState(0);
  useEffect(() => {
    let active = true;
    setFailed(false);
    void loadEditorialAtlas().then(data=>{if(active) setAtlas(data);}).catch(()=>{if(active) setFailed(true);});
    return () => { active = false; };
  },[attempt]);
  const retry = useCallback(()=>setAttempt(n=>n+1),[]);
  return {atlas,failed,retry};
}

export function EditorialLink({ to, navigate, children, tone = '' }: {
  to: string; navigate: Navigate; children: ReactNode; tone?: string;
}) {
  return <a href={hybridHref(to)} className={tone ? 'edButton ' + tone : undefined} onClick={event=>{
    if (event.button !== 0 || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    navigate(to);
  }}>{children}</a>;
}

function SectionRule({ label, detail }: {label:string;detail:string}) {
  return <div className="edRule" {...enter('label')}><span>{label}</span><span>{detail}</span></div>;
}

type AtlasTone = 'ink' | 'availability' | 'zones' | 'contour';
const zoneShades = {
  zones: ['#2f5a57','#2a4c5c','#45584a','#585443','#3b5e6c'],
  contour: ['#d9e2d3','#cbd9d0','#e2e0c8','#d4ddc2','#c3d4cb'],
};
const atlasNames: Record<AtlasTone,string> = {
  ink: 'Boundary map of Greater Hyderabad showing GHMC wards and zones. No measurements or monitoring stations are marked.',
  availability: 'GHMC wards shaded by illustrative availability estimates. Use the ward selector below to read one value.',
  zones: 'Decorative map of GHMC zones and wards. The shading encodes no values.',
  contour: 'Framed boundary illustration of GHMC zones and wards. The shading encodes no values.',
};

function MapIllustration({tone='ink', activeBeat=2}: {tone?:AtlasTone;activeBeat?:number}) {
  const {atlas,failed,retry}=useEditorialAtlas();
  const [focus,setFocus]=useState('');
  const interactive=tone==='availability';
  const focused=atlas?.wards.find(ward=>ward.key===focus);
  const shades=tone==='zones'?zoneShades.zones:tone==='contour'?zoneShades.contour:undefined;
  return <figure className={'edAtlas edAtlas--'+tone} data-beat={activeBeat} data-testid={'atlas-'+tone} {...enter('map',1)}>
    <div className="edAtlasStage">
      {atlas ? <svg viewBox={[-44,-35,atlas.width+88,atlas.height+115].join(' ')} role="img" aria-label={atlasNames[tone]}>
        <g className="edAtlasGrid" aria-hidden="true">
          {atlas.meridians.map(({x,label})=><g key={label}><line x1={x} x2={x} y1={0} y2={atlas.height}/><text x={x+6} y={atlas.height+23}>{label}</text></g>)}
          {atlas.parallels.map(({y,label})=><g key={label}><line x1={0} x2={atlas.width} y1={y} y2={y}/><text x={5} y={y-6}>{label}</text></g>)}
        </g>
        {shades&&<g className="edZoneFill">{atlas.zones.map(({key,path},i)=>
          <path key={key} d={path} fill={shades[i%shades.length]} style={{'--ed-step':i} as CSSProperties}/>)}</g>}
        <g className="edWardLines">{atlas.wards.map(ward=><path key={ward.key} d={ward.path}
          className={ward.key===focus?'isFocused':undefined}
          style={interactive?{fill:wardScoreColor(ward.score ?? Number.NaN)}:undefined}
          onPointerEnter={interactive?()=>setFocus(ward.key):undefined}>
          {interactive&&<title>{ward.name+' · illustrative availability '+ward.score+'/100'}</title>}
        </path>)}</g>
        <g className="edZoneLines">{atlas.zones.map(({key,path},i)=><path key={key} d={path} style={{'--ed-step':i} as CSSProperties}/>)}</g>
        <rect className="edAtlasFrame" x={-34} y={-27} width={atlas.width+68} height={atlas.height+99}/>
        <g className="edMapMeasure" transform={'translate('+(atlas.width-27)+' 12)'}>
          <path d="M0 5l-9 30 9-7 9 7z" fill="currentColor"/><text x="-5" y="-2">N</text>
        </g>
        <g className="edMapMeasure" transform={'translate(6 '+(atlas.height+47)+')'}>
          <path d={'M0 -5v10 M0 0h'+atlas.scale+' m0 -5v10'} stroke="currentColor" fill="none"/>
          <text x={atlas.scale+10} y="5">≈ 5 km</text>
        </g>
      </svg> : failed ? <div className="edAtlasFallback">
          <img src="/ward-plate.svg" alt="Hyderabad ward boundaries, bundled static map"/>
          <p role="status">The detailed boundary drawing could not load. <button type="button" onClick={retry}>Retry map</button></p>
        </div> :
        <div role="status" className="edAtlasSkeleton"><span>Loading ward boundaries…</span></div>}
    </div>
    <figcaption>
      <span className="edAtlasKey"><i data-key="ward" aria-hidden="true"/>{atlas?atlas.wards.length+' GHMC wards':'GHMC wards'}
        <i data-key="zone" aria-hidden="true"/>{atlas?atlas.zones.length+' zones':'Zones'}</span>
      {interactive?<>
        <span className="edRampKey">Less water<i className="edAvailabilityRamp" style={{background:wardScoreGradient}} aria-hidden="true"/>More water</span>
        <label className="edWardPick">Inspect a ward
          <select value={focus} onChange={event=>setFocus(event.target.value)} disabled={!atlas}>
            <option value="">Choose a ward</option>
            {atlas&&[...atlas.wards].sort((a,b)=>a.name.localeCompare(b.name)||a.key.localeCompare(b.key))
              .map(ward=><option key={ward.key} value={ward.key}>{ward.name}</option>)}
          </select>
        </label>
        <output aria-live="polite">{focused?focused.name+' · illustrative '+focused.score+'/100':'Illustrative demo estimate, not a measurement'}</output>
      </>:<span>{tone==='ink'?'Boundaries · DataMeet / OpenStreetMap':'Decorative shading · Boundaries: DataMeet / OpenStreetMap'}</span>}
    </figcaption>
  </figure>;
}

function latestModelRain(weather: WeatherSnapshot) {
  return [...(weather.rainDays ?? [])].reverse().find(day => !day.forecast && day.value !== null);
}

/** One provider grid point supports a point estimate only, never a citywide figure. */
function HeroRain({weather,onRetry}: {weather:WeatherSnapshot;onRetry?:()=>void}) {
  const latest=latestModelRain(weather);
  const loading=weather.fetchedAt==='Loading';
  return <div className="edHeroRain" data-testid="hero-rain" {...enter('stat',2)}>
    {latest ? <>
      <p className="edHeroRainValue"><strong>{latest.value?.toFixed(1)} mm</strong>
        <span>Daily rainfall · <time dateTime={latest.date}>{latest.date}</time> IST</span></p>
      {weather.syntheticDates?.includes(latest.date) ? <p><span className="demoTag">Synthetic</span> Demonstration rainfall for one Hyderabad grid point.</p> :
      <p>Open-Meteo weather-model estimate for one grid point
        {weather.grid?' near '+weather.grid[0].toFixed(3)+'°N, '+weather.grid[1].toFixed(3)+'°E':' in Hyderabad'}.
        Not a citywide average or a rain-gauge reading.</p>}
    </> : <p role="status">{loading?'Loading the Hyderabad grid-point rainfall estimate…':'Hyderabad grid-point rainfall estimate unavailable (Open-Meteo).'}
      {!loading&&onRetry&&<> <button type="button" onClick={onRetry}>Retry rainfall</button></>}</p>}
  </div>;
}

export function HybridHome({navigate,weather,onRetryWeather}: EditorialProps & {weather:WeatherSnapshot;onRetryWeather?:()=>void}) {
  return <section className="edPage hybridEditorial edDark edHome"><div className="edOuter edWide">
    <SectionRule label="Our aim · Urban water intelligence" detail="Hyderabad · Telangana"/>
    <div className="edSplit">
      <div className="edIntro" {...enter('hero')}>
        <h1 {...enter('heading')}>See water stress before it spreads</h1>
        <p>HydroPulse brings together measured groundwater records from monitoring wells, monitoring status, data-quality indicators and modelled rainfall context for Hyderabad.</p>
        <p className="edNote">That headline is our aim. This site does not issue validated early warnings, operational forecasts or building failure predictions.</p>
        <div className="edActions"><EditorialLink to="/map" navigate={navigate} tone="edPrimary">Explore the map <ArrowRight size={16} aria-hidden="true"/></EditorialLink>
          <EditorialLink to="/workflow" navigate={navigate} tone="edSecondary">How it works</EditorialLink></div>
      </div>
      <div className="edHeroVisual">
        <MapIllustration/>
        <HeroRain weather={weather} onRetry={onRetryWeather}/>
      </div>
    </div>
    <p className="edTextLinks"><EditorialLink to="/history" navigate={navigate}>Measured history</EditorialLink>
      <EditorialLink to="/report" navigate={navigate}>Model Report Card</EditorialLink></p>
    <div className="edHeroFoot">
      <span>Hyderabad</span>
      <EditorialLink to="/about" navigate={navigate}>Next: the problem <ArrowRight size={14} aria-hidden="true"/></EditorialLink>
    </div>
  </div></section>;
}

const problemBeats = [
  ['Groundwater is part of daily supply', 'Borewells sit alongside piped, tanker and recycled water. Rainfall varies between seasons and years, and a rainy day does not say how the water below a neighbourhood has responded.'],
  ['Demand and availability are uneven', 'Demand, access and depth to water can differ between nearby places. One citywide figure cannot describe them.'],
  ['The information has gaps', 'Rainfall, supply and groundwater are recorded separately. Monitoring wells cover only some places, and some records are old or incomplete. HydroPulse shows those gaps instead of filling them.'],
];

function WellSection() {
  return <div className="edDepth">
    <div><h2>A ward gives context. A monitoring well supplies the reading</h2>
      <p>Housing societies and water-board teams need to know when a local water level is falling unusually fast. A ward boundary helps locate a community. A monitoring well supplies the measurement.</p>
      <p>A station reading does not describe a whole ward or any private borewell.</p></div>
    <figure {...enter('graphic')}>
      <svg viewBox="0 0 190 260" role="img" aria-label="Schematic of depth measured downward from ground level to the water surface">
        <path d="M8 32h174M8 188h174" fill="none" stroke="currentColor" strokeDasharray="4 4"/>
        <path d="M64 32v194h54V32" fill="#e4e8dd" stroke="currentColor" strokeWidth="3"/>
        <path d="M66 188h50v36H66z" fill="#739e90"/>
        <path d="M146 35v150m-5-8 5 8 5-8" fill="none" stroke="currentColor" strokeWidth="2"/>
        <text x="8" y="22">Ground level</text><text x="8" y="246">Water surface</text>
      </svg>
      <figcaption>Depth below ground is measured down from the surface. A rising water level produces a smaller depth reading. Schematic, not to scale.</figcaption>
    </figure>
  </div>;
}

export function HybridProblem({navigate}: EditorialProps) {
  const track=useRef<HTMLDivElement>(null);
  const pin=useRef<HTMLDivElement>(null);
  const [pinned,setPinned]=useState(false);
  const [beat,setBeat]=useState(0);
  // The stacked page is the default. Pinning is switched on only after a successful measurement.
  useEffect(() => {
    const section=track.current, panel=pin.current;
    if (!section || !panel || typeof window.matchMedia!=='function') return;
    const media=window.matchMedia('(min-width: 980px) and (min-height: 700px) and (prefers-reduced-motion: no-preference)');
    let frame=0;
    let active=false;
    function update() {
      const travel=section!.offsetHeight-panel!.offsetHeight;
      if (!active || travel<=0) return;
      const progress=(100-section!.getBoundingClientRect().top)/travel;
      setBeat(Math.max(0,Math.min(2,Math.floor(progress*3))));
    }
    const defer=()=>{cancelAnimationFrame(frame);frame=requestAnimationFrame(update);};
    function measure() {
      // A panel taller than the viewport would hide text while pinned.
      active=media.matches && panel!.offsetHeight<=window.innerHeight-110;
      setPinned(active);
      defer();
    }
    const resize=typeof ResizeObserver==='function'?new ResizeObserver(measure):undefined;
    resize?.observe(panel);
    window.addEventListener('scroll',defer,{passive:true});
    window.addEventListener('resize',measure);
    media.addEventListener('change',measure);
    measure();
    return ()=>{
      cancelAnimationFrame(frame);resize?.disconnect();
      window.removeEventListener('scroll',defer);window.removeEventListener('resize',measure);
      media.removeEventListener('change',measure);
    };
  },[]);
  return <section className="edPage hybridEditorial edProblem">
    <div className="edOuter"><SectionRule label="The problem" detail="Hyderabad at ward scale"/>
      <div ref={track} className="edProblemTrack" data-pinned={pinned} data-testid="problem-track">
        <div ref={pin} className="edProblemPin">
          <div className="edSplit">
            <div>
              <h1 {...enter('heading')}>Where is water pressure building?</h1>
              <ol className="edProblemBeats">
                {problemBeats.map(([heading,copy],i)=><li key={heading} aria-current={pinned&&beat===i?'step':undefined}><h2>{heading}</h2><p>{copy}</p></li>)}
              </ol>
              <EditorialLink to="/solution" navigate={navigate} tone="edPrimary">See the solution <ArrowRight size={16} aria-hidden="true"/></EditorialLink>
            </div>
            <MapIllustration tone="availability" activeBeat={pinned?beat:2}/>
          </div>
          {pinned&&<div className="edProblemProgress" aria-hidden="true">{problemBeats.map(([heading],i)=><span key={heading} data-seen={i<=beat}/>)}</div>}
        </div>
      </div>
      <WellSection/>
    </div>
  </section>;
}

const capabilities = [
  ['Geography','Available','145 GHMC ward boundaries in five zones.'],
  ['Measured history','Available','Dated groundwater depths at monitoring wells, where records exist.'],
  ['Rainfall context','Modelled','Open-Meteo estimates with their sampling coverage stated.'],
  ['Forecast and scenarios','Experimental','No groundwater forecast is released. Ward stress and depth scenarios are illustrative.'],
];
export function HybridSolution({navigate}: EditorialProps) {
  const demo = useDemoMode();
  const shown = demo ? [...capabilities.slice(0,3),
    ['Forecast and scenarios','Simulated','14-day, 30-day and 12-month demonstration forecasts with rainfall scenarios.']] : capabilities;
  return <section className="edPage hybridEditorial edDark edSolution"><div className="edOuter">
    <SectionRule label="The solution" detail="Ward context · station evidence"/>
    <div className="edSplit">
      <div className="edIntro">
        <h1 {...enter('heading')}>Water evidence on one ward map</h1>
        <p>Find a place by its ward boundary. Read geography, station measurements and weather estimates side by side, each with its source and limits.</p>
        <dl className="edFacts">{shown.map(([title,status,copy],i)=><div key={title} {...enter('card',i)}>
          <dt>{title}<span className="edStatus" data-status={status.toLowerCase()}>{status}</span></dt><dd>{copy}</dd></div>)}</dl>
        <p className="edNote">{demo ? 'Demo Mode shows action plans and exploitation categories with synthetic examples.' : 'Planned, not yet available: issued area action plans and matched groundwater exploitation categories.'}</p>
        <div className="edActions"><EditorialLink to="/map" navigate={navigate} tone="edPrimary">Open the map <ArrowRight size={16} aria-hidden="true"/></EditorialLink>
          <EditorialLink to="/workflow" navigate={navigate} tone="edSecondary">Follow the data</EditorialLink></div>
      </div>
      <MapIllustration tone="zones"/>
    </div>
  </div></section>;
}

const steps=[
  {name:'Acquire',heading:'Six-hourly telemetry',body:'The local pipeline reads official NWDP groundwater telemetry for Telangana. Each source file has a fingerprint so a result can be traced to its inputs.',input:'Official CSV snapshots',output:'Source inventory',source:'National Water Data Portal (NWDP) · Telangana Ground Water Department telemetry'},
  {name:'Validate',heading:'Check each reading',body:'Station identity, units and quality flags travel with the measurement. A gap stays visible when a valid reading is missing.',input:'Telemetry rows',output:'Validated readings',source:'NWDP telemetry checked by HydroPulse validation rules'},
  {name:'Aggregate',heading:'Follow the daily level',body:'Valid readings at a station contribute to its daily median depth below ground.',input:'Station readings',output:'Daily station series',source:'Validated station readings'},
  {name:'Evaluate',heading:'Compare with persistence',body:'The local Bachupally trial compared a 14-day XGBoost estimate with the last known level. The model missed the release threshold.',input:'Dated evaluation windows',output:'Model Report Card',source:'Bachupally retrospective evaluation'},
  {name:'Assess',heading:'Read the measured change',body:'The measured warning compares a recent change with earlier seasons. Forecast evidence is unavailable when the model misses its gate.',input:'Daily depth and seasonal history',output:'Observed-only assessment',source:'Daily station levels and HydroPulse evidence rules'},
  {name:'Publish',heading:'Bring the record to residents',body:'Versioned public database views expose eligible measurements and published evidence. A dated historical record stays available when no publication can be read.',input:'Approved publication contracts',output:'Public views and historical fallback',source:'HydroPulse public groundwater publication'},
];
const namedSources = [
  ['National Water Data Portal','Telangana Ground Water Department groundwater level telemetry: station measurements.'],
  ['Open-Meteo','Weather-model rainfall estimates, shown separately from the groundwater pipeline.'],
  ['DataMeet / OpenStreetMap','GHMC ward and zone boundaries and map context.'],
];
function WorkflowCard({step}: {step:number}) {
  const row=steps[step];
  return <article className="workPanel edWorkCard"><small>Step {step+1} of {steps.length} · {row.name}</small><h2>{row.heading}</h2><p>{row.body}</p>
    <dl><dt>Input</dt><dd>{row.input}</dd><dt>Output</dt><dd>{row.output}</dd><dt>Source</dt><dd>{row.source}</dd></dl>
  </article>;
}
export function HybridWorkflow({navigate}: EditorialProps) {
  const [step,setStep]=useState(0);
  const previous=useRef<HTMLButtonElement>(null);
  const next=useRef<HTMLButtonElement>(null);
  const follow=useRef<'previous'|'next'>();
  // A button that becomes disabled drops focus, so hand it to the other control.
  useEffect(()=>{
    if(follow.current) (follow.current==='previous'?previous:next).current?.focus();
    follow.current=undefined;
  },[step]);
  function move(target:number) {
    if(target===0) follow.current='next';
    if(target===steps.length-1) follow.current='previous';
    setStep(target);
  }
  return <section className="edPage hybridEditorial edWorkflow"><div className="edOuter">
    <SectionRule label="Workflow" detail="From observation to publication"/>
    <h1 {...enter('heading')}>Follow the data from well to publication</h1>
    <p className="edLead">Six stages connect a groundwater reading to the evidence shown in the atlas.</p>
    <div className="edWorkflowDesktop" data-testid="workflow-desktop">
      <div className="workflowRail edWorkflowRail" role="group" aria-label="Processing steps" style={{'--ed-progress':step/(steps.length-1)} as CSSProperties}>
        {steps.map((row,i)=><button key={row.name} type="button" data-done={i<step} aria-current={i===step?'step':undefined} aria-pressed={step===i} onClick={()=>setStep(i)}>
          <span>{String(i+1).padStart(2,'0')}</span>{row.name}</button>)}
      </div>
      <div className="edWorkflowPanel">
        <div aria-live="polite"><WorkflowCard key={step} step={step}/></div>
        <div className="edActions"><button ref={previous} type="button" className="edButton edSecondary" disabled={step===0} onClick={()=>move(step-1)}>← Previous</button>
          <button ref={next} type="button" className="edButton edPrimary" disabled={step===steps.length-1} onClick={()=>move(step+1)}>Next step <ArrowRight size={16} aria-hidden="true"/></button></div>
      </div>
    </div>
    <ol className="edWorkflowMobile" data-testid="workflow-mobile">{steps.map((row,i)=><li key={row.name}><span aria-hidden="true">{String(i+1).padStart(2,'0')}</span><WorkflowCard step={i}/></li>)}</ol>
    <h2 className="edSubhead">Named sources</h2>
    <dl className="edSources" data-testid="workflow-sources">{namedSources.map(([name,copy])=><div key={name}><dt>{name}</dt><dd>{copy}</dd></div>)}</dl>
    <p className="edTextLinks"><EditorialLink to="/report" navigate={navigate}>Read the Model Report Card</EditorialLink></p>
  </div></section>;
}

function RainfallGraphic({weather,onRetry}: {weather:WeatherSnapshot;onRetry?:()=>void}) {
  const rows=weather.rainDays ?? [];
  const known=rows.filter(d=>d.value!==null);
  const max=Math.max(1,...known.map(d=>d.value ?? 0));
  const firstForecast=rows.findIndex(d=>d.forecast);
  const loading=weather.fetchedAt==='Loading';
  const missing=rows.length-known.length;
  return <div className="edRainGraphic" data-testid="features-rain" data-state={loading?'loading':!known.length?'unavailable':missing?'partial':'ready'}>
    {!known.length ? <p role="status">{loading?'Loading modeled rainfall…':'Modeled rainfall is unavailable. Open-Meteo returned no usable daily values.'}</p> :
      <>
        <p className="edScale">Scale 0 to {max.toFixed(1)} mm per day</p>
        <svg viewBox={'0 0 '+rows.length*13+' 140'} preserveAspectRatio="none" role="img"
          aria-label={'Daily modeled rainfall in millimetres from '+rows[0].date+' to '+rows[rows.length-1].date+'. The table below gives every date and value.'}>
          <line x1={0} x2={rows.length*13} y1={126} y2={126} stroke="currentColor" opacity=".35"/>
          {rows.map(({date,value,forecast},i)=> value===null ?
            <rect key={date} className="edRainMissing" x={i*13} y={129} width={8} height={9}><title>{date+' · unavailable'}</title></rect> :
            <rect key={date} className={forecast?'edRainBar isForecast':'edRainBar'} x={i*13} width={8} y={126-Math.max(1,value/max*113)} height={Math.max(1,value/max*113)}>
              <title>{date+' · '+value.toFixed(1)+' mm · '+(forecast?'Weather forecast':'Past model estimate')}</title>
            </rect>)}
          {firstForecast>=0 && <line x1={firstForecast*13-2} x2={firstForecast*13-2} y1={0} y2={138} stroke="currentColor" opacity=".7" strokeDasharray="3 4"/>}
        </svg>
        <p className="edChartCaption"><span>{rows[0].date}</span>{firstForecast>=0&&<span>Forecast from {rows[firstForecast].date}</span>}<span>{rows[rows.length-1].date}</span></p>
        <ul className="edRainKey"><li data-key="past">Past model estimate</li><li data-key="forecast">Weather forecast</li>{missing>0&&<li data-key="missing">Unavailable day</li>}</ul>
        {missing>0 && <p role="status">Partial data · {missing} {missing===1?'day':'days'} unavailable. Missing days are not zero rainfall.</p>}
        <details><summary>Daily values and dates</summary><table><caption>Open-Meteo, one Hyderabad grid point</caption>
          <thead><tr><th scope="col">Date (IST)</th><th scope="col">Type</th><th scope="col">Rainfall</th></tr></thead>
          <tbody>{rows.map(day=><tr key={day.date}><td>{day.date}</td><td>{day.forecast?'Weather forecast':'Past model estimate'}</td>
            <td>{day.value===null?'Unavailable':day.value.toFixed(1)+' mm'}</td></tr>)}</tbody>
        </table></details>
      </>}
    {(missing>0 || !known.length) && !loading && onRetry &&
      <button type="button" className="edButton edSecondary" onClick={onRetry}>Retry rainfall</button>}
    {Boolean(weather.syntheticDates?.length) && <p><span className="demoTag">Demo</span> Synthetic days: {weather.syntheticDates!.length} of {rows.length}.</p>}
    <p className="edAttribution">Rainfall: <a href="https://open-meteo.com/">Open-Meteo</a> weather model, one grid point. Not a rain-gauge or ward reading.</p>
  </div>;
}

export function HybridFeatures({navigate,weather,ward,onSelectWard,onExport,onRetryWeather}: EditorialProps & {
  weather: WeatherSnapshot; ward: WardMetric; onSelectWard:(ward:WardMetric)=>void;
  onExport:()=>void; onRetryWeather?:()=>void;
}) {
  const demo=useDemoMode();
  const {atlas,failed,retry}=useEditorialAtlas();
  const supply=[['Municipal',ward.municipalMld],['Borewell',ward.borewellMld],['Tanker',ward.tankerMld],['Recycled',ward.recycledMld]] as const;
  const supplyScale=Math.max(ward.demandMld,supply.reduce((sum,[,value])=>sum+value,0),.01);
  const projections=[['Now',ward.depthM],['+7 days',ward.proj7d],['+15 days',ward.proj15d],['+30 days',ward.proj30d]] as const;
  const maxDepth=Math.max(1,...projections.map(x=>x[1]));
  return <section className="edPage hybridEditorial edDark edFeatures"><div className="edOuter edWide">
    <SectionRule label="Features" detail="Explore the atlas"/>
    <h1 {...enter('heading')}>Rainfall, stress and depth scenarios, side by side</h1>
    <p className="edLead">Weather estimates, measured station evidence and illustrative ward scenarios each keep their own source.</p>
    <p className="edMeta" id="ed-ward-label">Quick select · showing {ward.name}</p>
    <div className="edWardChips" role="group" aria-labelledby="ed-ward-label">
      {FEATURED_WARD_NAMES.map(name=>{
        const option=findWardByName(name);
        return <button type="button" key={option.id} aria-pressed={ward.id===option.id} onClick={()=>onSelectWard(option)}>{option.name}</button>;
      })}
    </div>
    <div className="edBento hybridBento">
      <article className="edTile edTileRain" {...enter('card',0)}>
        <p className="edMeta">Weather · Open-Meteo model</p><h2>Daily rainfall at the Hyderabad grid point</h2>
        <RainfallGraphic weather={weather} onRetry={onRetryWeather}/>
        <EditorialLink to="/map" navigate={navigate}>Explore the rainfall map <ArrowRight size={15} aria-hidden="true"/></EditorialLink>
      </article>
      <article className="edTile edTileStress" {...enter('card',1)}><p className="edMeta">Illustrative · {ward.name}</p><h2>Water stress index</h2>
        <strong className="edValue">{ward.wsi}<small>%</small></strong>
        <div className="edSupply" aria-hidden="true">{supply.map(([label,value])=><span key={label} data-source={label} style={{width:value/supplyScale*100+'%'}}/>)}</div>
        <ul className="edSupplyKeys">{supply.map(([label,value])=><li key={label} data-source={label}><span>{label}</span><b>{value} MLD</b></li>)}
          <li><span>Total supply</span><b>{ward.supplyMld} MLD</b></li><li><span>Demand (full bar{ward.supplyMld>ward.demandMld?' is supply':''})</span><b>{ward.demandMld} MLD</b></li></ul>
        <p>Illustrative ward estimate. It is not an official assessment category (L0) and not a measured warning.</p>
      </article>
      <article className="edTile edTileProjection" {...enter('card',2)}><p className="edMeta">Illustrative scenario · {ward.name}</p><h2>Groundwater depth scenarios</h2>
        <dl className="edProjection">{projections.map(([label,value])=><div key={label}><dt>{label}</dt><dd><span className="edDepthBar" aria-hidden="true"><i style={{height:Math.max(0,value)/maxDepth*100+'%'}}/></span>{value} m</dd></div>)}</dl>
        <p>Bars hang from ground level on one scale, 0 to {maxDepth} m. A longer bar means water farther below the surface. Demonstration values, not a forecast.</p>
        <EditorialLink to="/forecast" navigate={navigate}>Explore ward scenarios <ArrowRight size={15} aria-hidden="true"/></EditorialLink>
      </article>
      <article className="edTile edTileGeo" {...enter('card',3)} data-testid="features-geography"><p className="edMeta">Geography</p>
        {atlas?<><strong className="edValue">{atlas.wards.length}</strong><p>GHMC wards in {atlas.zones.length} zones. Wards are administrative areas, not monitoring coverage.</p></>:
          <p role="status">{failed?'Ward and zone counts unavailable.':'Loading ward and zone counts…'}</p>}
        {failed&&!atlas&&<button type="button" className="edButton edSecondary" onClick={retry}>Retry geography</button>}
      </article>
      <article className="edTile edTileExport" {...enter('card',4)}><p className="edMeta">Ward snapshot</p><p>Download the selected ward’s illustrative summary as JSON.</p>
        <button type="button" className="edButton edPrimary" onClick={onExport}><Download size={16} aria-hidden="true"/>Export {ward.name}</button></article>
      <article className="edTile edTileRecords" {...enter('card',5)}><p className="edMeta">Measured evidence</p><h2>Published groundwater</h2>
        <ul><li><EditorialLink to="/history" navigate={navigate}>Measured history</EditorialLink></li>
          <li><EditorialLink to="/history" navigate={navigate}>Station discovery and comparison</EditorialLink></li>
          <li><EditorialLink to="/report" navigate={navigate}>Model Report Card</EditorialLink></li>
          <li><EditorialLink to="/account" navigate={navigate}>Account and saved areas</EditorialLink></li></ul>
      </article>
      <div className="edTile edTileTools borewellFoundation" {...enter('card',6)}><p className="edMeta">Local tools</p><h2>Community tools</h2>
        <details><summary>Borewell Check</summary><BorewellCheck/></details>
        <details><summary>Action Planner</summary><ActionPlanner/></details>
        <details><summary>Groundwater exploitation assessments</summary>
          {demo ? <div className="demoExploitation"><p><span className="demoTag">Demonstration categories</span> Wards by simulated stage of extraction.</p>
            <ul>{exploitationCounts().map(item=><li key={item.name}><span>{item.name} · {item.range}</span>
              <meter min={0} max={145} value={item.wards}/><b>{item.wards} wards</b></li>)}</ul>
            <EditorialLink to="/map?layer=exploitation" navigate={navigate}>Open the exploitation map <ArrowRight size={15} aria-hidden="true"/></EditorialLink></div> :
          <p>The official categories apply to assessment units, such as mandals. Categories and assessment years will appear when matching boundaries and reuse terms are verified.</p>}
          <p><a href="https://cgwb.gov.in/cgwbpnm/public/publication-detail/2123">CGWB Telangana assessment, 2025</a> · <a href="https://ingres.iith.ac.in/home">IN-GRES reports and maps</a></p>
        </details>
      </div>
    </div>
  </div></section>;
}

const intended = [
  ['Access','Put dated groundwater records within reach of residents and water-board teams.'],
  ['Evidence visibility','Show quality, freshness and missing data beside each reading.'],
  ['Preparedness','Help communities notice where closer monitoring may be needed.'],
  ['Decisions','Support comparison of separate signals before acting.'],
  ['Conservation planning','Give planning discussions a shared, sourced starting point.'],
];
const provenance = [
  ['Measured','Monitoring-well groundwater depths with measurement dates and quality information.','NWDP · Telangana Ground Water Department'],
  ['Modelled weather','Rainfall estimates and weather forecasts at the sampled grid point.','Open-Meteo'],
  ['Illustrative','Ward water stress, supply, demand, borewell risk and depth scenarios.','HydroPulse demonstration values'],
  ['Historical','Dated retrospective readings and the model evaluation, including its failed gate.','Bachupally retrospective report'],
  ['Unavailable','A released groundwater forecast. Nothing stands in for it.','Withheld until a model passes its gate'],
];
function Count({value}: {value:number}) {
  const ref=useRef<HTMLSpanElement>(null);
  const [number,setNumber]=useState(value);
  useEffect(()=>{
    setNumber(value);
    if(!ref.current || !('IntersectionObserver' in window) || matchMedia('(prefers-reduced-motion: reduce)').matches)return;
    let frame=0;
    const observer=new IntersectionObserver(entries=>{
      if(!entries.some(e=>e.isIntersecting))return;
      observer.disconnect();
      const begin=performance.now();
      const tick=(time:number)=>{
        const p=Math.max(0,Math.min(1,(time-begin)/850));
        setNumber(Math.round(value*(1-Math.pow(1-p,3))));
        if(p<1)frame=requestAnimationFrame(tick);
      };
      frame=requestAnimationFrame(tick);
    });
    observer.observe(ref.current);
    return ()=>{observer.disconnect();cancelAnimationFrame(frame);};
  },[value]);
  return <><span ref={ref} aria-hidden="true">{number}</span><span className="sr-only">{value}</span></>;
}
const impactStats: [number,string][] = [
  [145,'GHMC ward boundaries bundled with the map'],
  [5,'GHMC zones'],
  [4,'Historical decline episodes the measured signal identified in the Bachupally evaluation, after they occurred'],
  [44,'Scored weekly cutoffs behind the Bachupally model error figures'],
];
export function HybridImpact({navigate}: EditorialProps) {
  const demo=useDemoMode();
  const rows=demo ? [...provenance.slice(0,4),
    ['Simulated','Demo Mode forecasts, warnings, model metrics and notifications.','HydroPulse Demo Mode']] : provenance;
  return <section className="edPage hybridEditorial edImpact"><div className="edOuter">
    <SectionRule label="Impact" detail="Evidence in view"/>
    <h1 {...enter('heading')}>Every signal on one geography, each one sourced and kept separate</h1>
    <div className="edSplit">
      <div className="edIntro">
        <h2>What the project intends</h2>
        <dl className="edIntended">{intended.map(([name,copy])=><div key={name}><dt>{name}</dt><dd>{copy}</dd></div>)}</dl>
        <div className="edActions"><EditorialLink to="/map" navigate={navigate} tone="edPrimary">Inspect a ward <ArrowRight size={16} aria-hidden="true"/></EditorialLink>
          <EditorialLink to="/report" navigate={navigate} tone="edSecondary">Model Report Card</EditorialLink></div>
      </div>
      <MapIllustration tone="contour"/>
    </div>
    <div className="edDemonstrated" data-testid="impact-demonstrated">
      <div>
        <h2>What has been demonstrated</h2>
        <p>At Bachupally, the measured signal identified four historical episodes of unusual decline in the 2026 evaluation. It reported decline after it occurred.</p>
        <p>The forecast model failed its release gate: its error ratio against persistence was 0.984, and the gate required 0.95. The trial did not establish advance warning, water savings or prevented shortages.</p>
        <EditorialLink to="/report" navigate={navigate} tone="edSecondary">Read the failed evaluation <ArrowRight size={16} aria-hidden="true"/></EditorialLink>
      </div>
      <StationRecords path="/impact"/>
    </div>
    <dl className="edStats">{impactStats.map(([value,label],i)=><div key={label} {...enter('stat',i)}><dt><Count value={value}/></dt><dd>{label}</dd></div>)}</dl>
    <h2 className="edSubhead">Data and provenance</h2>
    <dl className="edProvenance">{rows.map(([name,copy,source])=><div key={name}><dt>{name}</dt><dd>{copy}</dd><dd className="edProvenanceSource">{source}</dd></div>)}</dl>
  </div></section>;
}

const footerLinks=[['/','Overview'],['/about','About'],['/solution','Solution'],['/workflow','Workflow'],['/features','Features'],
  ['/map','Map'],['/forecast','Analytics'],['/impact','Impact'],['/history','History'],['/report','Model Report Card'],['/account','Account']];
export function HybridClosing({navigate,brand}: EditorialProps & {brand?:ReactNode}) {
  function backToTop(){
    const reduced=window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    document.getElementById('main-content')?.focus({preventScroll:true});
    window.scrollTo({top:0,behavior:reduced?'instant':'smooth'});
  }
  return <section className="edPage hybridEditorial hybridClosing edDark edClosing" aria-labelledby="ed-closing-heading"><div className="edOuter edWide">
    <p className="edMeta" {...enter('label')}><MapPin size={15} aria-hidden="true"/> Explore Hyderabad</p>
    <h2 id="ed-closing-heading" {...enter('closing')}>Start with a ward.<br/>Follow the water</h2>
    <div className="edActions"><EditorialLink to="/map" navigate={navigate} tone="edPrimary">Open the map <ArrowRight size={18} aria-hidden="true"/></EditorialLink>
      <EditorialLink to="/workflow" navigate={navigate} tone="edSecondary">See how it works</EditorialLink></div>
    <footer className="edFooter">
      <div><EditorialLink to="/" navigate={navigate}>{brand??<span className="edFooterBrand"><Droplet size={22} aria-hidden="true"/> Hydro<b>Pulse</b></span>}</EditorialLink>
        <p>Hyderabad groundwater evidence and ward geography.</p></div>
      <nav aria-label="Footer"><h3>Explore</h3><div className="edFooterLinks">{footerLinks.map(([to,label])=><EditorialLink key={to} to={to} navigate={navigate}>{label}</EditorialLink>)}</div></nav>
      <div><h3>Data and provenance</h3><p>Groundwater telemetry: NWDP, Telangana Ground Water Department. Rainfall model estimates: Open-Meteo. GHMC boundaries: DataMeet and OpenStreetMap. Ward water scenarios are illustrative.</p>
        <button type="button" className="edButton edSecondary" onClick={backToTop}>Back to top <ArrowUp size={16} aria-hidden="true"/></button></div>
    </footer>
  </div></section>;
}
