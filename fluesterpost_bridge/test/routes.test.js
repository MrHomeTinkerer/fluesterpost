import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { after, before, beforeEach, test } from 'node:test';

import { Features, Settings } from '../src/config.js';
import { NotConnectedError, NotOnWhatsAppError } from '../src/errors.js';
import { SendQueue } from '../src/queue.js';
import { buildMediaContent, createApp, loadMedia } from '../src/routes.js';
import { normalizeNumber } from '../src/whatsapp.js';

const API_KEY = 'test-key';
const silent = { info() {}, warn() {}, error() {}, debug() {} };

// Nachbau des WhatsAppClient ohne echte Verbindung
class FakeWA {
  constructor() {
    this.reset();
  }

  reset() {
    this.status = 'connected';
    this.qr = null;
    this.me = { jid: '491700000000@s.whatsapp.net', number: '491700000000', name: 'Haus' };
    this.sent = [];
    this.notOnWhatsApp = new Set();
    this.reactions = [];
  }

  get connected() {
    return this.status === 'connected';
  }

  async resolveNumber(to) {
    if (!this.connected) throw new NotConnectedError();
    const n = normalizeNumber(to);
    if (this.notOnWhatsApp.has(n)) throw new NotOnWhatsAppError(n);
    return `${n}@s.whatsapp.net`;
  }

  async send(jid, content) {
    if (!this.connected) throw new NotConnectedError();
    this.sent.push({ jid, content });
    return `MSG${this.sent.length}`;
  }

  async react(messageId, emoji) {
    if (!this.connected) throw new NotConnectedError();
    if (messageId === 'unbekannt') {
      const { HttpError } = await import('../src/errors.js');
      throw new HttpError(404, 'nicht bekannt', 'unknown_message');
    }
    this.reactions.push({ messageId, emoji });
    return true;
  }

  async getGroups() {
    if (!this.connected) throw new NotConnectedError();
    return [{ id: '120363000000000001@g.us', name: 'Familie', participants: 4 }];
  }
}

const wa = new FakeWA();
let server;
let base;
let settings;

const fakeFetch = async (url) => {
  if (String(url).includes('missing')) return new Response('nope', { status: 404 });
  return new Response(Buffer.from('PNGDATA'), { status: 200, headers: { 'content-type': 'image/png' } });
};

before(async () => {
  settings = new Settings(fs.mkdtempSync(path.join(os.tmpdir(), 'fp-routes-')), '');
  const app = createApp({
    wa,
    apiKey: API_KEY,
    queue: new SendQueue({ intervalMs: 0 }),
    settings,
    features: new Features(fs.mkdtempSync(path.join(os.tmpdir(), 'fp-routes-f-'))),
    logger: silent,
    fetchImpl: fakeFetch,
  });
  await new Promise((resolve) => {
    server = app.listen(0, '127.0.0.1', resolve);
  });
  base = `http://127.0.0.1:${server.address().port}`;
});

after(() => server.close());
beforeEach(() => wa.reset());

function call(method, p, body, { key = API_KEY } = {}) {
  const headers = { 'Content-Type': 'application/json' };
  if (key) headers['X-Api-Key'] = key;
  return fetch(base + p, { method, headers, body: body === undefined ? undefined : JSON.stringify(body) });
}

test('ohne oder mit falschem API-Key → 401', async () => {
  assert.equal((await call('GET', '/status', undefined, { key: null })).status, 401);
  assert.equal((await call('GET', '/status', undefined, { key: 'falsch' })).status, 401);
});

test('GET /status', async () => {
  const res = await call('GET', '/status');
  assert.equal(res.status, 200);
  const data = await res.json();
  assert.equal(data.connected, true);
  assert.equal(data.number, '491700000000');
  assert.equal(data.webhook_configured, false);
  assert.deepEqual(data.notify, { enabled: false, devices: [], delay_minutes: 5, reconnect: false });
});

test('GET /qr: verbunden → 409, kein QR → 404, sonst PNG (auch per ?api_key)', async () => {
  assert.equal((await call('GET', '/qr')).status, 409);
  wa.status = 'connecting';
  assert.equal((await call('GET', '/qr')).status, 404);
  wa.status = 'qr';
  wa.qr = '2@abc,def,ghi';
  const res = await fetch(`${base}/qr?api_key=${API_KEY}`);
  assert.equal(res.status, 200);
  assert.equal(res.headers.get('content-type'), 'image/png');
  const buf = Buffer.from(await res.arrayBuffer());
  assert.equal(buf.subarray(1, 4).toString(), 'PNG');
  // Query-Key gilt nur für /qr
  assert.equal((await fetch(`${base}/status?api_key=${API_KEY}`)).status, 401);
});

test('POST /send', async () => {
  const res = await call('POST', '/send', { to: '+49 171 1234567', message: 'Waschmaschine fertig' });
  assert.equal(res.status, 200);
  assert.deepEqual(await res.json(), { success: true, id: 'MSG1' });
  assert.deepEqual(wa.sent[0], { jid: '491711234567@s.whatsapp.net', content: { text: 'Waschmaschine fertig' } });
});

test('POST /send: Fehlerfälle', async () => {
  assert.equal((await call('POST', '/send', { to: '49171', message: 'x' })).status, 400);
  assert.equal((await call('POST', '/send', { to: '491711234567' })).status, 400);
  wa.notOnWhatsApp.add('491711234567');
  const r = await call('POST', '/send', { to: '491711234567', message: 'x' });
  assert.equal(r.status, 404);
  assert.equal((await r.json()).code, 'not_on_whatsapp');
  wa.status = 'disconnected';
  assert.equal((await call('POST', '/send', { to: '491799999999', message: 'x' })).status, 503);
});

test('ungültiges JSON → 400', async () => {
  const res = await fetch(`${base}/send`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'X-Api-Key': API_KEY },
    body: '{kaputt',
  });
  assert.equal(res.status, 400);
  assert.equal((await res.json()).code, 'invalid_json');
});

test('POST /send/group', async () => {
  const res = await call('POST', '/send/group', { group_id: '120363000000000001', message: 'Hallo Familie' });
  assert.equal(res.status, 200);
  assert.equal(wa.sent[0].jid, '120363000000000001@g.us');
  assert.equal((await call('POST', '/send/group', { group_id: 'xyz', message: 'x' })).status, 400);
});

test('POST /send/media per Base64 an Nummer', async () => {
  const res = await call('POST', '/send/media', {
    to: '491711234567',
    base64: `data:image/jpeg;base64,${Buffer.from('JPEG').toString('base64')}`,
    caption: 'Haustür',
  });
  assert.equal(res.status, 200);
  const { content } = wa.sent[0];
  assert.equal(content.image.toString(), 'JPEG');
  assert.equal(content.caption, 'Haustür');
  assert.equal(content.mimetype, 'image/jpeg');
});

test('POST /send/media per URL an Gruppe, Fehler bei Download', async () => {
  const ok = await call('POST', '/send/media', { group_id: '120363000000000001', url: 'http://cam/snap.png' });
  assert.equal(ok.status, 200);
  assert.equal(wa.sent[0].content.image.toString(), 'PNGDATA');
  const bad = await call('POST', '/send/media', { group_id: '120363000000000001', url: 'http://cam/missing.png' });
  assert.equal(bad.status, 502);
  const both = await call('POST', '/send/media', { to: '491711234567', group_id: '1', url: 'http://x/y' });
  assert.equal(both.status, 400);
});

test('GET /groups', async () => {
  const res = await call('GET', '/groups');
  assert.deepEqual(await res.json(), {
    groups: [{ id: '120363000000000001@g.us', name: 'Familie', participants: 4 }],
  });
});

test('GET/PUT /webhook', async () => {
  assert.equal((await call('PUT', '/webhook', { url: 'ftp://x' })).status, 400);
  const put = await call('PUT', '/webhook', { url: 'http://homeassistant:8123/api/webhook/abc' });
  assert.equal(put.status, 200);
  const get = await (await call('GET', '/webhook')).json();
  assert.deepEqual(get, { url: 'http://homeassistant:8123/api/webhook/abc', source: 'runtime' });
  await call('PUT', '/webhook', { url: null });
  assert.equal((await (await call('GET', '/webhook')).json()).url, null);
});

test('unbekannter Endpunkt → 404', async () => {
  assert.equal((await call('GET', '/gibtsnicht')).status, 404);
});

test('buildMediaContent wählt den passenden Typ', () => {
  const buffer = Buffer.from('x');
  assert.ok('image' in buildMediaContent({ buffer, mimetype: 'image/png' }, 'c'));
  assert.ok('video' in buildMediaContent({ buffer, mimetype: 'video/mp4' }));
  assert.ok('audio' in buildMediaContent({ buffer, mimetype: 'audio/ogg' }));
  const doc = buildMediaContent({ buffer, mimetype: 'application/pdf', filename: 'a.pdf' }, 'Rechnung');
  assert.equal(doc.fileName, 'a.pdf');
  assert.equal(doc.caption, 'Rechnung');
});

test('loadMedia validiert Eingaben', async () => {
  await assert.rejects(loadMedia({}), /"url" oder "base64"/);
  await assert.rejects(loadMedia({ base64: 'QUJD' }), /mimetype/);
  await assert.rejects(loadMedia({ url: 'file:///etc/passwd' }), /http/);
  const m = await loadMedia({ base64: 'QUJD', mimetype: 'application/pdf' });
  assert.equal(m.buffer.toString(), 'ABC');
  assert.equal(m.filename, 'datei.pdf');
});

test('POST /react', async () => {
  const ok = await call('POST', '/react', { message_id: 'ABC', emoji: '👍' });
  assert.equal(ok.status, 200);
  assert.deepEqual(wa.reactions, [{ messageId: 'ABC', emoji: '👍' }]);
  const unknown = await call('POST', '/react', { message_id: 'unbekannt' });
  assert.equal(unknown.status, 404);
  assert.equal((await unknown.json()).code, 'unknown_message');
  wa.status = 'disconnected';
  assert.equal((await call('POST', '/react', { message_id: 'ABC' })).status, 503);
});

test('Fehlermeldungen in der Sprache der Anfrage (Deutsch, sonst Englisch)', async () => {
  wa.status = 'disconnected';
  const body = JSON.stringify({ to: '491711234567', message: 'x' });
  const ask = async (headers) =>
    (await (await fetch(`${base}/send`, { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-Api-Key': API_KEY, ...headers }, body })).json()).error;
  assert.equal(await ask({ 'X-Language': 'de' }), 'WhatsApp ist nicht verbunden');
  assert.equal(await ask({ 'Accept-Language': 'de-DE,de;q=0.9' }), 'WhatsApp ist nicht verbunden');
  assert.equal(await ask({ 'X-Language': 'en' }), 'WhatsApp is not connected');
  assert.equal(await ask({ 'Accept-Language': 'fr-FR' }), 'WhatsApp is not connected');
  assert.equal(await ask({}), 'WhatsApp is not connected');
  // Auch feste Meldungen (401)
  const unauth = await (await fetch(`${base}/status`, { headers: { 'X-Language': 'de' } })).json();
  assert.equal(unauth.error, 'Ungültiger oder fehlender API-Key');
});
