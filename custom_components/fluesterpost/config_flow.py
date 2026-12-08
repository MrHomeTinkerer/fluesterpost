"""Einrichtung über die Oberfläche: Bridge, Optionen und Empfänger."""

from __future__ import annotations

import logging
from typing import Any

from homeassistant.components import webhook
from homeassistant.config_entries import (
    ConfigEntry,
    ConfigEntryState,
    ConfigFlow,
    ConfigFlowResult,
    ConfigSubentryFlow,
    OptionsFlow,
    SubentryFlowResult,
)
from homeassistant.const import CONF_API_KEY, CONF_HOST, CONF_NAME, CONF_PORT
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)
import probatio as vol

from .api import CannotConnect, FluesterpostClient, FluesterpostError, InvalidAuth
from .bridge_app import ADD_APP_REPOSITORY_URL, AppState, async_find_bridge_app
from .const import (
    CONF_ALLOWED_SENDERS,
    CONF_RECIPIENT_TYPE,
    CONF_TARGET,
    CONF_WEBHOOK_ID,
    DEFAULT_HOST,
    DEFAULT_PORT,
    DOMAIN,
    RECIPIENT_GROUP,
    RECIPIENT_NUMBER,
    SUBENTRY_RECIPIENT,
)
from .helpers import normalize_group_id, normalize_number, normalize_sender_entry

_LOGGER = logging.getLogger(__name__)

BRIDGE_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_HOST, default=DEFAULT_HOST): TextSelector(),
        vol.Required(CONF_PORT, default=DEFAULT_PORT): NumberSelector(
            NumberSelectorConfig(min=1, max=65535, mode=NumberSelectorMode.BOX)
        ),
        vol.Required(CONF_API_KEY): TextSelector(
            TextSelectorConfig(type=TextSelectorType.PASSWORD)
        ),
    }
)

REAUTH_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_API_KEY): TextSelector(
            TextSelectorConfig(type=TextSelectorType.PASSWORD)
        ),
    }
)


async def _async_validate(hass: HomeAssistant, data: dict[str, Any]) -> dict[str, str]:
    """Verbindung zur Bridge prüfen. Gibt Fehler-Dict für das Formular zurück."""
    client = FluesterpostClient(
        async_get_clientsession(hass),
        data[CONF_HOST],
        int(data[CONF_PORT]),
        data[CONF_API_KEY],
        language=hass.config.language,
    )
    try:
        await client.async_get_status()
    except InvalidAuth:
        return {"base": "invalid_auth"}
    except CannotConnect:
        # Genauer sagen, woran es liegt, wenn der Supervisor die App kennt
        app = async_find_bridge_app(hass)
        if app.state is AppState.NOT_INSTALLED:
            return {"base": "app_not_installed"}
        if app.state is AppState.STOPPED:
            return {"base": "app_not_running"}
        return {"base": "cannot_connect"}
    except FluesterpostError:
        _LOGGER.exception("Unexpected error while checking the bridge")
        return {"base": "unknown"}
    return {}


def _clean(user_input: dict[str, Any]) -> dict[str, Any]:
    return {
        CONF_HOST: str(user_input[CONF_HOST]).strip(),
        CONF_PORT: int(user_input[CONF_PORT]),
        CONF_API_KEY: str(user_input[CONF_API_KEY]).strip(),
    }


class FluesterpostConfigFlow(ConfigFlow, domain=DOMAIN):
    """Einrichtung der Verbindung zur Flüsterpost-Bridge."""

    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Host, Port und API-Key abfragen."""
        errors: dict[str, str] = {}
        if user_input is not None:
            data = _clean(user_input)
            errors = await _async_validate(self.hass, data)
            if not errors:
                return self.async_create_entry(
                    title="Flüsterpost",
                    data={**data, CONF_WEBHOOK_ID: webhook.async_generate_id()},
                    options={CONF_ALLOWED_SENDERS: []},
                )
        # Host der installierten App vorschlagen (lokal: local-fluesterpost-bridge,
        # aus einem Repository: <kennung>-fluesterpost-bridge)
        suggested = user_input or {
            CONF_HOST: async_find_bridge_app(self.hass).hostname or DEFAULT_HOST
        }
        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(BRIDGE_SCHEMA, suggested),
            errors=errors,
            description_placeholders={"add_app_url": ADD_APP_REPOSITORY_URL},
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Host, Port oder API-Key nachträglich ändern."""
        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            data = _clean(user_input)
            errors = await _async_validate(self.hass, data)
            if not errors:
                return self._async_update_and_reload(entry, data)
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=self.add_suggested_values_to_schema(
                BRIDGE_SCHEMA, user_input or dict(entry.data)
            ),
            errors=errors,
            description_placeholders={"add_app_url": ADD_APP_REPOSITORY_URL},
        )

    async def async_step_reauth(self, entry_data: dict[str, Any]) -> ConfigFlowResult:
        """API-Key ungültig geworden."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Neuen API-Key abfragen."""
        entry = self._get_reauth_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            data = {**entry.data, CONF_API_KEY: str(user_input[CONF_API_KEY]).strip()}
            errors = await _async_validate(self.hass, data)
            if not errors:
                return self._async_update_and_reload(entry, {CONF_API_KEY: data[CONF_API_KEY]})
        return self.async_show_form(
            step_id="reauth_confirm", data_schema=REAUTH_SCHEMA, errors=errors
        )

    @callback
    def _async_update_and_reload(
        self, entry: ConfigEntry, data_updates: dict[str, Any]
    ) -> ConfigFlowResult:
        """Daten ändern und neu laden.

        Ist die Integration geladen, übernimmt das der Update-Listener in
        __init__.py. Sonst (z. B. Setup fehlgeschlagen) wird hier neu geladen.
        """
        if entry.state is not ConfigEntryState.LOADED:
            self.hass.config_entries.async_schedule_reload(entry.entry_id)
        return self.async_update_and_abort(entry, data_updates=data_updates)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        """Optionen: erlaubte Absender."""
        return FluesterpostOptionsFlow()

    @classmethod
    @callback
    def async_get_supported_subentry_types(
        cls, config_entry: ConfigEntry
    ) -> dict[str, type[ConfigSubentryFlow]]:
        """Empfänger können als Subentries hinzugefügt werden."""
        return {SUBENTRY_RECIPIENT: RecipientSubentryFlow}


class FluesterpostOptionsFlow(OptionsFlow):
    """Erlaubte Absender für eingehende Nachrichten."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Liste der erlaubten Absender bearbeiten."""
        errors: dict[str, str] = {}
        placeholders = {"invalid": ""}
        if user_input is not None:
            raw = [str(v) for v in user_input.get(CONF_ALLOWED_SENDERS, []) if str(v).strip()]
            invalid = [v for v in raw if normalize_sender_entry(v) is None]
            if invalid:
                errors[CONF_ALLOWED_SENDERS] = "invalid_sender"
                placeholders["invalid"] = ", ".join(invalid)
            else:
                cleaned = sorted({normalize_sender_entry(v) for v in raw})  # type: ignore[type-var]
                return self.async_create_entry(data={CONF_ALLOWED_SENDERS: cleaned})

        runtime = getattr(self.config_entry, "runtime_data", None)
        placeholders["webhook_url"] = runtime.webhook_url if runtime else "–"
        current = user_input or {
            CONF_ALLOWED_SENDERS: self.config_entry.options.get(CONF_ALLOWED_SENDERS, [])
        }
        schema = vol.Schema(
            {
                vol.Optional(CONF_ALLOWED_SENDERS, default=[]): SelectSelector(
                    SelectSelectorConfig(
                        options=self._sender_options(current[CONF_ALLOWED_SENDERS]),
                        multiple=True,
                        custom_value=True,
                        mode=SelectSelectorMode.DROPDOWN,
                    )
                ),
            }
        )
        return self.async_show_form(
            step_id="init",
            data_schema=self.add_suggested_values_to_schema(schema, current),
            errors=errors,
            description_placeholders=placeholders,
        )

    def _sender_options(self, selected: list[str]) -> list[SelectOptionDict]:
        """Auswahl: angelegte Empfänger (mit Namen) und schon eingetragene Werte.

        Gespeichert wird weiter die Nummer bzw. Gruppen-ID; der Name dient nur
        der Anzeige. Eigene Werte (z. B. LIDs) kann man zusätzlich eintippen.
        """
        options: dict[str, SelectOptionDict] = {}
        for sub in self.config_entry.subentries.values():
            target: str = sub.data[CONF_TARGET]
            if sub.data.get(CONF_RECIPIENT_TYPE) == RECIPIENT_GROUP:
                label = f"{sub.title} 👥"
            else:
                label = f"{sub.title} (+{target})"
            options[target] = SelectOptionDict(value=target, label=label)
        for value in selected:
            text = str(value).strip()
            if text and text not in options:
                options[text] = SelectOptionDict(value=text, label=text)
        return list(options.values())


class RecipientSubentryFlow(ConfigSubentryFlow):
    """Empfänger (Nummer oder Gruppe) hinzufügen → eigene Notify-Entity."""

    def __init__(self) -> None:
        """Zwischenspeicher für den Namen."""
        self._name: str = ""

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> SubentryFlowResult:
        """Auswahl: Nummer oder Gruppe."""
        return self.async_show_menu(step_id="user", menu_options=["number", "group"])

    async def async_step_number(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Empfänger mit Telefonnummer."""
        errors: dict[str, str] = {}
        if user_input is not None:
            number = normalize_number(user_input[CONF_TARGET])
            name = str(user_input[CONF_NAME]).strip()
            if number is None:
                errors[CONF_TARGET] = "invalid_number"
            elif self._target_exists(number):
                return self.async_abort(reason="already_configured")
            else:
                return self.async_create_entry(
                    title=name,
                    data={CONF_RECIPIENT_TYPE: RECIPIENT_NUMBER, CONF_TARGET: number},
                    unique_id=number,
                )
        schema = vol.Schema(
            {
                vol.Required(CONF_NAME): TextSelector(),
                vol.Required(CONF_TARGET): TextSelector(
                    TextSelectorConfig(type=TextSelectorType.TEL)
                ),
            }
        )
        return self.async_show_form(
            step_id="number",
            data_schema=self.add_suggested_values_to_schema(schema, user_input or {}),
            errors=errors,
        )

    async def async_step_group(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Empfänger-Gruppe: Auswahl aus der Liste der Bridge."""
        errors: dict[str, str] = {}
        entry = self._get_entry()
        groups: list[dict[str, Any]] = []
        runtime = getattr(entry, "runtime_data", None)
        if runtime is not None:
            try:
                groups = await runtime.client.async_get_groups()
            except FluesterpostError as err:
                _LOGGER.debug("Could not load groups: %s", err)

        if user_input is not None:
            group_id = normalize_group_id(user_input[CONF_TARGET])
            if group_id is None:
                errors[CONF_TARGET] = "invalid_group"
            elif self._target_exists(group_id):
                return self.async_abort(reason="already_configured")
            else:
                group_name = next((g.get("name") for g in groups if g.get("id") == group_id), None)
                name = str(user_input.get(CONF_NAME) or group_name or group_id).strip()
                return self.async_create_entry(
                    title=name,
                    data={CONF_RECIPIENT_TYPE: RECIPIENT_GROUP, CONF_TARGET: group_id},
                    unique_id=group_id,
                )

        target_selector: SelectSelector | TextSelector
        if groups:
            target_selector = SelectSelector(
                SelectSelectorConfig(
                    options=[
                        SelectOptionDict(value=g["id"], label=g.get("name") or g["id"])
                        for g in groups
                    ],
                    mode=SelectSelectorMode.DROPDOWN,
                    custom_value=True,
                )
            )
        else:
            target_selector = TextSelector()
        schema = vol.Schema(
            {
                vol.Required(CONF_TARGET): target_selector,
                vol.Optional(CONF_NAME): TextSelector(),
            }
        )
        return self.async_show_form(
            step_id="group",
            data_schema=self.add_suggested_values_to_schema(schema, user_input or {}),
            errors=errors,
        )

    def _target_exists(self, target: str) -> bool:
        entry = self._get_entry()
        return any(sub.data.get(CONF_TARGET) == target for sub in entry.subentries.values())
