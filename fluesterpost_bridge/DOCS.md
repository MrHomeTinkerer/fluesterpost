# Flüsterpost Bridge

Verbindet Home Assistant mit WhatsApp, ohne fremde Server.

> ⚠️ Inoffizielle Schnittstelle: WhatsApp kann die Nummer sperren.
> Am besten eine **Zweitnummer** verwenden.

## Erste Schritte

1. Add-on starten und in der Seitenleiste **Flüsterpost** öffnen
   (oder hier oben „Benutzeroberfläche öffnen“).
2. Auf dem Handy in WhatsApp: **Einstellungen → Verknüpfte Geräte → Gerät hinzufügen**
   und den QR-Code scannen.
3. Der Status wechselt auf **Verbunden**.
4. Die **Integration „Flüsterpost“** installieren (HACS oder von Hand) und unter
   **Einstellungen → Geräte & Dienste → Integration hinzufügen** einrichten.
   Dafür den **API-Schlüssel** von der Flüsterpost-Seite kopieren.

Der QR-Code und der API-Schlüssel stehen zusätzlich im **Protokoll**.
Die Verbindung bleibt nach Neustarts erhalten, ein neuer QR-Code ist nicht nötig.

## Die Seite „Flüsterpost“ in der Seitenleiste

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
- Reaktionen gehen auf die **letzten 500 Nachrichten** seit dem Start des Add-ons.
- Die WhatsApp-Sitzung liegt unter `/data` und ist in Backups des Add-ons enthalten –
  Backups entsprechend schützen.

## Erreichbarkeit

Innerhalb von Home Assistant: `http://local-fluesterpost-bridge:8099` (REST-API mit `X-Api-Key`).

Ausführliche Anleitung: [README auf GitHub](https://github.com/MrHomeTinkerer/fluesterpost#readme)
