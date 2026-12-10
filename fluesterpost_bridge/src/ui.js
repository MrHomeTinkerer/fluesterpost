// Seitenleisten-Seite (HA-Ingress). Läuft auf einem eigenen Port und nimmt nur
// Anfragen vom Ingress-Proxy von Home Assistant an (172.30.32.2). HA kümmert sich
// um die Anmeldung, deshalb braucht diese Seite keinen API-Key.

import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

import express from 'express';
import QRCode from 'qrcode';

import { HttpError, ValidationError } from './errors.js';
import { languageOf, localize, t } from './i18n.js';
import { postWebhook, requestWebhook } from './webhook.js';

const say = (req, de, en) => localize({ de, en }, languageOf(req));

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
  fetchImpl = fetch,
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
        logger.warn({ ip }, 'Rejected access to the sidebar page from an address that is not allowed');
      }
      return res.status(403).send(say(req, 'Nur über Home Assistant erreichbar', 'Only reachable through Home Assistant'));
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
      // Interner Hostname der App (lokal: local-fluesterpost-bridge, aus einem Repository: <kennung>-fluesterpost-bridge)
      hostname: os.hostname(),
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
    const text =
      typeof message === 'string' && message.trim() ? message : say(req, 'Test von Flüsterpost 🐸', 'Test from Flüsterpost 🐸');
    if (text.length > 4000) throw new ValidationError(t('Nachricht ist zu lang', 'Message is too long'));
    const id = await queue.run(async () => {
      const jid = await wa.resolveNumber(to);
      return wa.send(jid, { text });
    });
    logger.info('Test message sent from the sidebar page');
    res.json({ success: true, id });
  });

  app.get('/api/features', (req, res) => {
    res.json(features.get());
  });

  app.put('/api/features', (req, res) => {
    const body = req.body || {};
    const changes = {};
    for (const key of ['assist_enabled', 'assist_keyword', 'assist_groups', 'assist_react', 'notify_enabled', 'notify_devices', 'notify_delay', 'notify_reconnect']) {
      if (key in body) changes[key] = body[key];
    }
    const values = features.update(changes); // wirft bei ungültigen Werten einen ValidationError
    logger.info(
      { assist: values.assist_enabled, keyword: Boolean(values.assist_keyword), groups: values.assist_groups },
      'Settings changed',
    );
    // Sofort an die Integration melden. Klappt das nicht, holt sie es sich beim nächsten Abruf (60 s).
    if (settings.webhookUrl && Object.keys(changes).some((key) => key.startsWith('notify_'))) {
      postWebhook(
        settings.webhookUrl,
        { event: 'notify_settings', data: features.notifySettings() },
        { logger, retries: 1, fetchImpl },
      );
    }
    res.json({ success: true, ...values });
  });

  // Handys/Tablets mit der Home-Assistant-App: Die Liste kennt nur die Integration
  app.get('/api/notify-devices', async (req, res) => {
    const { devices } = await requestWebhook(settings.webhookUrl, { event: 'notify_devices', data: {} }, { fetchImpl });
    res.json({ devices: Array.isArray(devices) ? devices : [] });
  });

  app.post('/api/notify-test', async (req, res) => {
    const { notify_devices: devices } = features.get();
    if (!devices.length) throw new ValidationError(t('Bitte zuerst ein Gerät auswählen', 'Please select a device first'));
    const result = await requestWebhook(settings.webhookUrl, { event: 'notify_test', data: { devices } }, { fetchImpl });
    const failed = Array.isArray(result.failed) ? result.failed : [];
    logger.info({ sent: result.sent, failed: failed.length }, 'Test push notification requested from the sidebar page');
    res.json({ success: failed.length === 0, sent: result.sent ?? 0, failed });
  });

  app.post('/api/logout', async (req, res) => {
    await wa.logout();
    res.json({ success: true });
  });

  app.use((req, res) => {
    res.status(404).json({ success: false, error: say(req, 'Unbekannter Pfad', 'Unknown path') });
  });

  // Fehler-Handler: Express erkennt ihn an den 4 Parametern (next wird nicht genutzt).
  app.use((err, req, res, next) => {
    if (err instanceof HttpError) {
      return res.status(err.status).json({ success: false, error: err.text(languageOf(req)), code: err.code });
    }
    logger.error({ err }, 'Error in the sidebar page');
    return res.status(500).json({ success: false, error: err.message || say(req, 'Interner Fehler', 'Internal error') });
  });

  return app;
}
