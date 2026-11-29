import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import { existsSync } from 'node:fs';
import { mkdtemp, readFile, realpath, rm } from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import { setTimeout as pause } from 'node:timers/promises';
import { createServer, loadEnv } from 'vite';
import { parsePublication } from './src/data/offlinePublication.ts';

const [projectRef, envDirectory, publicationFile] = process.argv.slice(2);
assert.match(projectRef ?? '', /^[a-z0-9]{20}$/, 'Pass the expected Supabase project reference');
assert(envDirectory, 'Pass the folder containing the ignored frontend environment file');
const env = loadEnv('production', path.resolve(envDirectory), 'VITE_SUPABASE_');
const expected = 'https://' + projectRef + '.supabase.co';
assert.equal(env.VITE_SUPABASE_URL?.replace(/\/$/, '') === expected, true, 'Configured project differs from the expected target');
const key = env.VITE_SUPABASE_PUBLISHABLE_KEY ?? '';
if (!/^sb_publishable_[A-Za-z0-9_-]+$/.test(key)) {
  const pieces = key.split('.');
  let role;
  try { role = JSON.parse(Buffer.from(pieces[1] ?? '', 'base64url').toString()).role; } catch {}
  assert(role === 'anon' && pieces.length === 3, 'A Supabase publishable key or legacy anon key is required');
}

const snapshotText = publicationFile ? await readFile(publicationFile,'utf8') : null;
const snapshot = snapshotText ? parsePublication(JSON.parse(snapshotText)) : null;
const stationId = 'st_9635c3144c9d';
const referenceStation = snapshot?.collections.v_current_status.find(row=>row.station_id===stationId);
const referenceDay = snapshot?.collections.daily_levels.filter(row=>row.station_id===stationId)
  .sort((a,b)=>String(b.day).localeCompare(String(a.day)))[0];

async function readPublicView(view, fields, filter={}) {
  const url = new URL('/rest/v1/'+view, expected);
  url.search = new URLSearchParams({select:fields,...filter}).toString();
  const response = await fetch(url,{headers:{apikey:key},signal:AbortSignal.timeout(12000)});
  assert.equal(response.status,200,'Public GET '+view+' should succeed');
  return await response.json();
}

if (snapshot) {
  assert(referenceStation && referenceDay,'Expected snapshot lacks Bachupally reference');
  const [stations,latestDay,sources,cards] = await Promise.all([
    readPublicView('v_current_status','publication_id,station_id,status,observed_evidence,coord_status,display_latitude,display_longitude,outlook_available',{order:'station_id'}),
    readPublicView('daily_levels','day,median_depth_m,n_readings,n_flagged',{station_id:'eq.'+stationId,order:'day.desc',limit:'1'}),
    readPublicView('v_public_snapshots','resource_id,md5'),
    readPublicView('v_report_card','publication_id,station_id,outcome',{station_id:'eq.'+stationId}),
  ]);
  assert(stations.every(s=>String(s.publication_id)===snapshot.publicationId),'Live dataset differs from the supplied publication');
  assert.deepEqual(stations.map(s=>s.station_id).sort(),snapshot.collections.v_current_status.map(s=>s.station_id).sort(),
    'Live pilot areas differ from the supplied publication');
  const statusKeys = ['status','observed_evidence','coord_status','display_latitude','display_longitude','outlook_available'];
  const referenceById = new Map(snapshot.collections.v_current_status.map(row=>[row.station_id,row]));
  for (const station of stations) {
    const row = referenceById.get(station.station_id);
    for (const field of statusKeys) assert.equal(station[field],row[field],station.station_id+' '+field);
  }
  for (const field of ['day','median_depth_m','n_readings','n_flagged']) assert.equal(latestDay[0]?.[field],referenceDay[field],field);
  assert(snapshot.snapshots.every(s=>sources.some(live=>live.resource_id===s.resource_id && live.md5===s.md5)), 'Snapshot provenance mismatch');
  assert.deepEqual(cards.map(row=>row.outcome),snapshot.collections.v_report_card.filter(row=>row.station_id===stationId).map(row=>row.outcome));
  console.log('Public API matches publication '+snapshot.publicationId+' · '+stations.length+' pilots · Bachupally '+referenceDay.day+' '+referenceDay.median_depth_m+' m');
}

const browser = [process.env.CHROME_BIN, 'C:/Program Files/Google/Chrome/Application/chrome.exe',
  'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe', '/usr/bin/chromium', '/usr/bin/google-chrome']
  .find(file => file && existsSync(file));
assert(browser, 'Set CHROME_BIN to a Chromium executable');
const tempRoot = await realpath(os.tmpdir());
const profile = await mkdtemp(path.join(tempRoot, 'hydropulse-public-smoke-'));
const server = await createServer({
  configFile: false,
  envDir: false,
  logLevel: 'silent',
  define: {
    'import.meta.env.VITE_SUPABASE_URL': JSON.stringify(expected),
    'import.meta.env.VITE_SUPABASE_PUBLISHABLE_KEY': JSON.stringify(key),
    'import.meta.env.VITE_HAS_OFFLINE_PUBLICATION': JSON.stringify(String(Boolean(snapshot))),
  },
  plugins: snapshotText ? [{name:'verified-publication-snapshot',configureServer(vite) {
    vite.middlewares.use('/demo/snapshot.json',(_req,res)=>{
      res.setHeader('Content-Type','application/json');
      res.end(snapshotText);
    });
  }}] : [],
  server: { host: '127.0.0.1', port: 0 },
  esbuild: { jsx: 'automatic' },
});
let chrome;
let ws;
try {
  await server.listen();
  const origin = 'http://127.0.0.1:' + server.httpServer.address().port;
  chrome = spawn(browser, ['--headless=new','--disable-sync','--disable-background-networking',
    '--remote-debugging-port=0','--user-data-dir='+profile,'about:blank'], {windowsHide:true,stdio:'ignore'});
  const portFile = path.join(profile, 'DevToolsActivePort');
  for (let i = 0; i < 120 && !existsSync(portFile); i++) await pause(100);
  const debugPort = (await readFile(portFile, 'utf8')).split(/\r?\n/)[0];
  const tabs = await fetch('http://127.0.0.1:'+debugPort+'/json/list').then(res=>res.json());
  ws = new WebSocket(tabs.find(tab=>tab.type==='page').webSocketDebuggerUrl);
  await new Promise((resolve,reject)=>{
    ws.onopen = resolve;
    ws.onerror = reject;
  });
  let sequence = 0;
  const pending = new Map();
  const responses = [];
  const requests = new Map();
  ws.onmessage = ({data})=>{
    const packet = JSON.parse(data);
    const callback = pending.get(packet.id);
    if (callback) {
      pending.delete(packet.id);
      if (packet.error) callback.reject(new Error('Chromium command failed'));
      else callback.resolve(packet.result);
    }
    if (packet.method==='Network.requestWillBeSent') {
      requests.set(packet.params.requestId,packet.params.request.method);
    }
    if (packet.method==='Network.responseReceived') {
      const { url,status } = packet.params.response;
      if (requests.get(packet.params.requestId)==='GET' && url.startsWith(expected+'/rest/v1/v_current_status?')) responses.push(status);
    }
  };
  function call(method,params={}) {
    const id = ++sequence;
    return new Promise((resolve,reject)=>{
      pending.set(id,{resolve,reject});
      ws.send(JSON.stringify({id,method,params}));
    });
  }
  await call('Network.enable');
  async function dom(expression) {
    const { result } = await call('Runtime.evaluate',{expression,returnByValue:true});
    return result?.value;
  }
  async function check(expression,label) {
    for (let i=0; i<180; i++) {
      if (await dom(expression)) return;
      await pause(100);
    }
    throw new Error(label);
  }
  const navigate = route=>call('Page.navigate',{url:origin+route});
  async function chooseStation() {
    await check('document.querySelector(".stationDiscovery select")','Station directory unavailable');
    await dom('(()=>{const input=document.querySelector(".stationDiscovery select");input.value='+JSON.stringify(stationId)+';input.dispatchEvent(new Event("change",{bubbles:true}));})()');
  }
  if (snapshot && referenceDay && referenceStation) {
    const value = referenceDay.day + Number(referenceDay.median_depth_m).toFixed(3);
    for (const route of ['/history','/forecast','/report']) {
      await navigate(route);
      await chooseStation();
      if (route==='/history') {
        await check('document.querySelector(".publishedHistory tbody tr")?.textContent.includes('+JSON.stringify(value)+')','Published history depth mismatch');
        await dom('(()=>{const input=document.querySelector(".publishedHistory label:has(select) select option[value=\\"30\\"]").parentElement;input.value="30";input.dispatchEvent(new Event("change",{bubbles:true}));})()');
        await check('document.querySelectorAll(".publishedHistory tbody tr").length <= 30','History range did not filter measurements');
      }
      if (route==='/forecast') {
        await check('document.querySelector(".publishedHistory [aria-label^=Observed]")?.textContent.includes("Outlook unavailable")','Outlook unavailability not displayed');
        await check('document.querySelector(".publishedHistory [aria-label^=Observed]")?.textContent.includes('+JSON.stringify(String(referenceStation.observed_evidence)+'/100')+')','Observed evidence missing');
        await dom('document.querySelector(".stationDiscovery summary").click();document.querySelector(".stationDiscovery input[type=search]").focus()');
        await call('Input.insertText',{text:String(referenceStation.display_name)});
        await check('document.querySelector(".stationRanked li button")?.textContent.includes('+JSON.stringify(String(referenceStation.display_name))+')','Station search did not match publication');
        await dom('document.querySelector(".stationRanked li input").click()');
        await check('document.querySelector(".stationComparison")?.innerText.includes('+JSON.stringify(String(referenceStation.display_name))+')','Station comparison is unavailable');
        await dom('[...document.querySelectorAll(".publishedHistory summary")].find(s=>s.textContent.includes("Data sources")).click()');
        await check('document.querySelector("[aria-label=\\"Source provenance\\"]")?.textContent.includes('+JSON.stringify(String(snapshot.snapshots[0].md5))+')','Source provenance not displayed');
      }
      if (route==='/report') {
        await check('document.querySelector(".publishedHistory")?.textContent.includes("Evaluation · failed")','Failed evaluation not displayed');
      }
      console.log(route+' · published record rendered');
    }
    await call('Network.setBlockedURLs',{urls:[expected+'/rest/v1/*']});
    await navigate('/history');
    await check('document.querySelector(".publishedHistory")?.innerText.includes("Historical example from")','Historical fallback did not display');
    await chooseStation();
    await check('document.querySelector(".publishedHistory tbody tr")?.textContent.includes('+JSON.stringify(value)+')','Offline history depth mismatch');
    console.log('/history · actual offline export rendered after blocking the Data API');
  } else {
  for (const [route, historic] of [['/history','75.833'],['/forecast','Outlook unavailable'],['/report','Forecast release gate failed']]) {
    const previousCount = responses.length;
    await call('Page.navigate',{url:origin+route});
    const check = '({empty:document.querySelector(".publishedHistory")?.innerText.includes("No groundwater publication is available yet."),historical:document.body?.innerText.includes('+JSON.stringify(historic)+')})';
    let state;
    for (let i = 0; i < 180; i++) {
      const { result } = await call('Runtime.evaluate',{expression:check,returnByValue:true});
      state = result?.value;
      if (state?.empty && state?.historical && responses.length>previousCount) break;
      await pause(100);
    }
    const reads = responses.slice(previousCount);
    assert(reads.length && reads.every(status=>status===200), route+' should read the real public Data API (HTTP '+reads.join(', ')+')');
    assert(state?.empty && state?.historical, route+' should show the empty publication and historical content');
    console.log(route+' · live Supabase HTTP 200, empty publication and historical content');
  }
  }
} finally {
  ws?.close();
  chrome?.kill();
  await server.close();
  if (path.dirname(profile)===tempRoot && path.basename(profile).startsWith('hydropulse-public-smoke-')) {
    await rm(profile,{recursive:true,force:true,maxRetries:10,retryDelay:150}).catch(()=>{});
  }
}
