/** Sample wells and a simplified demonstration assessment. Not an approved engineering calculation. */
import { borewellFields, toMetres, type BorewellDraft } from '../data/borewellProfile';
import { findWardByName } from '../data/hyderabadEngine';
import { demoToday, isoDay } from './data';

export const demoBorewellKey = 'hydropulse:demo:borewell';
const samples = [
  { id: 'critical', label: 'Critical · Gachibowli apartment', ward: 'Gachibowli', pump: '32', drilled: '110', pumping: '30.5', need: '60', hours: '9.5', sump: '40' },
  { id: 'moderate', label: 'Moderate · Kukatpally society', ward: 'Kukatpally', pump: '38', drilled: '95', pumping: '31', need: '35', hours: '6', sump: '30' },
  { id: 'normal', label: 'Normal · Rajendra Nagar home', ward: 'Rajendra Nagar', pump: '60', drilled: '90', pumping: '19', need: '8', hours: '2', sump: '10' },
] as const;
export const demoSamples = samples.map(({ id, label }) => ({ id, label }));

export function demoDraft(id: string): BorewellDraft {
  const sample = samples.find(item => item.id === id) ?? samples[0];
  const day = (ago: number) => isoDay(demoToday() - ago * 86400000);
  return { ...borewellFields, depthUnit: 'm', pumpDepth: sample.pump, drilledDepth: sample.drilled,
    waterStruckDepths: '28, 54, 76', restingLevel: String(findWardByName(sample.ward).depthM), restingDate: day(3),
    pumpingLevel: sample.pumping, dailyNeed: sample.need, pumpingHours: sample.hours, sumpSize: sample.sump,
    pastEpisodes: sample.id === 'normal' ? '' : day(190) + ', ' + day(210) };
}

export function demoAssessment(draft: BorewellDraft) {
  const metres = (value: string) => value.trim() ? toMetres(value, draft.depthUnit) : NaN;
  const pump = metres(draft.pumpDepth);
  const resting = Number.isFinite(metres(draft.restingLevel)) ? metres(draft.restingLevel) : pump * .55;
  const pumping = Number.isFinite(metres(draft.pumpingLevel)) ? metres(draft.pumpingLevel) : resting + 8;
  const margin = pump - pumping;
  const after14 = margin - Math.max(.15, resting * .012);
  const level = after14 < 3 ? 'High' : after14 < 12 ? 'Moderate' : 'Low';
  const actions = level === 'High' ? ['Reduce pumping hours and split them into shorter runs', 'Arrange a backup supply for the next two weeks', 'Ask a qualified technician to check pump setting depth'] :
    level === 'Moderate' ? ['Measure pumping depth weekly', 'Stagger pump use across the day', 'Clean the recharge pit before the next rain'] :
    ['Keep a monthly depth record', 'Maintain the recharge structure', 'Recheck before summer'];
  const show = (value: number) => value.toFixed(1) + ' m';
  return { level, actions, column: show(Math.max(0, pump - resting)), margin: show(margin), after14: show(after14),
    drawdown: show(pumping - resting) };
}
