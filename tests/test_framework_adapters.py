"""Exercise native keyboards and update routing without Telegram credentials."""

import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest

from chatpack import ConfirmDialog, Form, JoinChecker, SelectMenu, TextInput


async def wait_for_prompt(adapter, chat_id, prompt_id):
    for _ in range(100):
        if adapter._chatpack_listener.is_waiting(chat_id, prompt_id):
            return
        await asyncio.sleep(0)
    raise AssertionError(f"ChatPack did not start listening for prompt {prompt_id}")


def test_aiogram_form_through_dispatcher():
    aiogram = pytest.importorskip("aiogram")
    from aiogram.types import CallbackQuery, Update, User
    from chatpack.adapters.aiogram import AiogramAdapter

    async def scenario():
        def message(message_id, text):
            return aiogram.types.Message(
                message_id=message_id, date=0,
                chat=aiogram.types.Chat(id=1, type="private"), text=text,
            )

        from_user = User(id=1, is_bot=False, first_name="Tester")
        bot = aiogram.Bot("123456:example")
        bot.send_message = AsyncMock(side_effect=[message(40, "Name"), message(41, "Topic")])
        bot.edit_message_text = AsyncMock()
        bot.answer_callback_query = AsyncMock()
        bot.delete_messages = AsyncMock()
        bot.get_chat_member = AsyncMock(return_value=SimpleNamespace(status="left"))

        async with bot:
            dispatcher = aiogram.Dispatcher()
            adapter = AiogramAdapter(bot, dispatcher)
            seen_queries = []

            @dispatcher.callback_query()
            async def other_callback(query):
                seen_queries.append(query.data)

            form = Form([
                TextInput("name", "Name"),
                SelectMenu("topic", "Topic", {"code": "Code"}),
            ], cleanup=True)
            task = asyncio.create_task(form.run(adapter, 1))
            try:
                await wait_for_prompt(adapter, 1, 40)
                await dispatcher.feed_update(bot, Update(update_id=1, message=message(7, "Ada")))
                await wait_for_prompt(adapter, 1, 41)
                keyboard = bot.send_message.await_args.kwargs["reply_markup"]
                payload = keyboard.inline_keyboard[0][0].callback_data
                for index, (prompt_id, data) in enumerate([(40, payload), (41, "app:own"), (41, payload)], 2):
                    query = CallbackQuery(
                        id=str(index), from_user=from_user, chat_instance="chat",
                        message=message(prompt_id, "Topic"), data=data,
                    )
                    await dispatcher.feed_update(bot, Update(update_id=index, callback_query=query))
                assert await task == {"name": "Ada", "topic": "code"}
                await asyncio.sleep(0)
                assert seen_queries == [payload, "app:own"]
                bot.answer_callback_query.assert_awaited_once()
                bot.delete_messages.assert_awaited_once_with(1, [40, 7, 41])
                gate = JoinChecker("gate", "Join", channels=["@one"])
                assert not await gate._check_membership(adapter, 1)
            finally:
                task.cancel()

    asyncio.run(scenario())


def test_telethon_form_and_callback_binding():
    telethon = pytest.importorskip("telethon")
    from chatpack.adapters.telethon import TelethonAdapter

    async def scenario():
        native = Mock()
        native._sequential_updates = False
        native.send_message = AsyncMock(return_value=SimpleNamespace(id=40, raw_text="Continue?"))
        adapter = TelethonAdapter(native)
        message_handler, callback_handler = [call.args[0] for call in native.add_event_handler.call_args_list]
        form = Form([ConfirmDialog("Continue?")])
        task = asyncio.create_task(form.run(adapter, 1))
        try:
            await wait_for_prompt(adapter, 1, 40)
            button = native.send_message.await_args.kwargs["buttons"][0][1]
            event = SimpleNamespace(
                id=4, chat_id=1, sender_id=1, is_private=True,
                message_id=39, data=button.data, answer=AsyncMock(),
            )
            await callback_handler(event)
            assert not task.done()
            event.message_id = 40
            with pytest.raises(telethon.events.StopPropagation):
                await callback_handler(event)
            assert await task == {"confirm": False}
            event.answer.assert_awaited_once_with(None, alert=False)
            await message_handler(SimpleNamespace(is_private=False))
        finally:
            task.cancel()

    asyncio.run(scenario())



def test_aiogram_contact_request_uses_native_reply_keyboard():
    aiogram = pytest.importorskip("aiogram")
    from aiogram.types import Chat, Contact, Message, ReplyKeyboardMarkup, ReplyKeyboardRemove, Update
    from chatpack import ContactInput
    from chatpack.adapters.aiogram import AiogramAdapter

    async def scenario():
        chat = Chat(id=1, type="private")
        prompt = Message(message_id=7, date=0, chat=chat, text="Phone?")
        closed = Message(message_id=8, date=0, chat=chat, text="Closed")
        contact = Contact(phone_number="+989121234567", first_name="User")
        incoming = Message(message_id=9, date=0, chat=chat, contact=contact)
        async with aiogram.Bot("123456:example") as bot:
            bot.send_message = AsyncMock(side_effect=[prompt, closed])
            dispatcher = aiogram.Dispatcher()
            adapter = AiogramAdapter(bot, dispatcher)
            task = asyncio.create_task(ContactInput("phone", "Phone?").ask_value(adapter, 1))
            try:
                await wait_for_prompt(adapter, 1, 7)
                markup = bot.send_message.await_args.kwargs["reply_markup"]
                assert isinstance(markup, ReplyKeyboardMarkup)
                assert markup.keyboard[0][0].request_contact
                await dispatcher.feed_update(bot, Update(update_id=1, message=incoming))
                assert await task == "+989121234567"
                assert isinstance(bot.send_message.await_args.kwargs["reply_markup"], ReplyKeyboardRemove)
            finally:
                task.cancel()

    asyncio.run(scenario())


def test_telethon_location_request_and_route():
    telethon = pytest.importorskip("telethon")
    from telethon.tl import types
    from chatpack import LocationInput
    from chatpack.adapters.telethon import TelethonAdapter

    async def scenario():
        client = Mock()
        client._sequential_updates = False
        client.send_message = AsyncMock(side_effect=[
            SimpleNamespace(id=7, raw_text="Where?"),
            SimpleNamespace(id=8, raw_text="Closed"),
        ])
        adapter = TelethonAdapter(client)
        task = asyncio.create_task(LocationInput("place", "Where?").ask_value(adapter, 1))
        try:
            await wait_for_prompt(adapter, 1, 7)
            button = client.send_message.await_args.kwargs["buttons"][0][0]
            assert isinstance(button.button, types.KeyboardButtonRequestGeoLocation)
            media = types.MessageMediaGeo(geo=types.GeoPoint(long=51, lat=0, access_hash=0))
            event = SimpleNamespace(
                id=9, is_private=True, chat_id=1, raw_text="",
                message=SimpleNamespace(media=media, voice=None),
            )
            with pytest.raises(telethon.events.StopPropagation):
                await adapter._messages(event)
            assert await task == {"latitude": 0, "longitude": 51}
            assert isinstance(client.send_message.await_args.kwargs["buttons"], types.ReplyKeyboardHide)
        finally:
            task.cancel()

    asyncio.run(scenario())

