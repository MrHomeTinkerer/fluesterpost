# Changelog

Deutsch und Englisch · German and English. App und Integration haben dieselbe Versionsnummer ·
The app and the integration share one version number.

## 0.8.1 – Mindestversion Home Assistant 2026.12.2 (Sicherheit) · Minimum version Home Assistant 2026.12.2 (security)

Bitte zuerst **Home Assistant auf 2026.12.2 oder neuer** aktualisieren ·
Please update **Home Assistant to 2026.12.2 or newer** first.

**Deutsch**
- **Flüsterpost setzt jetzt Home Assistant 2026.12.2 voraus.**
- **Warum?** In `orjson`, der Bibliothek, mit der Home Assistant JSON liest und schreibt, wurden kritische
  Sicherheitslücken bekannt. Home Assistant 2026.12.2 verwendet stattdessen `meteorjson`, eine korrigierte Variante von
  Trail of Bits ([Änderung #197772](https://github.com/home-assistant/core/pull/197772)).
- **Was hat Flüsterpost damit zu tun?** Flüsterpost bindet `orjson` nicht selbst ein, und die App (Node.js) ist nicht
  betroffen. Die Integration nutzt aber die JSON-Funktionen von Home Assistant, und darüber laufen auch Texte aus
  WhatsApp-Nachrichten, also Inhalte von anderen. Deshalb soll Flüsterpost nur mit der korrigierten Version laufen.
- Am Funktionsumfang ändert sich nichts.

**English**
- **Flüsterpost now requires Home Assistant 2026.12.2.**
- **Why?** Critical security vulnerabilities were disclosed in `orjson`, the library Home Assistant used to read and
  write JSON. Home Assistant 2026.12.2 uses `meteorjson` instead, a fixed fork by Trail of Bits
  ([change #197772](https://github.com/home-assistant/core/pull/197772)).
- **How does this concern Flüsterpost?** Flüsterpost does not include `orjson` itself, and the app (Node.js) is not
  affected. However, the integration uses Home Assistant's JSON functions, and these also process text from WhatsApp
  messages, i.e. content from other people. That is why Flüsterpost should only run with the fixed version.
- No changes to the features.

## 0.8.0 – Benachrichtigung bei Ausfall, ruhiger Verlauf · Outage notification, quieter history

Bitte App **und** Integration aktualisieren, danach Home Assistant neu starten ·
Please update both the app **and** the integration, then restart Home Assistant.

**Deutsch**
- **Neu: Benachrichtigung, wenn WhatsApp weg ist.** Auf der Seite der App wählst du die Handys und Tablets mit der
  Home-Assistant-App aus, die eine Nachricht bekommen. Wartezeit einstellbar, auf Wunsch auch eine Meldung, wenn die
  Verbindung wieder steht, dazu ein Knopf zum Testen. Verschickt wird sie von der Integration, also auch dann, wenn die App selbst nicht
  mehr läuft. Wer schon den Blueprint „WhatsApp getrennt“ benutzt, sollte nur eins von beidem einschalten.
- **Kurze Aussetzer füllen den Verlauf nicht mehr:** WhatsApp trennt die Verbindung mehrmals am Tag für ein paar
  Sekunden. Die Sensoren zeigen das erst an, wenn die Verbindung länger als 60 Sekunden weg ist. „Abgemeldet“ und
  „Wartet auf QR-Scan“ erscheinen weiterhin sofort.

**English**
- **New: notification when WhatsApp is disconnected.** On the app page you pick the phones and tablets with the Home
  Assistant app that get a notification. Adjustable delay, optionally also a message when the connection is back, and
  a test button. The integration sends it, so it also works when the app itself is no longer running. If you already use the
  “WhatsApp disconnected” blueprint, only enable one of the two.
- **Short dropouts no longer fill the history:** WhatsApp drops the connection for a few seconds several times a day.
  The sensors only show this once the connection has been down for more than 60 seconds. “Logged out” and “Waiting for
  QR scan” still appear immediately.

## 0.7.3

**Deutsch**
- Integration: Bei „Erlaubte Absender“ (Optionen) stehen deine angelegten Empfänger jetzt mit Namen zur Auswahl. Nummern oder Gruppen-IDs muss man nicht mehr abtippen. Eigene Werte (Nummern, Gruppen-IDs, LIDs) kann man weiterhin eintippen.
- App: keine Änderungen (gleiche Versionsnummer wie die Integration).

**English**
- Integration: “Allowed senders” (options) now lets you pick your recipients by name. No more typing numbers or group IDs. You can still type your own values (numbers, group IDs, LIDs).
- App: no changes (same version number as the integration).

## 0.7.2

**Deutsch**
- Dieser Changelog wird jetzt beim Update der App in Home Assistant angezeigt (Tab „Changelog“).
- Changelog auf Deutsch und Englisch.

**English**
- This changelog is now shown in Home Assistant when updating the app (“Changelog” tab).
- Changelog in German and English.

## 0.7.1 – App und Integration weisen aufeinander hin · App and integration point to each other

**Deutsch**
- **Seite der App:** Solange die Integration nicht verbunden ist, erscheint oben „Noch ein Schritt: die Integration
  einrichten“ mit Links zum Marketplace und zum Hinzufügen der Integration.
- **Einrichtungsdialog der Integration:** erkennt die installierte App über den Supervisor, füllt den richtigen Host aus
  (auch bei Installation aus GitHub: `<kennung>-fluesterpost-bridge`) und meldet genau, ob die App nicht installiert
  ist oder nicht läuft – mit Link zum Hinzufügen des App-Repositorys.
- Die Seite der App zeigt ihre tatsächliche interne Adresse.

**English**
- **App page:** while the integration is not connected, “One more step: set up the integration” appears at the top,
  with links to the Marketplace and to adding the integration.
- **Integration setup:** detects the installed app through the Supervisor, prefills the correct host (also when
  installed from GitHub: `<id>-fluesterpost-bridge`) and tells you whether the app is not installed or not running –
  with a link to add the app repository.
- The app page shows its actual internal address.

## 0.7.0 – Englisch, Qualität, Diagnose · English, quality, diagnostics

**Deutsch**
- App und Integration haben ab jetzt **dieselbe Versionsnummer**.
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

**English**
- The app and the integration now share **one version number**.
- **German and English:** if Home Assistant is set to German, everything is in German; for every other language in
  English. Applies to the sidebar page (by the language of the HA profile), bridge error messages, the blueprint,
  the Assist fallback answer and the device models.
- Example automations in German (`examples/de/`) and English (`examples/en/`), also on the sidebar page
- English README (`README.en.md`), bilingual app documentation and description
- New Home Assistant 2026.12 terms: **app** instead of add-on, **Marketplace** instead of HACS
- Own message when a file for `send_media` is larger than 50 MB
- Quality per the Home Assistant checklist: `probatio` instead of `voluptuous` (HA 2026.12), strictly type-checked
  (`mypy --strict`), 100 % test coverage, status sensors as diagnostic entities, shared base entity,
  Assist fallback answer from the translations
- README: sections “Known limitations”, “Supported accounts” and “Removal”
- **Diagnostics download** (*Devices & services → Flüsterpost → ⋮ → Download diagnostics*), without keys,
  numbers or names
- Notify entities are **unavailable** while the app is unreachable or WhatsApp is disconnected
- Log messages of the app and the integration in English

## 0.5.0 (App) / 0.4.0 (Integration) – erste Veröffentlichung · first release

**Deutsch**

*App „Flüsterpost Bridge“*
- WhatsApp-Verbindung per QR-Code (Baileys 7), Sitzung bleibt über Neustarts erhalten
- Automatischer Wiederaufbau der Verbindung; bei Abmeldung neuer QR-Code
- REST-API mit API-Schlüssel: Senden an Nummern und Gruppen, Medien, Reaktionen, Gruppenliste
- Sende-Bremse (1 Nachricht pro Sekunde, Warteschlange)
- Weiterleitung von Nachrichten, Reaktionen und Statusänderungen an Home Assistant
- Seite in der Seitenleiste: Status, QR-Code, API-Schlüssel, Testnachricht, Gruppen,
  Assist-Einstellungen, Beispiel-Automationen
- Zeitstempel im Protokoll in Ortszeit

*Integration „Flüsterpost“*
- Einrichtung über die Oberfläche, Webhook wird automatisch eingerichtet
- Empfänger (Nummer oder Gruppe) mit eigener Benachrichtigungs-Entität
- Aktionen `send_message`, `send_group_message`, `send_media`, `react`
- Ereignisse `fluesterpost_message_received` und `fluesterpost_reaction_received`, nur von erlaubten Absendern
- Assist per WhatsApp (optional): Stichwort, Gruppen, 👍-Quittung
- Sensor „Status“, Binärsensor „WhatsApp verbunden“, Reparatur-Meldungen
- Blueprint „Flüsterpost: WhatsApp getrennt“ (Push aufs Handy)
- Eigenes Symbol und Logo (App und Integration, auch für den Dunkelmodus)

**English**

*App “Flüsterpost Bridge”*
- WhatsApp connection via QR code (Baileys 7), the session survives restarts
- Automatic reconnect; new QR code after a logout
- REST API with API key: send to numbers and groups, media, reactions, group list
- Send throttle (1 message per second, queue)
- Forwarding of messages, reactions and status changes to Home Assistant
- Sidebar page: status, QR code, API key, test message, groups, Assist settings, example automations
- Log timestamps in local time

*Integration “Flüsterpost”*
- Set up through the UI, the webhook is set up automatically
- Recipients (number or group) with their own notify entity
- Actions `send_message`, `send_group_message`, `send_media`, `react`
- Events `fluesterpost_message_received` and `fluesterpost_reaction_received`, only from allowed senders
- Assist via WhatsApp (optional): keyword, groups, 👍 confirmation
- “Status” sensor, “WhatsApp connected” binary sensor, repair issues
- Blueprint “Flüsterpost: WhatsApp disconnected” (push notification to the phone)
- Own icon and logo (app and integration, also for dark mode)
