import assert from 'node:assert/strict';
import { test } from 'node:test';

import { localIsoTime } from '../src/logtime.js';

test('localIsoTime nutzt die Zeitzone aus TZ (Winter- und Sommerzeit)', () => {
  const before = process.env.TZ;
  try {
    process.env.TZ = 'Europe/Berlin';
    assert.equal(localIsoTime(new Date('2026-12-07T10:27:09.123Z')), '2026-12-07T11:27:09.123+01:00');
    assert.equal(localIsoTime(new Date('2026-07-01T10:00:00.000Z')), '2026-07-01T12:00:00.000+02:00');
    process.env.TZ = 'UTC';
    assert.equal(localIsoTime(new Date('2026-12-07T10:27:09.123Z')), '2026-12-07T10:27:09.123+00:00');
    process.env.TZ = 'America/St_Johns';
    assert.equal(localIsoTime(new Date('2026-12-07T10:00:00.000Z')), '2026-12-07T06:30:00.000-03:30');
  } finally {
    if (before === undefined) delete process.env.TZ;
    else process.env.TZ = before;
  }
});
