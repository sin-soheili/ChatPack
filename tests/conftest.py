"""Shared harness for the chatpack test suite.

Every test drives the *real* Pyrogram update objects, so the ``isinstance``
checks and the bound ``Message`` / ``CallbackQuery`` helper methods behave
exactly as they do in production, while all outbound API calls are captured by
:class:`FakeClient`. The suite therefore stays offline, credential-free, and
fast: no network, no Telegram rate limits, no sleeping on real timers.
"""

import asyncio
import datetime
import itertools
from typing import Optional

import pytest
from pyrogram.enums import ChatType, MessageMediaType
from pyrogram.errors import UserNotParticipant
from pyrogram.types import CallbackQuery, Chat, Message, Photo, User

from chatpack.utils.listener import listener_manager

CHAT_ID = 4242
USER_ID = 77

_message_ids = itertools.count(1000)
_callback_ids = itertools.count(1)


def make_user(user_id: int = USER_ID) -> User:
    """Builds a minimal non-bot user for private-chat updates."""
    return User(id=user_id, is_bot=False, first_name="Tester")


def make_chat(chat_id: int = CHAT_ID) -> Chat:
    """Builds a minimal private chat."""
    return Chat(id=chat_id, type=ChatType.PRIVATE)


class FakeClient:
    """Captures every outbound Pyrogram API call a component performs.

    Each ``async def`` mirrors the real ``pyrogram.Client`` signature closely
    enough that the components' bound-method shortcuts (``message.reply_text``,
    ``callback_query.answer``, ``message.copy``, ...) route through here.
    """

    def __init__(self) -> None:
        self.sent = []
        self.edited_texts = []
        self.reply_markups = []
        self.answered = []
        self.deleted = []
        self.member_of = set()
        self.api_calls = []

    def __getattr__(self, name):
        """Records any other Pyrogram API method a component reaches for.

        ``Message.copy`` for instance re-sends media through ``send_photo`` /
        ``send_video`` and text through ``send_message``, so the harness has to
        accept whatever the installed Pyrogram happens to call. Only known
        Pyrogram method prefixes are absorbed here — a typo in a test still
        raises ``AttributeError``.
        """
        prefixes = ("send_", "copy_", "edit_", "delete_", "answer_", "get_", "forward_")
        if name.startswith("_"):
            raise AttributeError(name)

        if not name.startswith(prefixes):
            raise AttributeError(name)

        async def recorder(*args, **kwargs):
            self.api_calls.append({"method": name, "args": args, "kwargs": kwargs})
            return None

        return recorder

    def calls_to(self, method: str) -> list:
        """Returns every recorded call of ``method`` (for example ``send_photo``)."""
        return [call for call in self.api_calls if call["method"] == method]

    def delivered_chats(self) -> list:
        """Returns the target chat of every outbound delivery, in order."""
        chats = [record["chat_id"] for record in self.sent]
        for call in self.api_calls:
            if call["args"]:
                chats.append(call["args"][0])
            elif "chat_id" in call["kwargs"]:
                chats.append(call["kwargs"]["chat_id"])
        return chats

    def last_text(self) -> Optional[str]:
        """Returns the text of the most recent ``send_message`` call."""
        return self.sent[-1]["text"] if self.sent else None

    def all_texts(self) -> list:
        """Returns the text of every ``send_message`` call, in order."""
        return [record["text"] for record in self.sent]

    async def send_message(self, chat_id, text=None, **kwargs):
        self.sent.append({"chat_id": chat_id, "text": text, "kwargs": kwargs})
        return Message(
            id=next(_message_ids), chat=make_chat(chat_id), text=text, client=self
        )

    async def edit_message_text(self, chat_id, message_id, text=None, **kwargs):
        self.edited_texts.append(
            {"chat_id": chat_id, "message_id": message_id, "text": text}
        )
        return Message(
            id=message_id, chat=make_chat(chat_id), text=text, client=self
        )

    async def edit_message_reply_markup(
        self, chat_id, message_id, reply_markup=None, **kwargs
    ):
        self.reply_markups.append(
            {
                "chat_id": chat_id,
                "message_id": message_id,
                "reply_markup": reply_markup,
            }
        )
        return True

    async def answer_callback_query(
        self, callback_query_id, text=None, show_alert=None, **kwargs
    ):
        self.answered.append(
            {"id": callback_query_id, "text": text, "show_alert": show_alert}
        )
        return True

    async def delete_messages(self, chat_id, message_ids, **kwargs):
        ids = [message_ids] if isinstance(message_ids, int) else list(message_ids)
        self.deleted.append({"chat_id": chat_id, "ids": ids})
        return len(ids)

    async def get_chat_member(self, chat_id, user_id):
        if (chat_id, user_id) not in self.member_of:
            raise UserNotParticipant()
        return None


def make_text_message(text, chat_id: int = CHAT_ID, client=None) -> Message:
    """Builds an incoming private text message."""
    return Message(
        id=next(_message_ids),
        chat=make_chat(chat_id),
        text=text,
        from_user=make_user(),
        client=client,
    )


def make_photo_message(
    file_id: str = "photo-1", chat_id: int = CHAT_ID, client=None
) -> Message:
    """Builds an incoming private photo message carrying a single photo size.

    ``media`` and ``empty`` are set explicitly because Pyrogram normally fills
    them from the parsed network update; without them ``Message.copy`` (used by
    ``BroadcastSender``) cannot tell that the message carries media and refuses
    to copy it.
    """
    photo = Photo(
        file_id=file_id,
        file_unique_id=f"{file_id}-unique",
        width=8,
        height=8,
        file_size=64,
        date=datetime.datetime.now(),
    )
    return Message(
        id=next(_message_ids),
        chat=make_chat(chat_id),
        photo=photo,
        media=MessageMediaType.PHOTO,
        empty=False,
        from_user=make_user(),
        client=client,
    )


def make_callback(
    data, chat_id: int = CHAT_ID, client=None, message=None
) -> CallbackQuery:
    """Builds an incoming callback query carrying the given payload."""
    return CallbackQuery(
        id=str(next(_callback_ids)),
        from_user=make_user(),
        chat_instance="chat-instance",
        message=message,
        data=data,
        client=client,
    )


async def wait_for_listener(chat_id: int = CHAT_ID, attempts: int = 500) -> None:
    """Yields control until ``chat_id`` owns a pending listener future."""
    for _ in range(attempts):
        if chat_id in listener_manager._listeners:
            return
        await asyncio.sleep(0)
    raise AssertionError("the field never registered a listener")


async def drain_loop(iterations: int = 3) -> None:
    """Lets the fire-and-forget cleanup tasks scheduled by forms execute."""
    for _ in range(iterations):
        await asyncio.sleep(0)


async def drive(pending, client, updates, chat_id: int = CHAT_ID):
    """Feeds ``updates`` into a pending coroutine as soon as it listens.

    ``pending`` is any coroutine that registers a listener (``field.ask(...)``,
    ``form.run(...)``, ``field.ask_value(...)``). Every update is pushed through
    the same registry the host bot's interceptors use, so the tests exercise the
    real routing path.
    """
    task = asyncio.create_task(pending)
    try:
        for update in updates:
            await wait_for_listener(chat_id)
            update._client = client
            listener_manager.resolve(chat_id, update)
            await asyncio.sleep(0)
        return await task
    finally:
        if not task.done():
            task.cancel()


async def run_field(field, client, updates, timeout: float = 5, chat_id: int = CHAT_ID):
    """Runs ``field.ask`` while feeding ``updates`` in order.

    Returns the ``(value, tracked_message_ids)`` tuple the field yields, and
    propagates whatever ``ask`` raises (for example ``asyncio.TimeoutError``).
    """
    pending = field.ask(client, chat_id, timeout=timeout)
    return await drive(pending, client, updates, chat_id)


async def run_form(form, client, updates, chat_id: int = CHAT_ID):
    """Runs ``form.run`` while feeding ``updates`` in order.

    The loop is drained afterwards so the fire-and-forget cleanup task a form
    schedules (``delete_messages``) has really executed before a test asserts on
    it — otherwise the assertion would race the loop shutdown.
    """
    pending = form.run(client, chat_id)
    result = await drive(pending, client, updates, chat_id)
    await drain_loop()
    return result


def first_button_payload(keyboard) -> str:
    """Returns the ``callback_data`` of the first button of a keyboard."""
    return keyboard.inline_keyboard[0][0].callback_data


def all_button_payloads(keyboard) -> list:
    """Returns every ``callback_data`` of a keyboard, row by row."""
    return [
        button.callback_data for row in keyboard.inline_keyboard for button in row
    ]


@pytest.fixture(autouse=True)
def clean_listeners():
    """Guarantees the listener registry cannot leak between tests."""
    listener_manager._listeners.clear()
    yield
    listener_manager._listeners.clear()


@pytest.fixture
def client() -> FakeClient:
    """Provides a fresh recording fake client."""
    return FakeClient()
