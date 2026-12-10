"""Konstanten für Flüsterpost."""

from datetime import timedelta
from typing import Final

DOMAIN: Final = "fluesterpost"

DEFAULT_HOST: Final = "local-fluesterpost-bridge"
DEFAULT_PORT: Final = 8099

CONF_WEBHOOK_ID: Final = "webhook_id"
CONF_ALLOWED_SENDERS: Final = "allowed_senders"

# Subentry „Empfänger“
SUBENTRY_RECIPIENT: Final = "recipient"
CONF_RECIPIENT_TYPE: Final = "recipient_type"
CONF_TARGET: Final = "target"
RECIPIENT_NUMBER: Final = "number"
RECIPIENT_GROUP: Final = "group"

EVENT_MESSAGE_RECEIVED: Final = "fluesterpost_message_received"
EVENT_REACTION_RECEIVED: Final = "fluesterpost_reaction_received"

SCAN_INTERVAL: Final = timedelta(seconds=60)

# Status-Werte der Bridge (siehe Bridge GET /status)
BRIDGE_STATES: Final = [
    "starting",
    "connecting",
    "qr",
    "connected",
    "disconnected",
    "logged_out",
]

# Zustände, in denen WhatsApp neu gekoppelt werden muss
RELINK_STATES: Final = ("qr", "logged_out")

# WhatsApp trennt die Leitung mehrmals am Tag für ein paar Sekunden. Erst wenn die Verbindung
# länger weg ist, wird das angezeigt.
OUTAGE_GRACE: Final = timedelta(seconds=60)

# Push-Nachricht über die Home-Assistant-App (eingestellt auf der Seite der App)
PUSH_CHECK_INTERVAL: Final = timedelta(seconds=30)
PUSH_DEFAULT_DELAY: Final = 5  # Minuten

# Service-Namen und Felder
SERVICE_SEND_MESSAGE: Final = "send_message"
SERVICE_SEND_GROUP_MESSAGE: Final = "send_group_message"
SERVICE_SEND_MEDIA: Final = "send_media"
SERVICE_REACT: Final = "react"

ATTR_TO: Final = "to"
ATTR_GROUP_ID: Final = "group_id"
ATTR_MESSAGE: Final = "message"
ATTR_URL: Final = "url"
ATTR_FILE: Final = "file"
ATTR_CAPTION: Final = "caption"
ATTR_FILENAME: Final = "filename"
ATTR_MESSAGE_ID: Final = "message_id"
ATTR_EMOJI: Final = "emoji"

# Reparatur-Meldungen (Einstellungen → Reparaturen)
ISSUE_RELINK_REQUIRED: Final = "relink_required"
ISSUE_BRIDGE_UNREACHABLE: Final = "bridge_unreachable"
ISSUE_DELAY: Final = timedelta(minutes=5)
INGRESS_PATH: Final = "/hassio/ingress/local_fluesterpost_bridge"

# Blueprint, den die Integration beim Start anlegt (falls noch nicht vorhanden)
# Je nach Sprache von Home Assistant: Deutsch nur bei „de…“, sonst Englisch
BLUEPRINT_FILES: Final = {"de": "whatsapp_getrennt.yaml", "en": "whatsapp_disconnected.yaml"}
