# Flüsterpost Bridge

**Deutsch** · [English](#english)

Verbindet Home Assistant mit WhatsApp, ohne fremde Server.

> ⚠️ Inoffizielle Schnittstelle: WhatsApp kann die Nummer sperren.
> Am besten eine **Zweitnummer** verwenden.

## Erste Schritte

1. App starten und in der Seitenleiste **Flüsterpost** öffnen
   (oder hier oben „Benutzeroberfläche öffnen“).
2. Auf dem Handy in WhatsApp: **Einstellungen → Verknüpfte Geräte → Gerät hinzufügen**
   und den QR-Code scannen.
3. Der Status wechselt auf **Verbunden**.
4. **Wichtig – die App allein reicht nicht:** Die **Integration „Flüsterpost“** installieren (über den **Marketplace** oder von Hand) und unter
   **Einstellungen → Geräte & Dienste → Integration hinzufügen** einrichten.
   Dafür den **API-Schlüssel** von der Flüsterpost-Seite kopieren.

Der QR-Code und der API-Schlüssel stehen zusätzlich im **Protokoll**.
Die Verbindung bleibt nach Neustarts erhalten, ein neuer QR-Code ist nicht nötig.

## Die Seite „Flüsterpost“ in der Seitenleiste

Die Seite erscheint auf Deutsch, wenn in deinem Home-Assistant-Profil Deutsch eingestellt ist,
sonst auf Englisch.

- **Verbindung:** Status, verbundene Nummer, Webhook
- **QR-Code** zum Koppeln (erneuert sich automatisch)
- **API-Schlüssel** anzeigen und kopieren (für die Integration)
- **Testnachricht** an eine Nummer senden
- **Gruppen** mit ihren IDs (für Gruppen-Nachrichten in Automationen)
- **🤖 Assist: Chatte mit deinem Zuhause** (optional, Standard aus):
  WhatsApp-Nachrichten gehen an den bevorzugten Sprachassistenten. Mit Stichwort
  (Auswahl oder eigenes), optional auch in Gruppen und mit 👍 statt Text bei erledigten Befehlen.
- **Beispiel-Automationen** zum Kopieren: Nachricht senden, auf Nachricht reagieren,
  Verbindung überwachen, Assist-Sätze, Reaktionen 👍/👎
- **Abmelden und neu koppeln**

Die Seite ist nur für Administratoren sichtbar und nur über Home Assistant erreichbar.

## Optionen

| Option | Bedeutung |
|---|---|
| `api_key` | Leer lassen = Schlüssel wird erzeugt und im Protokoll angezeigt |
| `webhook_url` | Optional, setzt normalerweise die Integration selbst |
| `log_level` | `trace`, `debug`, `info`, `warn`, `error`, `fatal` |

## Gut zu wissen

- Höchstens **eine Nachricht pro Sekunde** (verringert das Sperrrisiko); weitere warten in einer Warteschlange.
- WhatsApp meldet verknüpfte Geräte ab, wenn das Handy mit dieser Nummer etwa **14 Tage** offline war.
  Die Integration meldet das unter *Einstellungen → Reparaturen*.
- Reaktionen gehen auf die **letzten 500 Nachrichten** seit dem Start der App.
- Die WhatsApp-Sitzung liegt unter `/data` und ist in Backups der App enthalten –
  Backups entsprechend schützen.
- Innerhalb von Home Assistant ist die App unter der Adresse erreichbar, die auf der Flüsterpost-Seite steht
  (lokal installiert `http://local-fluesterpost-bridge:8099`, aus GitHub `http://<kennung>-fluesterpost-bridge:8099`;
  REST-API mit `X-Api-Key`). Die Integration erkennt sie automatisch.

Ausführliche Anleitung: [README auf GitHub](https://github.com/MrHomeTinkerer/fluesterpost#readme)

---

<a id="english"></a>

# Flüsterpost Bridge (English)

Connects Home Assistant to WhatsApp, without third-party servers.

> ⚠️ Unofficial interface: WhatsApp may ban the number.
> Preferably use a **secondary number**.

## Getting started

1. Start the app and open **Flüsterpost** in the sidebar
   (or “Open web UI” above).
2. On your phone in WhatsApp: **Settings → Linked devices → Link a device**
   and scan the QR code.
3. The status changes to **Connected**.
4. **Important – the app alone is not enough:** install the **“Flüsterpost” integration** (via the **Marketplace** or manually) and set it up under
   **Settings → Devices & services → Add integration**.
   Copy the **API key** from the Flüsterpost page for this.

The QR code and the API key are also shown in the **log**.
The connection survives restarts, no new QR code is needed.

## The “Flüsterpost” page in the sidebar

The page is shown in German if German is set in your Home Assistant profile, otherwise in English.

- **Connection:** status, linked number, webhook
- **QR code** for linking (refreshes automatically)
- **API key** to show and copy (for the integration)
- **Test message** to a number
- **Groups** with their IDs (for group messages in automations)
- **🤖 Assist: chat with your home** (optional, off by default):
  WhatsApp messages go to your preferred voice assistant. With a keyword (preset or custom),
  optionally also in groups and with 👍 instead of text for completed commands.
- **Example automations** to copy: send a message, react to a message, monitor the connection,
  Assist sentences, reactions 👍/👎
- **Log out and link again**

The page is only visible to administrators and only reachable through Home Assistant.

## Options

| Option | Meaning |
|---|---|
| `api_key` | Leave empty = a key is generated and shown in the log |
| `webhook_url` | Optional, normally set by the integration itself |
| `log_level` | `trace`, `debug`, `info`, `warn`, `error`, `fatal` |

## Good to know

- At most **one message per second** (reduces the ban risk); further messages wait in a queue.
- WhatsApp unlinks devices when the phone with this number has been offline for about **14 days**.
  The integration reports this under *Settings → Repairs*.
- Reactions work for the **last 500 messages** since the app started.
- The WhatsApp session is stored in `/data` and included in backups of the app –
  protect your backups accordingly.
- Inside Home Assistant the app is reachable at the address shown on the Flüsterpost page
  (installed locally `http://local-fluesterpost-bridge:8099`, from GitHub `http://<id>-fluesterpost-bridge:8099`;
  REST API with `X-Api-Key`). The integration detects it automatically.

Full guide: [README on GitHub](https://github.com/MrHomeTinkerer/fluesterpost/blob/main/README.en.md)
