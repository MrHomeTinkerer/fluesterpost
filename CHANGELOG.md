# Änderungen

## 0.7.1 – App und Integration weisen aufeinander hin

- **Seite der App:** Solange die Integration nicht verbunden ist, erscheint oben „Noch ein Schritt: die Integration
  einrichten“ mit Links zum Marketplace und zum Hinzufügen der Integration.
- **Einrichtungsdialog der Integration:** erkennt die installierte App über den Supervisor, füllt den richtigen Host aus
  (auch bei Installation aus GitHub: `<kennung>-fluesterpost-bridge`) und meldet genau, ob die App nicht installiert
  ist oder nicht läuft – mit Link zum Hinzufügen des App-Repositorys.
- Die Seite der App zeigt ihre tatsächliche interne Adresse.


## 0.7.0 – Englisch, Qualität, Diagnose

App und Integration haben ab jetzt **dieselbe Versionsnummer**.

- **Deutsch und Englisch:** Ist Home Assistant auf Deutsch eingestellt, ist alles auf Deutsch, bei jeder
  anderen Sprache auf Englisch. Betrifft die Seite in der Seitenleiste (nach Sprache des HA-Profils),
  Fehlermeldungen der Bridge, den Blueprint, die Assist-Ersatzantwort und die Gerätemodelle.
- Beispiel-Automationen auf Deutsch (`examples/de/`) und Englisch (`examples/en/`), auch in der Seitenleiste
- Englische README (`README.en.md`), zweisprachige App-Doku und -Beschreibung
- Neue Begriffe von Home Assistant 2026.12: **App** statt Add-on, **Marketplace** statt HACS
- Eigene Meldung, wenn eine Datei für `send_media` größer als 50 MB ist
- Qualität nach der Home-Assistant-Checkliste: `probatio` statt `voluptuous` (HA 2026.12), strikt typgeprüft
  (`mypy --strict`), Testabdeckung 100 %, Status-Sensoren als Diagnose-Entitäten, gemeinsame Basis-Entität,
  Assist-Ersatzantwort aus den Übersetzungen
- README: Abschnitte „Bekannte Einschränkungen“, „Unterstützte Konten“ und „Entfernen“
- **Diagnose-Download** (*Geräte & Dienste → Flüsterpost → ⋮ → Diagnose herunterladen*), ohne Schlüssel,
  Nummern oder Namen
- Benachrichtigungs-Entitäten sind **nicht verfügbar**, solange die App nicht erreichbar oder WhatsApp getrennt ist
- Protokoll-Meldungen von App und Integration auf Englisch


## 0.5.0 (App) / 0.4.0 (Integration) – erste Veröffentlichung

**Add-on „Flüsterpost Bridge“**
- WhatsApp-Verbindung per QR-Code (Baileys 7), Sitzung bleibt über Neustarts erhalten
- Automatischer Wiederaufbau der Verbindung; bei Abmeldung neuer QR-Code
- REST-API mit API-Schlüssel: Senden an Nummern und Gruppen, Medien, Reaktionen, Gruppenliste
- Sende-Bremse (1 Nachricht pro Sekunde, Warteschlange)
- Weiterleitung von Nachrichten, Reaktionen und Statusänderungen an Home Assistant
- Seite in der Seitenleiste: Status, QR-Code, API-Schlüssel, Testnachricht, Gruppen,
  Assist-Einstellungen, Beispiel-Automationen
- Zeitstempel im Protokoll in Ortszeit

**Integration „Flüsterpost“**
- Einrichtung über die Oberfläche, Webhook wird automatisch eingerichtet
- Empfänger (Nummer oder Gruppe) mit eigener Benachrichtigungs-Entität
- Aktionen `send_message`, `send_group_message`, `send_media`, `react`
- Ereignisse `fluesterpost_message_received` und `fluesterpost_reaction_received`, nur von erlaubten Absendern
- Assist per WhatsApp (optional): Stichwort, Gruppen, 👍-Quittung
- Sensor „Status“, Binärsensor „WhatsApp verbunden“, Reparatur-Meldungen
- Blueprint „Flüsterpost: WhatsApp getrennt“ (Push aufs Handy)
- Deutsch und Englisch
- Eigenes Symbol und Logo (Add-on und Integration, auch für den Dunkelmodus)
