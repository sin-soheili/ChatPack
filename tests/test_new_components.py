import asyncio
from types import SimpleNamespace

import pytest

from chatpack import (
    ContactInput, Form, LanguagePicker, LocationInput, MessagePreview,
    QuantityStepper, RankingMenu, RepeatableGroup, SupportHandoff, TagInput,
    TextInput, VoiceNoteInput,
)
from conftest import make_callback, make_text_message, run_field, run_form


def text(value):
    return make_text_message(value)


def click(field, action):
    return make_callback(f"cp:{field}:{action}")


def media(name, **values):
    message = make_text_message(None)
    setattr(message, name, SimpleNamespace(**values))
    return message


@pytest.mark.parametrize(
    "field,updates,expected",
    [
        (LocationInput("place", "Where?"), [text("  Main Street  ")], {"address": "Main Street"}),
        (
            LocationInput("place", "Where?"),
            [media("location", latitude=0.0, longitude=51.0)],
            {"latitude": 0.0, "longitude": 51.0},
        ),
        (
            ContactInput("phone", "Phone?"),
            [text("words"), text("+۹۸ (۹۱۲) ۱۲۳-۴۵۶۷")],
            "+989121234567",
        ),
        (
            ContactInput("phone", "Phone?"),
            [media("contact", phone_number="09121234567")],
            "09121234567",
        ),
        (
            VoiceNoteInput("voice", "Record", max_duration=10),
            [media("voice", file_id="too-long", duration=11), media("voice", file_id="ok", duration=3)],
            {"file_id": "ok", "duration": 3},
        ),
        (
            QuantityStepper("quantity", "How many?", minimum=1, maximum=4, step=2),
            [click("quantity", "minus"), click("quantity", "plus"), click("quantity", "plus"),
             click("quantity", "confirm")],
            4,
        ),
        (
            RankingMenu("rank", "Rank", {"first": "One", "second": "Two", "third": "Three"}, count=2),
            [click("rank", "rank:1"), click("rank", "undo"), click("rank", "rank:2"),
             click("rank", "rank:1")],
            ["third", "second"],
        ),
        (
            TagInput("tags", "Send one tag at a time", min_tags=1),
            [click("tags", "done"), text("Python"), text("python"), text("Bots"),
             click("tags", "remove:0"), click("tags", "done")],
            ["Bots"],
        ),
        (
            MessagePreview("draft", "Preview", "original"),
            [click("draft", "edit"), text("replacement"), click("draft", "approve")],
            {"action": "approved", "text": "replacement"},
        ),
        (
            MessagePreview("draft", "Preview", "original"),
            [click("draft", "discard")],
            {"action": "discarded", "text": None},
        ),
        (
            SupportHandoff("support", "Contact support?", summary="Conversation summary"),
            [click("support", "request"), click("support", "private")],
            {"requested": True, "summary": None},
        ),
        (
            SupportHandoff("support", "Contact support?", summary="Conversation summary"),
            [click("support", "request"), click("support", "share")],
            {"requested": True, "summary": "Conversation summary"},
        ),
        (
            SupportHandoff("support", "Contact support?", summary="Conversation summary"),
            [click("support", "cancel")],
            {"requested": False, "summary": None},
        ),
        (
            LanguagePicker("language", "Pick", {"fa": "فارسی", "en": "English"}),
            [click("language", "fa")],
            "fa",
        ),
        (
            RepeatableGroup("guests", lambda: [TextInput("name", "Name?")]),
            [text("Ada"), click("guests", "add"), text("Grace"), click("guests", "done")],
            [{"name": "Ada"}, {"name": "Grace"}],
        ),
        (
            RepeatableGroup("guests", lambda: [TextInput("name", "Name?")], min_entries=0),
            [click("guests", "done")],
            [],
        ),
    ],
)
def test_new_component_results(client, field, updates, expected):
    value, ids = asyncio.run(run_field(field, client, updates))
    assert value == expected
    assert ids


def test_sharing_keyboard_removed_on_cancel_and_tracked_for_cleanup(client):
    from pyrogram.types import ReplyKeyboardRemove

    form = Form([LocationInput("place", "Where?")], cleanup=True)
    assert asyncio.run(run_form(form, client, [text("/cancel")])) is None
    assert client.sent[0]["kwargs"]["reply_markup"].keyboard[0][0].request_location
    assert isinstance(client.sent[-1]["kwargs"]["reply_markup"], ReplyKeyboardRemove)
    assert len(client.deleted[0]["ids"]) == 3


def test_quantity_starts_fresh_when_reused(client):
    field = QuantityStepper("quantity", "How many?", initial=2, maximum=5)
    first, _ = asyncio.run(run_field(field, client, [click("quantity", "plus"), click("quantity", "confirm")]))
    second, _ = asyncio.run(run_field(field, client, [click("quantity", "confirm")]))
    assert (first, second) == (3, 2)

