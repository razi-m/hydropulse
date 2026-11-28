import test from 'node:test';
import assert from 'node:assert/strict';
import { borewellFields, readBorewellDraft, validateBorewell } from './src/data/borewellProfile.ts';

function validate(values) {
  return validateBorewell({ ...borewellFields, ...values }, '2026-11-29');
}

test('accepts a pump setting and disclosed optional measurements', () => {
  assert.deepEqual(validate({ pumpDepth: '102.5' }), {});
  assert.deepEqual(validate({
    pumpDepth: '102.5', drilledDepth: '120', waterStruckDepths: '60.25, 98',
    restingLevel: '0', restingDate: '2024-02-29', pumpingLevel: '81',
    dailyNeed: '10', pumpingHours: '3.25', sumpSize: '22',
  }), {});
});

test('reports missing pump depth, malformed and physically inconsistent measurements', () => {
  assert.match(validate({}).pumpDepth, /pump/);
  assert.match(validate({ pumpDepth: '3e2' }).pumpDepth, /decimal/);
  assert.match(validate({ pumpDepth: '100', drilledDepth: '100' }).pumpDepth, /shallower/);
  assert.match(validate({ pumpDepth: '100', pumpingLevel: '42', restingLevel: '57' }).pumpingLevel, /at least/);
  assert.match(validate({ pumpDepth: '100', waterStruckDepths: '60,0' }).waterStruckDepths, /positive/);
  assert.match(validate({ pumpDepth: '100', drilledDepth: '110', waterStruckDepths: '111' }).waterStruckDepths, /within/);
  assert.match(validate({ pumpDepth: '100', pumpingHours: '25' }).pumpingHours, /24 hours/);
});

test('requires paired resting observations and rejects impossible or future dates', () => {
  assert.match(validate({ pumpDepth: '100', restingLevel: '12' }).restingDate, /date/);
  assert.match(validate({ pumpDepth: '100', restingDate: '2026-11-29' }).restingLevel, /water level/);
  for (const date of ['2026-02-30', '2026-12-01', 'not a date']) {
    assert.match(validate({ pumpDepth: '100', restingLevel: '12', restingDate: date }).restingDate, /valid measurement date/);
  }
});

test('reads browser records by shape and discards unrelated fields', () => {
  const draft = { ...borewellFields, pumpDepth: '111' };
  assert.deepEqual(readBorewellDraft(JSON.stringify({ ...draft, unrelated: 12 })), draft);
  assert.equal(readBorewellDraft('{"pumpDepth":12}'), null);
  assert.equal(readBorewellDraft('[]'), null);
  assert.equal(readBorewellDraft('{broken json'), null);
  assert.equal(readBorewellDraft(null), null);
});


test('validates optional well history and restores drafts saved before that field existed', () => {
  assert.deepEqual(validate({ pumpDepth: '22', pastEpisodes: '2025-01-09, 2026-11-29' }), {});
  assert.match(validate({ pumpDepth: '22', pastEpisodes: '2026-01-09,2026-01-09' }).pastEpisodes, /only once/);
  assert.match(validate({ pumpDepth: '22', pastEpisodes: '2026-02-30,2026-12-01' }).pastEpisodes, /past dates/);
  const stored = { ...borewellFields, pumpDepth: '22' };
  delete stored.pastEpisodes;
  assert.deepEqual(readBorewellDraft(JSON.stringify(stored)), { ...borewellFields, pumpDepth: '22' });
});
