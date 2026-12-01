from pyrogram.enums import ParseMode
from pyrogram.types import CallbackQuery, Message

from chatpack.utils.listener import MessageListener


def native_parse_options(kwargs):
    if kwargs.get("parse_mode") == ParseMode.DISABLED:
        kwargs["parse_mode"] = None
    return kwargs


class Adapter:
    def __init__(self):
        self._chatpack_listener = MessageListener()

    def route_message(self, chat_id, native, message_id, text, photo=None, **media):
        if not self._chatpack_listener.is_waiting(chat_id):
            return False
        return self._chatpack_listener.resolve(
            chat_id, BridgedMessage(self, chat_id, native, message_id, text, photo, **media)
        )

    def route_callback(self, chat_id, native, message_id, data, user):
        if message_id is None or not isinstance(data, str) or not data.startswith("cp:"):
            return False
        if not self._chatpack_listener.is_waiting(chat_id, message_id):
            return False
        return self._chatpack_listener.resolve(
            chat_id, BridgedCallback(self, native, data, user)
        )


class BridgedMessage(Message):
    def __init__(self, adapter, chat_id, native, message_id, text=None, photo=None, **media):
        super().__init__(id=message_id, text=text, photo=photo, client=adapter, **media)
        self.native = native
        self.chat_id = chat_id

    async def edit_text(self, text, reply_markup=None, **kwargs):
        return await self._client.edit_text(self, text, reply_markup, **kwargs)

    async def edit_reply_markup(self, reply_markup=None):
        return await self._client.edit_reply_markup(self, reply_markup)

    async def reply_text(self, text):
        return await self._client.reply_text(self, text)

    async def copy(self, chat_id):
        return await self._client.copy_message(self, chat_id)


class BridgedCallback(CallbackQuery):
    def __init__(self, adapter, native, data, user):
        super().__init__(
            id=str(native.id), from_user=user, chat_instance="", data=data, client=adapter
        )
        self.native = native

    async def answer(self, text=None, show_alert=False):
        return await self._client.answer_callback(self.native, text, show_alert)

