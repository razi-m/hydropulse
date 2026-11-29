import { setDataMode, useDemoMode } from '../demo/mode';
import { useEffect, useRef, useState } from 'react';
import type { MouseEvent, ReactNode } from 'react';
import { ArrowUpRight, Waves } from 'lucide-react';
import { hybridHref, resolveHybridSearch } from '../data/hybridRoutes';
import { usePublicationState, type PublicationState } from '../data/publicationState';
import '../hybrid-global.css';

const navPages = [
  ['/', 'Overview'], ['/about', 'About'], ['/solution', 'Solution'], ['/workflow', 'Workflow'],
  ['/features', 'Features'], ['/map', 'Map'], ['/forecast', 'Analytics'], ['/impact', 'Impact'],
  ['/account', 'Account'],
] as const;
// Summary text of the community tools on the Features page.
const toolSummaries: Record<string, string> = { borewell: 'Borewell Check', planner: 'Action Planner' };

type Navigate = (path: string) => void;

export function HydroWordmark({ className = '' }: { className?: string }) {
  return <span className={`hydro-wordmark ${className}`}>
    <svg viewBox="0 0 24 24" fill="none" width="22" height="22" aria-hidden="true" focusable="false">
      <path d="M12 2.8C12 2.8 5.2 10.2 5.2 14.6a6.8 6.8 0 0 0 13.6 0C18.8 10.2 12 2.8 12 2.8Z"
        stroke="currentColor" strokeWidth="1.5" strokeLinejoin="round"/>
      <path d="M8.6 15.4h1.9l1.1-2.3 1.5 3.6 1.1-1.3h1.2"
        stroke="currentColor" strokeWidth="1.3" strokeLinecap="round" strokeLinejoin="round"/>
    </svg>
    <span>Hydro<span>Pulse</span></span>
  </span>;
}

function NavLink({ path, navigate, children, className, current, label }: {
  path: string; navigate: Navigate; children: ReactNode; className?: string;
  current?: 'page' | 'true'; label?: string;
}) {
  function follow(event: MouseEvent<HTMLAnchorElement>) {
    if (event.button !== 0 || event.metaKey || event.altKey || event.ctrlKey || event.shiftKey) return;
    event.preventDefault();
    navigate(path);
  }
  return <a href={hybridHref(path)} onClick={follow} className={className} aria-label={label}
    aria-current={current}>{children}</a>;
}

// Full label, short label for the narrowest phones, explanation.
const statusLabels: Record<PublicationState, readonly [string, string, string]> = {
  connecting: ['Connecting', 'Connecting', 'Checking for published measurements'],
  current: ['Current data', 'Current', 'A recent periodic publication is available. It is not a real-time sensor feed'],
  historical: ['Historical data', 'Historical', 'No current publication is shown. Dated records remain available'],
  offline: ['Offline data', 'Offline', 'Public reads are unreachable. A dated publication snapshot is available'],
  unavailable: ['Unavailable', 'Unavailable', 'The publication service is unreachable. The dated historical report is under Analytics'],
};

function PublicationBadge() {
  const status = usePublicationState();
  const [label, short, detail] = statusLabels[status];
  return <span className="hybrid-publication" data-status={status} data-testid="publication-badge"
    role="status" title={detail}>
    <i aria-hidden="true"/>
    <span className="hybrid-publication-long" aria-hidden="true">{label}</span>
    <span className="hybrid-publication-short" aria-hidden="true">{short}</span>
    <span className="sr-only">{label}. {detail}.</span>
  </span>;
}

type Assistant = { open: boolean; toggle: () => void };

function ModeSwitch({ demo }: { demo: boolean }) {
  return <div className="modeSwitch" role="group" aria-label="Data mode">
    <button type="button" aria-pressed={demo} title="Actual data where available, synthetic demonstration data elsewhere"
      onClick={() => setDataMode('demo')}>Demo<span className="sr-only"> mode</span></button>
    <button type="button" aria-pressed={!demo} title="Actual published data and its limits"
      onClick={() => setDataMode('live')}>Live<span className="sr-only"> mode</span></button>
  </div>;
}

export function HybridNavigation({ path, navigate, assistant }: { path: string; navigate: Navigate; assistant: Assistant }) {
  const [tucked, setTucked] = useState(false);
  const demo = useDemoMode();
  const header = useRef<HTMLElement>(null);
  const pointerInside = useRef(false);

  useEffect(() => { setTucked(false); }, [path]);

  // Hide after deliberate downward travel, return on a short upward scroll.
  useEffect(() => {
    const reduce = matchMedia('(prefers-reduced-motion: reduce)');
    let anchor = Math.max(0, window.scrollY);
    let hidden = false;
    let frame = 0;
    function show() { hidden = false; setTucked(false); }
    function measure() {
      frame = 0;
      const end = document.documentElement.scrollHeight - window.innerHeight;
      const y = Math.max(0, Math.min(window.scrollY, end));
      if (reduce.matches || y < 80 || pointerInside.current ||
          header.current?.contains(document.activeElement)) {
        anchor = y;
        show();
        return;
      }
      anchor = hidden ? Math.max(anchor, y) : Math.min(anchor, y);
      if (!hidden && y - anchor > 24) {
        hidden = true;
        anchor = y;
        setTucked(true);
      } else if (hidden && anchor - y > 10) {
        anchor = y;
        show();
      }
    }
    function scroll() { if (!frame) frame = requestAnimationFrame(measure); }
    show();
    window.addEventListener('scroll', scroll, { passive: true });
    reduce.addEventListener('change', show);
    return () => {
      cancelAnimationFrame(frame);
      window.removeEventListener('scroll', scroll);
      reduce.removeEventListener('change', show);
    };
  }, [path]);

  // A tool entry point opens its disclosure once the Features page is on screen.
  useEffect(() => {
    if (path !== '/features') return;
    const name = toolSummaries[resolveHybridSearch(window.location).get('tool') ?? ''];
    if (!name) return;
    let tries = 0;
    let timer = window.setTimeout(reveal, 80);
    function reveal() {
      const summary = Array.from(document.querySelectorAll<HTMLElement>('.borewellFoundation > details > summary'))
        .find(item => item.textContent?.trim() === name);
      if (!summary) {
        if (++tries < 40) timer = window.setTimeout(reveal, 80);
        return;
      }
      (summary.parentElement as HTMLDetailsElement).open = true;
      summary.focus({ preventScroll: true });
      summary.scrollIntoView({ block: 'start' });
    }
    return () => window.clearTimeout(timer);
  }, [path]);

  function go(url: string) {
    setTucked(false);
    navigate(url);
  }

  const current = (url: string) => path === url ? 'page' as const :
    url === '/forecast' && (path === '/history' || path === '/report') ? 'true' as const : undefined;
  const tabs = navPages.map(([url, label]) =>
    <NavLink key={url} path={url} navigate={go} className="hybrid-link" current={current(url)}>{label}</NavLink>);
  const mapLink = <NavLink path="/map" navigate={go} className="hybrid-map-cta hybridMapCta">
    Open the map <ArrowUpRight size={14} aria-hidden="true"/>
  </NavLink>;

  return <header ref={header}
    className={`atlasHeader hybrid-header${tucked ? ' is-tucked' : ''}`}
    onFocusCapture={() => setTucked(false)}>
    <a href="#main-content" className="atlasSkip" onClick={event => {
      // A plain fragment change would be read as a route, so move focus directly.
      event.preventDefault();
      const main = document.getElementById('main-content');
      main?.focus({ preventScroll: true });
      main?.scrollIntoView({ block: 'start' });
    }}>Skip to content</a>
    <div className="hybrid-header-inner"
      onPointerEnter={() => { pointerInside.current = true; }}
      onPointerLeave={() => { pointerInside.current = false; }}>
      <NavLink path="/" navigate={go} className="atlasLogo" label="HydroPulse home"><HydroWordmark/></NavLink>
      <nav aria-label="Main navigation" id="atlas-nav" className="hybrid-primary">{tabs}</nav>
      {!demo && <PublicationBadge/>}
      <ModeSwitch demo={demo}/>
      {mapLink}
      {/* The assistant sits in the bar, so it never floats over page content. */}
      <button type="button" id="assistant-toggle" className="hybrid-assistant" aria-expanded={assistant.open}
        aria-controls="assistant-panel" aria-label={assistant.open ? 'Close assistant' : 'Open Hydro-Pulse AI'}
        onClick={assistant.toggle}>
        <Waves size={18} aria-hidden="true"/><span aria-hidden="true">Ask Hydro-Pulse</span>
      </button>
    </div>
  </header>;
}
