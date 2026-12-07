// Fehlerklassen mit HTTP-Statuscode, damit routes.js sie einheitlich beantworten kann.

export class HttpError extends Error {
  constructor(status, message, code) {
    super(message);
    this.status = status;
    this.code = code;
  }
}

export class ValidationError extends HttpError {
  constructor(message) {
    super(400, message, 'invalid_request');
  }
}

export class NotConnectedError extends HttpError {
  constructor() {
    super(503, 'WhatsApp ist nicht verbunden', 'not_connected');
  }
}

export class NotOnWhatsAppError extends HttpError {
  constructor(number) {
    super(404, `Die Nummer ${number} ist nicht bei WhatsApp registriert`, 'not_on_whatsapp');
  }
}

export class QueueFullError extends HttpError {
  constructor() {
    super(429, 'Zu viele Nachrichten in der Warteschlange, bitte später erneut versuchen', 'queue_full');
  }
}
