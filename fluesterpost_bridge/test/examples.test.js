import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { test } from 'node:test';
import { fileURLToPath } from 'node:url';

// Die Vorlagen auf der Seite müssen exakt den geprüften Dateien in examples/ entsprechen
// (diese werden in tests/integration/test_examples.py gegen das HA-Schema validiert).
// Abgleich: python3 tools/sync_examples.py
const here = path.dirname(fileURLToPath(import.meta.url));
const html = fs.readFileSync(path.join(here, '../src/ui/index.html'), 'utf8');
const examples = path.join(here, '../../examples');

const unescape = (s) =>
  s.replace(/<[^>]+>/g, '').replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&quot;/g, '"').replace(/&amp;/g, '&');

const blocks = [...html.matchAll(/<pre id="([^"]+)" data-lang="(de|en)" data-example="([^"]+)" data-marks="[^"]*">([\s\S]*?)<\/pre>/g)];

test('Jede Vorlage auf der Seite entspricht ihrer Datei in examples/', () => {
  assert.equal(blocks.length, 8, 'erwartet: 4 Vorlagen × 2 Sprachen');
  for (const [, id, lang, file, content] of blocks) {
    assert.ok(file.startsWith(`${lang}/`), `${id}: Sprache passt nicht zur Datei ${file}`);
    assert.equal(unescape(content), fs.readFileSync(path.join(examples, file), 'utf8'), `${id} ≠ ${file}`);
  }
});

test('Jede Vorlage gibt es auf Deutsch und Englisch, mit passendem Kopieren-Knopf', () => {
  const ids = new Set(blocks.map(([, id]) => id));
  for (const [, base] of html.matchAll(/data-copy="([^"]+)"/g)) {
    assert.ok(ids.has(`${base}-de`), `${base}-de fehlt`);
    assert.ok(ids.has(`${base}-en`), `${base}-en fehlt`);
  }
});

test('Zu jedem deutschen Textbaustein gibt es einen englischen (gleich viele data-lang)', () => {
  const de = (html.match(/data-lang="de"/g) || []).length;
  const en = (html.match(/data-lang="en"/g) || []).length;
  assert.equal(de, en);
});
