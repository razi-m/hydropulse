/** A phone account simulated in this browser. It sends no code, message or request anywhere. */
import type { PersonalizationService, PrivateAccount } from '../components/Personalization';
import { FEATURED_WARD_NAMES, findWardByName } from '../data/hyderabadEngine';
import { demoActions, demoToday, isoDay, scenarioLabels, wardScenario } from './data';

export const demoCode = '123456';
const storageKey = 'hydropulse:demo:account';
interface Stored { signedIn: boolean; phone: string; areas: string[]; alerts: boolean; deletion: boolean }
const initial: Stored = { signedIn: true, phone: '+919876543210', areas: ['Kondapur', 'Gachibowli', 'Kapra'], alerts: true, deletion: false };

function read(): Stored {
  try {
    const value = JSON.parse(localStorage.getItem(storageKey) ?? 'null') as Stored | null;
    return value && Array.isArray(value.areas) ? value : initial;
  } catch { return initial; }
}
function write(next: Stored) {
  try { localStorage.setItem(storageKey, JSON.stringify(next)); } catch { /* The demo continues in memory. */ }
  memory = next;
  return next;
}
let memory = read();

function account(state: Stored): PrivateAccount {
  return {
    phoneMasked: '+91 ' + state.phone.slice(3, 5) + '••••••' + state.phone.slice(-2),
    areas: state.areas.map(name => ({ id: name, name })),
    availableAreas: FEATURED_WARD_NAMES.map(name => ({ id: name, name })),
    alertsEnabled: state.alerts, deletionRequested: state.deletion,
    borewellProfiles: [
      { id: 'apartment', label: 'Apartment borewell · Kondapur', episodeCount: 3 },
      { id: 'society', label: 'Society borewell · Gachibowli', episodeCount: 5 },
    ],
  };
}
export function demoSession() { return memory.signedIn ? account(memory) : null; }
export const demoService: PersonalizationService = {
  async sendCode(phone) { write({ ...memory, phone }); },
  async verifyCode(_phone, code) {
    if (code !== demoCode) throw Error('Wrong demonstration code');
    return account(write({ ...memory, signedIn: true, deletion: false }));
  },
  async signOut() { write({ ...memory, signedIn: false }); },
  async changeArea(id, saved) {
    const areas = saved ? [...new Set([...memory.areas, id])] : memory.areas.filter(name => name !== id);
    return account(write({ ...memory, areas }));
  },
  async changeAlertConsent(enabled) { return account(write({ ...memory, alerts: enabled })); },
  async requestDeletion() { return account(write({ ...memory, deletion: true })); },
};

export interface DemoNotification { id: string; date: string; area: string; kind: string; text: string }
/** Simulated WhatsApp history for the saved areas. */
export function demoNotifications(areas: readonly { name: string }[], alerts: boolean): DemoNotification[] {
  const day = (ago: number) => isoDay(demoToday() - ago * 86400000);
  const rows = areas.flatMap((area, i) => {
    const ward = findWardByName(area.name), scenario = wardScenario(ward);
    const first = { id: area.name + '-summary', date: day(2 + i), area: area.name, kind: 'Weekly summary',
      text: scenarioLabels[scenario] + ' scenario. Illustrative depth ' + ward.depthM + ' m below ground.' };
    return scenario === 'normal' ? [first] : [{ id: area.name + '-warning', date: day(1 + i), area: area.name, kind: 'Reviewed warning',
      text: 'Sent after a simulated review of a Watch. Suggested step: ' + demoActions(ward)[0].title + '.' }, first];
  });
  if (!alerts) return rows.filter(row => Date.parse(row.date) < demoToday() - 3 * 86400000);
  return rows.sort((a, b) => b.date.localeCompare(a.date));
}
