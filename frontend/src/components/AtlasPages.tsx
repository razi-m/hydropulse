import { useState } from 'react';
import { ArrowUpRight, Droplets, Menu, X } from 'lucide-react';

export const pages = [
  ['/', 'Overview'], ['/about', 'About'], ['/workflow', 'Workflow'], ['/features', 'Features'],
  ['/map', 'Map'], ['/forecast', 'Analytics'], ['/impact', 'Impact']
] as const;

type Navigate = (path: string) => void;

function Link({ path, children, navigate, className }: { path: string; children: React.ReactNode; navigate: Navigate; className?: string }) {
  return <a className={className} href={path} onClick={event => {
    if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey || event.button !== 0) return;
    event.preventDefault();
    navigate(path);
  }}>{children}</a>;
}

export function Navigation({ path, navigate }: { path: string; navigate: Navigate }) {
  const [open, setOpen] = useState(false);
  const go = (url: string) => { setOpen(false); navigate(url); };
  return <header className="atlasHeader" onKeyDown={event => {
    if (event.key === 'Escape') { setOpen(false); document.querySelector<HTMLButtonElement>('.atlasMenu')?.focus(); }
  }}>
    <a href="#main-content" className="atlasSkip">Skip to content</a>
    <Link path="/" navigate={go} className="atlasLogo"><Droplets aria-hidden="true"/>HYDRO-PULSE</Link>
    <button className="atlasMenu" aria-expanded={open} aria-controls="atlas-nav" aria-label={open ? 'Close navigation' : 'Open navigation'} onClick={() => setOpen(!open)}>{open ? <X/> : <Menu/>}</button>
    <nav aria-label="Main navigation" id="atlas-nav" className={open ? 'isOpen' : ''}>
      {pages.map(([url, label]) => <span key={url} aria-current={path === url || (url === '/forecast' && ['/history','/report'].includes(path)) ? 'page' : undefined}><Link path={url} navigate={go}>{label}</Link></span>)}
    </nav>
  </header>;
}

const steps = [
  ['Acquire', 'Six-hourly telemetry', 'The local pipeline reads official NWDP groundwater telemetry for Telangana. Each source file has a fingerprint so a result can be traced to its inputs.', 'Official CSV snapshots', 'Source inventory'],
  ['Validate', 'Check each reading', 'Station identity, units and quality flags travel with the measurement. A gap stays visible when a valid reading is missing.', 'Telemetry rows', 'Validated readings'],
  ['Aggregate', 'Follow the daily level', 'Valid readings at a station contribute to its daily median depth below ground. Daily levels provide the history for a retrospective evaluation.', 'Station readings', 'Daily station series'],
  ['Evaluate', 'Compare with persistence', 'The local Bachupally trial compares a 14-day XGBoost estimate with the last known level. The model missed the release threshold.', 'Dated evaluation windows', 'Model report card'],
  ['Assess', 'Read the measured change', 'The measured warning compares a recent change with earlier seasons. Forecast evidence is unavailable when the model misses its gate.', 'Daily depth and seasonal history', 'Observed-only assessment'],
  ['Publish', 'Bring the record to residents', 'The planned publication job will make versioned results available through public database views. This site currently quotes the dated local report.', 'Approved publication contracts', 'Public views pending']
];
export function Workflow() {
  const [step, setStep] = useState(0);
  const [label, headline, description, input, output] = steps[step];
  return <div className="workflowLayout"><div className="workflowRail" aria-label="Processing steps">{steps.map(([name], i) =>
    <button key={name} aria-pressed={step === i} onClick={() => setStep(i)}><span>{String(i+1).padStart(2,'0')}</span>{name}</button>)}</div>
    <article className="workPanel" key={label} aria-live="polite"><small>Step {step+1} of {steps.length}</small><h2>{headline}</h2><p>{description}</p><dl><dt>Input</dt><dd>{input}</dd><dt>Output</dt><dd>{output}</dd></dl></article></div>;
}

const copy = {
  '/about': ['Water below the city', 'Housing societies and water-board teams need to know when a local water level is falling unusually fast. A ward boundary helps locate a community. A monitoring well supplies the measurement.', 'How the assessment works', '/workflow'],
  '/features': ['Explore the atlas', 'Use the ward map to explore local geography and illustrative water indicators. Open Analytics for the dated station assessment and model evaluation.', 'Explore the ward map', '/map'],
  '/impact': ['What the pilot established', 'At Bachupally, the measured signal identified four historical episodes of unusual decline in the 2026 evaluation. It reported decline after it occurred. The trial did not establish advance warning or a reduction in water use.', 'Read the evaluation', '/report']
} as const;

export function EditorialPage({ path, navigate }: {path: keyof typeof copy; navigate: Navigate}) {
  const [title, body, label, url] = copy[path];
  return <section className="atlasEditorial"><div><p className="kicker">Hyderabad groundwater atlas</p><h1>{title}</h1><p className="lead">{body}</p><Link path={url} navigate={navigate} className="atlasAction">{label}<ArrowUpRight/></Link></div>
    {path === '/features' ? <div className="indexList">{[['/history','Station history','Two dated depths from the local evaluation'],['/report','Model report card','Measured error and release decision'],['/forecast','Ward scenarios','Illustrative rainfall and depth scenarios']].map(([url,label,note])=><Link key={url} path={url} navigate={navigate}><strong>{label}</strong><span>{note}</span><ArrowUpRight/></Link>)}</div> :
    path === '/impact' ? <figure className="evaluationFigure"><figcaption>Bachupally evaluation error</figcaption><dl>{[['Persistence',0.496],['XGBoost',0.488]].map(([name,value])=><div key={name} style={{gridColumn:'1/-1'}}><dt>{name}</dt><dd><meter min={0} max={0.6} value={Number(value)}/> {value} m</dd></div>)}</dl><small>Mean absolute error · 44 weekly cutoffs · M1B evaluation</small></figure> :
    <figure className="wellSection"><svg viewBox="0 0 190 260" role="img" aria-label="Schematic of depth measured downward from ground level to the water surface"><path d="M8 32h174M8 188h174" fill="none" stroke="#506b5d" strokeDasharray="4 4"/><path d="M64 32v194h54V32" fill="#e4e8dd" stroke="#52685c" strokeWidth="3"/><path d="M66 188h50v36H66z" fill="#739e90"/><path d="M146 35v150m-5-8 5 8 5-8" fill="none" stroke="#3b5d4e" strokeWidth="2"/></svg><figcaption>Depth below ground is measured down from the surface. A rising water level produces a smaller depth reading.</figcaption></figure>}
  </section>;
}

export function Home({navigate}: {navigate: Navigate}) {
  return <section className="atlasHome"><div className="heroCopy"><p className="kicker"><span className="surveyMark"/>Telangana · Groundwater atlas</p><h1>Hyderabad,<br/>below ground</h1><p className="lead">Explore the city’s ward boundaries and see what monitoring wells reveal about changes in groundwater depth.</p><div className="heroActions"><Link path="/map" navigate={navigate} className="atlasAction">Explore the map <ArrowUpRight/></Link><Link path="/report" navigate={navigate}>Read the pilot results</Link></div></div>
    <figure className="plate"><img src="/ward-plate.svg" alt="Hyderabad’s five zones subdivided into 145 ward boundaries"/><figcaption><span>Greater Hyderabad</span><span>145 wards · 5 zones</span></figcaption></figure></section>;
}

export function Analytics({path,navigate}: {path:string;navigate:Navigate}) {
  return <><p className="kicker">Bachupally · Local evaluation · 27 Nov 2026</p><h1>{path === '/report' ? 'Model report card' : path === '/history' ? 'Station history' : 'Groundwater outlook'}</h1>
    <nav className="analyticsTabs" aria-label="Analytics pages">{[['/forecast','Outlook'],['/history','History'],['/report','Report card']].map(([url,label])=><Link key={url} path={url} navigate={navigate} className={url===path?'current':''}>{label}</Link>)}</nav>
    {path==='/report' ? <article className="record"><h2>Forecast release gate failed</h2><p>The 14-day XGBoost model scored 0.488 m mean absolute error across 44 weekly cutoffs. Persistence scored 0.496 m. The error ratio of 0.984 exceeded the release threshold of 0.95.</p><p>22 non-overlapping windows qualified. Only 28 calibration errors were available for an interval, below the required 30.</p></article> :
    path==='/history' ? <article className="record"><h2>Daily median depth</h2><table><caption>Two endpoints documented in the pilot evaluation</caption><thead><tr><th>Date</th><th>Metres below ground</th></tr></thead><tbody><tr><td>13 Nov 2026</td><td>75.833</td></tr><tr><td>27 Nov 2026</td><td>74.545</td></tr></tbody></table><p>The level rose 1.288 m across the 14-day window. The complete historical feed awaits publication.</p></article> :
    <article className="record"><h2>No unusual measured decline</h2><p>Observed evidence quality was 100/100 at issue, with zero missing days in the preceding 28. A plateau of unknown cause limits interpretation.</p><h3>Outlook unavailable</h3><p>The model missed its release threshold. No day-14 prediction or forecast interval was issued.</p></article>}
    <small className="recordSource">Source · HydroPulse M1B evaluation, local retrospective report. Station coordinates await verification.</small></>;
}
