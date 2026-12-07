// REST-API der Bridge. Alle Endpunkte verlangen den Header X-Api-Key.

import crypto from 'node:crypto';

import express from 'express';
import QRCode from 'qrcode';

import { isValidWebhookUrl } from './config.js';
import { HttpError, ValidationError } from './errors.js';
import { toGroupJid } from './whatsapp.js';

const MAX_MEDIA_BYTES = 50 * 1024 * 1024;

function safeEqual(a, b) {
  const ha = crypto.createHash('sha256').update(String(a)).digest();
  const hb = crypto.createHash('sha256').update(String(b)).digest();
  return crypto.timingSafeEqual(ha, hb);
}

function requireText(value, field) {
  if (typeof value !== 'string' || !value.trim()) {
    throw new ValidationError(`Feld "${field}" fehlt oder ist leer`);
  }
  return value;
}

function guessFilename(url, mimetype) {
  try {
    const name = decodeURIComponent(new URL(url).pathname.split('/').pop() || '');
    if (name) return name;
  } catch {
    // ignorieren
  }
  const ext = (mimetype || '').split('/')[1]?.split(';')[0] || 'bin';
  return `datei.${ext}`;
}

/** Lädt das Medium aus URL oder Base64 und liefert Buffer, MIME-Typ und Dateiname. */
export async function loadMedia({ url, base64, mimetype, filename }, { fetchImpl = fetch } = {}) {
  if (url && base64) throw new ValidationError('Bitte entweder "url" oder "base64" angeben, nicht beides');
  if (!url && !base64) throw new ValidationError('Feld "url" oder "base64" fehlt');

  if (base64) {
    let data = String(base64);
    const m = data.match(/^data:([^;]+);base64,(.*)$/s);
    if (m) {
      mimetype = mimetype || m[1];
      data = m[2];
    }
    if (!mimetype) throw new ValidationError('Bei "base64" ist "mimetype" erforderlich');
    const buffer = Buffer.from(data, 'base64');
    if (!buffer.length) throw new ValidationError('"base64" enthält keine Daten');
    if (buffer.length > MAX_MEDIA_BYTES) throw new ValidationError('Datei ist größer als 50 MB');
    return { buffer, mimetype, filename: filename || guessFilename('', mimetype) };
  }

  let parsed;
  try {
    parsed = new URL(url);
  } catch {
    throw new ValidationError(`Ungültige URL "${url}"`);
  }
  if (parsed.protocol !== 'http:' && parsed.protocol !== 'https:') {
    throw new ValidationError('Nur http- und https-URLs sind erlaubt');
  }
  let res;
  try {
    res = await fetchImpl(parsed, { signal: AbortSignal.timeout(30000) });
  } catch (err) {
    throw new HttpError(502, `Datei konnte nicht geladen werden: ${err.message}`, 'media_download_failed');
  }
  if (!res.ok) {
    throw new HttpError(502, `Datei konnte nicht geladen werden (HTTP ${res.status})`, 'media_download_failed');
  }
  const length = Number(res.headers.get('content-length') || 0);
  if (length > MAX_MEDIA_BYTES) throw new ValidationError('Datei ist größer als 50 MB');
  const buffer = Buffer.from(await res.arrayBuffer());
  if (buffer.length > MAX_MEDIA_BYTES) throw new ValidationError('Datei ist größer als 50 MB');
  const type = mimetype || res.headers.get('content-type')?.split(';')[0] || 'application/octet-stream';
  return { buffer, mimetype: type, filename: filename || guessFilename(url, type) };
}

/** Baut den Baileys-Nachrichteninhalt passend zum MIME-Typ. */
export function buildMediaContent({ buffer, mimetype, filename }, caption) {
  const cap = caption || undefined;
  if (mimetype.startsWith('image/') && mimetype !== 'image/svg+xml') {
    return { image: buffer, mimetype, caption: cap };
  }
  if (mimetype.startsWith('video/')) return { video: buffer, mimetype, caption: cap };
  if (mimetype.startsWith('audio/')) return { audio: buffer, mimetype };
  return { document: buffer, mimetype, fileName: filename, caption: cap };
}

export function createApp({ wa, apiKey, queue, settings, logger, fetchImpl = fetch }) {
  const app = express();
  app.disable('x-powered-by');
  app.use(express.json({ limit: '70mb' }));

  // Authentifizierung. Für GET /qr ist zusätzlich ?api_key=… erlaubt,
  // damit man den QR-Code direkt im Browser öffnen kann.
  app.use((req, res, next) => {
    let provided = req.get('X-Api-Key');
    if (!provided && req.method === 'GET' && req.path === '/qr') provided = req.query.api_key;
    if (!provided || !safeEqual(provided, apiKey)) {
      return res.status(401).json({ success: false, error: 'Ungültiger oder fehlender API-Key', code: 'unauthorized' });
    }
    return next();
  });

  app.get('/status', (req, res) => {
    res.json({
      connected: wa.connected,
      status: wa.status,
      number: wa.me?.number ?? null,
      name: wa.me?.name ?? null,
      jid: wa.me?.jid ?? null,
      queue_length: queue.length,
      webhook_configured: Boolean(settings.webhookUrl),
    });
  });

  app.get('/qr', async (req, res) => {
    if (wa.connected) {
      return res.status(409).json({ success: false, error: 'Bereits verbunden, kein QR-Code nötig', code: 'already_connected' });
    }
    if (!wa.qr) {
      return res.status(404).json({ success: false, error: 'Noch kein QR-Code vorhanden, bitte kurz warten', code: 'no_qr' });
    }
    const png = await QRCode.toBuffer(wa.qr, { type: 'png', width: 400, margin: 2 });
    res.set('Cache-Control', 'no-store');
    return res.type('image/png').send(png);
  });

  app.post('/send', async (req, res) => {
    const { to, message } = req.body || {};
    requireText(message, 'message');
    const id = await queue.run(async () => {
      const jid = await wa.resolveNumber(to);
      return wa.send(jid, { text: message });
    });
    res.json({ success: true, id });
  });

  app.post('/send/group', async (req, res) => {
    const { group_id: groupId, message } = req.body || {};
    const jid = toGroupJid(groupId);
    requireText(message, 'message');
    const id = await queue.run(() => wa.send(jid, { text: message }));
    res.json({ success: true, id });
  });

  app.post('/send/media', async (req, res) => {
    const { to, group_id: groupId, url, base64, mimetype, filename, caption } = req.body || {};
    if ((to && groupId) || (!to && !groupId)) {
      throw new ValidationError('Bitte genau eines der Felder "to" oder "group_id" angeben');
    }
    const groupJid = groupId ? toGroupJid(groupId) : null;
    const media = await loadMedia({ url, base64, mimetype, filename }, { fetchImpl });
    const content = buildMediaContent(media, caption);
    const id = await queue.run(async () => {
      const jid = groupJid || (await wa.resolveNumber(to));
      return wa.send(jid, content);
    });
    res.json({ success: true, id });
  });

  app.post('/react', async (req, res) => {
    const { message_id: messageId, emoji } = req.body || {};
    await queue.run(() => wa.react(messageId, emoji));
    res.json({ success: true });
  });

  app.get('/groups', async (req, res) => {
    res.json({ groups: await wa.getGroups() });
  });

  app.get('/webhook', (req, res) => {
    res.json({ url: settings.webhookUrl, source: settings.webhookSource });
  });

  app.put('/webhook', (req, res) => {
    const { url } = req.body || {};
    if (url && !isValidWebhookUrl(url)) throw new ValidationError(`Ungültige Webhook-URL "${url}"`);
    settings.setWebhookUrl(url || null);
    logger.info({ source: settings.webhookSource }, url ? 'Webhook-URL gesetzt' : 'Webhook-URL zurückgesetzt');
    res.json({ success: true, url: settings.webhookUrl, source: settings.webhookSource });
  });

  app.use((req, res) => {
    res.status(404).json({ success: false, error: 'Unbekannter Endpunkt', code: 'not_found' });
  });

  // Express 5 leitet Fehler aus async-Handlern automatisch hierher.
  // Fehler-Handler: Express erkennt ihn an den 4 Parametern (next wird nicht genutzt).
  app.use((err, req, res, next) => {
    if (err instanceof HttpError) {
      return res.status(err.status).json({ success: false, error: err.message, code: err.code });
    }
    if (err.type === 'entity.parse.failed') {
      return res.status(400).json({ success: false, error: 'Ungültiges JSON', code: 'invalid_json' });
    }
    if (err.type === 'entity.too.large') {
      return res.status(413).json({ success: false, error: 'Anfrage zu groß', code: 'too_large' });
    }
    logger.error({ err }, 'Unerwarteter Fehler');
    return res.status(500).json({ success: false, error: err.message || 'Interner Fehler', code: 'internal_error' });
  });

  return app;
}
