import { useState } from 'react';
import { demoActions } from '../demo/data';
import { useDemoMode } from '../demo/mode';
import { FEATURED_WARD_NAMES, findWardByName } from '../data/hyderabadEngine';
export interface ActionSource {
  title: string;
  publisher: string;
  year?: number;
  url: string;
  verification: 'primary' | 'reported' | 'unverified';
  reportedOn?: string;
}

export interface IssuedActionCard {
  id: string;
  audience: 'community' | 'water_board';
  rank: number;
  title: string;
  reason: string;
  timing: string;
  steps: readonly string[];
  sources: readonly ActionSource[];
}

const references = [
  {title:'Manual on Artificial Recharge of Ground Water',publisher:'Central Ground Water Board',year:2007,
    url:'https://cgwb.gov.in/cgwbpnm/publication-detail/362'},
  {title:'Master Plan for Artificial Recharge to Groundwater in India – 2020',publisher:'Central Ground Water Board',year:2020,
    url:'https://cgwb.gov.in/cgwbpnm/publication-detail/324'},
  {title:'Telangana Water, Land and Trees Act, 2002',publisher:'India Code',year:2002,
    url:'https://indiacode.nic.in/bitstream/123456789/8587/1/act_10_of_2002.pdf'},
];

function sourceUrl(url:string) {
  try {
    const parsed = new URL(url);
    return parsed.protocol === 'https:' && !parsed.username && !parsed.password ? parsed.href : null;
  } catch {
    return null;
  }
}

function ActionCard({action}:{action:IssuedActionCard}) {
  const sources = action.sources.flatMap(source=>{
    const href = sourceUrl(source.url);
    if (!href || source.verification === 'unverified') return [];
    if (source.verification === 'reported' && !source.reportedOn) return [];
    return [{...source,href}];
  });
  return <li>
    <h4>{action.title}</h4>
    <p>{action.reason}</p>
    <p>Timing · {action.timing}</p>
    {action.steps.length > 0 && <ul>{action.steps.map((step,index)=><li key={index}>{step}</li>)}</ul>}
    {sources.length ? <ul aria-label="Action sources">{sources.map(source=>
      <li key={source.href}>
        {source.verification === 'reported' ? 'Reported by '+source.publisher+', '+source.reportedOn : 'Primary source · '+source.publisher}
        {source.year ? ' · '+source.year : ''} · <a href={source.href}>{source.title}</a>
      </li>)}</ul> : <p>General guidance</p>}
  </li>;
}

export function ActionPlanner({areaName:givenArea,actions:issued}:{
  areaName?:string;
  actions?:readonly IssuedActionCard[];
}) {
  const demo = useDemoMode();
  const [chosen,setChosen] = useState(givenArea ?? 'Gachibowli');
  const areaName = demo && !issued ? chosen : givenArea;
  const actions = issued ?? (demo ? demoActions(findWardByName(chosen)) : []);
  const community = actions.filter(action=>action.audience === 'community').sort((a,b)=>a.rank-b.rank);
  const waterBoard = actions.filter(action=>action.audience === 'water_board').sort((a,b)=>a.rank-b.rank);
  return <section aria-label="Action Planner" className="record actionPlanner">
    <h3>What to do</h3>
    {demo && !issued && <label>Area <select value={chosen} onChange={event=>setChosen(event.target.value)}>
      {FEATURED_WARD_NAMES.map(name=><option key={name}>{name}</option>)}</select></label>}
    {demo ? <p role="status"><span className="demoTag">Demonstration plan</span> {areaName} · not an issued recommendation.</p> :
    community.length || waterBoard.length ? <p>Issued area plan{areaName ? ' · '+areaName : ''}. Consult a qualified professional for site-specific engineering advice.</p> :
      <p role="status">No area action plan has been issued{areaName ? ' for '+areaName : ''}.</p>}
    {community.length > 0 && <><h4>Community actions</h4>
      <ol>{community.slice(0,3).map(action=><ActionCard key={action.id} action={action}/>)}</ol>
      {community.length > 3 && <details><summary>More steps</summary>
        <ol start={4}>{community.slice(3).map(action=><ActionCard key={action.id} action={action}/>)}</ol>
      </details>}
    </>}
    {waterBoard.length > 0 && <details><summary>Show water-board actions</summary>
      <ol>{waterBoard.map(action=><ActionCard key={action.id} action={action}/>)}</ol>
    </details>}
    <details><summary>Groundwater reference documents</summary>
      <p>These are background references. Any issued action carries its own source label.</p>
      <ul>{references.map(source=><li key={source.url}>
        <a href={source.url}>{source.title}</a> · {source.publisher}, {source.year}
      </li>)}</ul>
    </details>
  </section>;
}
