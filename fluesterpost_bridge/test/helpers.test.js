import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { test } from 'node:test';

import { Features, loadConfig, resolveApiKey, Settings } from '../src/config.js';
import { QueueFullError } from '../src/errors.js';
import { SendQueue } from '../src/queue.js';
import { postWebhook, requestWebhook } from '../src/webhook.js';
import {
  extractText,
  normalizeEmoji,
  normalizeNumber,
  RecentKeys,
  toGroupJid,
  toIsoTimestamp,
} from '../src/whatsapp.js';

const tmp = () => fs.mkdtempSync(path.join(os.tmpdir(), 'fp-test-'));

test('normalizeNumber akzeptiert gängige Schreibweisen', () => {
  assert.equal(normalizeNumber('+49 171 1234567'), '491711234567');
  assert.equal(normalizeNumber('0049-171-1234567'), '491711234567');
  assert.equal(normalizeNumber('491711234567'), '491711234567');
  assert.equal(normalizeNumber('491711234567@s.whatsapp.net'), '491711234567');
  assert.equal(normalizeNumber(491711234567), '491711234567');
});

test('normalizeNumber lehnt Unsinn ab', () => {
  assert.throws(() => normalizeNumber('abc'), /Ungültige Nummer/);
  assert.throws(() => normalizeNumber('123'), /Ungültige Nummer/);
  assert.throws(() => normalizeNumber(undefined), /"to"/);
});

test('toGroupJid', () => {
  assert.equal(toGroupJid('120363012345678901'), '120363012345678901@g.us');
  assert.equal(toGroupJid('120363012345678901@g.us'), '120363012345678901@g.us');
  assert.equal(toGroupJid('4917-1600000000@g.us'), '4917-1600000000@g.us');
  assert.throws(() => toGroupJid(''), /group_id/);
  assert.throws(() => toGroupJid('abc@g.us'), /Ungültige Gruppen-ID/);
});

test('extractText findet Text und Bildunterschriften', () => {
  assert.deepEqual(extractText({ conversation: 'Licht aus' }), { type: 'conversation', text: 'Licht aus' });
  assert.equal(extractText({ extendedTextMessage: { text: 'Hallo' } }).text, 'Hallo');
  assert.equal(extractText({ imageMessage: { caption: 'Foto' } }).text, 'Foto');
  assert.equal(extractText({ ephemeralMessage: { message: { conversation: 'flüchtig' } } }).text, 'flüchtig');
  assert.deepEqual(extractText(undefined), { type: null, text: '' });
});

test('toIsoTimestamp', () => {
  assert.equal(toIsoTimestamp(1700000000), '2023-11-14T22:13:20.000Z');
  assert.equal(toIsoTimestamp({ toNumber: () => 1700000000 }), '2023-11-14T22:13:20.000Z');
});

test('SendQueue hält den Mindestabstand ein und läuft nach Fehlern weiter', async () => {
  const q = new SendQueue({ intervalMs: 100 });
  const times = [];
  const start = Date.now();
  const results = await Promise.allSettled([
    q.run(async () => times.push(Date.now() - start)),
    q.run(async () => {
      times.push(Date.now() - start);
      throw new Error('kaputt');
    }),
    q.run(async () => times.push(Date.now() - start)),
  ]);
  assert.equal(results[1].status, 'rejected');
  assert.equal(results[2].status, 'fulfilled');
  assert.ok(times[1] - times[0] >= 90, `Abstand 1→2: ${times[1] - times[0]}`);
  assert.ok(times[2] - times[1] >= 90, `Abstand 2→3: ${times[2] - times[1]}`);
  assert.equal(q.length, 0);
});

test('SendQueue lehnt bei voller Warteschlange ab', async () => {
  const q = new SendQueue({ intervalMs: 10, maxPending: 1 });
  const first = q.run(() => new Promise((r) => setTimeout(r, 30)));
  await assert.rejects(q.run(async () => {}), QueueFullError);
  await first;
});

test('resolveApiKey erzeugt einmal und liest danach aus der Datei', () => {
  const dir = tmp();
  const a = resolveApiKey({ apiKeyOption: '', dataDir: dir });
  assert.equal(a.source, 'generated');
  assert.match(a.key, /^[0-9a-f]{48}$/);
  const b = resolveApiKey({ apiKeyOption: '', dataDir: dir });
  assert.deepEqual(b, { key: a.key, source: 'file' });
  const c = resolveApiKey({ apiKeyOption: 'geheim', dataDir: dir });
  assert.deepEqual(c, { key: 'geheim', source: 'option' });
  assert.equal(fs.statSync(path.join(dir, 'api_key')).mode & 0o777, 0o600);
});

test('loadConfig liest options.json', () => {
  const dir = tmp();
  fs.writeFileSync(
    path.join(dir, 'options.json'),
    JSON.stringify({ api_key: ' k ', webhook_url: 'http://ha/api/webhook/x', log_level: 'DEBUG' }),
  );
  const cfg = loadConfig({ FLUESTERPOST_DATA_DIR: dir });
  assert.equal(cfg.apiKeyOption, 'k');
  assert.equal(cfg.webhookUrlOption, 'http://ha/api/webhook/x');
  assert.equal(cfg.logLevel, 'debug');
  assert.equal(cfg.sessionDir, path.join(dir, 'session'));
  assert.equal(cfg.port, 8099);
});

test('Settings: Laufzeit-URL hat Vorrang und bleibt nach Neustart erhalten', () => {
  const dir = tmp();
  const s = new Settings(dir, 'http://option');
  assert.equal(s.webhookUrl, 'http://option');
  assert.equal(s.webhookSource, 'option');
  s.setWebhookUrl('http://runtime');
  assert.equal(new Settings(dir, 'http://option').webhookUrl, 'http://runtime');
  s.setWebhookUrl(null);
  assert.equal(new Settings(dir, 'http://option').webhookSource, 'option');
});

test('postWebhook wiederholt bei 5xx, nicht bei 4xx', async () => {
  let calls = 0;
  const fail500 = async () => {
    calls += 1;
    return { ok: false, status: 500 };
  };
  assert.equal(await postWebhook('http://x', {}, { fetchImpl: fail500, retries: 2 }), false);
  assert.equal(calls, 2);

  calls = 0;
  const fail404 = async () => {
    calls += 1;
    return { ok: false, status: 404 };
  };
  assert.equal(await postWebhook('http://x', {}, { fetchImpl: fail404, retries: 3 }), false);
  assert.equal(calls, 1);

  let body;
  const ok = async (url, init) => {
    body = JSON.parse(init.body);
    return { ok: true, status: 200 };
  };
  assert.equal(await postWebhook('http://x', { event: 'message' }, { fetchImpl: ok }), true);
  assert.deepEqual(body, { event: 'message' });
});

const NOTIFY = { notify_enabled: false, notify_devices: [], notify_delay: 5, notify_reconnect: false };

test('Features: speichern, nach Neustart erhalten, kaputte Datei → Standard', () => {
  const dir = tmp();
  const f = new Features(dir);
  assert.deepEqual(f.get(), { assist_enabled: false, assist_keyword: '', assist_groups: false, assist_react: false, ...NOTIFY });
  f.update({ assist_enabled: true, assist_keyword: 'Haus', assist_groups: false, assist_react: false, ...NOTIFY });
  assert.deepEqual(new Features(dir).get(), { assist_enabled: true, assist_keyword: 'Haus', assist_groups: false, assist_react: false, ...NOTIFY });
  assert.equal(fs.statSync(path.join(dir, 'features.json')).mode & 0o777, 0o600);
  assert.throws(() => f.update({ assist_enabled: 1 }), /true oder false/);
  assert.deepEqual(f.get(), { assist_enabled: true, assist_keyword: 'Haus', assist_groups: false, assist_react: false, ...NOTIFY }, 'bei Fehler unverändert');
  fs.writeFileSync(path.join(dir, 'features.json'), '{kaputt');
  assert.deepEqual(new Features(dir).get(), { assist_enabled: false, assist_keyword: '', assist_groups: false, assist_react: false, ...NOTIFY });
});

test('RecentKeys merkt sich die letzten Nachrichten und vergisst die ältesten', () => {
  const keys = new RecentKeys(2);
  keys.remember({ id: 'A', remoteJid: '1@s.whatsapp.net' });
  keys.remember({ id: 'B', remoteJid: '1@s.whatsapp.net' });
  keys.remember({ id: 'C', remoteJid: '1@s.whatsapp.net', participant: '2@s.whatsapp.net' });
  assert.equal(keys.size, 2);
  assert.equal(keys.get('A'), undefined);
  assert.deepEqual(keys.get('C'), { id: 'C', remoteJid: '1@s.whatsapp.net', participant: '2@s.whatsapp.net' });
  keys.remember(undefined);
  keys.remember({ id: 'X' }); // ohne Chat → ignoriert
  assert.equal(keys.size, 2);
});

test('normalizeEmoji', () => {
  assert.equal(normalizeEmoji(undefined), '👍');
  assert.equal(normalizeEmoji(' 👎 '), '👎');
  assert.equal(normalizeEmoji(''), '');
  assert.equal(normalizeEmoji('❤️'), '❤️');
  assert.throws(() => normalizeEmoji('das ist kein emoji'), /einzelnes Emoji/);
  assert.throws(() => normalizeEmoji(5), /Text/);
});

test('Features: Einstellungen aus älteren Versionen bleiben, neue Werte kommen dazu', () => {
  const dir = tmp();
  fs.writeFileSync(
    path.join(dir, 'features.json'),
    JSON.stringify({ assist_enabled: true, assist_keyword: 'Haus', assist_groups: true, assist_react: true }),
  );
  const f = new Features(dir);
  assert.deepEqual(f.get(), { assist_enabled: true, assist_keyword: 'Haus', assist_groups: true, assist_react: true, ...NOTIFY });
  f.update({ notify_enabled: true, notify_devices: ['a1', 'a1', 'b2'], notify_delay: 10 });
  assert.deepEqual(new Features(dir).notifySettings(), {
    enabled: true, devices: ['a1', 'b2'], delay_minutes: 10, reconnect: false,
  });
  for (const bad of [
    { notify_enabled: 1 }, { notify_reconnect: 'ja' }, { notify_devices: 'a1' }, { notify_devices: ['../x'] },
    { notify_delay: 0 }, { notify_delay: 1441 }, { notify_delay: '5' },
  ]) assert.throws(() => f.update(bad), undefined, JSON.stringify(bad));
});

test('requestWebhook liefert die Antwort oder eine verständliche Meldung', async () => {
  const answer = (body, status = 200) => async () => new Response(body, { status });
  assert.deepEqual(await requestWebhook('http://x', {}, { fetchImpl: answer('{"devices":[]}') }), { devices: [] });
  const code = (url, fetchImpl) => requestWebhook(url, {}, { fetchImpl }).then(() => null, (err) => err.code);
  assert.equal(await code(null), 'integration_missing');
  assert.equal(await code('http://x', answer('')), 'integration_outdated');
  assert.equal(await code('http://x', answer('null')), 'integration_outdated');
  assert.equal(await code('http://x', answer('', 500)), 'home_assistant_unreachable');
  assert.equal(await code('http://x', async () => { throw new Error('weg'); }), 'home_assistant_unreachable');
});
