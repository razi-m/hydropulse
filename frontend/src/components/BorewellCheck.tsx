import { useId, useRef, useState } from 'react';
import type { FormEvent } from 'react';
import {
  borewellFields, borewellStorageKey, readBorewellDraft, validateBorewell,
} from '../data/borewellProfile';
import type { BorewellDraft, BorewellField } from '../data/borewellProfile';

const measurementFields = [
  ['pumpDepth', 'Pump setting depth (m)'],
  ['drilledDepth', 'Total drilled depth (m)'],
  ['waterStruckDepths', 'Water-struck depths from the driller’s log (m)'],
  ['restingLevel', 'Resting depth to water (m)'],
  ['restingDate', 'Resting measurement date'],
  ['pumpingLevel', 'Pumping depth to water (m)'],
] as const;

const usageFields = [
  ['dailyNeed', 'Minimum daily water need (kL)'],
  ['pumpingHours', 'Typical pumping hours per day'],
  ['sumpSize', 'Sump capacity (kL)'],
  ['pastEpisodes', 'Dates when the well ran dry or yielded less water'],
] as const;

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

function initialDraft() {
  try {
    const raw = localStorage.getItem(borewellStorageKey);
    const draft = readBorewellDraft(raw);
    return {
      draft: draft ?? { ...borewellFields },
      hasSaved: raw !== null,
      notice: raw !== null && !draft ? 'This browser’s saved measurements could not be read.' : '',
    };
  } catch {
    return { draft: { ...borewellFields }, hasSaved: false, notice: 'Saved measurements could not be loaded.' };
  }
}

export function BorewellCheck({ stationName }: { stationName?: string }) {
  const id = useId();
  const form = useRef<HTMLFormElement>(null);
  const optional = useRef<HTMLDetailsElement>(null);
  const [initial] = useState(initialDraft);
  const [draft, setDraft] = useState(initial.draft);
  const [hasSaved, setHasSaved] = useState(initial.hasSaved);
  const [notice, setNotice] = useState(initial.notice);
  const [submitted, setSubmitted] = useState(false);
  const [reviewed, setReviewed] = useState(false);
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
      localStorage.setItem(borewellStorageKey, JSON.stringify(draft));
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
      localStorage.removeItem(borewellStorageKey);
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
      <label htmlFor={fieldId}>{label}{field === 'pumpDepth' ? ' (required)' : ''}</label>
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
    <p>Enter depths in metres below ground level. Use your borewell records or measured levels.</p>
    <p>Saved only in this browser on this device. HydroPulse sends none of these measurements to its servers. Anyone using this browser profile can reopen the saved measurements.</p>

    <form ref={form} onSubmit={save} noValidate autoComplete="off" aria-label="Borewell measurements">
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
      <h4 id={id + '-result'}>Borewell assessment unavailable</h4>
      <p>{stationName ? 'Station context · ' + stationName + '. ' : ''}{
        draft.restingLevel.trim()
          ? 'An assessment needs a measured station level near the date of your resting measurement.'
          : 'A borewell assessment needs your measured resting depth to water and its date.'
      }</p>
      {!draft.pumpingLevel.trim() && <p>Pumping drawdown is unknown.</p>}
      <p>In hard rock, water moves through fractures, so nearby wells can behave differently. Measurement timing and pumping conditions affect water levels. Mechanical faults are outside this assessment.</p>
    </section>}
  </section>;
}
