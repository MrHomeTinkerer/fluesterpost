import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { after, before, beforeEach, test } from 'node:test';

import { Features, Settings } from '../src/config.js';
import { NotConnectedError } from '../src/errors.js';
import { SendQueue } from '../src/queue.js';
import { createUiApp } from '../src/ui.js';
import { normalizeNumber } from '../src/whatsapp.js';

const silent = { info() {}, warn() {}, error() {}, debug() {} };

const NOTIFY = { notify_enabled: false, notify_devices: [], notify_delay: 5, notify_reconnect: false };

// Nachbau der Integration: merkt sich Ereignisse und antwortet wie der Webhook in Home Assistant
const events = [];
let answers = {};
const fakeHa = async (url, init) => {
  const body = JSON.parse(init.body);
  events.push(body);
  const answer = answers[body.event];
  return new Response(answer ? JSON.stringify(answer) : '', { status: 200 });
};

class FakeWA {
  constructor() {
    this.reset();
  }

  reset() {
    this.status = 'connected';
    this.qr = null;
    this.me = { number: '491700000000', name: 'Haus' };
    this.sent = [];
    this.logouts = 0;
  }

  get connected() {
    return this.status === 'connected';
  }

  async resolveNumber(to) {
    if (!this.connected) throw new NotConnectedError();
    return `${normalizeNumber(to)}@s.whatsapp.net`;
  }

  async send(jid, content) {
    this.sent.push({ jid, content });
    return 'ID1';
  }

  async getGroups() {
    return [{ id: '1@g.us', name: '<b>Familie</b>', participants: 3 }];
  }

  async logout() {
    this.logouts += 1;
    this.status = 'logged_out';
  }
}

const wa = new FakeWA();
const servers = [];
let base;
let blockedBase;

function start(allowedIps) {
  const app = createUiApp({
    wa,
    apiKey: 'geheimer-key',
    queue: new SendQueue({ intervalMs: 0 }),
    settings: new Settings(fs.mkdtempSync(path.join(os.tmpdir(), 'fp-ui-')), 'http://ha/api/webhook/x'),
    features: new Features(fs.mkdtempSync(path.join(os.tmpdir(), 'fp-features-'))),
    logger: silent,
    allowedIps,
    fetchImpl: fakeHa,
  });
  return new Promise((resolve) => {
    const s = app.listen(0, '127.0.0.1', () => resolve(`http://127.0.0.1:${s.address().port}`));
    servers.push(s);
  });
}

before(async () => {
  base = await start(['127.0.0.1']);
  blockedBase = await start(['172.30.32.2']);
});
after(() => servers.forEach((s) => s.close()));
beforeEach(() => wa.reset());

const post = (p, body) =>
  fetch(base + p, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });

test('nur erlaubte IPs (Standard: Ingress 172.30.32.2) dürfen zugreifen', async () => {
  assert.equal((await fetch(`${blockedBase}/`)).status, 403);
  assert.equal((await fetch(`${blockedBase}/api/key`)).status, 403);
});

test('Startseite wird ausgeliefert und nutzt relative Pfade (wichtig für Ingress)', async () => {
  const res = await fetch(`${base}/`);
  assert.equal(res.status, 200);
  assert.match(res.headers.get('content-type'), /text\/html/);
  const html = await res.text();
  assert.match(html, /Flüsterpost/);
  assert.doesNotMatch(html, /fetch\(['"]\/|src=['"]\//, 'keine absoluten Pfade');
});

test('/api/status', async () => {
  const s = await (await fetch(`${base}/api/status`)).json();
  assert.equal(s.connected, true);
  assert.equal(s.number, '491700000000');
  assert.equal(s.webhook_source, 'option');
  assert.equal(s.has_qr, false);
});

test('/api/qr.png nur ohne Verbindung und mit QR', async () => {
  assert.equal((await fetch(`${base}/api/qr.png`)).status, 404);
  wa.status = 'qr';
  wa.qr = '2@abc';
  const res = await fetch(`${base}/api/qr.png`);
  assert.equal(res.status, 200);
  assert.equal(res.headers.get('content-type'), 'image/png');
  assert.equal(res.headers.get('cache-control'), 'no-store');
});

test('/api/key liefert den Schlüssel', async () => {
  assert.deepEqual(await (await fetch(`${base}/api/key`)).json(), { api_key: 'geheimer-key' });
});

test('/api/groups', async () => {
  const { groups } = await (await fetch(`${base}/api/groups`)).json();
  assert.equal(groups[0].name, '<b>Familie</b>');
});

test('/api/send-test mit Standardtext und Fehlerfällen', async () => {
  const ok = await post('/api/send-test', { to: '+49 171 1234567', message: '' });
  assert.equal(ok.status, 200);
  // Ohne Sprachangabe → Englisch (Regel: nur Deutsch bei „de“)
  assert.deepEqual(wa.sent[0], { jid: '491711234567@s.whatsapp.net', content: { text: 'Test from Flüsterpost 🐸' } });
  assert.equal((await post('/api/send-test', { to: 'abc' })).status, 400);
  wa.status = 'disconnected';
  assert.equal((await post('/api/send-test', { to: '491711234567' })).status, 503);
});

test('/api/logout ruft wa.logout auf', async () => {
  const res = await post('/api/logout', {});
  assert.equal(res.status, 200);
  assert.equal(wa.logouts, 1);
});

const put = (p, body) =>
  fetch(base + p, { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });

test('/api/features: Assist ist standardmäßig aus und lässt sich schalten', async () => {
  assert.deepEqual(await (await fetch(`${base}/api/features`)).json(), {
    assist_enabled: false,
    assist_keyword: '',
    assist_groups: false,
    assist_react: false,
    ...NOTIFY,
  });
  const on = await put('/api/features', { assist_enabled: true, assist_keyword: '  Haus ' });
  assert.equal(on.status, 200);
  assert.deepEqual(await on.json(), {
    success: true,
    assist_enabled: true,
    assist_keyword: 'Haus',
    assist_groups: false,
    assist_react: false,
    ...NOTIFY,
  });
  const grp = await (await put('/api/features', { assist_groups: true })).json();
  assert.equal(grp.assist_groups, true);
  assert.equal(grp.assist_keyword, 'Haus', 'andere Werte bleiben');
  assert.equal((await put('/api/features', { assist_groups: 'ja' })).status, 400);
  // Nur das Stichwort ändern, Schalter bleibt
  const kw = await (await put('/api/features', { assist_keyword: '' })).json();
  assert.equal(kw.assist_enabled, true);
  assert.equal(kw.assist_keyword, '');
  // Unbekannte Felder werden ignoriert, ungültige Werte abgelehnt
  assert.equal((await put('/api/features', { assist_enabled: 'ja' })).status, 400);
  assert.equal((await put('/api/features', { assist_keyword: 'x'.repeat(31) })).status, 400);
  await put('/api/features', { assist_enabled: false });
});

test('Skript der Seite ist syntaktisch gültig', async () => {
  const { Script } = await import('node:vm');
  const html = await (await fetch(`${base}/`)).text();
  const scripts = [...html.matchAll(/<script>([\s\S]*?)<\/script>/g)].map((m) => m[1]);
  assert.ok(scripts.length >= 2, 'Spracherkennung und Hauptskript erwartet');
  for (const code of scripts) assert.doesNotThrow(() => new Script(code));
});

test('Seite ist zweisprachig und wählt Deutsch nur bei Deutsch', async () => {
  const html = await (await fetch(`${base}/`)).text();
  assert.match(html, /<span data-lang="de">Verbindung<\/span><span data-lang="en">Connection<\/span>/);
  // Spracherkennung: Deutsch nur bei „de…“, sonst Englisch
  const detect = html.match(/<script>([\s\S]*?)<\/script>/)[1];
  const { Script, createContext } = await import('node:vm');
  const run = (lang, search = '') => {
    const body = { dataset: {} };
    const ctx = createContext({
      URLSearchParams, location: { search }, window: {}, navigator: { languages: [lang], language: lang },
      document: { body, documentElement: {} },
    });
    ctx.window.parent = ctx.window;
    new Script(detect).runInContext(ctx);
    return body.dataset.uiLang;
  };
  assert.equal(run('de-DE'), 'de');
  assert.equal(run('en-US'), 'en');
  assert.equal(run('fr-FR'), 'en');
  assert.equal(run('nl'), 'en');
  assert.equal(run('en-US', '?lang=de'), 'de');
});

test('Standardtext der Testnachricht folgt der Sprache', async () => {
  const send = (lang) =>
    fetch(`${base}/api/send-test`, { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-Language': lang }, body: JSON.stringify({ to: '491711234567' }) });
  await send('de');
  await send('fr');
  assert.deepEqual(wa.sent.map((m) => m.content.text), ['Test von Flüsterpost 🐸', 'Test from Flüsterpost 🐸']);
});

test('Status nennt den echten Hostnamen; Hinweis „Integration einrichten“ ist auf der Seite', async () => {
  const os = await import('node:os');
  const s = await (await fetch(`${base}/api/status`)).json();
  assert.equal(s.hostname, os.hostname());
  const html = await (await fetch(`${base}/`)).text();
  assert.match(html, /id="setup-banner"/);
  assert.match(html, /href="\/_my_redirect\/config_flow_start\?domain=fluesterpost" target="_top"/);
  assert.match(html, /href="\/marketplace" target="_top"/);
});

test('Benachrichtigung: Geräte von der Integration, Speichern meldet sofort, Test nur mit Auswahl', async () => {
  answers = {};
  // Ältere Integration antwortet ohne Inhalt → verständlicher Hinweis
  const old = await fetch(`${base}/api/notify-devices`, { headers: { 'X-Language': 'de' } });
  assert.equal(old.status, 502);
  assert.match((await old.json()).error, /0\.8\.0/);

  answers = { notify_devices: { devices: [{ id: 'a1', name: 'Handy' }] }, notify_test: { sent: 1, failed: [] } };
  assert.deepEqual(await (await fetch(`${base}/api/notify-devices`)).json(), { devices: [{ id: 'a1', name: 'Handy' }] });
  assert.equal((await post('/api/notify-test', {})).status, 400, 'ohne Gerät kein Test');

  events.length = 0;
  const saved = await (await put('/api/features', { notify_enabled: true, notify_devices: ['a1'], notify_delay: 10 })).json();
  assert.deepEqual(saved.notify_devices, ['a1']);
  assert.deepEqual(events, [
    { event: 'notify_settings', data: { enabled: true, devices: ['a1'], delay_minutes: 10, reconnect: false } },
  ]);
  await put('/api/features', { assist_react: false });
  assert.equal(events.length, 1, 'Assist-Einstellungen lösen keine Meldung aus');

  assert.deepEqual(await (await post('/api/notify-test', {})).json(), { success: true, sent: 1, failed: [] });
  assert.deepEqual(events.at(-1), { event: 'notify_test', data: { devices: ['a1'] } });
  answers.notify_test = { sent: 0, failed: ['Handy'] };
  assert.deepEqual(await (await post('/api/notify-test', {})).json(), { success: false, sent: 0, failed: ['Handy'] });
});
