import { demoCode, demoNotifications } from '../demo/account';
import { useState } from 'react';

export interface PrivateAccount {
  phoneMasked: string;
  areas: readonly { id: string; name: string }[];
  availableAreas: readonly { id: string; name: string }[];
  alertsEnabled: boolean;
  borewellProfiles: readonly { id: string; label: string; episodeCount: number }[];
  deletionRequested: boolean;
}
export interface PersonalizationService {
  sendCode(phone: string): Promise<void>;
  verifyCode(phone: string, code: string): Promise<PrivateAccount>;
  signOut(): Promise<void>;
  changeArea(id: string, saved: boolean): Promise<PrivateAccount>;
  changeAlertConsent(enabled: boolean): Promise<PrivateAccount>;
  requestDeletion(): Promise<PrivateAccount>;
}

export function indiaPhone(value: string) {
  const compact = value.trim().replace(/[ ()-]/g, '');
  const national = compact.startsWith('+91') ? compact.slice(3) : compact;
  return /^[6-9]\d{9}$/.test(national) ? '+91' + national : null;
}

export function Personalization({service, session = null, simulated = false}: {
  simulated?: boolean;
  service?: PersonalizationService;
  session?: PrivateAccount | null;
}) {
  const [account, setAccount] = useState(session);
  const [phone, setPhone] = useState('');
  const [sentTo, setSentTo] = useState('');
  const [code, setCode] = useState('');
  const [message, setMessage] = useState('');
  const [pending, setPending] = useState(false);
  const [confirmDeletion, setConfirmDeletion] = useState(false);
  const [area, setArea] = useState('');

  async function run(task: (adapter: PersonalizationService) => Promise<void>) {
    if (!service || pending) return;
    setPending(true);
    setMessage('');
    try { await task(service); } catch { setMessage('The request could not be completed. Try again.'); }
    finally { setPending(false); }
  }

  return <section className="atlasStory"><p className="kicker">Personalization</p><h1>Your HydroPulse account</h1>
    {!account ? <article className="record"><h2>Sign in with your phone</h2>
      {!service && <p>Phone verification and private account storage are awaiting activation. The atlas and published data are available without an account.</p>}
      {simulated && <p><span className="demoTag">Simulated sign-in</span> Enter any Indian mobile number, then the code {demoCode}. No message is sent.</p>}
      <form onSubmit={event=>{
        event.preventDefault();
        if (sentTo) {
          if (!/^\d{6}$/.test(code.trim())) { setMessage('Enter the six-digit code.'); return; }
          void run(async adapter=>{setAccount(await adapter.verifyCode(sentTo,code.trim()));setCode('');setSentTo('');setPhone('');});
        } else {
          const normalized=indiaPhone(phone);
          if (!normalized) { setMessage('Enter a valid Indian mobile number.');return; }
          void run(async adapter=>{await adapter.sendCode(normalized);setSentTo(normalized);});
        }
      }}>
        <fieldset disabled={!service || pending}>
        {sentTo ? <label>One-time code <input autoComplete="one-time-code" inputMode="numeric" value={code}
          onChange={event=>setCode(event.target.value)} maxLength={6} required/></label> :
          <label>Indian mobile number <input type="tel" autoComplete="tel" placeholder="+91" value={phone}
            onChange={event=>setPhone(event.target.value)} required/></label>}
        <button disabled={pending} type="submit">{sentTo?'Verify code':'Send code'}</button>
        {sentTo && <button disabled={pending} type="button" onClick={()=>{setCode('');setSentTo('');setMessage('');}}>Change number</button>}
        </fieldset>
      </form>
    </article> : <>
      <article className="record"><h2>Signed in · {account.phoneMasked}</h2>
        <button disabled={!service || pending} type="button" onClick={()=>void run(async adapter=>{await adapter.signOut();setAccount(null);setArea('');setConfirmDeletion(false);})}>Sign out</button>
        <h3>Saved areas</h3>
        {account.areas.length===0 && <p>No saved areas yet.</p>}
        <ul>{account.areas.map(item=><li key={item.id}>{item.name} <button disabled={!service || pending} type="button"
          aria-label={'Remove '+item.name} onClick={()=>void run(async adapter=>setAccount(await adapter.changeArea(item.id,false)))}>Remove</button></li>)}</ul>
        <form onSubmit={event=>{event.preventDefault();if (area) void run(async adapter=>{setAccount(await adapter.changeArea(area,true));setArea('');});}}>
          <label>Area to save <select value={area} onChange={event=>setArea(event.target.value)}>
            <option value="">Select an area</option>{account.availableAreas.filter(item=>!account.areas.some(saved=>saved.id===item.id))
              .map(item=><option key={item.id} value={item.id}>{item.name}</option>)}
          </select></label><button type="submit" disabled={!service || !area || pending}>Save area</button>
        </form>
      </article>
      {simulated && <article className="record demoHistoryList"><h2>Notification history</h2>
        <p><span className="demoTag">Simulated WhatsApp</span> Nothing was sent.</p>
        <ul>{demoNotifications(account.areas,account.alertsEnabled).map(note=><li key={note.id}>
          <b>{note.kind} · {note.area}</b> <time dateTime={note.date}>{note.date}</time><span>{note.text}</span></li>)}</ul>
        {!account.alertsEnabled && <p>Alerts are paused. Earlier simulated messages remain.</p>}
      </article>}
      <article className="record"><h2>Privacy and alerts</h2>
        <p>WhatsApp alerts are optional. You can withdraw consent here. A Watch that needs verification sends no automatic alert.</p>
        <label><input type="checkbox" disabled={!service || pending} checked={account.alertsEnabled} onChange={event=>{
          const enabled=event.target.checked;
          void run(async adapter=>setAccount(await adapter.changeAlertConsent(enabled)));
        }}/> Receive WhatsApp alerts for my saved areas</label>
        <h3>Private borewell profiles</h3>
        {!account.borewellProfiles.length && <p>No account profiles stored.</p>}
        <ul>{account.borewellProfiles.map(profile=><li key={profile.id}>{profile.label} · {profile.episodeCount} recorded episodes</li>)}</ul>
        <h3>Account deletion</h3>
        {account.deletionRequested ? <p>Deletion requested.</p> : confirmDeletion ? <>
          <p>Confirm your request to delete this account and its saved data.</p>
          <button type="button" disabled={!service || pending} onClick={()=>void run(async adapter=>{setAccount(await adapter.requestDeletion());setConfirmDeletion(false);})}>Confirm deletion request</button>
          <button type="button" onClick={()=>setConfirmDeletion(false)}>Cancel</button>
        </> : <button type="button" disabled={!service || pending} onClick={()=>setConfirmDeletion(true)}>Request account deletion</button>}
      </article>
    </>}
    <p role="status" aria-live="polite">{pending ? 'Working…' : message}</p>
  </section>;
}
