// Einstiegspunkt der Flüsterpost-Bridge.

import pino from 'pino';

import { Features, loadConfig, resolveApiKey, Settings } from './config.js';
import { pinoLocalTime } from './logtime.js';
import { SendQueue } from './queue.js';
import { createApp } from './routes.js';
import { createUiApp, INGRESS_IP } from './ui.js';
import { postWebhook } from './webhook.js';
import { WhatsAppClient } from './whatsapp.js';

const config = loadConfig();
const logger = pino({ level: config.logLevel, base: undefined, timestamp: pinoLocalTime });

const { key: apiKey, source: apiKeySource } = resolveApiKey(config);
if (apiKeySource !== 'option') {
  logger.info(
    `API-Key${apiKeySource === 'generated' ? ' (neu erzeugt)' : ''}: ${apiKey}  ` +
      '→ diesen Key in der Flüsterpost-Integration eintragen',
  );
}

const settings = new Settings(config.dataDir, config.webhookUrlOption);
const features = new Features(config.dataDir);
const queue = new SendQueue({ intervalMs: config.sendIntervalMs });

// Baileys ist auf "info" sehr gesprächig, deshalb nur bei debug/trace mitloggen.
const baileysLogLevel = ['debug', 'trace'].includes(config.logLevel) ? config.logLevel : 'warn';
const wa = new WhatsAppClient({ sessionDir: config.sessionDir, logger, baileysLogLevel });

wa.on('message', async (payload) => {
  const url = settings.webhookUrl;
  logger.debug({ from: payload.sender_number || payload.sender_jid, group: payload.is_group }, 'Nachricht empfangen');
  if (!url) {
    logger.debug('Keine Webhook-URL gesetzt, Nachricht wird nicht weitergeleitet');
    return;
  }
  // Die Integration entscheidet anhand von „assist“, ob Assist antworten soll
  const f = features.get();
  const assist = { enabled: f.assist_enabled, keyword: f.assist_keyword, groups: f.assist_groups, react: f.assist_react };
  await postWebhook(url, { event: 'message', data: payload, assist }, { logger });
});

// Reaktionen (z. B. 👍 auf eine Nachricht von Home Assistant) weiterleiten
wa.on('reaction', async (payload) => {
  const url = settings.webhookUrl;
  if (!url) return;
  await postWebhook(url, { event: 'reaction', data: payload }, { logger });
});

// Statusänderungen sofort an Home Assistant melden (statt nur alle 60 s abgefragt).
// Ohne Wiederholung: Falls es nicht klappt, holt die Integration den Status beim nächsten Abruf.
wa.on('status', async (status) => {
  const url = settings.webhookUrl;
  if (!url) return;
  const data = {
    status,
    connected: wa.connected,
    number: wa.me?.number ?? null,
    name: wa.me?.name ?? null,
  };
  await postWebhook(url, { event: 'status', data }, { logger, retries: 1 });
});

const app = createApp({ wa, apiKey, queue, settings, logger });
const server = app.listen(config.port, () => {
  logger.info({ port: config.port }, 'Flüsterpost-Bridge läuft');
});

// Seitenleisten-Seite (Ingress)
const uiApp = createUiApp({
  wa,
  apiKey,
  queue,
  settings,
  features,
  logger,
  allowedIps: [INGRESS_IP, ...config.uiExtraAllowedIps],
});
const uiServer = uiApp.listen(config.uiPort, () => {
  logger.info({ port: config.uiPort }, 'Oberfläche für die Seitenleiste läuft');
});

wa.start().catch((err) => {
  logger.fatal({ err }, 'WhatsApp-Verbindung konnte nicht gestartet werden');
  process.exit(1);
});

async function shutdown(signal) {
  logger.info({ signal }, 'Beende Flüsterpost-Bridge');
  server.close();
  uiServer.close();
  await wa.stop();
  process.exit(0);
}
process.on('SIGTERM', () => shutdown('SIGTERM'));
process.on('SIGINT', () => shutdown('SIGINT'));
