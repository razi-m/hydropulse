import { useEffect, useLayoutEffect, useRef, useState, type RefObject } from 'react';

/*
 * Class and attribute contract for other components:
 *   data-enter       staggered viewport entrance, ordered by --enter-order (data-reveal also opts in)
 *   data-no-reveal   opt out of entrances
 *   data-pop         pop when the element's text changes          data-warning      never pop
 *   .waterMeasure    CSS pop for a value remounted with key={value}
 *   data-glow        opt in to the pointer highlight              data-no-droplets  no droplets over this area
 */

const REDUCED = '(prefers-reduced-motion: reduce)';
const FINE = '(hover: hover) and (pointer: fine) and (prefers-reduced-motion: no-preference)';
const INTRO_REVEAL = 'hydro:intro-reveal';

const entrances = [
  '.edRule', '.edOuter h1', '.edLead', '.edIntro > p', '.edActions', '.edHeroFoot', '.edAtlas', '.edWardChips',
  '.edBento > .edTile', '.edFacts > div', '.edProblemBeats > li', '.edWorkflowRail', '.edWorkflowPanel',
  '.edWorkflowMobile > li', '.edStats > div', '.edImpact h2', '.edProvenance > div', '.edClosing .edMeta',
  '.edClosing h2', '.edFooter > *', '.atlasMain .sectionHeader > div', '[data-enter]', '[data-reveal]',
].join(',');
const values = '.edValue,.edProjection dd,.primaryMetric strong,.wardMetricList strong,.supplySummary strong,[data-pop]';
const neverPop = '[role=alert],[data-warning]';
const noDroplets = '.leaflet-container,.mapWorkspace,form,fieldset,label,input,select,textarea,[contenteditable],' +
  '[role=dialog],.borewellCheck,.actionPlanner,.chatPanel,[data-no-droplets]';
const glows = '.edButton,.atlasAction,.atlasExport,.hybrid-map-cta,.hybrid-header #atlas-nav > a,.hybrid-assistant,' +
  '.edTile,.edFacts > div,.edStats > div,.edProvenance > div,.indexList a,[data-glow]';
const interactive = 'a[href],button:not(:disabled),summary,[role=button],.edTile';

function useMedia(query: string) {
  const [matches, setMatches] = useState(() => matchMedia(query).matches);
  useEffect(() => {
    const media = matchMedia(query);
    const update = () => setMatches(media.matches);
    update();
    media.addEventListener('change', update);
    return () => media.removeEventListener('change', update);
  }, [query]);
  return matches;
}

/** True while the film still fully covers the page. */
const introCovers = () => document.querySelector('.hydroIntro:not(.is-dissolving)') !== null;

/**
 * Staggered viewport entrances. No stylesheet hides anything: an element is only held back by its own
 * running animation, so content stays visible if observers or animations are unavailable.
 */
function useEntrances(reduced: boolean) {
  useLayoutEffect(() => {
    if (reduced || !('IntersectionObserver' in window) || !Element.prototype.animate) return;
    const seen = new WeakSet<Element>();
    const running = new Set<Animation>();
    let frame = 0;
    const order = (element: Element) => Number((element as HTMLElement).style.getPropertyValue('--enter-order')) || 0;
    const observer = new IntersectionObserver(entries => {
      // Elements arriving together are staggered 80ms apart, in their declared order.
      entries.filter(entry => entry.isIntersecting).map(entry => entry.target)
        .sort((a, b) => order(a) - order(b))
        .forEach((element, index) => {
          observer.unobserve(element);
          const animation = element.animate(
            [{ opacity: 0, translate: '0 18px' }, { opacity: 1, translate: '0 0' }],
            { duration: 620, delay: Math.min(index, 7) * 80, easing: 'cubic-bezier(.22,1,.36,1)', fill: 'backwards' });
          if (introCovers()) animation.pause();
          running.add(animation);
          animation.onfinish = () => running.delete(animation);
        });
    });
    function scan() {
      frame = 0;
      document.querySelectorAll(entrances).forEach(element => {
        if (seen.has(element) || element.closest('[data-no-reveal]')) return;
        seen.add(element);
        // A wrapper of other targets stays still, so nested content never fades twice.
        if (!element.querySelector(entrances)) observer.observe(element);
      });
    }
    function release() {
      if (!introCovers()) running.forEach(animation => animation.play());
    }
    // Routes and lazy sections add elements later, so look again when the page changes.
    const changes = new MutationObserver(() => { if (!frame) frame = requestAnimationFrame(scan); });
    changes.observe(document.body, { childList: true, subtree: true });
    addEventListener(INTRO_REVEAL, release);
    scan();
    return () => {
      removeEventListener(INTRO_REVEAL, release);
      changes.disconnect();
      observer.disconnect();
      cancelAnimationFrame(frame);
      running.forEach(animation => animation.cancel());
    };
  }, [reduced]);
}

/** A short rise when an illustrative value changes. Movement only: the text stays exact and readable. */
function useValuePop(reduced: boolean) {
  useEffect(() => {
    if (reduced || !Element.prototype.animate) return;
    const observer = new MutationObserver(records => {
      const changed = new Set<Element>();
      for (const record of records) {
        const element = record.target instanceof Element ? record.target : record.target.parentElement;
        const value = element?.closest(values);
        if (value && !value.closest(neverPop)) changed.add(value);
      }
      changed.forEach(value => value.animate(
        [{ translate: '0 6px', scale: '.96' }, { translate: '0 -1px', scale: '1.03', offset: .65 }, { translate: '0 0', scale: '1' }],
        { duration: 430, easing: 'cubic-bezier(.22,1,.36,1)' }));
    });
    observer.observe(document.body, { characterData: true, childList: true, subtree: true });
    return () => observer.disconnect();
  }, [reduced]);
}

/** Pointer-following highlight. It paints a background only, so focus outlines are unaffected. */
function usePointerHighlight(enabled: boolean) {
  useEffect(() => {
    if (!enabled) return;
    let target: HTMLElement | null = null;
    function clear() {
      target?.classList.remove('waterHighlight');
      target = null;
    }
    function move(event: PointerEvent) {
      const element = event.target instanceof Element ? event.target : null;
      const next = event.pointerType === 'mouse' && !element?.closest('input,select,textarea,.leaflet-container')
        ? element?.closest<HTMLElement>(glows) ?? null : null;
      if (next !== target) clear();
      if (!next) return;
      const box = next.getBoundingClientRect();
      next.style.setProperty('--water-x', event.clientX - box.left + 'px');
      next.style.setProperty('--water-y', event.clientY - box.top + 'px');
      // A React re-render can rewrite className, so the class is applied on every move.
      next.classList.add('waterHighlight');
      target = next;
    }
    addEventListener('pointermove', move, { passive: true });
    document.documentElement.addEventListener('pointerleave', clear);
    return () => {
      clear();
      removeEventListener('pointermove', move);
      document.documentElement.removeEventListener('pointerleave', clear);
    };
  }, [enabled]);
}

interface Drop { x: number; y: number; vx: number; vy: number; age: number; life: number; size: number }
const MAX_DROPS = 90;

/** Blue water droplets on one canvas: a short trail plus bursts on hover and click. Idle means no frames. */
function useDroplets(ref: RefObject<HTMLCanvasElement>, enabled: boolean) {
  useEffect(() => {
    const canvas = ref.current;
    const context = canvas?.getContext('2d');
    if (!enabled || !canvas || !context) return;
    const drops: Drop[] = [];
    let frame = 0, previous = 0, lastSpawn = 0, lastX = -100, lastY = -100;
    let over: Element | null = null;
    function resize() {
      const scale = Math.min(devicePixelRatio || 1, 2);
      canvas!.width = Math.round(innerWidth * scale);
      canvas!.height = Math.round(innerHeight * scale);
      context!.setTransform(scale, 0, 0, scale, 0, 0);
    }
    function stop() {
      cancelAnimationFrame(frame);
      frame = 0;
      drops.length = 0;
      context!.clearRect(0, 0, innerWidth, innerHeight);
    }
    function render(now: number) {
      const step = Math.min(.05, Math.max(0, now - previous) / 1000);
      previous = now;
      context!.clearRect(0, 0, innerWidth, innerHeight);
      for (let i = drops.length - 1; i >= 0; i--) {
        const drop = drops[i];
        drop.age += step;
        if (drop.age >= drop.life) { drops.splice(i, 1); continue; }
        drop.vy += 160 * step;
        drop.x += drop.vx * step;
        drop.y += drop.vy * step;
        const left = 1 - drop.age / drop.life;
        context!.beginPath();
        context!.ellipse(drop.x, drop.y, drop.size * .8 * left + .4, drop.size * 1.3 * left + .6, 0, 0, Math.PI * 2);
        context!.fillStyle = `rgba(74,139,187,${.75 * left})`;
        context!.shadowColor = 'rgba(74,139,187,.6)';
        context!.shadowBlur = 8;
        context!.fill();
      }
      frame = drops.length ? requestAnimationFrame(render) : 0;
    }
    function spawn(x: number, y: number, count: number, burst: boolean) {
      for (let i = 0; i < count && drops.length < MAX_DROPS; i++) {
        const angle = burst ? Math.random() * Math.PI * 2 : Math.PI * (.25 + Math.random() * .5);
        const speed = burst ? 40 + Math.random() * 90 : 10 + Math.random() * 30;
        drops.push({
          x, y, vx: Math.cos(angle) * speed * (burst ? 1 : .4), vy: Math.sin(angle) * speed,
          age: 0, life: .55 + Math.random() * .5, size: 1.4 + Math.random() * 2,
        });
      }
      if (!frame && drops.length) { previous = performance.now(); frame = requestAnimationFrame(render); }
    }
    /** The element under a mouse pointer if droplets are allowed there; otherwise clears the canvas. */
    function open(event: PointerEvent) {
      const element = event.target instanceof Element ? event.target : null;
      if (event.pointerType === 'mouse' && element && !document.hidden && !introCovers() &&
          !element.closest(noDroplets)) return element;
      over = null;
      stop();
      return null;
    }
    function move(event: PointerEvent) {
      const element = open(event);
      if (!element) return;
      const next = element.closest(interactive);
      if (next && next !== over) spawn(event.clientX, event.clientY, 9, true);
      over = next;
      const now = performance.now();
      if (now - lastSpawn > 55 && Math.hypot(event.clientX - lastX, event.clientY - lastY) > 10) {
        lastSpawn = now;
        lastX = event.clientX;
        lastY = event.clientY;
        spawn(lastX, lastY, next ? 2 : 1, false);
      }
    }
    function press(event: PointerEvent) {
      if (open(event)) spawn(event.clientX, event.clientY, 14, true);
    }
    resize();
    addEventListener('resize', resize);
    addEventListener('pointermove', move, { passive: true });
    addEventListener('pointerdown', press, { passive: true });
    addEventListener('blur', stop);
    document.documentElement.addEventListener('pointerleave', stop);
    document.addEventListener('visibilitychange', stop);
    return () => {
      stop();
      removeEventListener('resize', resize);
      removeEventListener('pointermove', move);
      removeEventListener('pointerdown', press);
      removeEventListener('blur', stop);
      document.documentElement.removeEventListener('pointerleave', stop);
      document.removeEventListener('visibilitychange', stop);
    };
  }, [ref, enabled]);
}

/** Site-wide motion layer: droplets, pointer highlight, viewport entrances and value pops. */
export function WaterCursor() {
  const ref = useRef<HTMLCanvasElement>(null);
  const fine = useMedia(FINE);
  const reduced = useMedia(REDUCED);
  useDroplets(ref, fine);
  usePointerHighlight(fine);
  useEntrances(reduced);
  useValuePop(reduced);
  return <canvas ref={ref} className="waterCursor" aria-hidden="true"/>;
}

/** Film length in seconds; the overlay never outlives it by more than a short margin. */
const FILM_SECONDS = 10.03;
const FADE_MS = 700;
const START_LIMIT_MS = 5000;
const STALL_LIMIT_SECONDS = 4;

/**
 * The startup film: played once, at natural speed, then faded into the page. The caller decides whether
 * it plays (first entry of a session, motion allowed) and passes a stable onExit. Every failure path
 * calls onExit, which opens the page.
 */
export function HydroIntro({ src, onExit }: { src: string; onExit: () => void }) {
  const video = useRef<HTMLVideoElement>(null);
  const skip = useRef<HTMLButtonElement>(null);
  const exited = useRef(false);
  const [dissolving, setDissolving] = useState(false);
  function exit() {
    if (exited.current) return;
    exited.current = true;
    video.current?.pause();
    onExit();
  }
  const dissolve = () => setDissolving(true);

  useEffect(() => {
    const film = video.current;
    const motion = matchMedia(REDUCED);
    if (!film || motion.matches) { exit(); return; }
    try { sessionStorage.setItem('hydropulse:intro-seen', 'yes'); } catch { /* storage unavailable */ }
    let active = true, started = false, lastTime = 0, stalled = 0;
    const playing = () => { started = true; };
    const reduce = () => { if (motion.matches) exit(); };
    function keys(event: KeyboardEvent) {
      if (event.key === 'Escape') { event.preventDefault(); exit(); }
      if (event.key === 'Tab') { event.preventDefault(); skip.current?.focus(); }
    }
    skip.current?.focus();
    motion.addEventListener('change', reduce);
    addEventListener('keydown', keys);
    film.addEventListener('playing', playing);
    film.muted = true;
    film.play().catch(() => { if (active) exit(); });
    const startLimit = window.setTimeout(() => { if (!started) exit(); }, START_LIMIT_MS);
    const hardLimit = window.setTimeout(exit, (FILM_SECONDS + 8) * 1000);
    const stallCheck = window.setInterval(() => {
      if (!started || document.hidden || film.ended) return;
      stalled = film.currentTime === lastTime ? stalled + 1 : 0;
      lastTime = film.currentTime;
      if (stalled >= STALL_LIMIT_SECONDS) exit();
    }, 1000);
    return () => {
      active = false;
      clearTimeout(startLimit);
      clearTimeout(hardLimit);
      clearInterval(stallCheck);
      motion.removeEventListener('change', reduce);
      removeEventListener('keydown', keys);
      film.removeEventListener('playing', playing);
      dispatchEvent(new Event(INTRO_REVEAL));
      // After a real unmount, stop any download still in progress.
      queueMicrotask(() => {
        if (film.isConnected) return;
        film.pause();
        film.removeAttribute('src');
        film.load();
      });
    };
    // Runs once per mounted film; onExit is stable.
  }, []);

  useEffect(() => {
    if (!dissolving) return;
    // The page starts its entrances underneath while the film fades.
    dispatchEvent(new Event(INTRO_REVEAL));
    const timer = window.setTimeout(exit, FADE_MS);
    return () => clearTimeout(timer);
  }, [dissolving]);

  return <div className={'hydroIntro' + (dissolving ? ' is-dissolving' : '')} role="dialog"
    aria-modal="true" aria-label="HydroPulse introduction">
    {/* The page renders underneath; once the film can play through, the map code is fetched too. */}
    <video ref={video} src={src} muted autoPlay playsInline preload="auto" disablePictureInPicture
      aria-hidden="true" tabIndex={-1} onError={exit} onEnded={dissolve}
      onCanPlayThrough={() => { void import('./MapExperience').catch(() => {}); }}/>
    <button ref={skip} className="introSkip" type="button" onClick={exit}>Skip intro</button>
  </div>;
}
