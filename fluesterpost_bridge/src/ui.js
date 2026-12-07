// Seitenleisten-Seite (HA-Ingress). Läuft auf einem eigenen Port und nimmt nur
// Anfragen vom Ingress-Proxy von Home Assistant an (172.30.32.2). HA kümmert sich
// um die Anmeldung, deshalb braucht diese Seite keinen API-Key.

import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

import express from 'express';
import QRCode from 'qrcode';

import { HttpError, ValidationError } from './errors.js';

export const INGRESS_IP = '172.30.32.2';

const indexHtml = fs.readFileSync(
  path.join(path.dirname(fileURLToPath(import.meta.url)), 'ui', 'index.html'),
  'utf8',
);

function clientIp(req) {
  return String(req.socket.remoteAddress || '').replace(/^::ffff:/, '');
}

export function createUiApp({
  wa,
  apiKey,
  queue,
  settings,
  features,
  logger,
  allowedIps = [INGRESS_IP],
}) {
  const app = express();
  app.disable('x-powered-by');
  app.use(express.json({ limit: '100kb' }));

  const lastWarned = new Map(); // IP → Zeitpunkt, damit das Protokoll nicht überläuft

  app.use((req, res, next) => {
    const ip = clientIp(req);
    if (!allowedIps.includes(ip)) {
      const now = Date.now();
      if (now - (lastWarned.get(ip) || 0) > 60000) {
        lastWarned.set(ip, now);
        logger.warn({ ip }, 'Zugriff auf die Oberfläche von nicht erlaubter Adresse abgelehnt');
      }
      return res.status(403).send('Nur über Home Assistant erreichbar');
    }
    res.set('Cache-Control', 'no-store');
    return next();
  });

  app.get('/', (req, res) => {
    res.type('html').send(indexHtml);
  });

  app.get('/api/status', (req, res) => {
    res.json({
      connected: wa.connected,
      status: wa.status,
      has_qr: Boolean(wa.qr),
      number: wa.me?.number ?? null,
      name: wa.me?.name ?? null,
      queue_length: queue.length,
      webhook_url: settings.webhookUrl,
      webhook_source: settings.webhookSource,
    });
  });

  app.get('/api/qr.png', async (req, res) => {
    if (wa.connected || !wa.qr) return res.status(404).end();
    const png = await QRCode.toBuffer(wa.qr, { type: 'png', width: 320, margin: 2 });
    return res.type('image/png').send(png);
  });

  app.get('/api/key', (req, res) => {
    res.json({ api_key: apiKey });
  });

  app.get('/api/groups', async (req, res) => {
    res.json({ groups: await wa.getGroups() });
  });

  app.post('/api/send-test', async (req, res) => {
    const { to, message } = req.body || {};
    const text = typeof message === 'string' && message.trim() ? message : 'Test von Flüsterpost 🐸';
    if (text.length > 4000) throw new ValidationError('Nachricht ist zu lang');
    const id = await queue.run(async () => {
      const jid = await wa.resolveNumber(to);
      return wa.send(jid, { text });
    });
    logger.info('Testnachricht über die Oberfläche gesendet');
    res.json({ success: true, id });
  });

  app.get('/api/features', (req, res) => {
    res.json(features.get());
  });

  app.put('/api/features', (req, res) => {
    const body = req.body || {};
    const changes = {};
    for (const key of ['assist_enabled', 'assist_keyword', 'assist_groups', 'assist_react']) {
      if (key in body) changes[key] = body[key];
    }
    let values;
    try {
      values = features.update(changes);
    } catch (err) {
      throw new ValidationError(err.message);
    }
    logger.info(
      { assist: values.assist_enabled, keyword: Boolean(values.assist_keyword), groups: values.assist_groups },
      'Einstellungen geändert',
    );
    res.json({ success: true, ...values });
  });

  app.post('/api/logout', async (req, res) => {
    await wa.logout();
    res.json({ success: true });
  });

  app.use((req, res) => {
    res.status(404).json({ success: false, error: 'Unbekannter Pfad' });
  });

  // Fehler-Handler: Express erkennt ihn an den 4 Parametern (next wird nicht genutzt).
  app.use((err, req, res, next) => {
    if (err instanceof HttpError) {
      return res.status(err.status).json({ success: false, error: err.message, code: err.code });
    }
    logger.error({ err }, 'Fehler in der Oberfläche');
    return res.status(500).json({ success: false, error: err.message || 'Interner Fehler' });
  });

  return app;
}
