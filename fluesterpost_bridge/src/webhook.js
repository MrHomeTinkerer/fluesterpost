// Leitet Ereignisse (eingehende Nachrichten) per HTTP-POST an die Webhook-URL weiter.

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
      logger?.warn({ status: res.status, attempt }, 'Webhook antwortet mit Fehlerstatus');
      // 4xx (z. B. Webhook nicht registriert) wird nicht wiederholt.
      if (res.status >= 400 && res.status < 500) return false;
    } catch (err) {
      logger?.warn({ err: err.message, attempt }, 'Webhook nicht erreichbar');
    }
    if (attempt < retries) await sleep(1000 * 2 ** (attempt - 1));
  }
  return false;
}
