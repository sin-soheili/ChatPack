"""Tests for media collection, broadcasting, and the membership gate."""

import asyncio

from pyrogram.errors import UserNotParticipant

from conftest import (
    CHAT_ID,
    USER_ID,
    all_button_payloads,
    drive,
    make_callback,
    make_photo_message,
    make_text_message,
    run_field,
)
from chatpack import BroadcastSender, JoinChecker, PhotoCollector


def test_photo_collector_stores_file_ids_and_returns_a_copy(client):
    field = PhotoCollector(key="photos", prompt="Send photos", min_photos=1, max_photos=3)

    assert all_button_payloads(field._get_kwargs()["reply_markup"]) == ["cp:photos:done"]

    value, _ = asyncio.run(
        run_field(
            field,
            client,
            [
                make_photo_message("file-1"),
                make_photo_message("file-2"),
                make_callback("cp:photos:done"),
            ],
        )
    )

    assert value == ["file-1", "file-2"]
    value.append("tampered")
    assert field.collected_photos == ["file-1", "file-2"]


def test_photo_collector_repaints_the_finish_button_counter(client):
    field = PhotoCollector(key="photos", prompt="Send photos", min_photos=1)

    asyncio.run(
        run_field(
            field,
            client,
            [make_photo_message("file-1"), make_callback("cp:photos:done")],
        )
    )

    assert len(client.reply_markups) == 1
    labels = [
        button.text
        for row in client.reply_markups[0]["reply_markup"].inline_keyboard
        for button in row
    ]
    assert labels == [f"{field.confirm_text} (1)"]


def test_photo_collector_rejects_photos_beyond_the_cap(client):
    field = PhotoCollector(key="photos", prompt="Send photos", min_photos=1, max_photos=1)

    value, _ = asyncio.run(
        run_field(
            field,
            client,
            [
                make_photo_message("file-1"),
                make_photo_message("file-2"),
                make_callback("cp:photos:done"),
            ],
        )
    )

    assert value == ["file-1"]
    assert client.all_texts()[-1] == f"\u26a0\ufe0f {field.max_photos_alert.format(max=1)}"


def test_photo_collector_enforces_the_minimum_before_finishing(client):
    field = PhotoCollector(key="photos", prompt="Send photos", min_photos=2)

    value, _ = asyncio.run(
        run_field(
            field,
            client,
            [
                make_photo_message("file-1"),
                make_callback("cp:photos:done"),
                make_photo_message("file-2"),
                make_callback("cp:photos:done"),
            ],
        )
    )

    assert value == ["file-1", "file-2"]
    blocked = [answer for answer in client.answered if answer["show_alert"]]
    assert len(blocked) == 1
    assert "2" in blocked[0]["text"]


def test_photo_collector_keeps_waiting_on_plain_text(client):
    field = PhotoCollector(key="photos", prompt="Send photos", min_photos=1)

    value, _ = asyncio.run(
        run_field(
            field,
            client,
            [
                make_text_message("this is not a photo"),
                make_photo_message("file-1"),
                make_callback("cp:photos:done"),
            ],
        )
    )

    assert value == ["file-1"]


def test_photo_collector_ignores_a_payload_from_another_field(client):
    field = PhotoCollector(key="photos", prompt="Send photos", min_photos=1)

    value, _ = asyncio.run(
        run_field(
            field,
            client,
            [
                make_photo_message("file-1"),
                make_callback("cp:other:done"),
                make_callback("cp:photos:done"),
            ],
        )
    )

    assert value == ["file-1"]


def test_broadcast_delivers_the_message_to_every_target(client):
    sender = BroadcastSender(user_ids=[11, 22, 33])

    stats, _ = asyncio.run(run_field(sender, client, [make_text_message("hello")]))

    assert stats == {"success": 3, "failed": 0, "total": 3}
    # the prompt goes to the admin chat, then the payload once per target
    assert client.delivered_chats() == [CHAT_ID, 11, 22, 33]
    assert client.all_texts()[1:] == ["hello"] * 3


def test_broadcast_counts_failures_without_aborting(client):
    sender = BroadcastSender(user_ids=[11, 22])
    original_send = client.send_message

    async def flaky_send(chat_id, text=None, **kwargs):
        if chat_id == 11:
            raise RuntimeError("user blocked the bot")
        return await original_send(chat_id, text=text, **kwargs)

    client.send_message = flaky_send

    stats, _ = asyncio.run(run_field(sender, client, [make_text_message("hello")]))

    assert stats == {"success": 1, "failed": 1, "total": 2}


def test_broadcast_re_sends_media_through_the_cached_media_endpoint(client):
    """A photo payload is replicated as native media, not as a text caption."""
    sender = BroadcastSender(user_ids=[11, 22])

    stats, _ = asyncio.run(run_field(sender, client, [make_photo_message("file-9")]))

    assert stats == {"success": 2, "failed": 0, "total": 2}
    media_calls = client.calls_to("send_cached_media")
    assert [call["kwargs"]["chat_id"] for call in media_calls] == [11, 22]
    assert media_calls[0]["kwargs"]["file_id"] == "file-9"


def test_join_checker_links_at_channels_only():
    checker = JoinChecker(key="gate", prompt="Join", channels=["@backpack_dev", 12345])

    keyboard = checker._get_kwargs()["reply_markup"]
    urls = [button.url for row in keyboard.inline_keyboard for button in row if button.url]

    assert urls == ["https://t.me/backpack_dev"]
    assert all_button_payloads(keyboard)[-1] == "cp:gate:verify"


def test_join_checker_all_mode_requires_every_channel(client):
    checker = JoinChecker(key="gate", prompt="Join", channels=["@a", "@b"], mode="all")

    client.member_of = {("@a", USER_ID)}
    assert asyncio.run(checker._check_membership(client, USER_ID)) is False

    client.member_of = {("@a", USER_ID), ("@b", USER_ID)}
    assert asyncio.run(checker._check_membership(client, USER_ID)) is True


def test_join_checker_any_mode_needs_one_channel(client):
    checker = JoinChecker(key="gate", prompt="Join", channels=["@a", "@b"], mode="any")

    client.member_of = {("@b", USER_ID)}
    assert asyncio.run(checker._check_membership(client, USER_ID)) is True


def test_join_checker_fails_closed_then_passes_after_joining(client):
    outcomes = {"calls": 0}

    async def get_chat_member(chat_id, user_id):
        outcomes["calls"] += 1
        if outcomes["calls"] == 1:
            raise UserNotParticipant()
        return None

    client.get_chat_member = get_chat_member
    checker = JoinChecker(key="gate", prompt="Join", channels=["@backpack_dev"])

    value, _ = asyncio.run(
        run_field(
            checker,
            client,
            [make_callback("cp:gate:verify"), make_callback("cp:gate:verify")],
        )
    )

    assert value is True
    assert client.answered[0]["show_alert"] is True
    assert client.answered[-1]["show_alert"] is None


def test_join_checker_ignores_a_payload_from_another_field(client):
    client.member_of = {("@backpack_dev", USER_ID)}
    checker = JoinChecker(key="gate", prompt="Join", channels=["@backpack_dev"])

    value, _ = asyncio.run(
        run_field(
            checker,
            client,
            [make_callback("cp:other:verify"), make_callback("cp:gate:verify")],
        )
    )

    assert value is True
    assert len(client.answered) == 1  # only the genuine verify click answered


def test_photo_collector_ask_value_returns_the_file_ids(client):
    field = PhotoCollector(key="photos", prompt="Send photos", min_photos=1)

    value = asyncio.run(
        drive(
            field.ask_value(client, CHAT_ID),
            client,
            [make_photo_message("file-1"), make_callback("cp:photos:done")],
        )
    )

    assert value == ["file-1"]


def test_join_checker_ask_value_returns_the_boolean(client):
    client.member_of = {("@backpack_dev", USER_ID)}
    checker = JoinChecker(key="gate", prompt="Join", channels=["@backpack_dev"])

    value = asyncio.run(
        drive(
            checker.ask_value(client, CHAT_ID),
            client,
            [make_callback("cp:gate:verify")],
        )
    )

    assert value is True


def test_broadcast_ask_value_returns_the_statistics(client):
    sender = BroadcastSender(user_ids=[11])

    stats = asyncio.run(
        drive(sender.ask_value(client, CHAT_ID), client, [make_text_message("hi")])
    )

    assert stats == {"success": 1, "failed": 0, "total": 1}
