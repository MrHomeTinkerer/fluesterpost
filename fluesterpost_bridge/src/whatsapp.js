// Baileys-Verbindung: Session, QR-Code, Reconnect mit Backoff, Senden, Empfangen.

import { EventEmitter } from 'node:events';
import fs from 'node:fs/promises';

import makeWASocket, {
  Browsers,
  DisconnectReason,
  fetchLatestBaileysVersion,
  getContentType,
  isJidGroup,
  isJidStatusBroadcast,
  isLidUser,
  isPnUser,
  jidDecode,
  jidNormalizedUser,
  normalizeMessageContent,
  useMultiFileAuthState,
} from '@whiskeysockets/baileys';
import QRCode from 'qrcode';

import { HttpError, NotConnectedError, NotOnWhatsAppError, ValidationError } from './errors.js';
import { t } from './i18n.js';

const BACKOFF_MIN_MS = 2000;
const BACKOFF_MAX_MS = 5 * 60 * 1000;

// ---------- Reine Hilfsfunktionen (getestet in tests/bridge) ----------

/** "+49 171 1234567", "0049171…", "49171…" → "49171…". Wirft bei ungültiger Eingabe. */
export function normalizeNumber(input) {
  if (typeof input !== 'string' && typeof input !== 'number') {
    throw new ValidationError(t('Feld "to" fehlt oder ist ungültig', 'Field "to" is missing or invalid'));
  }
  let n = String(input).trim();
  if (n.includes('@')) n = n.split('@')[0];
  n = n.replace(/[\s\-()/.]/g, '');
  if (n.startsWith('+')) n = n.slice(1);
  else if (n.startsWith('00')) n = n.slice(2);
  if (!/^\d{7,15}$/.test(n)) {
    throw new ValidationError(
      t(
        `Ungültige Nummer "${input}". Bitte im internationalen Format ohne führende 0 angeben, z. B. 49171…`,
        `Invalid number "${input}". Please use the international format without a leading 0, e.g. 49171…`,
      ),
    );
  }
  return n;
}

/** "1203…" oder "1203…@g.us" → "1203…@g.us". */
export function toGroupJid(input) {
  if (typeof input !== 'string' || !input.trim()) {
    throw new ValidationError(t('Feld "group_id" fehlt oder ist ungültig', 'Field "group_id" is missing or invalid'));
  }
  const id = input.trim();
  const jid = id.endsWith('@g.us') ? id : `${id}@g.us`;
  if (!/^[\d-]+@g\.us$/.test(jid)) {
    throw new ValidationError(t(`Ungültige Gruppen-ID "${input}"`, `Invalid group ID "${input}"`));
  }
  return jid;
}

/** Text aus einer Nachricht ziehen (auch Bildunterschriften). */
export function extractText(message) {
  const content = normalizeMessageContent(message);
  if (!content) return { type: null, text: '' };
  const type = getContentType(content) || null;
  const text =
    content.conversation ||
    content.extendedTextMessage?.text ||
    content.imageMessage?.caption ||
    content.videoMessage?.caption ||
    content.documentMessage?.caption ||
    content.buttonsResponseMessage?.selectedDisplayText ||
    content.listResponseMessage?.title ||
    '';
  return { type, text };
}

/** Baileys liefert Zeitstempel als number oder Long. */
export function toIsoTimestamp(ts) {
  const seconds = Number(ts?.toNumber ? ts.toNumber() : ts);
  return new Date((Number.isFinite(seconds) && seconds > 0 ? seconds * 1000 : Date.now())).toISOString();
}

/**
 * Merkt sich die Schlüssel der letzten Nachrichten (empfangen und gesendet),
 * damit Home Assistant später per Nachrichten-ID darauf reagieren kann.
 * Nur im Speicher: Nach einem Neustart der Bridge sind ältere Nachrichten unbekannt.
 */
export class RecentKeys {
  constructor(limit = 500) {
    this.limit = limit;
    this.map = new Map();
  }

  remember(key) {
    if (!key?.id || !key.remoteJid) return;
    this.map.delete(key.id);
    this.map.set(key.id, { ...key });
    while (this.map.size > this.limit) {
      this.map.delete(this.map.keys().next().value);
    }
  }

  get(id) {
    return this.map.get(id);
  }

  get size() {
    return this.map.size;
  }
}

/** Emoji für eine Reaktion prüfen ('' = Reaktion entfernen). */
export function normalizeEmoji(emoji) {
  if (emoji === undefined || emoji === null) return '👍';
  if (typeof emoji !== 'string') throw new ValidationError(t('Feld "emoji" muss Text sein', 'Field "emoji" must be text'));
  const value = emoji.trim();
  if ([...value].length > 8) {
    throw new ValidationError(t('Bitte nur ein einzelnes Emoji angeben', 'Please provide a single emoji only'));
  }
  return value;
}

function backoffDelay(attempt) {
  const base = Math.min(BACKOFF_MIN_MS * 2 ** attempt, BACKOFF_MAX_MS);
  return Math.round(base * (0.8 + Math.random() * 0.4));
}

// ---------- Client ----------

export class WhatsAppClient extends EventEmitter {
  constructor({ sessionDir, logger, baileysLogLevel = 'warn' }) {
    super();
    this.sessionDir = sessionDir;
    this.logger = logger;
    this.baileysLogger = logger.child({ module: 'baileys' });
    this.baileysLogger.level = baileysLogLevel;

    this.sock = null;
    this.status = 'starting'; // starting | connecting | qr | connected | disconnected | logged_out
    this.qr = null;
    this.me = null;
    this.attempt = 0;
    this.stopped = false;
    this.reconnectTimer = null;
    this.recentKeys = new RecentKeys();
  }

  get connected() {
    return this.status === 'connected';
  }

  async start() {
    this.stopped = false;
    await this.#connect();
  }

  async stop() {
    this.stopped = true;
    clearTimeout(this.reconnectTimer);
    if (this.sock) {
      this.sock.ev.removeAllListeners();
      try {
        await this.sock.end(undefined);
      } catch {
        // Beim Beenden egal
      }
      this.sock = null;
    }
  }

  /**
   * Meldet das Gerät bei WhatsApp ab, löscht die Session und startet neu,
   * sodass ein frischer QR-Code erscheint. Funktioniert auch ohne aktive Verbindung.
   */
  async logout() {
    this.logger.warn('Abmeldung angefordert: Session wird gelöscht, ein neuer QR-Code folgt.');
    clearTimeout(this.reconnectTimer);
    const sock = this.sock;
    this.sock = null;
    this.me = null;
    this.qr = null;
    this.#setStatus('logged_out');
    if (sock) {
      // Listener zuerst entfernen, damit das "close"-Ereignis nicht doppelt verarbeitet wird.
      sock.ev.removeAllListeners();
      try {
        await sock.logout();
      } catch (err) {
        this.logger.debug({ err: err.message }, 'Abmelden bei WhatsApp fehlgeschlagen, Session wird trotzdem gelöscht');
        try {
          await sock.end(undefined);
        } catch {
          // egal
        }
      }
    }
    await fs.rm(this.sessionDir, { recursive: true, force: true });
    this.attempt = 0;
    this.#scheduleReconnect(500);
  }

  async #connect() {
    if (this.stopped) return;
    this.#setStatus('connecting');

    await fs.mkdir(this.sessionDir, { recursive: true });
    const { state, saveCreds } = await useMultiFileAuthState(this.sessionDir);

    let version;
    try {
      ({ version } = await fetchLatestBaileysVersion());
    } catch (err) {
      this.logger.debug({ err: err.message }, 'Aktuelle WA-Web-Version nicht abrufbar, nutze Baileys-Standard');
    }

    const sock = makeWASocket({
      auth: state,
      version,
      logger: this.baileysLogger,
      browser: Browsers.ubuntu('Chrome'),
      markOnlineOnConnect: false,
      syncFullHistory: false,
    });
    this.sock = sock;

    sock.ev.on('creds.update', saveCreds);
    sock.ev.on('connection.update', (update) => {
      this.#onConnectionUpdate(sock, update).catch((err) =>
        this.logger.error({ err }, 'Fehler bei der Verarbeitung des Verbindungsstatus'),
      );
    });
    sock.ev.on('messages.upsert', (event) => {
      this.#onMessages(sock, event).catch((err) =>
        this.logger.error({ err }, 'Fehler bei der Verarbeitung eingehender Nachrichten'),
      );
    });
  }

  async #onConnectionUpdate(sock, { connection, lastDisconnect, qr }) {
    if (sock !== this.sock) return; // Veraltetes Socket

    if (qr) {
      this.qr = qr;
      this.#setStatus('qr');
      const ascii = await QRCode.toString(qr, { type: 'terminal', small: true });
      this.logger.info('Neuer QR-Code: In WhatsApp unter „Verknüpfte Geräte“ scannen (auch als Bild unter GET /qr)');
      process.stdout.write(`\n${ascii}\n`);
      this.emit('qr', qr);
    }

    if (connection === 'open') {
      this.qr = null;
      this.attempt = 0;
      const id = jidNormalizedUser(sock.user?.id);
      this.me = {
        jid: id,
        number: jidDecode(id)?.user ?? null,
        name: sock.user?.name || sock.user?.notify || null,
      };
      this.#setStatus('connected');
      this.logger.info({ number: this.me.number }, 'Mit WhatsApp verbunden');
      return;
    }

    if (connection === 'close') {
      this.me = null;
      const code = lastDisconnect?.error?.output?.statusCode;
      if (this.stopped) return;

      if (code === DisconnectReason.loggedOut) {
        this.logger.warn('Von WhatsApp abgemeldet. Session wird gelöscht, ein neuer QR-Code folgt.');
        this.#setStatus('logged_out');
        await fs.rm(this.sessionDir, { recursive: true, force: true });
        this.attempt = 0;
        this.#scheduleReconnect(1000);
        return;
      }

      if (code === DisconnectReason.restartRequired) {
        // Normal direkt nach dem QR-Scan
        this.logger.info('WhatsApp verlangt Neustart der Verbindung');
        this.#scheduleReconnect(0);
        return;
      }

      if (code === DisconnectReason.connectionReplaced) {
        this.logger.error('Die Session wurde an anderer Stelle geöffnet (läuft die Bridge doppelt?)');
      } else if (code === DisconnectReason.forbidden) {
        this.logger.error('WhatsApp verweigert den Zugriff (403). Die Nummer könnte gesperrt sein.');
      }

      this.#setStatus('disconnected');
      const delay = backoffDelay(this.attempt);
      this.attempt += 1;
      this.logger.warn({ code, delay_s: Math.round(delay / 1000) }, 'Verbindung getrennt, neuer Versuch folgt');
      this.#scheduleReconnect(delay);
    }
  }

  #scheduleReconnect(delay) {
    clearTimeout(this.reconnectTimer);
    if (this.sock) {
      this.sock.ev.removeAllListeners();
      this.sock = null;
    }
    this.reconnectTimer = setTimeout(() => {
      this.#connect().catch((err) => {
        this.logger.error({ err }, 'Verbindungsaufbau fehlgeschlagen');
        this.#setStatus('disconnected');
        const next = backoffDelay(this.attempt);
        this.attempt += 1;
        this.#scheduleReconnect(next);
      });
    }, delay);
  }

  #setStatus(status) {
    if (this.status !== status) {
      this.status = status;
      this.emit('status', status);
    }
  }

  // ---------- Empfangen ----------

  async #onMessages(sock, { messages, type }) {
    if (type !== 'notify') return; // Nur neue Nachrichten, keine History
    for (const msg of messages) {
      const payload = await this.#toPayload(sock, msg);
      if (!payload) continue;
      if (payload.kind === 'reaction') {
        delete payload.kind;
        this.emit('reaction', payload);
      } else {
        this.recentKeys.remember(msg.key);
        this.emit('message', payload);
      }
    }
  }

  /** Sucht zu einer LID oder Telefonnummer-JID beide Varianten. */
  async #resolveSender(sock, jid, altJid) {
    const candidates = [jid, altJid].filter(Boolean);
    let pn = candidates.find((j) => isPnUser(j)) || null;
    const lid = candidates.find((j) => isLidUser(j)) || null;
    if (!pn && lid) {
      try {
        pn = await sock.signalRepository?.lidMapping?.getPNForLID(lid);
      } catch (err) {
        this.logger.debug({ err: err.message }, 'LID-Zuordnung fehlgeschlagen');
      }
    }
    pn = pn ? jidNormalizedUser(pn) : null;
    return {
      jid: pn || jidNormalizedUser(jid),
      number: pn ? jidDecode(pn)?.user ?? null : null,
      lid: lid ? jidNormalizedUser(lid) : null,
    };
  }

  async #toPayload(sock, msg) {
    const key = msg.key || {};
    const chatJid = key.remoteJid;
    if (!chatJid || key.fromMe || isJidStatusBroadcast(chatJid)) return null;

    const { type, text } = extractText(msg.message);
    if (!type || type === 'protocolMessage') return null;

    const isGroup = Boolean(isJidGroup(chatJid));
    const sender = isGroup
      ? await this.#resolveSender(sock, key.participant, key.participantAlt)
      : await this.#resolveSender(sock, chatJid, key.remoteJidAlt);

    if (type === 'reactionMessage') {
      const reaction = normalizeMessageContent(msg.message)?.reactionMessage;
      if (!reaction?.key?.id) return null;
      return {
        kind: 'reaction',
        message_id: reaction.key.id,
        // true = Reaktion auf eine Nachricht, die die Bridge (Home Assistant) gesendet hat
        target_from_me: Boolean(reaction.key.fromMe),
        emoji: reaction.text || '',
        removed: !reaction.text,
        chat_jid: chatJid,
        is_group: isGroup,
        group_id: isGroup ? chatJid : null,
        sender_jid: sender.jid,
        sender_number: sender.number,
        sender_lid: sender.lid,
        sender_name: msg.pushName || null,
        timestamp: toIsoTimestamp(msg.messageTimestamp),
      };
    }

    return {
      id: key.id,
      chat_jid: chatJid,
      is_group: isGroup,
      group_id: isGroup ? chatJid : null,
      sender_jid: sender.jid,
      sender_number: sender.number,
      sender_lid: sender.lid,
      sender_name: msg.pushName || null,
      text,
      message_type: type,
      timestamp: toIsoTimestamp(msg.messageTimestamp),
    };
  }

  // ---------- Senden ----------

  #requireSocket() {
    if (!this.connected || !this.sock) throw new NotConnectedError();
    return this.sock;
  }

  async resolveNumber(to) {
    const number = normalizeNumber(to);
    const sock = this.#requireSocket();
    const [result] = (await sock.onWhatsApp(number)) || [];
    if (!result?.exists) throw new NotOnWhatsAppError(number);
    return `${number}@s.whatsapp.net`;
  }

  async send(jid, content) {
    const sock = this.#requireSocket();
    const sent = await sock.sendMessage(jid, content);
    this.recentKeys.remember(sent?.key);
    return sent?.key?.id ?? null;
  }

  /** Mit einem Emoji auf eine bekannte Nachricht reagieren ('' entfernt die Reaktion). */
  async react(messageId, emoji) {
    if (typeof messageId !== 'string' || !messageId.trim()) {
      throw new ValidationError(t('Feld "message_id" fehlt', 'Field "message_id" is missing'));
    }
    const text = normalizeEmoji(emoji);
    const key = this.recentKeys.get(messageId.trim());
    if (!key) {
      throw new HttpError(
        404,
        t(
          'Diese Nachricht ist der Bridge nicht (mehr) bekannt. Reagieren geht nur auf die letzten 500 Nachrichten seit dem letzten Start.',
          'This message is not (or no longer) known to the bridge. Reactions only work for the last 500 messages since the last start.',
        ),
        'unknown_message',
      );
    }
    const sock = this.#requireSocket();
    await sock.sendMessage(key.remoteJid, { react: { text, key } });
    return true;
  }

  async getGroups() {
    const sock = this.#requireSocket();
    const groups = await sock.groupFetchAllParticipating();
    return Object.values(groups)
      .map((g) => ({ id: g.id, name: g.subject, participants: g.participants?.length ?? 0 }))
      .sort((a, b) => a.name.localeCompare(b.name, 'de'));
  }
}
