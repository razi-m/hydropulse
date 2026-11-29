import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import { existsSync } from 'node:fs';
import { mkdtemp, readFile, realpath, rm } from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import { setTimeout as pause } from 'node:timers/promises';
import { createServer, loadEnv } from 'vite';

const [projectRef, envDirectory] = process.argv.slice(2);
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
    'import.meta.env.VITE_HAS_OFFLINE_PUBLICATION': JSON.stringify('false'),
  },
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
} finally {
  ws?.close();
  chrome?.kill();
  await server.close();
  if (path.dirname(profile)===tempRoot && path.basename(profile).startsWith('hydropulse-public-smoke-')) {
    await rm(profile,{recursive:true,force:true,maxRetries:10,retryDelay:150}).catch(()=>{});
  }
}
