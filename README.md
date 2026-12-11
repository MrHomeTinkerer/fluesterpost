<p align="center">
  <img alt="Flüsterpost" src="docs/logo.png" width="420">
</p>

# Flüsterpost

**Deutsch** · [English](README.en.md)

**Selbst gehostete WhatsApp-Anbindung für Home Assistant.**
Kein GREEN-API, keine fremden Server, kein Meta-Business-Account.
*Home Assistant flüstert, WhatsApp kommt an.*

> [!WARNING]
> Flüsterpost nutzt eine **inoffizielle** WhatsApp-Schnittstelle ([Baileys](https://github.com/WhiskeySockets/Baileys)).
> WhatsApp kann Nummern, die so verbunden sind, **sperren**. Verwende am besten eine **Zweitnummer**
> und nicht deine Hauptnummer. Nutzung auf eigene Gefahr. Dieses Projekt steht in keiner Verbindung
> zu WhatsApp oder Meta.

Flüsterpost besteht aus zwei Teilen – **du brauchst beide**:

| Teil | Was es macht |
|---|---|
| **App „Flüsterpost Bridge“** (früher „Add-on“) | Verbindet sich per QR-Code mit WhatsApp (wie WhatsApp Web) und stellt eine lokale REST-API bereit. Mit eigener Seite in der Seitenleiste. |
| **Integration „Flüsterpost“** | Bringt WhatsApp in Home Assistant: Benachrichtigungen, Aktionen, Ereignisse, Sensoren – alles über die Oberfläche einrichtbar. |

Fehlt eines der beiden, weist das andere darauf hin: Die Seite der App zeigt „Noch ein Schritt: die Integration einrichten“,
und der Einrichtungsdialog der Integration meldet, ob die App nicht installiert ist oder nicht läuft.

---

## Inhalt

- [Funktionen](#funktionen)
- [Voraussetzungen](#voraussetzungen)
- [Installation](#installation)
- [Einrichtung](#einrichtung)
- [Nachrichten senden](#nachrichten-senden)
- [Nachrichten empfangen](#nachrichten-empfangen)
- [Reaktionen 👍/👎](#reaktionen-)
- [Assist per WhatsApp](#assist-per-whatsapp)
- [Verbindung überwachen](#verbindung-überwachen)
- [Beispiel-Automationen](#beispiel-automationen)
- [Bekannte Einschränkungen](#bekannte-einschränkungen)
- [Unterstützte Konten](#unterstützte-konten)
- [Entfernen](#entfernen)
- [Sicherheit und Datenschutz](#sicherheit-und-datenschutz)
- [Fehlersuche](#fehlersuche)
- [REST-API der Bridge](#rest-api-der-bridge)
- [Entwicklung](#entwicklung)
- [Lizenz](#lizenz)

---

## Funktionen

- 📤 **Senden** an Nummern und Gruppen – Text, Bilder, Videos, Audio, Dokumente (per URL oder lokaler Datei, z. B. Kamera-Snapshot)
- 🔔 **Benachrichtigungs-Entitäten** pro Empfänger (`notify.send_message`), mit Titel; „nicht verfügbar“, solange WhatsApp getrennt ist
- 📥 **Empfangen**: eingehende Nachrichten lösen das Ereignis `fluesterpost_message_received` aus – **nur von erlaubten Absendern**
- 👍 **Reaktionen** in beide Richtungen: Home Assistant reagiert mit Emoji, und du kannst auf Rückfragen mit 👍/👎 antworten
- 🤖 **Assist per WhatsApp** (optional): schreib deinem Zuhause wie dem Sprachassistenten, mit Stichwort, auch in Gruppen
- 🩺 **Verbindungsüberwachung**: Sensor, Reparatur-Meldungen und Push-Nachricht aufs Handy, Geräte auf der Seite der App auswählbar
- 🖥️ **Seite in der Seitenleiste**: QR-Code, Status, API-Schlüssel, Testnachricht, Gruppen-IDs, Beispiel-Automationen, Assist-Einstellungen
- 🔁 **Neustarts ohne neuen QR-Code**, automatischer Wiederaufbau der Verbindung
- 🐢 **Sende-Bremse**: höchstens eine Nachricht pro Sekunde (verringert das Sperrrisiko), Warteschlange statt Verlust
- 🇩🇪🇬🇧 **Deutsch und Englisch:** Ist Home Assistant auf Deutsch eingestellt, ist alles auf Deutsch; bei jeder anderen Sprache auf Englisch

## Voraussetzungen

- **Home Assistant OS** oder **Supervised** (für die App), mindestens **Home Assistant 2026.12.2**
  (enthält die Korrektur für Sicherheitslücken in der JSON-Bibliothek `orjson`, siehe [Changelog](fluesterpost_bridge/CHANGELOG.md))
- Architektur **amd64** oder **aarch64** (z. B. Raspberry Pi 4/5, Intel/AMD-PCs, VMs)
- Ein Handy mit WhatsApp für die Nummer, die Flüsterpost verwenden soll (am besten eine Zweitnummer).
  Das Handy muss gelegentlich online sein: WhatsApp meldet verknüpfte Geräte ab, wenn das Handy etwa
  **14 Tage** nicht online war.

## Installation

### 1. App (früher „Add-on“)

[![Repository zu Home Assistant hinzufügen](https://my.home-assistant.io/badges/supervisor_add_addon_repository.svg)](https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2FMrHomeTinkerer%2Ffluesterpost)

Oder von Hand:

1. **Einstellungen → Apps**, dort den Store öffnen → **⋮ → Repositories**
2. `https://github.com/MrHomeTinkerer/fluesterpost` hinzufügen
3. **Flüsterpost Bridge** installieren (das Bauen dauert ein paar Minuten) und **starten**
4. **„In Seitenleiste anzeigen“** einschalten

### 2. Integration

**Mit dem Marketplace** (in Home Assistant eingebaut, Nachfolger von HACS):

1. **Marketplace** in der Seitenleiste öffnen → **⋮** → benutzerdefiniertes Repository hinzufügen:
   `https://github.com/MrHomeTinkerer/fluesterpost`, Kategorie **Integration**
2. **Flüsterpost** installieren
3. Home Assistant **neu starten**

> [!NOTE]
> Für benutzerdefinierte Repositories muss der Marketplace mit GitHub verbunden sein
> (*Einstellungen → Geräte & Dienste → Marketplace → Neu konfigurieren*).

**Ohne Marketplace:** Den Ordner `custom_components/fluesterpost` nach `/config/custom_components/` kopieren und Home Assistant neu starten.

## Einrichtung

1. **WhatsApp verbinden:** In der Seitenleiste **Flüsterpost** öffnen. Auf dem Handy in WhatsApp
   **Einstellungen → Verknüpfte Geräte → Gerät hinzufügen** und den QR-Code scannen.
   Der Status wechselt auf **„Verbunden“**.
2. **API-Schlüssel kopieren:** Auf derselben Seite unter **API-Schlüssel** → „Kopieren“.
   (Steht auch im Protokoll der App.)
3. **Integration hinzufügen:** **Einstellungen → Geräte & Dienste → Integration hinzufügen → Flüsterpost**.
   Host und Port (`8099`) sind vorausgefüllt – den Host erkennt die Integration an der installierten App
   (lokal installiert: `local-fluesterpost-bridge`, aus GitHub: `<kennung>-fluesterpost-bridge`). Nur den API-Schlüssel eintragen.
   Fehlt die App oder läuft sie nicht, sagt der Dialog das genau und verlinkt die Installation.
   Den Webhook für eingehende Nachrichten richtet die Integration selbst ein.
4. **Empfänger anlegen:** Bei der Integration **„Empfänger hinzufügen“** → *Telefonnummer* oder *Gruppe*
   (Gruppen werden aus einer Liste gewählt). Jeder Empfänger bekommt eine eigene Entität, z. B. `notify.whatsapp_ich`.
5. **Erlaubte Absender festlegen:** Bei der Integration **„Konfigurieren“** → deine Empfänger aus der Liste
   anhaken oder Nummern (z. B. `49171…`), Gruppen-IDs (`…@g.us`) bzw. LIDs (`…@lid`) eintippen. **Ohne Eintrag kommt keine Nachricht in Home Assistant an.**

### App-Optionen

| Option | Bedeutung |
|---|---|
| `api_key` | Leer lassen → wird beim ersten Start zufällig erzeugt |
| `webhook_url` | Optional, setzt normalerweise die Integration selbst |
| `log_level` | `trace`, `debug`, `info` (Standard), `warn`, `error`, `fatal` |

## Nachrichten senden

**Über einen Empfänger (Benachrichtigung):**

```yaml
action: notify.send_message
target:
  entity_id: notify.whatsapp_ich
data:
  title: "Waschmaschine"
  message: "Die Wäsche ist fertig! 🧺"
```

Der Titel erscheint **fett** über der Nachricht.

**Über die Aktionen der Integration:**

| Aktion | Felder |
|---|---|
| `fluesterpost.send_message` | `to` (Nummer, international), `message` |
| `fluesterpost.send_group_message` | `group_id`, `message` |
| `fluesterpost.send_media` | `to` **oder** `group_id`; `url` **oder** `file`; optional `caption`, `filename` |
| `fluesterpost.react` | `message_id`, `emoji` (Standard 👍, leer = Reaktion entfernen) |

Alle `send_*`-Aktionen geben auf Wunsch die `message_id` zurück (`response_variable`).

```yaml
action: fluesterpost.send_media
data:
  group_id: "120363012345678901@g.us"
  file: /config/www/snapshot.jpg
  caption: "Jemand steht vor der Tür"
```

Lokale Dateien müssen unter [`allowlist_external_dirs`](https://www.home-assistant.io/integrations/homeassistant/#allowlist_external_dirs)
freigegeben sein. Gruppen-IDs stehen auf der Flüsterpost-Seite in der Seitenleiste.

## Nachrichten empfangen

Jede Nachricht eines **erlaubten Absenders** löst das Ereignis `fluesterpost_message_received` aus:

| Feld | Inhalt |
|---|---|
| `sender` | Nummer des Absenders (z. B. `491711234567`) |
| `sender_name` | Anzeigename in WhatsApp |
| `sender_lid` | WhatsApp-LID (falls die Nummer nicht bekannt ist) |
| `text` | Text bzw. Bildunterschrift |
| `is_group`, `group_id` | Gruppennachricht ja/nein, Gruppen-ID |
| `timestamp` | Zeitpunkt (ISO 8601) |
| `message_id` | ID der Nachricht (z. B. für `fluesterpost.react`) |
| `message_type` | z. B. `conversation`, `imageMessage` |
| `assist` | `true`, wenn Assist die Nachricht beantwortet hat |

Zum Ausprobieren: **Entwicklerwerkzeuge → Ereignisse → `fluesterpost_message_received` lauschen**.

## Reaktionen 👍/👎

- **Home Assistant reagiert:** `fluesterpost.react` mit der `message_id` einer empfangenen oder gesendeten Nachricht.
- **Du reagierst:** Jede Reaktion eines erlaubten Absenders löst `fluesterpost_reaction_received` aus
  (`message_id`, `emoji`, `removed`, `target_from_me`, `sender`, `sender_name`, `is_group`, `group_id`, `timestamp`).

Damit lassen sich **Rückfragen** bauen – siehe [`examples/rueckfrage_mit_reaktion.yaml`](examples/de/rueckfrage_mit_reaktion.yaml).
Wichtig: Dafür `fluesterpost.send_message` verwenden (nicht `notify`), denn nur die Aktion liefert die `message_id`.

Reagieren geht auf die **letzten 500 Nachrichten** seit dem letzten Start der App.

## Assist per WhatsApp

Optional, in der Seitenleiste ein- und ausschaltbar (Standard: aus). Dann beantwortet dein
**bevorzugter Sprachassistent** (Einstellungen → Sprachassistenten) WhatsApp-Nachrichten – genau wie bei der Sprachsteuerung.

- **Stichwort** (Auswahl oder eigenes, z. B. „Haus“): Nur Nachrichten wie „Haus, mach das Licht aus“ gehen an Assist.
  So kommen sich Assist und eigene Automationen nicht in die Quere.
- **Gruppenchats** (optional): nur mit Stichwort, Antwort geht in die Gruppe.
- **Erledigte Befehle nur mit 👍 bestätigen** (optional): statt „Licht ausgeschaltet“ kommt ein Daumen.
  Fragen und Fehler werden weiter als Text beantwortet.
- Rückfragen von Assist („Welches Licht?“) funktionieren im selben Chat weiter.
- Assist antwortet nur **erlaubten Absendern** und steuert nur, was für Assist **freigegeben** ist.

> [!TIP]
> Der eingebaute Assistent beantwortet „Wie warm ist es im …?“ nur mit **Thermostaten**.
> Mit [`examples/temperatur_im_raum.yaml`](examples/de/temperatur_im_raum.yaml) nutzt er auch Temperatursensoren.

## Verbindung überwachen

- **Binärsensor „WhatsApp verbunden“** (aus = getrennt, abgemeldet oder App nicht erreichbar)
- **Sensor „Status“** (`connected`, `qr`, `connecting`, `disconnected`, `logged_out`, `starting`)
- **Reparatur-Meldungen** unter *Einstellungen → Reparaturen*, wenn WhatsApp länger als 5 Minuten
  getrennt ist oder die App nicht erreichbar ist – sie verschwinden von selbst
- **Benachrichtigung aufs Handy:** Auf der Flüsterpost-Seite unter „Benachrichtigung, wenn WhatsApp weg ist“
  die Geräte mit der Home-Assistant-App auswählen. Funktioniert auch, wenn die App Flüsterpost Bridge nicht mehr läuft.
- **Blueprint „Flüsterpost: WhatsApp getrennt“** als Alternative für eigene Abläufe: Push-Nachricht aufs Handy (Home-Assistant-App), Gerät per Auswahl.
  Die Integration legt ihn automatisch unter *Einstellungen → Automationen & Szenen → Blueprints* an
  (auf Deutsch, wenn Home Assistant auf Deutsch eingestellt ist, sonst auf Englisch).

Statusänderungen meldet die Bridge sofort, zusätzlich fragt die Integration alle 60 Sekunden nach.
WhatsApp trennt die Verbindung mehrmals am Tag für ein paar Sekunden. Damit das den Verlauf nicht füllt, zeigen die
Sensoren eine Trennung erst nach 60 Sekunden an („abgemeldet“ und „QR-Code“ sofort).

## Beispiel-Automationen

Alle Vorlagen liegen in [`examples/de/`](examples/de/) (englisch: [`examples/en/`](examples/en/)) und stehen mit Kopieren-Knopf auch auf der Flüsterpost-Seite in der Seitenleiste.
Einfügen: *Automation erstellen → ⋮ → In YAML bearbeiten*.

**Benachrichtigung, wenn die Waschmaschine fertig ist** ([`waschmaschine_fertig.yaml`](examples/de/waschmaschine_fertig.yaml)):

```yaml
alias: "WhatsApp: Waschmaschine fertig"
description: "Schickt eine WhatsApp, wenn die Waschmaschine 3 Minuten lang kaum noch Strom braucht."
mode: single
triggers:
  - trigger: numeric_state
    entity_id: sensor.waschmaschine_leistung
    below: 5
    for:
      minutes: 3
actions:
  - action: notify.send_message
    target:
      entity_id: notify.whatsapp_ich
    data:
      title: "Waschmaschine"
      message: "Die Wäsche ist fertig! 🧺"
```

**Auf „Licht aus“ reagieren – nur von erlaubten Nummern** ([`licht_aus_per_whatsapp.yaml`](examples/de/licht_aus_per_whatsapp.yaml)):

```yaml
alias: "WhatsApp: Licht aus per Nachricht"
description: "Schaltet das Licht aus, wenn ein erlaubter Absender „Licht aus“ schreibt, und antwortet."
mode: single
triggers:
  - trigger: event
    event_type: fluesterpost_message_received
conditions:
  - condition: template
    value_template: "{{ trigger.event.data.text | trim | lower == 'licht aus' }}"
actions:
  - action: light.turn_off
    target:
      entity_id: light.wohnzimmer
  - action: fluesterpost.send_message
    data:
      to: "{{ trigger.event.data.sender }}"
      message: "Erledigt, das Licht ist aus. 💡"
```

> [!IMPORTANT]
> Die Prüfung „nur erlaubte Nummern“ übernimmt die Integration: Nachrichten anderer Absender lösen
> das Ereignis gar nicht erst aus. Trotzdem gilt: Nur Absender eintragen, denen du die Steuerung deines Zuhauses anvertraust.

Weitere Vorlagen: [`rueckfrage_mit_reaktion.yaml`](examples/de/rueckfrage_mit_reaktion.yaml) (Rückfrage mit 👍/👎),
[`temperatur_im_raum.yaml`](examples/de/temperatur_im_raum.yaml) (Assist-Sätze für Temperatursensoren).

## Bekannte Einschränkungen

- **Inoffizielle Schnittstelle:** WhatsApp kann die Nummer sperren; Änderungen bei WhatsApp können Flüsterpost
  zeitweise lahmlegen, bis Baileys angepasst ist.
- **Ein WhatsApp-Konto pro Home Assistant** (eine Bridge, eine Integration).
- Das Handy mit der Nummer muss etwa **alle 14 Tage online** sein, sonst meldet WhatsApp die Bridge ab.
- **Empfangen:** Text und Bildunterschriften. Bilder, Sprachnachrichten und Dateien selbst werden nicht gespeichert.
- **Reaktionen** nur auf die letzten 500 Nachrichten seit dem Start der App.
- **Die App** braucht Home Assistant OS oder Supervised (für Home Assistant Container gibt es keine Apps).
- **Home Assistant mit eigenem SSL-Zertifikat** (`ssl_certificate`): Die interne Webhook-URL passt nicht zum Zertifikat.
- Der **eingebaute Assistent** versteht nur feste Satzmuster (siehe Assist-Sätze); freie Sätze brauchen einen KI-Agenten.

## Unterstützte Konten

- Normale **WhatsApp-Konten** und Konten der **WhatsApp Business App**, verbunden als „verknüpftes Gerät“.
- **Nicht** die WhatsApp Business **API** (Cloud API) von Meta.

## Entfernen

1. **Integration:** *Einstellungen → Geräte & Dienste → Flüsterpost → ⋮ → Löschen*.
   Die Webhook-URL in der Bridge wird dabei automatisch zurückgesetzt.
2. Installiert über den Marketplace: dort **Flüsterpost → Deinstallieren**; sonst den Ordner
   `custom_components/fluesterpost` löschen. Danach Home Assistant neu starten.
3. **App:** *Einstellungen → Apps → Flüsterpost Bridge → Deinstallieren* (löscht auch die gespeicherte WhatsApp-Sitzung).
4. **Auf dem Handy:** WhatsApp → *Einstellungen → Verknüpfte Geräte* → das Gerät (Chrome/Ubuntu) **abmelden**.
5. Optional: eigene Automationen und den Blueprint unter *Einstellungen → Automationen & Szenen → Blueprints* löschen.

## Sicherheit und Datenschutz

- Alles läuft **lokal** in deinem Home Assistant. Nachrichten gehen direkt zwischen der Bridge und WhatsApp.
- Die REST-API der Bridge verlangt einen **API-Schlüssel** (`X-Api-Key`) und ist nur im internen
  Home-Assistant-Netz erreichbar (Port 8099 ist nach außen standardmäßig geschlossen).
- Die Seite in der Seitenleiste ist nur über Home Assistant (Ingress) und nur für Administratoren erreichbar.
  Sie erscheint in der Sprache deines Home-Assistant-Profils (Deutsch, sonst Englisch).
- Der Webhook für eingehende Nachrichten ist auf das lokale Netz beschränkt (`local_only`).
- Eingehende Nachrichten erreichen Home Assistant **nur von erlaubten Absendern**.
- Die WhatsApp-Sitzung liegt in der App unter `/data` und ist in Backups der App enthalten.
  Wer ein solches Backup hat, kann die Sitzung übernehmen – Backups entsprechend schützen.

## Fehlersuche

| Problem | Lösung |
|---|---|
| QR-Code erscheint nicht | Protokoll der App prüfen; Seite in der Seitenleiste neu laden |
| „WhatsApp ist nicht verbunden“ | Status auf der Flüsterpost-Seite prüfen, ggf. QR-Code neu scannen |
| Reparatur „WhatsApp neu koppeln“ | Handy mit der Nummer war zu lange offline oder Gerät wurde in WhatsApp entfernt → QR neu scannen |
| Eingehende Nachrichten kommen nicht an | Absender unter „Konfigurieren → Erlaubte Absender“ eingetragen? Webhook-URL steht ebenfalls dort |
| „Die Nummer ist nicht bei WhatsApp registriert“ | Nummer international ohne führende 0 angeben (`49171…`) |
| Reaktion: „Nachricht nicht (mehr) bekannt“ | Nur die letzten 500 Nachrichten seit dem Start der App sind bekannt |
| Home Assistant nutzt SSL direkt (`ssl_certificate`) | Die Webhook-URL `https://homeassistant:…` passt dann nicht zum Zertifikat – bekannte Einschränkung |

Mehr Details: App-Option `log_level: debug`. Für Fehlerberichte: *Einstellungen → Geräte & Dienste → Flüsterpost → ⋮ →
Diagnose herunterladen* – Schlüssel, Nummern und Namen sind darin unkenntlich gemacht.

## REST-API der Bridge

Für eigene Werkzeuge; alle Aufrufe brauchen den Header `X-Api-Key`. Fehlermeldungen kommen auf Deutsch,
wenn die Anfrage Deutsch verlangt (`X-Language: de` oder `Accept-Language: de…`), sonst auf Englisch.

| Methode | Pfad | Zweck |
|---|---|---|
| `GET` | `/status` | Verbindungsstatus, eigene Nummer, Warteschlange |
| `GET` | `/qr` | QR-Code als PNG (Schlüssel auch als `?api_key=` möglich) |
| `POST` | `/send` | `{ "to": "49171…", "message": "…" }` |
| `POST` | `/send/group` | `{ "group_id": "…@g.us", "message": "…" }` |
| `POST` | `/send/media` | `to` oder `group_id`; `url` oder `base64` (+ `mimetype`); optional `caption`, `filename` |
| `POST` | `/react` | `{ "message_id": "…", "emoji": "👍" }` |
| `GET` | `/groups` | Gruppen mit ID, Name, Mitgliederzahl |
| `GET`/`PUT` | `/webhook` | Webhook-URL lesen/setzen |

Fehler kommen immer als `{ "success": false, "error": "…", "code": "…" }`.

## Entwicklung

```text
fluesterpost/
├── repository.yaml                 # App-Repository
├── fluesterpost_bridge/            # App (Node.js, Baileys)
│   ├── src/                        # Bridge, REST-API, Seitenleiste
│   └── test/                       # node:test
├── custom_components/fluesterpost/ # Integration (Python)
├── tests/integration/              # pytest-homeassistant-custom-component
├── examples/de, examples/en        # Beispiel-Automationen (getestet)
└── tools/sync_examples.py          # überträgt die Beispiele in die Seitenleiste
```

- **Bridge:** `cd fluesterpost_bridge && npm ci && npm test && npm run lint`
- **Integration:** `ruff check . && ruff format --check .`, `mypy custom_components/fluesterpost` (strikt, siehe `mypy.ini`) und die Tests mit
  `pytest-homeassistant-custom-component`. Home Assistant 2026.12 ersetzt `httpx` durch `httpx2`;
  deshalb Home Assistant vor pytest laden: `python -c "import homeassistant, sys, pytest; sys.exit(pytest.main())"`

## Lizenz

[MIT](LICENSE). Flüsterpost nutzt [Baileys](https://github.com/WhiskeySockets/Baileys) (MIT).
WhatsApp ist eine Marke von Meta Platforms, Inc.; dieses Projekt ist davon unabhängig.
