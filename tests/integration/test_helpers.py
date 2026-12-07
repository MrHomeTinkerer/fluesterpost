"""Tests der reinen Hilfsfunktionen."""

from custom_components.fluesterpost.helpers import (
    build_event_data,
    format_message,
    is_sender_allowed,
    normalize_group_id,
    normalize_number,
    normalize_sender_entry,
)


def test_normalize_number() -> None:
    assert normalize_number("+49 171 1234567") == "491711234567"
    assert normalize_number("0049-171-1234567") == "491711234567"
    assert normalize_number("491711234567@s.whatsapp.net") == "491711234567"
    assert normalize_number("abc") is None
    assert normalize_number("123") is None


def test_normalize_group_id() -> None:
    assert normalize_group_id("120363000000000001") == "120363000000000001@g.us"
    assert normalize_group_id("120363000000000001@g.us") == "120363000000000001@g.us"
    assert normalize_group_id("xyz") is None


def test_normalize_sender_entry() -> None:
    assert normalize_sender_entry("+49 171 1111111") == "491711111111"
    assert normalize_sender_entry("120363000000000001@g.us") == "120363000000000001@g.us"
    assert normalize_sender_entry("12345678901234@lid") == "12345678901234@lid"
    assert normalize_sender_entry("abc@lid") is None
    assert normalize_sender_entry("  ") is None


def test_is_sender_allowed() -> None:
    allowed = ["+49 171 1111111", "120363000000000001@g.us", "999888777666@lid"]
    assert is_sender_allowed(allowed, {"sender_number": "491711111111"})
    assert not is_sender_allowed(allowed, {"sender_number": "491722222222"})
    # Unbekannte Nummer, aber erlaubte Gruppe
    assert is_sender_allowed(
        allowed,
        {"sender_number": "491722222222", "is_group": True, "group_id": "120363000000000001@g.us"},
    )
    # Gruppen-ID zählt nur bei Gruppennachrichten
    assert not is_sender_allowed(
        allowed,
        {"sender_number": "491722222222", "is_group": False, "group_id": "120363000000000001@g.us"},
    )
    # Nur LID bekannt
    assert is_sender_allowed(allowed, {"sender_number": None, "sender_lid": "999888777666@lid"})
    # Leere Liste blockiert alles
    assert not is_sender_allowed([], {"sender_number": "491711111111"})


def test_build_event_data() -> None:
    data = build_event_data(
        {
            "id": "ABC",
            "sender_number": "491711111111",
            "sender_name": "Alex",
            "sender_lid": None,
            "text": "Licht aus",
            "is_group": False,
            "group_id": None,
            "timestamp": "2026-12-07T10:00:00.000Z",
            "message_type": "conversation",
        }
    )
    assert data == {
        "sender": "491711111111",
        "sender_name": "Alex",
        "sender_lid": None,
        "text": "Licht aus",
        "is_group": False,
        "group_id": None,
        "timestamp": "2026-12-07T10:00:00.000Z",
        "message_id": "ABC",
        "message_type": "conversation",
    }


def test_format_message() -> None:
    assert format_message("Text", None) == "Text"
    assert format_message("Text", "Titel") == "*Titel*\nText"
