import { demoAssessment, demoBorewellKey, demoDraft, demoSamples } from '../demo/borewell';
import { useDemoMode } from '../demo/mode';
import { useId, useRef, useState } from 'react';
import type { FormEvent } from 'react';
import {
  borewellFields, borewellStorageKey, changeDepthUnit, readBorewellDraft, toMetres, validateBorewell,
} from '../data/borewellProfile';
import type { BorewellDraft, BorewellField, DepthUnit } from '../data/borewellProfile';

const measurementFields = [
  ['pumpDepth', 'Pump setting depth'],
  ['drilledDepth', 'Total drilled depth'],
  ['waterStruckDepths', 'Water-struck depths from the driller’s log'],
  ['restingLevel', 'Resting depth to water'],
  ['restingDate', 'Resting measurement date'],
  ['pumpingLevel', 'Pumping depth to water'],
] as const;

const usageFields = [
  ['dailyNeed', 'Minimum daily water need (kL)'],
  ['pumpingHours', 'Typical pumping hours per day'],
  ['sumpSize', 'Sump capacity (kL)'],
  ['pastEpisodes', 'Dates when the well ran dry or yielded less water'],
] as const;

const depthInputs = new Set<BorewellField>(['pumpDepth', 'drilledDepth', 'waterStruckDepths', 'restingLevel', 'pumpingLevel']);

const fieldHints: Partial<Record<BorewellField, string>> = {
  waterStruckDepths: 'Separate the depths with commas.',
  restingLevel: 'Use a measurement taken with the pump off after the level has settled.',
  pumpingLevel: 'Use a depth measured while the pump is running.',
  pastEpisodes: 'Use YYYY-MM-DD and separate dates with commas. Dates stay here for your reference.',
};

function todayInHyderabad() {
  const parts = new Intl.DateTimeFormat('en', {
    timeZone: 'Asia/Kolkata', year: 'numeric', month: '2-digit', day: '2-digit',
  }).formatToParts(new Date());
  return ['year', 'month', 'day'].map(type => parts.find(part => part.type === type)?.value).join('-');
}

// Demo Mode keeps its own copy, so a visitor's real measurements are never read or replaced.
function initialDraft(demo: boolean) {
  try {
    const raw = localStorage.getItem(demo ? demoBorewellKey : borewellStorageKey);
    const draft = readBorewellDraft(raw);
    return {
      draft: draft ?? (demo ? demoDraft('critical') : { ...borewellFields }),
      hasSaved: raw !== null,
      notice: raw !== null && !draft ? 'This browser’s saved measurements could not be read.' : '',
    };
  } catch {
    return { draft: demo ? demoDraft('critical') : { ...borewellFields }, hasSaved: false, notice: 'Saved measurements could not be loaded.' };
  }
}

export function BorewellCheck({ stationName }: { stationName?: string }) {
  const id = useId();
  const form = useRef<HTMLFormElement>(null);
  const optional = useRef<HTMLDetailsElement>(null);
  const demo = useDemoMode();
  const storageKey = demo ? demoBorewellKey : borewellStorageKey;
  const [initial] = useState(() => initialDraft(demo));
  const [draft, setDraft] = useState(initial.draft);
  const [hasSaved, setHasSaved] = useState(initial.hasSaved);
  const [notice, setNotice] = useState(initial.notice);
  const [submitted, setSubmitted] = useState(false);
  const [reviewed, setReviewed] = useState(demo);
  const today = todayInHyderabad();
  const errors = submitted ? validateBorewell(draft, today) : {};

  function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSubmitted(true);
    const problems = validateBorewell(draft, today);
    const firstInvalid = [...measurementFields, ...usageFields].find(([field]) => problems[field]);
    if (firstInvalid) {
      const field = firstInvalid[0];
      setNotice('Review the highlighted measurements.');
      if (optional.current && usageFields.some(([name]) => name === field)) optional.current.open = true;
      (form.current?.elements.namedItem(field) as HTMLInputElement | null)?.focus();
      return;
    }

    setReviewed(true);
    try {
      localStorage.setItem(storageKey, JSON.stringify(draft));
      setHasSaved(true);
      setNotice('Measurements saved in this browser.');
    } catch {
      setNotice('This browser did not save the measurements. They are available while this form is open.');
    }
  }

  function clearForm() {
    setDraft({ ...borewellFields });
    setSubmitted(false);
    setReviewed(false);
  }

  function deleteSaved() {
    try {
      localStorage.removeItem(storageKey);
      setHasSaved(false);
      clearForm();
      setNotice('Borewell measurements deleted from this browser.');
    } catch {
      setNotice('This browser could not delete the saved measurements.');
    }
  }

  function input([field, label]: readonly [BorewellField, string]) {
    const date = field === 'restingDate';
    const hint = fieldHints[field];
    const fieldId = id + '-' + field;
    const helpId = fieldId + '-help';
    return <div key={field} className="grid min-w-0 gap-1">
      <label htmlFor={fieldId}>{label}{depthInputs.has(field) ? ' (' + draft.depthUnit + ')' : ''}{field === 'pumpDepth' ? ' (required)' : ''}</label>
      <input id={fieldId} name={field} type={date ? 'date' : 'text'}
        inputMode={date || field === 'waterStruckDepths' || field === 'pastEpisodes' ? undefined : 'decimal'} max={date ? today : undefined}
        value={draft[field]} autoComplete="off" required={field === 'pumpDepth'}
        aria-invalid={errors[field] ? true : undefined}
        aria-describedby={errors[field] || hint ? helpId : undefined}
        className="w-full min-w-0 rounded-sm border border-[var(--rule)] bg-transparent px-3 py-2"
        onChange={event => {
          const value = event.target.value;
          setDraft(previous => ({ ...previous, [field]: value }));
          setReviewed(false);
          setNotice('');
        }}/>
      {(errors[field] || hint) && <small id={helpId}>{errors[field] || hint}</small>}
    </div>;
  }

  return <section className="record borewellCheck" aria-labelledby={id + '-heading'}>
    <h3 id={id + '-heading'}>Check my borewell</h3>
    <p>Enter depths below ground level. Use your borewell records or measured levels. Select metres or feet for all depths.</p>
    <p>Saved only in this browser on this device. HydroPulse sends none of these measurements to its servers. Anyone using this browser profile can reopen the saved measurements.</p>

    {demo && <div className="demoSamples"><span className="demoTag">Sample wells</span>
      {demoSamples.map(sample => <button key={sample.id} type="button" onClick={() => {
        setDraft(demoDraft(sample.id)); setSubmitted(false); setReviewed(true); setNotice(sample.label + ' loaded.');
      }}>{sample.label}</button>)}</div>}

    <form ref={form} onSubmit={save} noValidate autoComplete="off" aria-label="Borewell measurements">
      <label htmlFor={id + '-unit'}>Depth units</label>{' '}
      <select id={id + '-unit'} value={draft.depthUnit}
        className="rounded-sm border border-[var(--rule)] bg-transparent px-2 py-1"
        onChange={event => {
          const unit = event.target.value as DepthUnit;
          const next = changeDepthUnit(draft, unit);
          if (!next) {
            setNotice('Correct the depth entries before changing units.');
            return;
          }
          setDraft(next);
          setReviewed(false);
          setNotice('Depths are now in ' + (unit === 'm' ? 'metres.' : 'feet.'));
        }}>
        <option value="m">Metres (m)</option>
        <option value="ft">Feet (ft)</option>
      </select>
      <fieldset className="my-4 grid grid-cols-[repeat(auto-fit,minmax(min(100%,14rem),1fr))] gap-4">
        <legend>Borewell measurements</legend>
        {measurementFields.map(input)}
      </fieldset>
      <details ref={optional} className="my-4">
        <summary>Optional water use and well history</summary>
        <fieldset aria-label="Water use and well history" className="my-4 grid grid-cols-[repeat(auto-fit,minmax(min(100%,14rem),1fr))] gap-4">
          {usageFields.map(input)}
        </fieldset>
      </details>
      <div className="flex flex-wrap gap-2">
        <button type="submit" className="rounded-sm bg-[var(--forest)] px-3 py-2 text-white">Save and review</button>
        <button type="button" className="rounded-sm border border-[var(--rule)] px-3 py-2" onClick={() => {
          clearForm();
          setNotice(hasSaved ? 'Form cleared. The saved copy remains in this browser.' : 'Form cleared.');
        }}>Clear form</button>
        <button type="button" className="rounded-sm border border-[var(--rule)] px-3 py-2"
          onClick={deleteSaved}>Delete my borewell data</button>
      </div>
    </form>

    <p role="status" aria-live="polite">{notice}</p>
    {reviewed && <section aria-labelledby={id + '-result'}>
      <h4 id={id + '-result'}>{demo ? 'Borewell assessment · ' + demoAssessment(draft).level + ' 14-day risk' : 'Borewell assessment unavailable · Limited data'}</h4>
      {demo && <p><span className="demoTag">Demonstration calculation</span> Simplified for presentation; not an approved engineering method.</p>}
      <h5>Your well records</h5>
      <dl className="grid grid-cols-[minmax(0,1fr)_auto] gap-x-4 gap-y-2">
        {measurementFields.filter(([field]) => depthInputs.has(field) && field !== 'waterStruckDepths' && draft[field].trim()).map(([field, label]) =>
          <div key={field} className="contents">
            <dt>{label}</dt>
            <dd>{draft[field]} {draft.depthUnit}{draft.depthUnit === 'ft' &&
              ' (' + new Intl.NumberFormat('en', { maximumFractionDigits: 3 }).format(toMetres(draft[field], draft.depthUnit)) + ' m)'}</dd>
          </div>
        )}
        {draft.restingDate && <div className="contents">
          <dt>Resting measurement date</dt><dd><time dateTime={draft.restingDate}>{draft.restingDate}</time></dd>
        </div>}
      </dl>
      {!demo && <><p>{stationName ? 'Station context · ' + stationName + '. Its distance from your well has not been checked. ' : 'Station context unavailable. '}
        Station readings describe the surrounding groundwater. Private-well levels come from your own measurements.</p>
      {!draft.restingLevel.trim() && <p>Add a dated resting depth to water to prepare for an assessment.</p>}
      {!draft.pumpingLevel.trim() && <p>Pumping drawdown is unknown, so the real risk is higher than a resting level alone suggests.</p>}
      <dl className="grid grid-cols-[minmax(0,1fr)_auto] gap-x-4 gap-y-2">
        <dt>Water column and pump margin</dt><dd>Not assessed</dd>
        <dt>14-day risk</dt><dd>Unavailable</dd>
        <dt>Society action recommendations</dt><dd>Unavailable</dd>
      </dl>
      <p>A well assessment needs a matched station reading and an approved calculation. The 14-day result also needs a released station forecast.</p>
      </>}
      {demo && (() => { const result = demoAssessment(draft); return <>
        <dl className="grid grid-cols-[minmax(0,1fr)_auto] gap-x-4 gap-y-2">
          <dt>Water column above the pump setting</dt><dd>{result.column}</dd>
          <dt>Drawdown while pumping</dt><dd>{result.drawdown}</dd>
          <dt>Pump margin now</dt><dd>{result.margin}</dd>
          <dt>Pump margin in 14 days</dt><dd>{result.after14}</dd>
          <dt>14-day risk</dt><dd><strong className={'demoRisk ' + result.level.toLowerCase()}>{result.level}</strong></dd>
        </dl>
        <h5>Recommended next steps</h5>
        <ul>{result.actions.map(step => <li key={step}>{step}</li>)}</ul>
      </>; })()}
      <p>In hard rock, water moves through fractures, so nearby wells can behave differently. Measurement timing and pumping conditions affect water levels. Mechanical faults are outside this assessment.</p>
      <p>General guidance, not an engineering survey.</p>
    </section>}
  </section>;
}
