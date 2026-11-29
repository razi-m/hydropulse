// Browser checks for the hybrid interface against a historical offline publication.
//
//   HYDROPULSE_TEST_SNAPSHOT=<offline-1 snapshot.json> node hybrid-smoke.mjs
//
// The script builds into a temporary folder with a placeholder public-read address, then answers every
// external request itself: public reads fail (to exercise the offline fallback), weather is stubbed and
// map tiles are replaced. No database, provider or tile server is contacted.
// Optional: HYBRID_RESULTS=<file.json>, HYBRID_SHOTS=<folder>, HYBRID_ONLY=<substring of a check name>.
import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import { existsSync } from 'node:fs';
import { mkdir, mkdtemp, readFile, rm, writeFile } from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import { setTimeout as pause } from 'node:timers/promises';
import { build, preview } from 'vite';

const executable = [process.env.CHROME_BIN, 'C:/Program Files/Google/Chrome/Application/chrome.exe',
  'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe', '/usr/bin/chromium', '/usr/bin/google-chrome']
  .find(file => file && existsSync(file));
assert(executable, 'Set CHROME_BIN to a local Chromium executable.');
const snapshotFile = process.env.HYDROPULSE_TEST_SNAPSHOT ?? 'public/demo/snapshot.json';
assert(existsSync(snapshotFile), 'Set HYDROPULSE_TEST_SNAPSHOT to an offline-1 publication export.');
const snapshotBody = await readFile(snapshotFile);
const snapshot = JSON.parse(snapshotBody.toString('utf8'));
const shots = process.env.HYBRID_SHOTS;
if (shots) await mkdir(shots, { recursive: true });

const work = await mkdtemp(path.join(os.tmpdir(), 'hydropulse-hybrid-'));
const outDir = path.join(work, 'dist');
const profile = path.join(work, 'profile');
await mkdir(profile);
const publicHost = 'hydropulse-test.invalid';
await build({ logLevel: 'error', define: {
  'import.meta.env.VITE_HAS_OFFLINE_PUBLICATION': JSON.stringify('true'),
  'import.meta.env.VITE_SUPABASE_URL': JSON.stringify('https://' + publicHost),
  'import.meta.env.VITE_SUPABASE_PUBLISHABLE_KEY': JSON.stringify('disposable-test'),
}, build: { outDir, emptyOutDir: true } });
const server = await preview({ build: { outDir }, preview: { host: '127.0.0.1', port: 0 } });
const origin = 'http://127.0.0.1:' + server.httpServer.address().port;
const chrome = spawn(executable, ['--headless=new', '--disable-sync', '--disable-background-networking',
  '--remote-debugging-port=0', '--user-data-dir=' + profile, 'about:blank'], { windowsHide: true, stdio: 'ignore' });

// 30 past days and 16 forecast days. Day 29 is a measured zero, day 27 has no reading.
const weatherDates = Array.from({ length: 46 }, (_, i) => new Date(Date.UTC(2026, 9, 30 + i)).toISOString().slice(0, 10));
const weatherAmounts = weatherDates.map((_, i) => i === 29 ? 0 : i === 27 ? null : 1 + i % 9);
const tile = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mN8/5+hHgAHggJ/PchI7wAAAABJRU5ErkJggg==', 'base64');

let ws;
const results = [];
const measurements = {};
let weatherMode = 'ok';
let snapshotMode = 'ok';
let mediaMode = 'ok';
const faults = [];
let requests = [];
const blockedExternal = new Set();
try {
  const portFile = path.join(profile, 'DevToolsActivePort');
  for (let i = 0; i < 150 && !existsSync(portFile); i++) await pause(100);
  await pause(200);
  const debug = 'http://127.0.0.1:' + (await readFile(portFile, 'utf8')).split(/\r?\n/)[0];
  const target = (await fetch(debug + '/json/list').then(r => r.json())).find(t => t.type === 'page');
  ws = new WebSocket(target.webSocketDebuggerUrl);
  await new Promise((resolve, reject) => { ws.onopen = resolve; ws.onerror = reject; });
  let seq = 0;
  const pending = new Map();
  const call = (method, params = {}) => new Promise((resolve, reject) => {
    const id = ++seq; pending.set(id, { resolve, reject }); ws.send(JSON.stringify({ id, method, params }));
  });
  const respond = (requestId, body, type, code = 200) => call('Fetch.fulfillRequest', { requestId, responseCode: code,
    responseHeaders: [{ name: 'Content-Type', value: type }, { name: 'Access-Control-Allow-Origin', value: '*' }],
    body: Buffer.from(body).toString('base64') });
  const fail = requestId => call('Fetch.failRequest', { requestId, errorReason: 'InternetDisconnected' });
  ws.onmessage = ({ data }) => {
    const { id, method, params: p, result, error } = JSON.parse(data);
    if (id) { const t = pending.get(id); if (t) { pending.delete(id); error ? t.reject(Error(error.message)) : t.resolve(result); } return; }
    if (method === 'Runtime.exceptionThrown') faults.push(p.exceptionDetails.exception?.description || p.exceptionDetails.text);
    if (method === 'Runtime.consoleAPICalled' && p.type === 'error') faults.push(p.args.map(v => v.value ?? v.description).join(' '));
    if (method === 'Network.requestWillBeSent') requests.push(p.request.url);
    if (method !== 'Fetch.requestPaused') return;
    const url = new URL(p.request.url);
    let task;
    if (url.pathname === '/demo/snapshot.json') task = snapshotMode === 'ok' ? respond(p.requestId, snapshotBody, 'application/json') : fail(p.requestId);
    else if (url.pathname.endsWith('.mp4') && mediaMode === 'broken') task = fail(p.requestId);
    else if (url.origin === origin) task = call('Fetch.continueRequest', { requestId: p.requestId });
    else if (url.hostname === 'api.open-meteo.com') task = weatherMode !== 'ok' ? fail(p.requestId) : respond(p.requestId, JSON.stringify({
      latitude: 17.4, longitude: 78.45, daily_units: { precipitation_sum: 'mm' },
      daily: { time: weatherDates, precipitation_sum: weatherAmounts, temperature_2m_max: weatherDates.map(() => 28) },
    }), 'application/json');
    else if (url.hostname === 'tile.openstreetmap.org') task = respond(p.requestId, tile, 'image/png');
    else { blockedExternal.add(url.hostname); task = fail(p.requestId); }
    task.catch(() => {});
  };
  async function dom(expression) {
    const r = await call('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true })
      .catch(error => { throw Error(error.message + ' while evaluating ' + expression.slice(0, 160)); });
    if (r.exceptionDetails) throw Error(r.exceptionDetails.exception?.description || r.exceptionDetails.text);
    return r.result.value;
  }
  async function until(expression, tries = 80) {
    for (let i = 0; i < tries; i++) {
      // A reload can replace the document between two polls.
      if (await dom('Boolean(' + expression + ')').catch(error => {
        if (!/navigated or closed|context was destroyed|reading 'dataset'|of null/.test(error.message) || i === tries - 1) throw error;
      })) return;
      await pause(100);
    }
    throw Error('Not met: ' + expression + ' at ' + await dom('location.pathname+location.search+location.hash'));
  }
  const q = selector => 'document.querySelector(' + JSON.stringify(selector) + ')';
  const click = selector => dom(q(selector) + '.click()');
  const clickText = (selector, text) => dom('[...document.querySelectorAll(' + JSON.stringify(selector) +
    ')].find(e=>e.textContent.trim()===' + JSON.stringify(text) + ').click()');
  const text = selector => dom(q(selector) + '?.innerText ?? ""');
  const key = async (name, code, extra = {}) => {
    await call('Input.dispatchKeyEvent', { type: 'keyDown', key: name, code: name, windowsVirtualKeyCode: code, ...extra,
      ...(name === 'Enter' ? { text: '\r' } : {}) });
    await call('Input.dispatchKeyEvent', { type: 'keyUp', key: name, code: name, windowsVirtualKeyCode: code, ...extra });
  };
  const escape = () => key('Escape', 27);
  const tab = () => key('Tab', 9);
  const mouse = (type, x, y) => call('Input.dispatchMouseEvent', { type, x, y, button: type === 'mouseMoved' ? 'none' : 'left', clickCount: 1 });
  async function viewport(width, height = { 1920: 1080, 1440: 900, 1280: 800, 1241: 800, 1024: 768, 768: 1024, 390: 844, 360: 800 }[width], reduced = false) {
    await call('Emulation.setDeviceMetricsOverride', { width, height, deviceScaleFactor: 1, mobile: width < 500 });
    await call('Emulation.setTouchEmulationEnabled', { enabled: width < 500 });
    await call('Emulation.setEmulatedMedia', { features: [{ name: 'prefers-reduced-motion', value: reduced ? 'reduce' : 'no-preference' }] });
  }
  async function visit(route, ready = 'document.querySelector("main h1")') {
    await call('Page.navigate', { url: 'about:blank' });
    await call('Page.navigate', { url: origin + route });
    await until(ready);
    await pause(150);
  }
  const mapReady = 'document.querySelectorAll(".leaflet-overlay-pane path").length > 140';
  async function shot(name) {
    if (!shots) return;
    await pause(350);
    const image = await call('Page.captureScreenshot', { format: 'jpeg', quality: 75 });
    await writeFile(path.join(shots, name + '.jpg'), Buffer.from(image.data, 'base64'));
  }
  async function check(name, task) {
    if (process.env.HYBRID_ONLY && !name.includes(process.env.HYBRID_ONLY)) return;
    faults.length = 0;
    weatherMode = 'ok'; snapshotMode = 'ok'; mediaMode = 'ok';
    try {
      await task();
      // Failures requested by a check appear as network messages only; application faults are never expected.
      assert.deepEqual(faults.filter(f => !/Failed to load resource/.test(f)), [], 'application faults');
      results.push({ name, passed: true });
      console.log('pass  ' + name);
    } catch (error) {
      results.push({ name, passed: false, error: String(error.message ?? error).slice(0, 900) });
      console.log('FAIL  ' + name + '\n      ' + String(error.message ?? error).slice(0, 900));
      if (process.env.HYBRID_DEBUG) console.log(error.stack);
      await shot('failed-' + name.replace(/[^a-z0-9]+/gi, '-').slice(0, 50)).catch(() => {});
    }
  }

  await call('Page.enable'); await call('Runtime.enable'); await call('Network.enable');
  await call('Network.setCacheDisabled', { cacheDisabled: true });
  // A headless window is not focused, which would suppress focus events.
  await call('Emulation.setFocusEmulationEnabled', { enabled: true });
  await call('Fetch.enable', { patterns: [{ urlPattern: '*' }] });
  const liveSeed = await call('Page.addScriptToEvaluateOnNewDocument', { source:
    "try{if(!localStorage.getItem('hydropulse:data-mode'))localStorage.setItem('hydropulse:data-mode','live')}catch{}" });
  const seed = async () => (await call('Page.addScriptToEvaluateOnNewDocument', { source:
    "try{sessionStorage.setItem('hydropulse:intro-seen','yes')}catch{}" })).identifier;

  /* ---------- startup film (runs before the session is seeded) ---------- */
  const introGone = '!document.querySelector(".hydroIntro")';
  const pageOpen = introGone + ' && !document.querySelector(".hybridApp").inert && !document.body.classList.contains("intro-is-open")';
  async function freshHome(route = '/') {
    await visit('/about');
    // Leaving a page mid-film ends the film, which records it as seen: close it before clearing.
    await dom('document.querySelector(".introSkip")?.click()');
    await pause(100);
    await dom('sessionStorage.clear()');
    await visit(route);
  }
  await check('intro: plays on first home visit, Skip focused, page inert, immediate skip, once per session', async () => {
    await viewport(1440);
    requests = [];
    await freshHome();
    await until(q('.hydroIntro video') + '?.currentTime > 0.4');
    assert.equal(await dom('document.activeElement.textContent'), 'Skip intro');
    assert.equal(await dom(q('.hybridApp') + '.inert'), true);
    const skip = await dom('(()=>{const r=document.querySelector(".introSkip").getBoundingClientRect();return {w:r.width,h:r.height,right:r.right,bottom:r.bottom}})()');
    assert(skip.h >= 44 && skip.right <= 1440 && skip.bottom <= 900, JSON.stringify(skip));
    await until(q('.hydroIntro video') + '.currentTime > 2.4', 100);
    await shot('intro-frame-1440');
    measurements.introRequests = requests.filter(u => u.endsWith('.mp4')).length;
    await tab();
    assert.equal(await dom('document.activeElement.textContent'), 'Skip intro');
    await click('.introSkip');
    assert.equal(await dom('Boolean(' + pageOpen + ')'), true, 'page opens in the same task');
    await until('document.activeElement?.id === "main-content"');
    assert.equal(await dom('sessionStorage.getItem("hydropulse:intro-seen")'), 'yes');
    requests = [];
    await call('Page.reload');
    await pause(300);
    await until('document.querySelector("main h1")');
    assert.equal(await dom('Boolean(' + introGone + ')'), true);
    assert.equal(requests.filter(u => u.endsWith('.mp4')).length, 0);
  });
  await check('intro: finishes by itself and Escape skips', async () => {
    await viewport(390);
    await freshHome();
    await until(q('.hydroIntro video') + '?.currentTime > 0.3');
    await shot('intro-frame-390');
    await until(pageOpen, 150);
    await freshHome();
    await until(q('.introSkip'));
    await escape();
    await until(pageOpen, 5);
  });
  await check('intro: plays on the first entry to any page, then never again in the session', async () => {
    await viewport(1440);
    await freshHome('/#map');
    await until(q('.introSkip'));
    await click('.introSkip');
    await until(pageOpen + ' && ' + q('.hybridRoute') + '.dataset.path === "/map"');
    await visit('/history');
    assert.equal(await dom('Boolean(' + introGone + ')'), true);
  });
  await check('intro: muted, natural speed, no controls or loop, aspect ratio kept', async () => {
    for (const [width, height] of [[1440, 900], [390, 844]]) {
      await viewport(width, height);
      await freshHome();
      await until(q('.hydroIntro video') + '?.currentTime > 2');
      const film = await dom('(()=>{const v=document.querySelector(".hydroIntro video"),r=v.getBoundingClientRect();return {muted:v.muted,loop:v.loop,controls:v.controls,rate:v.playbackRate,fit:getComputedStyle(v).objectFit,w:r.width,h:r.height,over:document.documentElement.scrollWidth-document.documentElement.clientWidth}})()');
      assert(film.muted && !film.loop && !film.controls && film.rate === 1 && film.over <= 1, JSON.stringify(film));
      if (width > height) assert(film.fit === 'cover' && Math.abs(film.w - width) < 1 && Math.abs(film.h - height) < 1, JSON.stringify(film));
      else assert(Math.abs(film.w / film.h - 16 / 9) < .02 && film.w >= width, JSON.stringify(film));
      await until(q('.hydroIntro video') + '.currentTime > 7', 120);
      await shot('loader-' + width);
      await click('.introSkip');
    }
  });
  await check('intro: absent with reduced motion', async () => {
    await viewport(1440, 900, true);
    requests = [];
    await freshHome();
    await pause(300);
    assert.equal(await dom('Boolean(' + pageOpen + ')'), true);
    assert.equal(requests.filter(u => u.endsWith('.mp4')).length, 0);
  });
  await check('intro: media failure opens the page', async () => {
    await viewport(1440);
    mediaMode = 'broken';
    await freshHome();
    await until(pageOpen, 30);
  });
  await check('intro: blocked autoplay opens the page', async () => {
    await viewport(1440);
    const { identifier } = await call('Page.addScriptToEvaluateOnNewDocument', { source:
      'HTMLMediaElement.prototype.play=function(){return Promise.reject(new DOMException("blocked","NotAllowedError"))}' });
    try { await freshHome(); await until(pageOpen, 30); }
    finally { await call('Page.removeScriptToEvaluateOnNewDocument', { identifier }); }
  });
  await seed();

  /* ---------- routes and navigation ---------- */
  const routes = ['/', '/about', '/solution', '/workflow', '/features', '/map', '/impact', '/forecast', '/history', '/report', '/account'];
  const hashFor = { '/': 'top', '/about': 'problem' };
  const hashOf = route => '#' + (hashFor[route] ?? route.slice(1));
  const headings = {};
  await check('routes: direct load, one h1, landmarks, no horizontal overflow at six widths', async () => {
    const problems = [];
    for (const width of [1920, 1440, 1024, 768, 390, 360]) {
      await viewport(width);
      for (const route of routes) {
        await visit(route, route === '/map' ? mapReady : undefined);
        await pause(250);
        const found = await dom(`(()=>({path:location.pathname,
          h1:[...document.querySelectorAll('h1')].map(e=>e.textContent.trim()),
          main:document.querySelectorAll('main').length,header:document.querySelectorAll('body header.hybrid-header').length,
          nav:document.querySelectorAll('nav[aria-label="Main navigation"]').length,
          over:document.documentElement.scrollWidth-document.documentElement.clientWidth,
          bar:(()=>{const box=document.querySelector('.hybrid-header-inner').getBoundingClientRect();
            return [...document.querySelectorAll('.hybrid-header-inner :is(a,button,.hybrid-publication)')].filter(e=>e.getClientRects().length).filter(e=>{const r=e.getBoundingClientRect();return r.left<box.left-1||r.right>box.right+1||r.top<box.top-1||r.bottom>box.bottom+1}).map(e=>e.textContent||e.className)})()}))()`);
        if (found.path !== route || found.h1.length !== 1 || found.main !== 1 || found.header !== 1 || found.nav !== 1 ||
          found.over > 1 || found.bar.length) problems.push({ width, route, ...found });
        if (width === 1440) headings[route] = found.h1[0];
      }
    }
    assert.deepEqual(problems, []);
  });
  await check('routes: navigation bar contents stay inside the bar at 1241 and 1280', async () => {
    for (const width of [1241, 1280]) {
      await viewport(width);
      await visit('/about');
      const bar = await dom(`(()=>{const inner=document.querySelector('.hybrid-header-inner');const box=inner.getBoundingClientRect();
        const items=[...inner.querySelectorAll(':scope > a, :scope > button, :scope > span, :scope > nav > a')].filter(e=>e.getClientRects().length);
        return {outside:items.filter(e=>{const r=e.getBoundingClientRect();return r.right>box.right+1||r.left<box.left-1}).length,
          wrapped:items.filter(e=>e.getBoundingClientRect().height>48).length,height:box.height,scroll:inner.scrollWidth-inner.clientWidth}})()`);
      assert(bar.outside === 0 && bar.wrapped === 0 && bar.height <= 64, width + ' ' + JSON.stringify(bar));
    }
  });
  await check('routes: hash entry, refresh, in-app navigation, back and forward', async () => {
    await viewport(1440);
    for (const route of routes) {
      await visit('/' + hashOf(route), route === '/map' ? mapReady : undefined);
      assert.equal(await dom(q('.hybridRoute') + '.dataset.path'), route, hashOf(route));
    }
    await visit('/#history');
    await call('Page.reload'); await pause(400);
    await until(q('.hybridRoute') + '?.dataset.path === "/history"');
    await visit('/');
    // Start from a short session history; Chrome keeps at most 50 entries.
    await call('Page.resetNavigationHistory');
    const trail = ['/about', '/solution', '/workflow', '/features', '/map', '/forecast', '/impact'];
    for (const route of trail) {
      await click('#atlas-nav a[href="/' + hashOf(route) + '"]');
      await until(q('.hybridRoute') + '.dataset.path === "' + route + '" && location.hash === "' + hashOf(route) + '" && document.querySelector("main h1")');
      await until('document.activeElement?.id === "main-content" && scrollY === 0', 20);
      assert.equal(await dom(q('.hybrid-link[aria-current=page]') + '.getAttribute("href")'), '/' + hashOf(route));
    }
    for (const route of [...trail.slice(0, -1).reverse(), '/']) {
      await dom('history.back()');
      await until(q('.hybridRoute') + '.dataset.path === "' + route + '"');
    }
    for (const route of trail.slice(0, 3)) {
      await dom('history.forward()');
      await until(q('.hybridRoute') + '.dataset.path === "' + route + '"');
    }
    await visit('/nowhere');
    assert.equal(await text('main h1'), 'Page unavailable');
  });
  await check('routes: skip link moves focus to main without changing the view', async () => {
    await viewport(1440);
    await visit('/about');
    await dom('document.activeElement.blur()');
    await tab();
    assert.equal(await dom('document.activeElement.textContent'), 'Skip to content');
    await key('Enter', 13);
    await until('document.activeElement.id === "main-content" && document.querySelector(".hybridRoute").dataset.path === "/about"', 10);
  });
  await check('deep links: ward and borewell tool', async () => {
    await viewport(1440);
    await visit('/?ward=gachibowli#map', mapReady);
    await until(q('.wardDetailHeading h3') + '.textContent === "Gachibowli"');
    await visit('/map?ward=madhapur', mapReady);
    await until(q('.wardDetailHeading h3') + '.textContent === "Madhapur"');
    for (const width of [1440, 390]) {
      await viewport(width);
      await visit('/?tool=borewell#features');
      await until('[...document.querySelectorAll(".borewellFoundation > details")].some(d=>d.open && d.querySelector("summary").textContent==="Borewell Check")');
      await until('document.activeElement.textContent === "Borewell Check"');
      await pause(900);
      const box = await dom('(()=>{const r=document.activeElement.getBoundingClientRect();return {top:r.top,bottom:r.bottom,h:innerHeight}})()');
      assert(box.top >= 0 && box.bottom <= box.h, width + ' summary in view ' + JSON.stringify(box));
    }
  });
  const tucked = 'document.querySelector(".hybrid-header").classList.contains("is-tucked")';
  async function scrollSteps(delta, steps) {
    for (let i = 0; i < steps; i++) { await dom('scrollBy({top:' + delta + ',behavior:"instant"})'); await pause(60); }
  }
  await check('navbar: hides on downward scroll, returns on upward scroll, stays while focused', async () => {
    for (const width of [1440, 390]) {
      await viewport(width);
      await visit('/features');
      await dom('document.activeElement?.blur()');
      await scrollSteps(120, 6);
      await until(tucked, 15);
      await scrollSteps(-40, 2);
      await until('!' + tucked, 15);
      await dom(q('.hybrid-header .atlasLogo') + '.focus({preventScroll:true})');
      await scrollSteps(120, 6);
      await pause(200);
      assert.equal(await dom(tucked), false, width + ' focus inside keeps the bar');
      await dom('document.activeElement.blur();scrollTo({top:0,behavior:"instant"})');
      await pause(150);
      await scrollSteps(120, 4);
      await until(tucked, 15);
      await dom(q('.hybrid-header .atlasLogo') + '.focus({preventScroll:true})');
      await until('!' + tucked, 10);
    }
  });
  await check('navbar: every tab sits on the bar at six widths with no menu, and navigates', async () => {
    const tabs = ['/', '/about', '/solution', '/workflow', '/features', '/map', '/forecast', '/impact', '/account'];
    for (const width of [1920, 1440, 1024, 768, 390, 360]) {
      await viewport(width);
      await visit('/about');
      const found = await dom(`(()=>{const bar=document.querySelector('.hybrid-header-inner').getBoundingClientRect();
        const links=[...document.querySelectorAll('#atlas-nav a.hybrid-link')];
        return {count:links.length,menu:document.querySelectorAll('.hybrid-menu,#atlas-more,.hybrid-drawer').length,
          bad:links.filter(a=>{const r=a.getBoundingClientRect();return !(r.width>=43.5&&r.height>=43.5&&r.left>=bar.left-1&&r.right<=bar.right+1&&r.top>=bar.top-1&&r.bottom<=bar.bottom+1&&r.left>=0&&r.right<=innerWidth)}).map(a=>a.textContent)}})()`);
      assert.deepEqual(found, { count: tabs.length, menu: 0, bad: [] }, 'width ' + width);
      if (width === 390) await shot('tabs-390');
    }
    for (const width of [1440, 390]) {
      await viewport(width);
      await visit('/about');
      for (const route of [...tabs.slice(2), '/', '/about']) {
        await click('#atlas-nav a[href="/' + hashOf(route) + '"]');
        await until(q('.hybridRoute') + '.dataset.path === "' + route + '" && document.querySelector(".hybrid-link[aria-current=page]")?.getAttribute("href") === "/' + hashOf(route) + '"');
      }
    }
  });
  await check('action planner: deep link opens it with no issued plan', async () => {
    await viewport(1440);
    await visit('/?tool=planner#features');
    await until('[...document.querySelectorAll(".borewellFoundation > details")].some(d=>d.open && d.querySelector("summary").textContent==="Action Planner")');
    await until('document.querySelector(".actionPlanner [role=status]")?.textContent.includes("No area action plan has been issued") && !document.querySelector(".actionPlanner ol")');
  });
  await check('assistant: in the bar, keyboard reachable, never floating over content, Escape restores focus', async () => {
    for (const width of [1920, 1440, 1024, 768, 390, 360]) {
      await viewport(width);
      await visit('/about');
      const place = await dom('(()=>{const b=document.querySelector("#assistant-toggle"),r=b.getBoundingClientRect(),bar=document.querySelector(".hybrid-header-inner").getBoundingClientRect();return {inside:r.top>=bar.top&&r.bottom<=bar.bottom&&r.left>=bar.left&&r.right<=bar.right,w:r.width,h:r.height,name:b.getAttribute("aria-label"),floating:[...document.querySelectorAll("body *")].filter(e=>{const s=getComputedStyle(e),x=e.getBoundingClientRect();return s.position==="fixed"&&s.visibility!=="hidden"&&s.pointerEvents!=="none"&&s.opacity!=="0"&&x.width&&x.height&&x.bottom>innerHeight-120&&x.height<innerHeight/2}).map(e=>String(e.className))}})()');
      assert(place.inside && place.w >= 44 && place.h >= 44 && place.name === 'Open Hydro-Pulse AI', width + ' ' + JSON.stringify(place));
      assert.deepEqual(place.floating, [], 'floating elements at ' + width);
      await dom(q('#assistant-toggle') + '.focus()');
      await key('Enter', 13);
      await until('!' + q('#assistant-panel') + '.hidden && document.activeElement.closest(".chatInput")', 20);
      await pause(300);
      const panel = await dom('(()=>{const r=document.querySelector("#assistant-panel").getBoundingClientRect();return {l:r.left,r:r.right,t:r.top,b:r.bottom,w:innerWidth,h:innerHeight}})()');
      assert(panel.l >= 0 && panel.r <= panel.w + 1 && panel.t >= 0 && panel.b <= panel.h + 1, JSON.stringify(panel));
      await call('Input.insertText', { text: 'Kondapur' });
      await key('Enter', 13);
      await until(q('.chatMessages') + '.textContent.includes("Demo reply: connect an AI service")', 20);
      assert((await text('.chatDemoNote')).includes('no AI service connected'));
      if (width === 390) await shot('assistant-390');
      await escape();
      await until(q('#assistant-panel') + '.hidden && document.activeElement.id === "assistant-toggle"', 10);
    }
  });

  /* ---------- map ---------- */
  const heading = q('.wardDetailHeading h3') + '.textContent';
  const rainButton = label => '[...document.querySelectorAll(".mapRainToolbar button")].find(b=>(b.getAttribute("aria-label")||b.textContent)===' + JSON.stringify(label) + ')';
  const current = () => text('.mapTimelineCurrent');
  const layerPressed = () => dom(q('.mapToolbar .mapControlGroup button[aria-pressed=true]') + '.textContent');
  const setSelect = (selector, value) => dom('(()=>{const s=' + q(selector) + ';s.value=' + JSON.stringify(value) + ';s.dispatchEvent(new Event("change",{bubbles:true}))})()');
  const overlap = (a, b) => dom('(()=>{const a=' + q(a) + '.getBoundingClientRect(),b=' + q(b) + '.getBoundingClientRect();return a.left<b.right&&b.left<a.right&&a.top<b.bottom&&b.top<a.bottom})()');
  // A screen point that lands on a ward polygon other than the selected one.
  const wardPoint = `(()=>{const box=document.querySelector('.leafletCanvas').getBoundingClientRect();
    const selected=document.querySelector('.wardDetailHeading h3').textContent;
    for(let y=Math.max(box.top+90,100);y<Math.min(box.bottom-90,innerHeight-40);y+=23)for(let x=box.left+40;x<box.right-70;x+=29){
      const e=document.elementFromPoint(x,y);if(e?.matches('path.leaflet-interactive')&&e.getAttribute('stroke-width')==='0.6')return {x,y};}return null})()`;
  async function mapFlow(width) {
    await viewport(width);
    await visit('/map', mapReady);
    await until(q('.mapRainToolbar output'));
    const size = await dom('(()=>{const r=document.querySelector(".leafletCanvas").getBoundingClientRect();const paths=[...document.querySelectorAll(".leaflet-overlay-pane path")].filter(p=>p.getBoundingClientRect().width>2).length;return {w:r.width,h:r.height,paths}})()');
    assert(size.w > width * .55 && size.h >= 400 && size.paths > 100, JSON.stringify(size));
    for (const label of ['Availability', 'Water stress', 'Borewell risk', 'Recharge', 'Rainfall']) {
      await clickText('.mapToolbar .mapControlGroup button', label);
      await until(q('.mapToolbar .mapControlGroup button[aria-pressed=true]') + '.textContent === "' + label + '"', 10);
      assert((await dom(q('.atlasLegend') + '.textContent')).includes(label === 'Rainfall' ? 'Open-Meteo' : 'illustrative'), label + ' legend');
      assert((await dom(q('.wardDetails') + '.textContent')).toLowerCase().includes(label === 'Rainfall' ? 'model estimate' : 'illustrative'), label + ' inspector');
    }
    await dom(q('.mapSearch input') + '.focus()');
    await call('Input.insertText', { text: 'gachibo' });
    await until(q('.searchResults button'), 10);
    await key('Enter', 13);
    await until(heading + ' === "Gachibowli"', 10);
    await dom(q('.mapSearch input') + '.focus()');
    await call('Input.insertText', { text: 'zzzz' });
    await until(q('.searchResults') + '?.textContent.includes("No wards match")', 10);
    await escape();
    await until('!' + q('.searchResults'), 10);
    await clickText('.wardShortcuts button', 'Kondapur');
    await until(heading + ' === "Kondapur"', 10);

    // Zero, missing, complete and incomplete totals.
    const defaultDay = await current();
    assert(defaultDay.includes('28 Nov 2026'), defaultDay);
    assert.equal(await text('.mapRainValue'), '0 mm');
    await dom(rainButton('Previous rainfall day') + '.click()');
    await until(q('.mapTimelineCurrent') + '.innerText.includes("27 Nov")', 10);
    await dom(rainButton('Previous rainfall day') + '.click()');
    await until(q('.mapRainValue') + '.innerText === "Unavailable"', 10);
    await dom(rainButton('Today') + '.click()');
    await until(q('.mapTimelineCurrent') + '.innerText.includes("29 Nov") && ' + q('.mapTimelineCurrent') + '.innerText.includes("Forecast")', 10);
    await setSelect('.rainPeriod select', weatherDates[29]);
    await dom(rainButton('7-day total') + '.click()');
    await until(q('.mapRainValue') + '.innerText === "Unavailable" && ' + q('.mapRainInspector') + '.innerText.includes("6 of 7 days have readings")', 10);
    await setSelect('.rainPeriod select', weatherDates[10]);
    const total = weatherAmounts.slice(4, 11).reduce((a, b) => a + b, 0);
    await until(q('.mapRainValue') + '.innerText.replace(/\\s+/g," ") === "' + total + ' mm"', 10);
    await setSelect('.rainPeriod select', weatherDates[3]);
    await until(q('.mapRainValue') + '.innerText === "Unavailable"', 10);
    await dom(rainButton('Daily') + '.click()');
    await setSelect('.rainPeriod select', weatherDates[5]);
    const before = await current();
    await dom(rainButton('Next rainfall day') + '.click()');
    await until(q('.mapTimelineCurrent') + '.innerText !== ' + JSON.stringify(before), 10);
    await dom(rainButton('Play rainfall timeline') + '.click()');
    await until(rainButton('Pause rainfall timeline'), 10);
    const playing = await current();
    await until(q('.mapTimelineCurrent') + '.innerText !== ' + JSON.stringify(playing), 20);
    await dom(rainButton('Pause rainfall timeline') + '.click()');
    const paused = await current();
    await pause(1000);
    assert.equal(await current(), paused);
    assert((await dom(q('.mapRainTable') + '.textContent')).includes('No reading'));

    // Legend, zoom control and tooltip.
    await click('.atlasLegend summary');
    await until(q('.atlasLegend') + '.open', 10);
    const legend = await text('.atlasLegend');
    for (const entry of ['0 mm', 'Reading unavailable', 'No supported ward estimate', 'not warning levels']) assert(legend.includes(entry), entry);
    await dom(q('.largeMap') + '.scrollIntoView({block:"center"})');
    await pause(350);
    assert.equal(await overlap('.atlasLegend', '.leaflet-control-zoom'), false, 'legend over zoom');
    assert.equal(await overlap('.atlasLegend', '.expandMapButton'), false, 'legend over fullscreen button');
    await shot('map-legend-' + width);
    await click('.atlasLegend summary');
    await pause(250);
    const point = await dom(wardPoint);
    assert(point, 'no ward polygon on screen');
    if (width > 500) {
      await mouse('mouseMoved', point.x - 1, point.y - 1);
      await mouse('mouseMoved', point.x, point.y);
      await until(q('.jd-leaflet-tooltip') + '?.textContent.includes("Rainfall")', 20);
      const tip = await dom('(()=>{const t=document.querySelector(".jd-leaflet-tooltip"),r=t.getBoundingClientRect(),m=document.querySelector(".leafletCanvas").getBoundingClientRect(),s=getComputedStyle(t);return {background:s.backgroundColor,border:s.borderTopWidth,top:r.top-m.top,bottom:m.bottom-r.bottom}})()');
      assert(tip.background === 'rgb(244, 234, 211)' && tip.border === '1px' && tip.top >= -1 && tip.bottom >= -1, 'tooltip ' + JSON.stringify(tip));
      await shot('map-tooltip-' + width);
    }
    const old = await dom(heading);
    await mouse('mouseMoved', point.x, point.y);
    await mouse('mousePressed', point.x, point.y);
    await mouse('mouseReleased', point.x, point.y);
    await until(heading + ' !== ' + JSON.stringify(old), 20);

    // Export keeps its schema.
    await dom('window.__exports=[];const make=URL.createObjectURL.bind(URL);URL.createObjectURL=blob=>{blob.text().then(t=>window.__exports.push(t));return make(blob)};HTMLAnchorElement.prototype.__click??=HTMLAnchorElement.prototype.click;HTMLAnchorElement.prototype.click=function(){if(this.download){window.__download=this.download;return}return this.__click()}');
    await click('.wardDetails .atlasExport');
    await until('window.__exports.length === 1', 20);
    const payload = JSON.parse(await dom('window.__exports[0]'));
    assert.deepEqual(Object.keys(payload), ['exportedAt', 'city', 'selectedWard', 'weatherSource', 'note', 'wardSummary']);
    assert(payload.note.includes('illustrative') && payload.wardSummary.fullName === payload.selectedWard);
    assert((await dom('window.__download')).startsWith('hydro-pulse-'));
    await until(q('.hybridToast') + '?.textContent.includes("Exported")', 10);

    // Fullscreen.
    await click('.expandMapButton');
    await until(q('.mapExpanded') + ' && document.activeElement.textContent.includes("Exit fullscreen")', 20);
    await pause(700);
    const full = await dom('(()=>{const w=document.querySelector(".mapExpanded").getBoundingClientRect(),m=document.querySelector(".leafletCanvas").getBoundingClientRect();const visible=[...document.querySelectorAll(".leaflet-overlay-pane path")].filter(p=>{const r=p.getBoundingClientRect();return r.width>2&&r.bottom>0&&r.top<innerHeight&&r.right>0&&r.left<innerWidth}).length;return {ww:w.width,wh:w.height,mh:m.height,mt:m.top,visible,iw:innerWidth,ih:innerHeight,over:document.querySelector(".mapExpanded").scrollWidth-document.querySelector(".mapExpanded").clientWidth}})()');
    assert(Math.abs(full.ww - full.iw) < 2 && Math.abs(full.wh - full.ih) < 2 && full.mh >= 300 && full.mt < full.ih * .6 && full.visible > (width > 500 ? 40 : 20) && full.over <= 1, JSON.stringify(full));
    // The map itself, not the inspector or the toolbar, is what shows in the middle of the map frame.
    assert(await dom('(()=>{const m=document.querySelector(".leafletCanvas").getBoundingClientRect();return [.3,.5,.7].every(f=>Boolean(document.elementFromPoint(m.left+m.width/2,m.top+Math.min(m.height,innerHeight-m.top)*f)?.closest(".leafletWrap")))})()'), 'map geometry is covered');
    const stacked = await dom('(()=>{const p=document.querySelector(".mapExpanded .mapPanel").getBoundingClientRect(),a=document.querySelector(".mapExpanded .wardDetails").getBoundingClientRect(),c=document.querySelector(".mapExpanded .mapCaption").getBoundingClientRect();return {panel:p.bottom,aside:a.top,caption:c.bottom,beside:a.left>=p.right-1}})()');
    assert(stacked.caption <= stacked.panel + 1 && (stacked.beside || stacked.aside >= stacked.panel - 1), JSON.stringify(stacked));
    await shot('map-fullscreen-' + width);
    await click('.atlasLegend summary');
    await pause(200);
    assert.equal(await overlap('.atlasLegend', '.leaflet-control-zoom'), false, 'fullscreen legend over zoom');
    await shot('map-fullscreen-legend-' + width);
    await click('.atlasLegend summary');
    await dom(q('.mapExpanded .wardDetailHeading') + '.scrollIntoView({block:"center"})');
    await pause(200);
    assert(await dom('(()=>{const h=document.querySelector(".mapExpanded .wardDetailHeading h3"),r=h.getBoundingClientRect(),e=document.elementFromPoint(r.left+5,r.top+r.height/2);return r.top>=0&&r.bottom<=innerHeight&&h.contains(e)})()'), 'inspector reachable');
    for (let i = 0; i < 4; i++) await tab();
    assert(await dom('Boolean(document.activeElement.closest(".mapExpanded"))'), 'focus stays in fullscreen');
    await escape();
    await until('!' + q('.mapExpanded') + ' && document.activeElement.classList.contains("expandMapButton")', 20);

    // Resize keeps the view; leaving the page resets it.
    await clickText('.mapToolbar .mapControlGroup button', 'Water stress');
    const kept = await dom(heading);
    await viewport(width === 360 ? 768 : width - 80, 760);
    await pause(500);
    assert.equal(await layerPressed(), 'Water stress');
    assert.equal(await dom(heading), kept);
    await viewport(width);
    await clickText('.mapToolbar .mapControlGroup button', 'Rainfall');
    await setSelect('.rainPeriod select', weatherDates[5]);
    await dom(rainButton('7-day total') + '.click()');
    await viewport(width === 360 ? 768 : width - 80, 760);
    await pause(400);
    assert((await current()).includes('4 Nov'), await current());
    assert.equal(await dom(rainButton('7-day total') + '.getAttribute("aria-pressed")'), 'true');
    await viewport(width);
    await clickText('.mapToolbar .mapControlGroup button', 'Recharge');
    await dom('history.pushState(null,"","/#history");dispatchEvent(new PopStateEvent("popstate"))');
    await until('!' + q('.mapExperience'));
    await dom('history.back()');
    await until(mapReady + ' && ' + q('.mapRainToolbar output'));
    assert.equal(await layerPressed(), 'Rainfall');
    assert((await current()).includes('28 Nov'), await current());
    assert.equal(await dom(rainButton('Daily') + '.getAttribute("aria-pressed")'), 'true');
    assert.equal(await dom(heading), kept);
    assert.equal(await dom('document.body.classList.contains("map-is-expanded")'), false);
  }
  for (const width of [1440, 390, 360]) await check('map: controls, rainfall, legend, export, fullscreen and reset at ' + width, () => mapFlow(width));
  await check('map: illustrative markers only; no monitoring station is plotted', async () => {
    await viewport(1440);
    await visit('/map', mapReady);
    assert.equal(await dom('document.querySelectorAll(".illustrativeStation").length'), 0);
    await dom('[...document.querySelectorAll(".atlasOverlays label")].find(l=>l.textContent.includes("Demo stations")).querySelector("input").click()');
    await until('document.querySelectorAll(".illustrativeStation").length > 0', 10);
    assert((await dom(q('.atlasLegend') + '.textContent')).includes('Illustrative station marker'));
    const names = snapshot.current_status.map(s => s.display_name);
    const mapText = await text('.mapExperience');
    assert.deepEqual(names.filter(n => n.includes('Bachupally') && mapText.includes(n)), []);
  });
  await check('map: weather failure shows no values and retry recovers', async () => {
    await viewport(390);
    weatherMode = 'fail';
    await visit('/map', mapReady);
    await until(q('.mapRainNotice') + '?.textContent.includes("Rainfall data unavailable") && ' + q('.rainPeriod') + '.innerText.includes("Rainfall unavailable")');
    assert.equal(await dom('document.querySelectorAll(".hybridRainPoint").length'), 0);
    assert(!/\d\s*mm/.test(await text('.wardDetails')), 'no rainfall amount');
    await visit('/');
    await until(q('[data-testid=hero-rain]') + '?.textContent.includes("unavailable")');
    await visit('/features');
    await until(q('[data-testid=features-rain]') + '?.dataset.state === "unavailable"');
    weatherMode = 'ok';
    await clickText('[data-testid=features-rain] button', 'Retry rainfall');
    await until(q('[data-testid=features-rain]') + '.dataset.state === "partial" && ' + q('[data-testid=features-rain]') + '.textContent.includes("Missing days are not zero rainfall")');
  });

  /* ---------- published groundwater (offline fallback after a failed public read) ---------- */
  const select = '.publishedHistory .stationDiscovery select';
  const stationsLoaded = q(select) + '?.options.length === 146';
  const bachupally = 'st_9635c3144c9d';
  await check('operational: failed public read falls back to the dated snapshot; history shows Bachupally measurements', async () => {
    await viewport(1440);
    await visit('/history', stationsLoaded);
    await until(q('[data-testid=publication-badge]') + '.dataset.status === "offline"');
    assert((await text('.publishedHistory')).includes('Historical example from 29 Nov 2026'));
    await setSelect(select, bachupally);
    const levels = snapshot.daily_levels.filter(d => d.station_id === bachupally).length;
    await until('document.querySelectorAll(".publishedHistory tbody tr").length === ' + Math.min(400, levels));
    assert((await dom(q('.publishedHistory tbody tr') + '.textContent')).includes('2026-11-2774.545'));
    await until(q('.publishedHistory .depthHistory svg'));
    await dom(q('.publishedHistory .depthHistory') + '.scrollIntoView({block:"center"})');
    await shot('history-chart-1440');
    await viewport(390);
    await dom(q('.publishedHistory .depthHistory') + '.scrollIntoView({block:"center"})');
    await shot('history-chart-390');
  });
  await check('operational: outlook unavailable and failed report card for Bachupally', async () => {
    await viewport(1440);
    await visit('/forecast', stationsLoaded);
    await setSelect(select, bachupally);
    await until(q('.publishedHistory') + '.innerText.includes("Outlook unavailable") && ' + q('.publishedHistory') + '.innerText.includes("100/100")');
    const body = await text('.publishedHistory');
    assert(body.includes('ratio 0.984') && body.includes('Rose 1.288 m') && !/probabilit(y|ies) of \d|\d+% chance/i.test(body));
    await visit('/report', stationsLoaded);
    await setSelect(select, bachupally);
    await until(q('.evaluationCard') + '?.innerText.includes("Evaluation · failed")');
    assert((await text('.evaluationCard')).includes('0.488 m'));
  });
  await check('operational: every Watch needs verification; conflict and unverified positions are not mapped', async () => {
    await viewport(1440);
    await visit('/forecast', stationsLoaded);
    const rows = snapshot.current_status;
    const watches = rows.filter(s => s.status === 'watch');
    assert(watches.length > 0);
    const seen = await dom(`(async()=>{const s=document.querySelector(${JSON.stringify(select)});const out={};
      for(const o of [...s.options]){s.value=o.value;s.dispatchEvent(new Event('change',{bubbles:true}));
        await new Promise(r=>setTimeout(r,0));await new Promise(r=>requestAnimationFrame(r));
        out[o.value]={status:document.querySelector('[data-testid=station-status]').textContent,
          note:document.querySelector('[data-testid=watch-verification]')?.textContent??'',
          position:document.querySelector('[data-testid=station-position] p').textContent};}return out})()`);
    for (const station of rows) {
      const shown = seen[station.station_id];
      assert(shown, station.station_id);
      if (station.status === 'watch') assert(shown.note.includes('needs verification') && shown.note.includes('not an alert'), station.display_name);
      else assert.equal(shown.note, '', station.display_name);
      if (shown.status.includes('Watch')) assert(shown.status.includes('needs verification'), shown.status);
      if (['conflict', 'unverified'].includes(station.coord_status)) assert(shown.position.includes('not mapped'), station.display_name);
      else if (station.coord_status === 'plausible') assert(shown.position.includes('not independently verified'), station.display_name);
      assert(!shown.position.includes('Independently confirmed'));
    }
    await click('.stationDiscovery summary');
    const listed = await dom('[...document.querySelectorAll(".stationRanked li > span")].map(e=>e.textContent).filter(t=>t.startsWith("Watch"))');
    assert(listed.length > 0 && listed.every(t => t.startsWith('Watch · needs verification')), listed.length + ' watches');
    await click('.stationFilters input[type=checkbox]');
    await until('document.querySelectorAll(".stationRanked li").length === 0 && document.body.innerText.includes("independently confirmed")', 10);
    await click('.stationFilters input[type=checkbox]');
    await setSelect(select, watches[0].station_id);
    await dom(q('[data-testid=station-status]') + '.scrollIntoView({block:"center"})');
    await shot('watch-station-1440');
    await viewport(390);
    await dom(q('[data-testid=station-status]') + '.scrollIntoView({block:"center"})');
    await shot('watch-station-390');
  });
  await check('operational: snapshot failure is explained and retry recovers', async () => {
    await viewport(1440);
    snapshotMode = 'fail';
    await visit('/history', 'document.body.innerText.includes("Historical snapshot unavailable")');
    assert.equal(await dom('document.querySelector(".publishedHistory")'), null);
    await until('document.body.innerText.includes("75.833")');
    snapshotMode = 'ok';
    await clickText('[data-testid=chart-state] button', 'Retry');
    await until(stationsLoaded);
  });

  /* ---------- local products ---------- */
  await check('borewell: validation, unit conversion, save, clear and delete', async () => {
    await viewport(390);
    await visit('/?tool=borewell#features');
    await dom('localStorage.clear()');
    await visit('/?tool=borewell#features', q('.borewellCheck input[name=pumpDepth]'));
    const value = name => dom(q('.borewellCheck input[name=' + name + ']') + '.value');
    const type = async (name, entry) => {
      await dom(q('.borewellCheck input[name=' + name + ']') + '.focus()');
      await call('Input.insertText', { text: entry });
    };
    await click('.borewellCheck button[type=submit]');
    await until('document.activeElement.name === "pumpDepth" && document.activeElement.getAttribute("aria-invalid") === "true"', 10);
    await type('pumpDepth', '30');
    await type('restingLevel', '12');
    // A resting level needs its measurement date.
    await click('.borewellCheck button[type=submit]');
    await until('document.activeElement.name === "restingDate" && localStorage.getItem("hydropulse:borewell-profile:v1") === null', 10);
    await dom('(()=>{const e=document.querySelector(".borewellCheck input[name=restingDate]");Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,"value").set.call(e,"2026-11-20");e.dispatchEvent(new Event("input",{bubbles:true}))})()');
    await setSelect('.borewellCheck select', 'ft');
    await until(q('.borewellCheck input[name=pumpDepth]') + '.value !== "30"', 10);
    assert(Math.abs(Number(await value('pumpDepth')) - 98.425) < .01);
    await setSelect('.borewellCheck select', 'm');
    assert(Math.abs(Number(await value('pumpDepth')) - 30) < .01);
    await click('.borewellCheck button[type=submit]');
    await until('document.body.innerText.includes("Borewell assessment unavailable") && localStorage.getItem("hydropulse:borewell-profile:v1")', 10);
    await clickText('.borewellCheck button', 'Clear form');
    assert.equal(await value('pumpDepth'), '');
    assert(await dom('Boolean(localStorage.getItem("hydropulse:borewell-profile:v1"))'));
    await clickText('.borewellCheck button', 'Delete my borewell data');
    await until('localStorage.getItem("hydropulse:borewell-profile:v1") === null', 10);
    assert((await text('.borewellCheck')).includes('deleted from this browser'));
  });
  await check('account, action planner and illustrative scenarios', async () => {
    await viewport(1440);
    await visit('/account');
    assert((await text('main')).includes('Phone verification and private account storage are awaiting activation'));
    assert(await dom(q('main input[type=tel]') + '.matches(":disabled")'));
    await visit('/features');
    await clickText('.borewellFoundation > details > summary', 'Action Planner');
    await until(q('.actionPlanner [role=status]') + '?.textContent.includes("No area action plan has been issued")');
    await visit('/forecast');
    assert.equal(await dom(q('.recharts-surface')), null);
    await click('.scenarioDemo summary');
    await until(q('.scenarioDemo .recharts-surface'), 100);
    assert(/illustrative|development fixture/i.test(await text('.scenarioDemo')));
  });

  /* ---------- motion preferences and layout stability ---------- */
  await check('motion: content is visible and pinned story works with motion allowed', async () => {
    await viewport(1440);
    await visit('/about');
    await until(q('[data-testid=problem-track]') + '?.dataset.pinned === "true"', 20);
    await pause(900);
    assert.deepEqual(await dom('[...document.querySelectorAll(".edProblemBeats h2")].filter(e=>Number(getComputedStyle(e.closest("li")).opacity)<.3).length'), 0);
    await viewport(390);
    await until(q('[data-testid=problem-track]') + '.dataset.pinned === "false"', 20);
  });
  await check('motion: reduced motion gives no particles, no pinning, stacked visible content, no playback', async () => {
    await viewport(1440, 900, true);
    await visit('/about');
    assert.equal(await dom(q('[data-testid=problem-track]') + '.dataset.pinned'), 'false');
    await mouse('mouseMoved', 200, 300);
    await mouse('mouseMoved', 420, 360);
    await pause(120);
    const state = await dom(`(()=>{const c=document.querySelector('.waterCursor');const data=c.getContext('2d').getImageData(0,0,c.width,c.height).data;let painted=0;for(let i=3;i<data.length;i+=4)if(data[i])painted++;
      return {painted,display:getComputedStyle(c).display,running:document.getAnimations().filter(a=>a.playState==='running'&&(a.effect?.getComputedTiming().duration??0)>50).length,
      hidden:[...document.querySelectorAll('main :is(h1,h2,p,li,figure)')].filter(e=>Number(getComputedStyle(e).opacity)<.99).length}})()`);
    assert.deepEqual(state, { painted: 0, display: 'none', running: 0, hidden: 0 });
    for (const route of ['/', '/workflow', '/impact', '/features']) {
      await visit(route);
      await pause(200);
      assert.equal(await dom('[...document.querySelectorAll("main :is(h1,h2,p,li,figure,dl,article)")].filter(e=>Number(getComputedStyle(e).opacity)<.99).length'), 0, route);
    }
    await visit('/impact');
    assert.equal(await dom(q('.edStats dt span') + '.textContent'), '145');
    await visit('/map', mapReady);
    await until(rainButton('Play rainfall timeline') + '?.disabled === true', 30);
  });
  await check('layout shift and chunk loading on home and map', async () => {
    const { identifier } = await call('Page.addScriptToEvaluateOnNewDocument', { source:
      "window.__shift=0;window.__sources=[];new PerformanceObserver(l=>{for(const e of l.getEntries())if(!e.hadRecentInput){window.__shift+=e.value;window.__sources.push(...(e.sources||[]).map(s=>String(s.node?.className||s.node?.nodeName)+' '+e.value.toFixed(3)))}}).observe({type:'layout-shift',buffered:true})" });
    try {
      for (const width of [1440, 390]) for (const [name, route] of [['home', '/'], ['map', '/map']]) {
        await viewport(width);
        requests = [];
        await visit(route, route === '/map' ? mapReady : undefined);
        await pause(3500);
        measurements[`layoutShift-${name}-${width}`] = Number((await dom('window.__shift')).toFixed(4));
        measurements[`layoutShiftSources-${name}-${width}`] = [...new Set(await dom('window.__sources'))].slice(0, 8);
        measurements[`loaded-${name}-${width}`] = [...new Set(requests.filter(u => u.startsWith(origin)).map(u => new URL(u).pathname))];
      }
    } finally { await call('Page.removeScriptToEvaluateOnNewDocument', { identifier }); }
    assert(!measurements['loaded-home-1440'].some(p => /MapExperience|ModulesSection|\.mp4/.test(p)), 'home loads only its own chunks');
    for (const [key_, value] of Object.entries(measurements)) if (/^layoutShift-/.test(key_)) assert(value < .1, key_ + ' = ' + value);
  });
  await call('Page.removeScriptToEvaluateOnNewDocument', { identifier: liveSeed.identifier });

  /* ---------- Demo Mode ---------- */
  const demoOn = async (route, ready) => {
    await visit('/about');
    await dom('localStorage.setItem("hydropulse:data-mode","demo")');
    await visit(route, ready);
  };
  const emptyText = /unavailable|insufficient data|no results|coming soon|not yet available|awaiting activation|not assessed|no .{0,30}(stored|issued|published|recorded)|no saved areas|will appear when/i;
  await check('demo: default mode, every page populated, no empty states, no external reads or writes', async () => {
    await viewport(1440);
    await visit('/about');
    await dom('localStorage.clear()');
    requests = [];
    const found = [];
    for (const route of routes) {
      await visit(route, route === '/map' ? mapReady : undefined);
      assert.equal(await dom(q('.modeSwitch button[aria-pressed=true]') + '.textContent'), 'Demo mode', route);
      if (['/forecast', '/history', '/report'].includes(route)) await until(q('.publishedHistory h2'));
      await pause(900);
      const shown = await dom(q('main') + '.innerText');
      const hit = shown.match(emptyText);
      if (hit) found.push(route + ': ' + shown.slice(Math.max(0, hit.index - 60), hit.index + 80).replace(/\s+/g, ' '));
      assert((await dom('document.documentElement.scrollWidth-document.documentElement.clientWidth')) <= 1, route);
      await shot('demo' + (route === '/' ? '-home' : route.replace('/', '-')) + '-1440');
    }
    assert.deepEqual(found, []);
    assert.deepEqual(requests.filter(u => u.includes(publicHost)), [], 'no database request in Demo Mode');
  });
  await check('demo: forecast, rainfall scenarios, history, report and station comparison', async () => {
    await viewport(1440);
    await demoOn('/forecast');
    await until(q('[data-testid=demo-outlook] .demoAhead'));
    const typical = await text('.demoHeadline');
    await dom('document.querySelector(".demoOutlook").scrollIntoView()');
    await shot('demo-forecast-chart');
    await clickText('.demoControls button', '12 months');
    await clickText('.demoControls button', 'Dry season');
    await until(q('.demoHeadline') + '.innerText !== ' + JSON.stringify(typical));
    await visit('/history');
    await until('document.querySelectorAll(".depthHistory .chartMarker").length > 300');
    await visit('/report');
    await until(q('.demoBars meter'));
    assert((await text('.publishedHistory')).includes('not validated research results'));
    await dom('document.querySelector(".stationDiscovery details").open = true');
    await dom('[...document.querySelectorAll(".stationRanked input")].slice(0,2).forEach(box=>box.click())');
    await until('document.querySelectorAll(".stationComparison article").length === 2');
    assert(!(await text('.stationComparison')).match(/unavailable/i));
    await dom('document.querySelector(".actualRecords").open = true');
    await until(q('.actualRecords') + '.innerText.includes("Forecast release gate failed")');
  });
  await check('demo: map layers, exploitation, markers and ward rainfall are populated', async () => {
    for (const width of [1440, 390]) {
      await viewport(width);
      await demoOn('/map', mapReady);
      await until('document.querySelectorAll(".illustrativeStation").length >= 11 && document.querySelectorAll(".illustrativeWell").length >= 5');
      assert(!(await text('.wardDetails')).match(emptyText));
      await clickText('.mapControlGroup button', 'Exploitation');
      await until(q('.wardDetails') + '.innerText.includes("Stage of extraction")');
      await shot('demo-exploitation-' + width);
    }
  });
  await check('demo: simulated sign-in, saved areas, notifications, borewell samples, planner and assistant', async () => {
    await viewport(1440);
    await demoOn('/account');
    await until(q('.demoHistoryList li'));
    await clickText('.record button', 'Sign out');
    await until(q('input[type=tel]'));
    const type = async (selector, value) => { await dom(q(selector) + '.focus()'); await call('Input.insertText', { text: value }); };
    await type('input[type=tel]', '9876543210');
    await clickText('.record button', 'Send code');
    await until(q('input[autocomplete=one-time-code]'));
    await type('input[autocomplete=one-time-code]', '123456');
    await clickText('.record button', 'Verify code');
    await until(q('.demoHistoryList li'));
    await shot('demo-account-signed-in');
    await visit('/?tool=borewell#features');
    await until(q('.demoRisk') + '?.textContent === "High"');
    await clickText('.demoSamples button', 'Normal · Rajendra Nagar home');
    await until(q('.demoRisk') + '.textContent === "Low"');
    await visit('/?tool=planner#features');
    await until('document.querySelectorAll(".actionPlanner ol li").length >= 3');
    await click('#assistant-toggle');
    await type('.chatInput input', 'How is Kapra');
    await key('Enter', 13);
    await until(q('.chatMessages') + '.textContent.includes("Demo answer for Kapra")');
  });
  await check('demo: switching to Live restores genuine behaviour and the choice persists', async () => {
    await viewport(1440);
    await demoOn('/forecast');
    await click('.modeSwitch button:last-child');
    await until('!' + q('[data-testid=demo-outlook]') + ' && ' + q('[data-testid=publication-badge]'));
    await until(q('main') + '.innerText.includes("Outlook unavailable")', 150);
    await visit('/account');
    assert((await text('main')).includes('awaiting activation'));
    await call('Page.reload'); await pause(500);
    await until(q('.modeSwitch button[aria-pressed=true]') + '?.textContent === "Live mode"');
    await click('.modeSwitch button:first-child');
    await until(q('.demoHistoryList'));
  });
  await check('demo: tabs and mode switch fit the bar at every width', async () => {
    for (const width of [1920, 1440, 1280, 1241, 1024, 768, 390, 360]) {
      await viewport(width);
      for (const mode of ['demo', 'live']) {
        await visit('/about');
        await dom('localStorage.setItem("hydropulse:data-mode","' + mode + '")');
        await visit('/about');
        const outside = await dom(`(()=>{const bar=document.querySelector('.hybrid-header-inner').getBoundingClientRect();
          return [...document.querySelectorAll('.hybrid-header-inner :is(a,button)')].filter(e=>e.getClientRects().length).filter(e=>{const r=e.getBoundingClientRect();return r.left<bar.left-1||r.right>bar.right+1||r.bottom>bar.bottom+1||r.right>innerWidth}).map(e=>e.textContent)})()`);
        assert.deepEqual(outside, [], width + ' ' + mode);
        if (mode === 'demo' && width <= 390) await shot('demo-nav-' + width);
      }
    }
    await dom('localStorage.setItem("hydropulse:data-mode","live")');
  });
  assert(!blockedExternal.size || [...blockedExternal].every(host => host === publicHost || /fonts\.(googleapis|gstatic)\.com/.test(host)),
    'unexpected external hosts: ' + [...blockedExternal]);
} finally {
  const failed = results.filter(r => !r.passed);
  console.log(`\n${results.length - failed.length} passed, ${failed.length} failed`);
  if (process.env.HYBRID_RESULTS) await writeFile(process.env.HYBRID_RESULTS,
    JSON.stringify({ results, measurements, blockedExternal: [...blockedExternal] }, null, 1));
  ws?.close(); chrome.kill();
  await new Promise(resolve => server.httpServer.close(resolve));
  await pause(600);
  await rm(work, { recursive: true, force: true }).catch(() => {});
  if (failed.length || !results.length) process.exitCode = 1;
}
