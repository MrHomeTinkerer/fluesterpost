// Zeitstempel fürs Log in Ortszeit (Zeitzone aus TZ, die der Supervisor setzt),
// damit die Bridge-Zeilen zu den übrigen Home-Assistant-Logs passen.

const pad = (n, len = 2) => String(Math.abs(n)).padStart(len, '0');

export function localIsoTime(date = new Date()) {
  const offset = -date.getTimezoneOffset();
  const sign = offset >= 0 ? '+' : '-';
  return (
    `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}` +
    `T${pad(date.getHours())}:${pad(date.getMinutes())}:${pad(date.getSeconds())}` +
    `.${pad(date.getMilliseconds(), 3)}${sign}${pad(Math.floor(Math.abs(offset) / 60))}:${pad(Math.abs(offset) % 60)}`
  );
}

/** Für pino: `timestamp: pinoLocalTime` */
export const pinoLocalTime = () => `,"time":"${localIsoTime()}"`;
