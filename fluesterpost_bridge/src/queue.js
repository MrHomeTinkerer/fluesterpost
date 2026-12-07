// Einfaches Rate-Limit: Sendeaufträge laufen nacheinander mit Mindestabstand
// (Standard 1 Sekunde), um WhatsApp-Sperren zu vermeiden.

import { QueueFullError } from './errors.js';

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

export class SendQueue {
  constructor({ intervalMs = 1000, maxPending = 50 } = {}) {
    this.intervalMs = intervalMs;
    this.maxPending = maxPending;
    this.pending = 0;
    this.lastRun = 0;
    this.tail = Promise.resolve();
  }

  get length() {
    return this.pending;
  }

  run(task) {
    if (this.pending >= this.maxPending) {
      return Promise.reject(new QueueFullError());
    }
    this.pending += 1;
    const result = this.tail.then(async () => {
      const wait = this.lastRun + this.intervalMs - Date.now();
      if (wait > 0) await sleep(wait);
      try {
        return await task();
      } finally {
        this.lastRun = Date.now();
        this.pending -= 1;
      }
    });
    // Fehler eines Auftrags dürfen die Kette nicht abbrechen.
    this.tail = result.catch(() => {});
    return result;
  }
}
