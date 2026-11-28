import assert from 'node:assert/strict';
import test from 'node:test';
import { warningLabel, evidence, rankStations, headline, gateTitle } from './src/data/stationStatus.ts';

const base = {id:'1',name:'A',observed:'normal',forecast:'unavailable',observedEvidence:100,forecastEvidence:null,severity:null};
test('CT-03 decision table and stale override', () => {
  const states=['unusual','normal','unavailable'];
  const labels=[
    'Watch: observed and forecast decline','Watch: observed decline','Watch: observed decline',
    'Watch: forecast decline','No unusual decline detected (measured or forecast)','No unusual measured decline · Outlook unavailable',
    'Watch: forecast decline','No unusual decline in the forecast · Measured evidence unavailable','Insufficient data'
  ];
  for (const observed of states) for (const forecast of states) {
    const row={...base,observed,forecast};
    assert.equal(warningLabel(row),labels.shift());
    assert.equal(warningLabel(row,'2026-11-27'),'Insufficient data: no new readings since 2026-11-27');
  }
});
test('evidence distinguishes absence, zero, and both band edges',()=>{
  assert.deepEqual([null,0,49,50,74,75,100].map(evidence),
    ['Unavailable','0/100 · Low','49/100 · Low','50/100 · Medium','74/100 · Medium','75/100 · High','100/100 · High']);
  assert.equal(headline({...base,observedEvidence:null,forecastEvidence:0}),0);
});
test('ranking honors effective groups, severity-setting score, secondary evidence and identity',()=>{
  const watch={...base,observed:'unusual',forecast:'unusual',severity:2,observedEvidence:90,forecastEvidence:80,headlineEvidence:80};
  const rows=[base,{...base,id:'2',stale:true},{...watch,id:'3'}, {...watch,id:'4',observedEvidence:95},{...watch,id:'5',severity:3}];
  assert.deepEqual(rows.sort(rankStations).map(s=>s.id),['5','4','3','2','1']);
});

test('reported outcomes are independent of rounded error ratios', () => {
  assert.equal(gateTitle('failed'),'Forecast release gate failed');
  assert.equal(gateTitle('passed'),'Forecast release gate passed');
  assert.equal(gateTitle('training_unavailable'),'Model training unavailable');
});
