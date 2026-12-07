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

Der QR-Code und der API-Schlüssel stehen zusätzlich im **Protokoll**.

## Die Seite „Flüsterpost“ in der Seitenleiste

- **Verbindung:** Status, verbundene Nummer, Webhook
- **QR-Code** zum Koppeln (erneuert sich automatisch)
- **API-Schlüssel** anzeigen und kopieren (für die Integration)
- **Testnachricht** an eine Nummer senden
- **Gruppen** mit ihren IDs (für Gruppen-Nachrichten in Automationen)
- **Abmelden und neu koppeln**

Die Seite ist nur für Administratoren sichtbar und nur über Home Assistant erreichbar.

Die Verbindung bleibt nach Neustarts erhalten, ein neuer QR-Code ist nicht nötig.

## Optionen

| Option | Bedeutung |
|---|---|
| `api_key` | Leer lassen = Schlüssel wird erzeugt und im Protokoll angezeigt |
| `webhook_url` | Optional, setzt normalerweise die Integration selbst |
| `log_level` | `trace`, `debug`, `info`, `warn`, `error`, `fatal` |

## Erreichbarkeit

Innerhalb von Home Assistant: `http://local-fluesterpost-bridge:8099`
