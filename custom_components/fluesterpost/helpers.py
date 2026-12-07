"""Reine Hilfsfunktionen (ohne Home-Assistant-Abhängigkeiten, gut testbar)."""

from __future__ import annotations

import re
from typing import Any

_NUMBER_CLEAN = re.compile(r"[\s\-()/.]")
_GROUP_RE = re.compile(r"^[\d-]+@g\.us$")
_LID_RE = re.compile(r"^\d+@lid$")


def normalize_number(value: str) -> str | None:
    """'+49 171 123…', '0049171…', '49171…@s.whatsapp.net' → '49171…'. None wenn ungültig."""
    text = str(value).strip()
    if "@" in text:
        text = text.split("@", 1)[0]
    text = _NUMBER_CLEAN.sub("", text)
    if text.startswith("+"):
        text = text[1:]
    elif text.startswith("00"):
        text = text[2:]
    if text.isdigit() and 7 <= len(text) <= 15:
        return text
    return None


def normalize_group_id(value: str) -> str | None:
    """'1203…' oder '1203…@g.us' → '1203…@g.us'. None wenn ungültig."""
    text = str(value).strip()
    if not text.endswith("@g.us"):
        text = f"{text}@g.us"
    return text if _GROUP_RE.match(text) else None


def normalize_sender_entry(value: str) -> str | None:
    """Eintrag der Absender-Liste normalisieren.

    Erlaubt sind Telefonnummern, Gruppen-IDs (…@g.us) und LIDs (…@lid).
    """
    text = str(value).strip()
    if not text:
        return None
    if text.endswith("@g.us"):
        return normalize_group_id(text)
    if text.endswith("@lid"):
        return text if _LID_RE.match(text) else None
    return normalize_number(text)


def is_sender_allowed(allowed: list[str], data: dict[str, Any]) -> bool:
    """Prüft, ob eine eingehende Nachricht von einem erlaubten Absender stammt.

    - Nummer des Absenders steht in der Liste, oder
    - LID des Absenders steht in der Liste, oder
    - Nachricht kommt aus einer Gruppe, deren ID in der Liste steht.
    Leere Liste = niemand ist erlaubt.
    """
    entries = {e for e in (normalize_sender_entry(a) for a in allowed) if e}
    if not entries:
        return False
    number = data.get("sender_number")
    if number and normalize_number(number) in entries:
        return True
    lid = data.get("sender_lid")
    if lid and lid in entries:
        return True
    group_id = data.get("group_id")
    return bool(data.get("is_group") and group_id and group_id in entries)


def build_event_data(data: dict[str, Any]) -> dict[str, Any]:
    """Payload der Bridge → Daten für das Event fluesterpost_message_received."""
    return {
        "sender": data.get("sender_number"),
        "sender_name": data.get("sender_name"),
        "sender_lid": data.get("sender_lid"),
        "text": data.get("text") or "",
        "is_group": bool(data.get("is_group")),
        "group_id": data.get("group_id"),
        "timestamp": data.get("timestamp"),
        "message_id": data.get("id"),
        "message_type": data.get("message_type"),
    }


def build_reaction_event_data(data: dict[str, Any]) -> dict[str, Any]:
    """Payload der Bridge → Daten für das Event fluesterpost_reaction_received."""
    return {
        "message_id": data.get("message_id"),
        "emoji": data.get("emoji") or "",
        "removed": bool(data.get("removed")),
        "target_from_me": bool(data.get("target_from_me")),
        "sender": data.get("sender_number"),
        "sender_name": data.get("sender_name"),
        "sender_lid": data.get("sender_lid"),
        "is_group": bool(data.get("is_group")),
        "group_id": data.get("group_id"),
        "timestamp": data.get("timestamp"),
    }


def is_german(language: str | None) -> bool:
    """Sprachregel: Deutsch nur bei „de…“, alles andere wird Englisch."""
    return (language or "").strip().lower().startswith("de")


def format_message(message: str, title: str | None) -> str:
    """Titel fett (WhatsApp-Formatierung) vor die Nachricht setzen."""
    if title:
        return f"*{title}*\n{message}"
    return message


_KEYWORD_SEPARATORS = " ,:;.!?-–—"


def strip_keyword(text: str, keyword: str) -> str | None:
    """Stichwort am Anfang entfernen. None, wenn die Nachricht nicht damit beginnt.

    Groß-/Kleinschreibung egal. Das Stichwort muss ein eigenes Wort sein
    („Haus, …“ ja, „Hausaufgaben“ nein). Ohne Stichwort kommt der Text unverändert zurück.
    """
    text = (text or "").strip()
    keyword = (keyword or "").strip()
    if not keyword:
        return text or None
    if text[: len(keyword)].lower() != keyword.lower():
        return None
    rest = text[len(keyword) :]
    if rest and rest[0].isalnum():
        return None
    rest = rest.lstrip(_KEYWORD_SEPARATORS)
    return rest or None


def assist_request(assist: Any, data: dict[str, Any]) -> tuple[str, str] | None:
    """Entscheidet, ob Assist auf eine (bereits erlaubte) Nachricht antworten soll.

    Rückgabe: (Text für Assist, Gesprächsschlüssel) oder None.
    - Assist muss eingeschaltet sein.
    - Einzelchat: braucht die Nummer des Absenders (für die Antwort).
    - Gruppe: nur, wenn Gruppen eingeschaltet sind UND ein Stichwort gesetzt ist.
    """
    if not isinstance(assist, dict) or assist.get("enabled") is not True:
        return None
    keyword = str(assist.get("keyword") or "")
    if data.get("is_group"):
        group_id = data.get("group_id")
        if assist.get("groups") is not True or not keyword.strip() or not group_id:
            return None
        key = f"{group_id}|{data.get('sender_number') or data.get('sender_lid') or ''}"
    else:
        if not data.get("sender_number"):
            return None
        key = str(data["sender_number"])
    text = strip_keyword(str(data.get("text") or ""), keyword)
    return (text, key) if text else None
