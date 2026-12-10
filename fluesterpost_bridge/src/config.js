// Konfiguration: liest die Add-on-Optionen (/data/options.json) bzw. Umgebungsvariablen
// und verwaltet dauerhaft gespeicherte Werte (API-Key, Webhook-URL) im Datenordner.

import crypto from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';

import { ValidationError } from './errors.js';
import { t } from './i18n.js';

const LOG_LEVELS = new Set(['trace', 'debug', 'info', 'warn', 'error', 'fatal']);

export function loadConfig(env = process.env) {
  const dataDir = env.FLUESTERPOST_DATA_DIR || '/data';
  const optionsFile = env.FLUESTERPOST_OPTIONS || path.join(dataDir, 'options.json');

  let options = {};
  if (fs.existsSync(optionsFile)) {
    options = JSON.parse(fs.readFileSync(optionsFile, 'utf8'));
  }

  const logLevel = String(options.log_level || env.FLUESTERPOST_LOG_LEVEL || 'info').toLowerCase();

  return {
    dataDir,
    sessionDir: path.join(dataDir, 'session'),
    port: Number(env.FLUESTERPOST_PORT || 8099),
    uiPort: Number(env.FLUESTERPOST_UI_PORT || 8098),
    // Nur für Tests außerhalb von HA: zusätzliche erlaubte IPs für die Oberfläche (kommagetrennt)
    uiExtraAllowedIps: String(env.FLUESTERPOST_UI_ALLOW || '')
      .split(',')
      .map((s) => s.trim())
      .filter(Boolean),
    apiKeyOption: String(options.api_key ?? env.FLUESTERPOST_API_KEY ?? '').trim(),
    webhookUrlOption: String(options.webhook_url ?? env.FLUESTERPOST_WEBHOOK_URL ?? '').trim(),
    logLevel: LOG_LEVELS.has(logLevel) ? logLevel : 'info',
    sendIntervalMs: Number(env.FLUESTERPOST_SEND_INTERVAL_MS || 1000),
  };
}

/**
 * Liefert den API-Key.
 * - Ist die Option `api_key` gesetzt, wird sie verwendet.
 * - Sonst wird ein gespeicherter Key aus <dataDir>/api_key gelesen
 *   oder beim ersten Start zufällig erzeugt und dort gespeichert.
 */
export function resolveApiKey({ apiKeyOption, dataDir }) {
  if (apiKeyOption) {
    return { key: apiKeyOption, source: 'option' };
  }
  const file = path.join(dataDir, 'api_key');
  if (fs.existsSync(file)) {
    const key = fs.readFileSync(file, 'utf8').trim();
    if (key) return { key, source: 'file' };
  }
  const key = crypto.randomBytes(24).toString('hex');
  fs.mkdirSync(dataDir, { recursive: true });
  fs.writeFileSync(file, `${key}\n`, { mode: 0o600 });
  return { key, source: 'generated' };
}

export function isValidWebhookUrl(url) {
  try {
    const u = new URL(url);
    return u.protocol === 'http:' || u.protocol === 'https:';
  } catch {
    return false;
  }
}

/**
 * Webhook-URL: Die Integration kann sie zur Laufzeit setzen (PUT /webhook).
 * Dieser Wert wird in <dataDir>/webhook.json gespeichert und hat Vorrang
 * vor der Add-on-Option `webhook_url`.
 */
export class Settings {
  constructor(dataDir, webhookUrlOption = '') {
    this.file = path.join(dataDir, 'webhook.json');
    this.webhookUrlOption = webhookUrlOption;
    this.runtimeWebhookUrl = null;
    if (fs.existsSync(this.file)) {
      try {
        this.runtimeWebhookUrl = JSON.parse(fs.readFileSync(this.file, 'utf8')).url || null;
      } catch {
        this.runtimeWebhookUrl = null;
      }
    }
  }

  get webhookUrl() {
    return this.runtimeWebhookUrl || this.webhookUrlOption || null;
  }

  get webhookSource() {
    if (this.runtimeWebhookUrl) return 'runtime';
    if (this.webhookUrlOption) return 'option';
    return null;
  }

  setWebhookUrl(url) {
    this.runtimeWebhookUrl = url || null;
    fs.mkdirSync(path.dirname(this.file), { recursive: true });
    if (this.runtimeWebhookUrl) {
      fs.writeFileSync(this.file, JSON.stringify({ url: this.runtimeWebhookUrl }), { mode: 0o600 });
    } else if (fs.existsSync(this.file)) {
      fs.unlinkSync(this.file);
    }
  }
}

/**
 * Optionale Funktionen, die man in der Seitenleiste ein- und ausschalten kann.
 * Gespeichert in <dataDir>/features.json.
 */
export const DEFAULT_FEATURES = Object.freeze({
  assist_enabled: false,
  assist_keyword: '',
  assist_groups: false,
  assist_react: false,
  // Push-Nachricht über die Home-Assistant-App, wenn WhatsApp länger weg ist
  notify_enabled: false,
  notify_devices: Object.freeze([]), // IDs, die die Integration vergibt
  notify_delay: 5, // Minuten
  notify_reconnect: false,
});

const MAX_KEYWORD_LENGTH = 30;
const MAX_NOTIFY_DEVICES = 50;
const MAX_NOTIFY_DELAY = 1440; // 24 Stunden

function requireBoolean(value, name) {
  if (typeof value !== 'boolean') {
    throw new ValidationError(t(`"${name}" muss true oder false sein`, `"${name}" must be true or false`));
  }
  return value;
}

export class Features {
  constructor(dataDir) {
    this.file = path.join(dataDir, 'features.json');
    this.values = { ...DEFAULT_FEATURES };
    if (fs.existsSync(this.file)) {
      try {
        this.values = Features.validate({ ...DEFAULT_FEATURES, ...JSON.parse(fs.readFileSync(this.file, 'utf8')) });
      } catch {
        this.values = { ...DEFAULT_FEATURES };
      }
    }
  }

  /** Prüft und bereinigt Werte. Wirft bei ungültigen Werten einen Error mit deutscher Meldung. */
  static validate(input) {
    const out = {};
    if (typeof input.assist_enabled !== 'boolean') {
      throw new ValidationError(t('"assist_enabled" muss true oder false sein', '"assist_enabled" must be true or false'));
    }
    out.assist_enabled = input.assist_enabled;
    const keyword = typeof input.assist_keyword === 'string' ? input.assist_keyword.trim() : '';
    if (keyword.length > MAX_KEYWORD_LENGTH) {
      throw new ValidationError(
        t(
          `Das Stichwort darf höchstens ${MAX_KEYWORD_LENGTH} Zeichen lang sein`,
          `The keyword may be at most ${MAX_KEYWORD_LENGTH} characters long`,
        ),
      );
    }
    out.assist_keyword = keyword;
    if (typeof input.assist_groups !== 'boolean') {
      throw new ValidationError(t('"assist_groups" muss true oder false sein', '"assist_groups" must be true or false'));
    }
    out.assist_groups = input.assist_groups;
    if (typeof input.assist_react !== 'boolean') {
      throw new ValidationError(t('"assist_react" muss true oder false sein', '"assist_react" must be true or false'));
    }
    out.assist_react = input.assist_react;

    out.notify_enabled = requireBoolean(input.notify_enabled, 'notify_enabled');
    out.notify_reconnect = requireBoolean(input.notify_reconnect, 'notify_reconnect');
    const devices = input.notify_devices;
    if (
      !Array.isArray(devices) ||
      devices.length > MAX_NOTIFY_DEVICES ||
      !devices.every((id) => typeof id === 'string' && /^[\w-]{1,64}$/.test(id))
    ) {
      throw new ValidationError(t('Ungültige Geräteauswahl', 'Invalid device selection'));
    }
    out.notify_devices = [...new Set(devices)];
    const delay = input.notify_delay;
    if (!Number.isInteger(delay) || delay < 1 || delay > MAX_NOTIFY_DELAY) {
      throw new ValidationError(
        t(
          `Die Wartezeit muss zwischen 1 und ${MAX_NOTIFY_DELAY} Minuten liegen`,
          `The delay must be between 1 and ${MAX_NOTIFY_DELAY} minutes`,
        ),
      );
    }
    out.notify_delay = delay;
    return out;
  }

  /** Einstellungen der Push-Nachricht, wie die Integration sie bekommt. */
  notifySettings() {
    const v = this.values;
    return {
      enabled: v.notify_enabled,
      devices: [...v.notify_devices],
      delay_minutes: v.notify_delay,
      reconnect: v.notify_reconnect,
    };
  }

  get() {
    return { ...this.values };
  }

  update(changes) {
    this.values = Features.validate({ ...this.values, ...changes });
    fs.mkdirSync(path.dirname(this.file), { recursive: true });
    fs.writeFileSync(this.file, JSON.stringify(this.values), { mode: 0o600 });
    return this.get();
  }
}
