import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { test } from 'node:test';
import { fileURLToPath } from 'node:url';

// Die Vorlagen auf der Seite müssen exakt den geprüften Dateien in examples/ entsprechen
// (diese werden in tests/integration/test_examples.py gegen das HA-Schema validiert).
const here = path.dirname(fileURLToPath(import.meta.url));
const html = fs.readFileSync(path.join(here, '../src/ui/index.html'), 'utf8');
const examples = path.join(here, '../../examples');

function preText(id) {
  const m = html.match(new RegExp(`<pre id="${id}">([\\s\\S]*?)</pre>`));
  assert.ok(m, `<pre id="${id}"> fehlt`);
  // Wie textContent im Browser: Tags entfernen, Entities auflösen
  return m[1]
    .replace(/<[^>]+>/g, '')
    .replace(/&lt;/g, '<')
    .replace(/&gt;/g, '>')
    .replace(/&quot;/g, '"')
    .replace(/&amp;/g, '&');
}

test('Vorlage „Senden“ entspricht examples/waschmaschine_fertig.yaml', () => {
  assert.equal(preText('code-send'), fs.readFileSync(path.join(examples, 'waschmaschine_fertig.yaml'), 'utf8'));
});

test('Vorlage „Empfangen“ entspricht examples/licht_aus_per_whatsapp.yaml', () => {
  assert.equal(
    preText('code-receive'),
    fs.readFileSync(path.join(examples, 'licht_aus_per_whatsapp.yaml'), 'utf8'),
  );
});

test('Vorlage „Assist-Sätze“ entspricht examples/temperatur_im_raum.yaml', () => {
  assert.equal(preText('code-temp'), fs.readFileSync(path.join(examples, 'temperatur_im_raum.yaml'), 'utf8'));
});

test('Vorlage „Reaktionen“ entspricht examples/rueckfrage_mit_reaktion.yaml', () => {
  assert.equal(preText('code-react'), fs.readFileSync(path.join(examples, 'rueckfrage_mit_reaktion.yaml'), 'utf8'));
});
