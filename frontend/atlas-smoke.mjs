import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import { existsSync } from 'node:fs';
import { mkdir, mkdtemp, readFile, writeFile } from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import { setTimeout as pause } from 'node:timers/promises';
import { createServer, preview } from 'vite';

const executable = [process.env.CHROME_BIN, 'C:/Program Files/Google/Chrome/Application/chrome.exe',
  'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe', '/usr/bin/chromium', '/usr/bin/google-chrome']
  .find(file => file && existsSync(file));
assert(executable, 'Set CHROME_BIN to a local Chromium executable.');
const results = await mkdtemp(path.join(os.tmpdir(), 'hydropulse-atlas-'));
const profile = path.join(results, 'profile');
await mkdir(profile);
const databasePort = process.env.HYDROPULSE_TEST_REST_PORT;
if (databasePort && !/^\d{1,5}$/.test(databasePort)) throw Error('Invalid local test port');
let simulateEmptyPublication = false;
const server = databasePort ? await createServer({
  configFile:false,envDir:false,define:{
    'import.meta.env.VITE_HAS_OFFLINE_PUBLICATION':JSON.stringify('true'),
    'import.meta.env.VITE_SUPABASE_URL':'window.location.origin',
    'import.meta.env.VITE_SUPABASE_PUBLISHABLE_KEY':JSON.stringify('disposable-test')
  },plugins:[{name:'disposable-snapshot',configureServer(vite) {
    vite.middlewares.use('/rest/v1',(_req,res,next)=>{
      if (!simulateEmptyPublication) { next(); return; }
      res.setHeader('Content-Type','application/json');
      res.end('[]');
    });
    vite.middlewares.use('/demo/snapshot.json',async (_req,res)=>{
      res.setHeader('Content-Type','application/json');
      res.end(await readFile(process.env.HYDROPULSE_TEST_SNAPSHOT));
    });
  }}],server:{host:'127.0.0.1',port:0,proxy:{
    '/rest/v1':{target:'http://127.0.0.1:'+databasePort,rewrite:url=>url.replace(/^\/rest\/v1/,'')}
  }},esbuild:{jsx:'automatic'}
}) : await preview({ preview: {host:'127.0.0.1', port:0} });
if (databasePort) await server.listen();
const origin = 'http://127.0.0.1:' + server.httpServer.address().port;
const chrome = spawn(executable, ['--headless=new','--disable-sync','--disable-background-networking','--remote-debugging-port=0','--user-data-dir='+profile,'about:blank'], {windowsHide:true,stdio:'ignore'});
let ws;
try {
  const portFile = path.join(profile, 'DevToolsActivePort');
  for (let i=0; i<120 && !existsSync(portFile); i++) await pause(100);
  const debug = 'http://127.0.0.1:' + (await readFile(portFile,'utf8')).split(/\r?\n/)[0];
  const target = (await fetch(debug+'/json/list').then(r=>r.json())).find(t=>t.type==='page');
  ws = new WebSocket(target.webSocketDebuggerUrl);
  await new Promise((resolve,reject)=>{ws.onopen=resolve; ws.onerror=reject;});
  let seq = 0;
  const pending = new Map();
  function call(method,params={}) {
    const id=++seq;
    return new Promise((resolve,reject)=>{
      pending.set(id,{resolve,reject}); ws.send(JSON.stringify({id,method,params}));
    });
  }
  let wetResponse = false;
  let observingLive = false;
  let archiveMode = 'serve';
  let resumeArchive;
  const archivePath = /\/assets\/retrospective-[^/]+\.json$/;
  const hosts = new Map();
  const failures = new Set();
  const faults=[];
  const responses=[];
  ws.onmessage=({data})=>{
    const {id,method,params:p,result,error}=JSON.parse(data);
    if (id) {const task=pending.get(id); if(task){pending.delete(id); error ? task.reject(Error(error.message)) : task.resolve(result);} return;}
    if(method==='Runtime.exceptionThrown') faults.push(p.exceptionDetails.exception?.description || p.exceptionDetails.text);
    if(method==='Runtime.consoleAPICalled' && p.type==='error') faults.push(p.args.map(v=>v.value??v.description).join(' '));
    if (observingLive && method === 'Network.requestWillBeSent') {
      hosts.set(p.requestId, new URL(p.request.url).hostname);
    }
    if (observingLive && method === 'Network.loadingFailed') {
      failures.add([hosts.get(p.requestId), p.errorText, p.blockedReason, p.corsErrorStatus?.corsError].filter(Boolean).join(' '));
    }
    if(method==='Network.responseReceived') responses.push([p.response.url,p.response.status]);
    if(method==='Fetch.requestPaused'){
      if (archivePath.test(new URL(p.request.url).pathname)) {
        const requestId = p.requestId;
        if (archiveMode === 'hold') resumeArchive = () => call('Fetch.continueRequest',{requestId});
        else if (archiveMode === 'offline') void call('Fetch.failRequest',{requestId,errorReason:'InternetDisconnected'});
        else if (archiveMode === 'invalid') void call('Fetch.fulfillRequest',{requestId,responseCode:200,body:Buffer.from('{}').toString('base64')});
        else void call('Fetch.continueRequest',{requestId});
        return;
      }
      if(!wetResponse || !p.request.url.includes('api.open-meteo.com')) {
        void call('Fetch.failRequest',{requestId:p.requestId,errorReason:'InternetDisconnected'}); return;
      }
      const dates=Array.from({length:46},(_,i)=>new Date(Date.UTC(2026,9,i+1)).toISOString().slice(0,10));
      const payload={latitude:17.4,longitude:78.5,daily_units:{precipitation_sum:'mm'},daily:{
        time:dates,precipitation_sum:dates.map((_,i)=>i===1?null:i%12),temperature_2m_max:dates.map(()=>28)}};
      void call('Fetch.fulfillRequest',{requestId:p.requestId,responseCode:200,responseHeaders:[
        {name:'Content-Type',value:'application/json'}, {name:'Access-Control-Allow-Origin',value:'*'}
      ],body:Buffer.from(JSON.stringify(payload)).toString('base64')});
    }
  };
  async function dom(expression) {
    const r=await call('Runtime.evaluate',{expression,awaitPromise:true,returnByValue:true});
    if(r.exceptionDetails) throw Error(r.exceptionDetails.exception?.description || r.exceptionDetails.text);
    return r.result.value;
  }
  async function check(expression) {
    for(let i=0;i<70;i++){if(await dom('Boolean('+expression+')')) return;await pause(100);}
    throw Error('Browser assertion: '+expression+' at '+await dom('location.pathname'));
  }
  const click = selector => dom('document.querySelector('+JSON.stringify(selector)+').click()');
  const nav = route => call('Page.navigate',{url:origin+route});
  await call('Page.enable');await call('Runtime.enable');await call('Network.enable');
  // The startup film plays once per session on the home view. These checks cover the page itself.
  await call('Page.addScriptToEvaluateOnNewDocument',{source:"try{sessionStorage.setItem('hydropulse:intro-seen','yes');localStorage.setItem('hydropulse:data-mode','live')}catch{}"});
  await call('Fetch.enable',{patterns:[{urlPattern:'https://*'},{urlPattern:'*/assets/retrospective-*.json'}]});
  if (databasePort) {
    simulateEmptyPublication=true;
    await nav('/history');
    await check('document.body.innerText.includes("No groundwater publication is available yet") && document.body.innerText.includes("75.833")');
    simulateEmptyPublication=false;
    await nav('/history');
    await check('document.querySelector(".publishedHistory select")?.options.length === 146');
    await dom('(()=>{const el=document.querySelector(".publishedHistory select");el.value="st_9635c3144c9d";el.dispatchEvent(new Event("change",{bubbles:true}));})()');
    await check('document.querySelector(".publishedHistory tbody tr")?.textContent.includes("2026-11-2774.545")');
    await check('document.querySelectorAll(".publishedHistory tbody tr").length === 400');
    await dom('(()=>{const el=[...document.querySelectorAll(".publishedHistory select")].find(select=>[...select.options].some(opt=>opt.value==="30"));el.value="30";el.dispatchEvent(new Event("change",{bubbles:true}));})()');
    await check('document.querySelectorAll(".publishedHistory tbody tr").length > 0 && document.querySelectorAll(".publishedHistory tbody tr").length <= 30 && document.querySelector(".publishedHistory tbody tr")?.textContent.includes("74.545")');

    for (const [route, expected] of [['/report','Evaluation · failed'],['/forecast','Outlook unavailable']]) {
      await nav(route);
      await check('document.querySelector(".publishedHistory select")?.options.length === 146');
      await dom('(()=>{const el=document.querySelector(".publishedHistory select");el.value="st_9635c3144c9d";el.dispatchEvent(new Event("change",{bubbles:true}));})()');
      await check('document.querySelector(".publishedHistory").innerText.includes('+JSON.stringify(expected)+')');
      if (route === '/forecast') await check('document.querySelector(".publishedHistory")?.innerText.includes("100/100")');

    }
    await click('.stationDiscovery summary');
    await dom('document.querySelector(".stationDiscovery input[type=search]").focus()');
    await call('Input.insertText',{text:'Bachupally'});
    await check('document.querySelector(".stationRanked li button")?.textContent==="Bachupally"');
    await click('.stationRanked li input');
    await check('document.querySelector(".stationComparison").innerText.includes("Bachupally")');
    await click('.stationFilters input[type=checkbox]');
    await check('document.querySelectorAll(".stationRanked li").length===0');
    await call('Network.setBlockedURLs',{urls:['*/rest/v1/*']});
    await nav('/history');
    await check('document.querySelector(".publishedHistory")?.innerText.includes("Historical example from")');
    await dom('(()=>{const el=document.querySelector(".publishedHistory select");el.value="st_9635c3144c9d";el.dispatchEvent(new Event("change",{bubbles:true}));})()');
    await check('document.querySelector(".publishedHistory tbody tr")?.textContent.includes("2026-11-2774.545")');
    assert.deepEqual(faults,[]);
    console.log('Historical offline-1 fallback passed with PostgREST unreachable.');
    console.log('Local Chromium → PostgREST → PostgreSQL: 146 pilot stations; 400 Bachupally daily rows; latest 74.545 m.');
  } else {
  for(const width of [1440,768,360]){
    const height=width===360?800:900;
    await call('Emulation.setDeviceMetricsOverride',{width,height,screenWidth:width,screenHeight:height,deviceScaleFactor:1,mobile:width===360});
    await call('Emulation.setTouchEmulationEnabled',{enabled:width===360});
    await call('Emulation.setEmulatedMedia',{features:[{name:'prefers-reduced-motion',value:width===360?'reduce':'no-preference'}]});
    for(const route of ['/','/about','/workflow','/features','/map','/forecast','/history','/report','/impact','/account']){
      await nav(route);
      await check('location.pathname === '+JSON.stringify(route)+' && document.querySelector("main h1") && document.querySelector(".atlasHeader")');
      if(route==='/map') await check('document.querySelectorAll(".leaflet-overlay-pane path").length > 140');
      await pause(420);
      const size = await dom('({content:document.documentElement.scrollWidth, viewport:document.documentElement.clientWidth})');
      assert(size.content <= size.viewport+1,route+' overflow '+JSON.stringify(size)+' at '+width);
      if(width!==768){
        const shot=await call('Page.captureScreenshot',{format:'png'});
        await writeFile(path.join(results,width+'-'+(route.slice(1)||'home')+'.png'),Buffer.from(shot.data,'base64'));
      }
      if(route==='/workflow'){
        await click('.workflowRail button:last-child');await check('document.querySelector(".workPanel h2").textContent.includes("residents")');
      }
      if(route==='/report') await check('document.body.innerText.includes("0.984") && document.body.innerText.includes("0.95")');
    }
    console.log('Routes and layout passed at '+width+'px');
  }
  await nav('/map');await check('document.querySelectorAll(".leaflet-overlay-pane path").length>140');
  await click('.wardShortcuts button:not(.selected)');
  const ward=await dom('document.querySelector(".wardDetailHeading h3").textContent');
  await click('.expandMapButton');await check('document.querySelector(".mapExpanded")');
  await click('.atlasLegend summary');await check('document.querySelector(".atlasLegend").open');
  await click('.atlasOverlays input');await check('!document.querySelector(".atlasOverlays input").checked');
  await call('Input.dispatchKeyEvent',{type:'keyDown',key:'Escape',code:'Escape',windowsVirtualKeyCode:27});
  await check('!document.querySelector(".mapExpanded")');
  await dom('[...document.querySelectorAll(".mapControlGroup button")].find(b=>b.textContent==="Rainfall").click()');
  await check('document.querySelector(".rainPeriod").innerText.includes("Rainfall unavailable")');
  await click('#atlas-nav a[href="/#forecast"]');await check('location.hash==="#forecast" && document.querySelector(".scenarioDemo")');
  await click('.scenarioDemo summary');await check('document.querySelector(".scenarioDemo").open && document.querySelector(".recharts-surface")');
  await dom('history.back()');await check('location.pathname==="/map" && !document.querySelector(".mapSection").parentNode.hidden');
  assert.equal(await dom('document.querySelector(".wardDetailHeading h3").textContent'),ward);
  await dom('history.forward()');await check('location.hash==="#forecast" && document.querySelector(".scenarioDemo")');
  wetResponse=true;await nav('/map');await check('document.querySelectorAll(".leaflet-overlay-pane path").length>140');
  await dom('[...document.querySelectorAll(".mapControlGroup button")].find(b=>b.textContent==="Rainfall").click()');
  await check('document.querySelector(".rainPeriod select")');
  for(const [index,color] of [[0,'#c4402f'],[1,'#89908c'],[11,'#157a46']]){
    await dom('(()=>{const s=document.querySelector(".rainPeriod select");s.selectedIndex='+index+';s.dispatchEvent(new Event("change",{bubbles:true}));})()');
    await check('document.querySelector(".leaflet-overlay-pane path[fill=\''+color+'\']")');
  }
  assert(responses.some(([url,code])=>url.endsWith('/data/hyderabad-wards.geojson') && code===200));
  assert.deepEqual(faults,[]);
  console.log('Fullscreen, overlays, legend, history navigation, fixture chart, missing rainfall and injected grid samples passed. No application exceptions or console errors.');
  await call('Network.setCacheDisabled', {cacheDisabled:true});
  archiveMode='hold';
  await nav('/history');
  await check('document.body.innerText.includes("Loading historical station report")');
  for (let i=0; i<100 && !resumeArchive; i++) await pause(20);
  assert(resumeArchive);
  await resumeArchive();
  await check('document.body.innerText.includes("75.833")');
  await check('document.querySelectorAll(".depthHistory circle").length === 2 && document.body.innerText.includes("rose 1.288 m")');
  await check('document.querySelector(".record time").dateTime === "2026-11-13"');
  archiveMode='offline';
  await nav('/history');
  await check('document.body.innerText.includes("Offline copy of historical report")');
  await click('.record details summary');
  await dom('document.querySelector(".record input").focus()');
  await call('Input.insertText',{text:'unknown'});
  await check('document.body.innerText.includes("No matching stations")');
  await dom('document.querySelector(".record input").select()');
  await call('Input.insertText',{text:'bachu'});
  await check('document.querySelector(".record ol button")');
  await call('Input.dispatchKeyEvent',{type:'keyDown',key:'Tab',windowsVirtualKeyCode:9});
  await check('document.activeElement === document.querySelector(".record input[type=checkbox]")');
  await call('Input.dispatchKeyEvent',{type:'keyDown',key:'Tab',windowsVirtualKeyCode:9});
  await check('document.activeElement === document.querySelector(".record ol button")');
  await click('.record input[type=checkbox]');
  await check('document.body.innerText.includes("No verified stations match this search.")');
  archiveMode='invalid';
  await nav('/forecast');
  await check('document.querySelector("[role=alert] button")');
  archiveMode='serve';
  await click('[role=alert] button');
  await check('document.body.innerText.includes("Outlook unavailable")');
  assert.deepEqual(faults,[]);
  console.log('Report loading, invalid payload, retry, offline cache and keyboard search passed.');
  if (process.argv.includes('--live')) {
    await call('Fetch.disable');
    await call('Network.setCacheDisabled', {cacheDisabled:true});
    observingLive = true;
    await nav('/map');
    await check('document.querySelectorAll(".leaflet-overlay-pane path").length > 140');
    await dom('[...document.querySelectorAll(".mapControlGroup button")].find(b => b.textContent === "Rainfall").click()');
    for (let i = 0; i < 100 && !await dom('document.querySelector(".rainPeriod select") !== null'); i++) await pause(100);
    for (let i = 0; i < 150 && !await dom('[...document.querySelectorAll(".leaflet-tile")].some(t=>t.naturalWidth>0)'); i++) await pause(100);
    console.log('Live browser observations', await dom('({dates:document.querySelector(".rainPeriod select")?.length ?? 0, period:document.querySelector(".rainPeriod")?.innerText.slice(0,140),tiles:[...document.querySelectorAll(".leaflet-tile")].filter(t=>t.naturalWidth>0).length})'));
    console.log('Live network errors', [...failures]);
    console.log('Live provider HTTP statuses', [...new Set(responses.filter(([u])=>/open-meteo|openstreetmap/.test(u)).map(([u,code])=>new URL(u).hostname+' '+code))]);
    const liveShot = await call('Page.captureScreenshot',{format:'png'});
    await writeFile(path.join(results,'live-map.png'),Buffer.from(liveShot.data,'base64'));
  }
  await nav('/features');
  await check('document.querySelector(".borewellFoundation summary")');
  await dom('[...document.querySelectorAll(".borewellFoundation > details > summary")].find(e=>e.textContent==="Action Planner").click()');
  await check('document.querySelector(".actionPlanner [role=status]")?.textContent.includes("No area action plan has been issued") && !document.querySelector(".actionPlanner ol")');

  await click('.borewellFoundation summary');
  await click('.borewellCheck button[type=submit]');
  await check('document.activeElement?.name==="pumpDepth" && document.activeElement.getAttribute("aria-invalid")==="true"');
  await call('Input.insertText',{text:'30'});
  await click('.borewellCheck button[type=submit]');
  await check('document.body.innerText.includes("Borewell assessment unavailable")');
  await nav('/features');
  await check('document.querySelector(".borewellCheck input[name=pumpDepth]")?.value==="30"');
  await click('.borewellFoundation summary');
  await dom('[...document.querySelectorAll(".borewellCheck button")].find(b=>b.textContent==="Delete my borewell data").click()');
  await check('localStorage.getItem("hydropulse:borewell-profile:v1")===null');
  console.log('Borewell form validation, local save, reload and deletion passed.');
  await nav('/account');
  await check('document.body.innerText.includes("Phone verification and private account storage are awaiting activation") && document.querySelector("main input[type=tel]")?.matches(":disabled")');

  console.log('Screenshots: '+results);
  }
} finally {
  ws?.close(); chrome.kill(); if (databasePort) await server.close(); else await new Promise(resolve=>server.httpServer.close(resolve));
}
