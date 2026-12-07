import assert from 'node:assert/strict';
import { test } from 'node:test';

import { NotConnectedError, ValidationError } from '../src/errors.js';
import { languageOf, localize, normalizeLanguage, t } from '../src/i18n.js';

const req = (headers) => ({ get: (name) => headers[name.toLowerCase()] });

test('Sprachregel: Deutsch → Deutsch, alles andere → Englisch', () => {
  for (const code of ['de', 'de-DE', 'de-AT', 'de-CH', 'DE']) assert.equal(normalizeLanguage(code), 'de', code);
  for (const code of ['en', 'en-US', 'fr', 'nl', 'es-ES', '', undefined, 'deutsch-nicht']) {
    assert.equal(normalizeLanguage(code), 'en', String(code));
  }
});

test('languageOf: X-Language vor Accept-Language, erste Präferenz zählt', () => {
  assert.equal(languageOf(req({ 'x-language': 'de' })), 'de');
  assert.equal(languageOf(req({ 'x-language': 'fr', 'accept-language': 'de-DE' })), 'en');
  assert.equal(languageOf(req({ 'accept-language': 'de-DE,de;q=0.9,en;q=0.8' })), 'de');
  assert.equal(languageOf(req({ 'accept-language': 'en-US,de;q=0.8' })), 'en');
  assert.equal(languageOf(req({ 'accept-language': 'fr-FR,fr;q=0.9' })), 'en');
  assert.equal(languageOf(req({})), 'en');
});

test('Fehler liefern beide Sprachen, .message bleibt deutsch', () => {
  const err = new NotConnectedError();
  assert.equal(err.text('de'), 'WhatsApp ist nicht verbunden');
  assert.equal(err.text('en'), 'WhatsApp is not connected');
  assert.equal(err.message, 'WhatsApp ist nicht verbunden');
  const v = new ValidationError(t('Falsch', 'Wrong'));
  assert.equal(v.text('en'), 'Wrong');
  assert.equal(localize('nur Text', 'en'), 'nur Text');
});
