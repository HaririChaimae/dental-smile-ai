import test from 'node:test';
import assert from 'node:assert/strict';
import {timeLabel,dateLabel} from '../lib/api.ts';
test('clinic hour remains 09:00 independently from ICU timezone rules',()=>{
  assert.equal(timeLabel('2026-12-10T09:00:00+01:00'),'09:00');
  assert.equal(timeLabel('2027-02-15T09:00:00+00:00'),'09:00');
});
test('clinic date is preserved around midnight and Ramadan offsets',()=>{
  assert.match(dateLabel('2026-12-10T00:15:00+01:00'),/10 décembre 2026/);
  assert.match(dateLabel('2027-02-15T23:45:00+00:00'),/15 février 2027/);
});
