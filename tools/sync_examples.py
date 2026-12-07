#!/usr/bin/env python3
"""Überträgt die Beispiel-Automationen aus examples/ in die Seitenleiste.

Jedes <pre data-example="de/datei.yaml" data-marks="a|b"> in
fluesterpost_bridge/src/ui/index.html bekommt den Inhalt der Datei (HTML-sicher),
die in data-marks genannten Stellen werden mit <mark> hervorgehoben.
Aufruf im Projektordner: python3 tools/sync_examples.py
Der Test fluesterpost_bridge/test/examples.test.js prüft, dass Seite und Dateien übereinstimmen.
"""

import html
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
PAGE = ROOT / "fluesterpost_bridge/src/ui/index.html"
EXAMPLES = ROOT / "examples"

PRE = re.compile(
    r'(<pre id="[^"]+" data-lang="[^"]+" '
    r'data-example="([^"]+)" data-marks="([^"]*)">)(.*?)(</pre>)',
    re.S,
)


def render(match: re.Match) -> str:
    """Inhalt eines <pre>-Blocks aus der Beispieldatei erzeugen."""
    start, file, marks, _old, end = match.groups()
    text = html.escape((EXAMPLES / file).read_text(encoding="utf-8"), quote=False)
    for mark in filter(None, marks.split("|")):
        if html.escape(mark, quote=False) not in text:  # Tippfehler in data-marks erkennen
            raise SystemExit(f"Markierung „{mark}“ nicht in {file} gefunden")
        text = text.replace(
            html.escape(mark, quote=False), f"<mark>{html.escape(mark, quote=False)}</mark>"
        )
    return f"{start}{text}{end}"


page = PAGE.read_text(encoding="utf-8")
new, count = PRE.subn(render, page)
PAGE.write_text(new, encoding="utf-8")
print(f"{count} Vorlagen übertragen")
