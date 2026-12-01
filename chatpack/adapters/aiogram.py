from aiogram.types import (
    InlineKeyboardButton, InlineKeyboardMarkup, KeyboardButton, Message,
    ReplyKeyboardMarkup, ReplyKeyboardRemove,
)
from pyrogram.types import ReplyKeyboardMarkup as ChatPackReplyKeyboard
from pyrogram.types import ReplyKeyboardRemove as ChatPackRemoveKeyboard

from chatpack.adapters._bridge import Adapter, BridgedMessage, native_parse_options


def _markup(markup):
    native_types = (InlineKeyboardMarkup, ReplyKeyboardMarkup, ReplyKeyboardRemove)
    if markup is None or isinstance(markup, native_types):
        return markup
    if isinstance(markup, ChatPackRemoveKeyboard):
        return ReplyKeyboardRemove(remove_keyboard=True, selective=markup.selective)
    if isinstance(markup, ChatPackReplyKeyboard):
        return ReplyKeyboardMarkup(
            keyboard=[
                [KeyboardButton(
                    text=button.text, request_contact=button.request_contact,
                    request_location=button.request_location,
                ) for button in row]
                for row in markup.keyboard
            ],
            resize_keyboard=markup.resize_keyboard, one_time_keyboard=markup.one_time_keyboard,
            selective=markup.selective,
        )
    if not hasattr(markup, "inline_keyboard"):
        return markup
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(
                text=button.text, url=button.url, callback_data=button.callback_data
            )
            for button in row
        ]
        for row in markup.inline_keyboard
    ])


class AiogramAdapter(Adapter):
    """Connect one aiogram 3 Bot to a Dispatcher or Router before polling."""

    def __init__(self, bot, router):
        super().__init__()
        self.bot = bot
        router.message.outer_middleware(self._messages)
        router.callback_query.outer_middleware(self._callbacks)

    async def _messages(self, handler, event, data):
        if data.get("bot") is self.bot and event.chat.type == "private":
            consumed = self.route_message(
                event.chat.id, event, event.message_id,
                event.text, event.photo[-1] if event.photo else None,
                location=event.location, contact=event.contact, voice=event.voice,
            )
            if consumed:
                return None
        return await handler(event, data)

    async def _callbacks(self, handler, event, data):
        message = event.message
        if (
            data.get("bot") is self.bot
            and isinstance(message, Message)
            and message.chat.type == "private"
            and self.route_callback(
                message.chat.id, event, message.message_id, event.data, event.from_user
            )
        ):
            return None
        return await handler(event, data)

    async def send_message(self, chat_id, text, *, reply_markup=None, **kwargs):
        message = await self.bot.send_message(
            chat_id, text, reply_markup=_markup(reply_markup), **native_parse_options(kwargs)
        )
        return BridgedMessage(self, chat_id, message, message.message_id, message.text)

    async def edit_text(self, message, text, markup, **kwargs):
        return await self.bot.edit_message_text(
            text=text, chat_id=message.chat_id, message_id=message.id,
            reply_markup=_markup(markup), **native_parse_options(kwargs),
        )

    async def edit_reply_markup(self, message, markup):
        return await self.bot.edit_message_reply_markup(
            chat_id=message.chat_id, message_id=message.id, reply_markup=_markup(markup)
        )

    async def reply_text(self, message, text):
        return await self.bot.send_message(message.chat_id, text, reply_to_message_id=message.id)

    async def copy_message(self, message, chat_id):
        return await self.bot.copy_message(chat_id, message.chat_id, message.id)

    async def answer_callback(self, event, text, show_alert):
        return await self.bot.answer_callback_query(event.id, text=text, show_alert=show_alert)

    async def delete_messages(self, chat_id, message_ids):
        ids = list(dict.fromkeys(message_ids))
        for start in range(0, len(ids), 100):
            await self.bot.delete_messages(chat_id, ids[start:start + 100])

    async def get_chat_member(self, chat_id, user_id):
        return await self.bot.get_chat_member(chat_id, user_id)

