// Zweisprachige Meldungen (Deutsch/Englisch).
// Regel: Ist die bevorzugte Sprache Deutsch → Deutsch, sonst immer Englisch.

/** Meldung in beiden Sprachen. */
export const t = (de, en) => ({ de, en });

/** 'de' oder 'en' aus einem Sprachcode wie „de-DE“, „en“, „fr“. */
export function normalizeLanguage(code) {
  return /^de\b/i.test(String(code || '').trim()) ? 'de' : 'en';
}

/**
 * Sprache einer Anfrage: Header „X-Language“ (setzen Integration und Seitenleiste),
 * sonst die erste Sprache aus „Accept-Language“, sonst Englisch.
 */
export function languageOf(req) {
  const explicit = req.get?.('X-Language');
  if (explicit) return normalizeLanguage(explicit);
  const first = String(req.get?.('Accept-Language') || '').split(',')[0];
  return normalizeLanguage(first);
}

/** Text in der gewünschten Sprache (Strings werden unverändert zurückgegeben). */
export function localize(messages, lang) {
  if (messages && typeof messages === 'object') return messages[lang] ?? messages.en ?? messages.de;
  return String(messages ?? '');
}
