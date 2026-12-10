// Leitet Ereignisse (eingehende Nachrichten) per HTTP-POST an die Webhook-URL weiter.

import { HttpError } from './errors.js';
import { t } from './i18n.js';

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

export async function postWebhook(url, body, { logger, retries = 3, timeoutMs = 10000, fetchImpl = fetch } = {}) {
  for (let attempt = 1; attempt <= retries; attempt += 1) {
    try {
      const res = await fetchImpl(url, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
        signal: AbortSignal.timeout(timeoutMs),
      });
      if (res.ok) return true;
      logger?.warn({ status: res.status, attempt }, 'Webhook returned an error status');
      // 4xx (z. B. Webhook nicht registriert) wird nicht wiederholt.
      if (res.status >= 400 && res.status < 500) return false;
    } catch (err) {
      logger?.warn({ err: err.message, attempt }, 'Webhook not reachable');
    }
    if (attempt < retries) await sleep(1000 * 2 ** (attempt - 1));
  }
  return false;
}

/**
 * Fragt die Integration etwas über den Webhook und liefert ihre JSON-Antwort.
 * Wirft einen HttpError mit verständlicher Meldung, wenn das nicht klappt.
 */
export async function requestWebhook(url, body, { timeoutMs = 45000, fetchImpl = fetch } = {}) {
  if (!url) {
    throw new HttpError(
      409,
      t('Die Flüsterpost-Integration ist noch nicht eingerichtet', 'The Flüsterpost integration is not set up yet'),
      'integration_missing',
    );
  }
  let res;
  let text;
  try {
    res = await fetchImpl(url, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
      signal: AbortSignal.timeout(timeoutMs),
    });
    text = await res.text();
  } catch {
    res = null;
  }
  if (!res?.ok) {
    throw new HttpError(
      502,
      t('Home Assistant ist gerade nicht erreichbar', 'Home Assistant is not reachable right now'),
      'home_assistant_unreachable',
    );
  }
  // Nicht geladene oder ältere Integration: Home Assistant antwortet mit 200 ohne Inhalt
  try {
    const data = JSON.parse(text);
    if (data && typeof data === 'object') return data;
  } catch {
    // unten behandelt
  }
  throw new HttpError(
    502,
    t(
      'Die Flüsterpost-Integration antwortet nicht. Bitte auf Version 0.8.0 oder neuer aktualisieren und Home Assistant neu starten.',
      'The Flüsterpost integration does not respond. Please update it to version 0.8.0 or newer and restart Home Assistant.',
    ),
    'integration_outdated',
  );
}
