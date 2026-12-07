// Fehlerklassen mit HTTP-Statuscode, damit routes.js sie einheitlich beantworten kann.
// Meldungen sind zweisprachig ({de, en}); ausgegeben wird je nach Sprache der Anfrage.

import { localize, t } from './i18n.js';

export class HttpError extends Error {
  constructor(status, messages, code) {
    super(localize(messages, 'de'));
    this.messages = messages;
    this.status = status;
    this.code = code;
  }

  /** Meldung in 'de' oder 'en'. */
  text(lang) {
    return localize(this.messages, lang);
  }
}

export class ValidationError extends HttpError {
  constructor(messages) {
    super(400, messages, 'invalid_request');
  }
}

export class NotConnectedError extends HttpError {
  constructor() {
    super(503, t('WhatsApp ist nicht verbunden', 'WhatsApp is not connected'), 'not_connected');
  }
}

export class NotOnWhatsAppError extends HttpError {
  constructor(number) {
    super(
      404,
      t(`Die Nummer ${number} ist nicht bei WhatsApp registriert`, `The number ${number} is not registered on WhatsApp`),
      'not_on_whatsapp',
    );
  }
}

export class QueueFullError extends HttpError {
  constructor() {
    super(
      429,
      t(
        'Zu viele Nachrichten in der Warteschlange, bitte später erneut versuchen',
        'Too many messages in the queue, please try again later',
      ),
      'queue_full',
    );
  }
}
