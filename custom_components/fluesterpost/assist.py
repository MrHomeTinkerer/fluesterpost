"""Assist per WhatsApp: Nachricht an den bevorzugten Sprachassistenten, Antwort zurück."""

from __future__ import annotations

import logging
from typing import Any

from homeassistant.components import conversation
from homeassistant.core import Context, HomeAssistant
from homeassistant.helpers import intent
from homeassistant.helpers.translation import async_get_translations

from .api import FluesterpostClient, FluesterpostError
from .const import DOMAIN
from .helpers import is_german

_LOGGER = logging.getLogger(__name__)

# Gesprächs-IDs pro Chat, damit Rückfragen („Welches Licht?“) funktionieren.
# HA beendet Gespräche nach 5 Minuten Ruhe selbst; eine abgelaufene ID ist harmlos.
_conversations: dict[str, str] = {}


async def _async_unavailable_text(hass: HomeAssistant, language: str | None) -> str:
    """Ersatzantwort aus strings.json – Deutsch nur bei Deutsch, sonst Englisch."""
    lang = "de" if is_german(language) else "en"
    translations = await async_get_translations(hass, lang, "exceptions", [DOMAIN])
    return translations.get(
        f"component.{DOMAIN}.exceptions.assist_unavailable.message",
        "Sorry, Assist is not available right now.",
    )


def _is_executed_command(response: intent.IntentResponse) -> bool:
    """True, wenn Assist etwas geschaltet hat (nicht bei Fragen, Fehlern oder eigenen Sätzen)."""
    return response.response_type == intent.IntentResponseType.ACTION_DONE and bool(
        response.success_results
    )


def _preferred_agent(hass: HomeAssistant) -> tuple[str | None, str]:
    """Agent und Sprache des bevorzugten Assistenten (Einstellungen → Sprachassistenten)."""
    language = hass.config.language
    if "assist_pipeline" not in hass.config.components:
        return None, language
    try:
        from homeassistant.components import assist_pipeline  # noqa: PLC0415

        pipeline = assist_pipeline.async_get_pipeline(hass)
    except Exception:
        _LOGGER.debug("Bevorzugter Assistent nicht ermittelbar, nutze Standard")
        return None, language
    pipeline_language = pipeline.conversation_language
    if pipeline_language and pipeline_language != "*":
        language = pipeline_language
    return pipeline.conversation_engine, language


async def async_assist_reply(
    hass: HomeAssistant,
    client: FluesterpostClient,
    data: dict[str, Any],
    text: str,
    conversation_key: str,
    *,
    react_on_success: bool = False,
) -> None:
    """Text von Assist verarbeiten lassen und die Antwort per WhatsApp schicken.

    Mit react_on_success wird ein erfolgreich ausgeführter Befehl (z. B. „Licht aus“) nur mit 👍
    auf die Nachricht quittiert. Fragen und Fehler werden weiterhin als Text beantwortet.
    """
    agent_id, language = _preferred_agent(hass)
    try:
        result = await conversation.async_converse(
            hass,
            text,
            _conversations.get(conversation_key),
            Context(),
            language=language,
            agent_id=agent_id,
        )
    except Exception:
        _LOGGER.exception("Assist konnte die Nachricht nicht verarbeiten")
        speech = await _async_unavailable_text(hass, language)
    else:
        if result.conversation_id:
            _conversations[conversation_key] = result.conversation_id
        speech = (result.response.speech.get("plain") or {}).get("speech") or ""
        if react_on_success and _is_executed_command(result.response) and data.get("id"):
            try:
                await client.async_react(data["id"], "👍")
            except FluesterpostError as err:
                _LOGGER.warning("👍-Quittung nicht möglich, antworte mit Text: %s", err)
            else:
                return

    if not speech.strip():
        _LOGGER.debug("Assist hat keine Antwort geliefert")
        return
    try:
        if data.get("is_group"):
            await client.async_send_group_message(data["group_id"], speech)
        else:
            await client.async_send_message(data["sender_number"], speech)
    except FluesterpostError as err:
        _LOGGER.warning("Antwort von Assist konnte nicht gesendet werden: %s", err)
