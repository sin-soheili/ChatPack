from types import SimpleNamespace

from pyrogram.types import ReplyKeyboardMarkup, ReplyKeyboardRemove
from telethon import Button, events, utils
from telethon.tl.functions.channels import GetParticipantRequest
from telethon.tl.types import (
    ChannelParticipantLeft, DocumentAttributeAudio, MessageMediaContact,
    MessageMediaPhoto, MessageMediaWebPage, ReplyInlineMarkup,
)

from chatpack.adapters._bridge import Adapter, BridgedMessage, native_parse_options


def _buttons(markup):
    if markup is None:
        return None
    if isinstance(markup, ReplyKeyboardRemove):
        return Button.clear(selective=markup.selective)
    if isinstance(markup, ReplyKeyboardMarkup):
        rows = []
        flags = {
            "resize": markup.resize_keyboard,
            "single_use": markup.one_time_keyboard,
            "selective": markup.selective,
        }
        for row in markup.keyboard:
            buttons = []
            for button in row:
                if button.request_contact:
                    factory = Button.request_phone
                elif button.request_location:
                    factory = Button.request_location
                else:
                    factory = Button.text
                buttons.append(factory(button.text, **flags))
            rows.append(buttons)
        return rows
    return [
        [
            Button.url(button.text, button.url)
            if button.url else Button.inline(button.text, button.callback_data)
            for button in row
        ]
        for row in markup.inline_keyboard
    ]


class TelethonAdapter(Adapter):
    """Connect Telethon 1.x bot updates before registering application handlers."""

    def __init__(self, client):
        super().__init__()
        if getattr(client, "_sequential_updates", False):
            raise ValueError("TelethonAdapter requires sequential_updates=False.")
        self.client = client
        client.add_event_handler(self._messages, events.NewMessage(incoming=True))
        client.add_event_handler(self._callbacks, events.CallbackQuery())

    async def _messages(self, event):
        if not event.is_private or not self._chatpack_listener.is_waiting(event.chat_id):
            return
        message = event.message
        media = message.media
        photo = None
        if isinstance(media, MessageMediaPhoto):
            file_id = utils.pack_bot_file_id(media.photo)
            if file_id:
                photo = SimpleNamespace(file_id=file_id)

        geo = getattr(media, "geo", None)
        location = None
        if hasattr(geo, "lat") and hasattr(geo, "long"):
            location = SimpleNamespace(latitude=geo.lat, longitude=geo.long)
        contact = None
        if isinstance(media, MessageMediaContact):
            contact = SimpleNamespace(phone_number=media.phone_number)

        voice = None
        if message.voice:
            audio = next(
                (
                    attr for attr in message.voice.attributes
                    if isinstance(attr, DocumentAttributeAudio)
                ),
                None,
            )
            file_id = utils.pack_bot_file_id(message.voice)
            if audio and file_id:
                voice = SimpleNamespace(file_id=file_id, duration=audio.duration)

        text = event.raw_text if media is None or isinstance(media, MessageMediaWebPage) else None
        if self.route_message(
            event.chat_id, message, event.id, text, photo,
            location=location, contact=contact, voice=voice,
        ):
            raise events.StopPropagation

    async def _callbacks(self, event):
        if not event.is_private or not event.data:
            return
        try:
            data = event.data.decode("utf-8")
        except UnicodeDecodeError:
            return
        user = SimpleNamespace(id=event.sender_id)
        if self.route_callback(event.chat_id, event, event.message_id, data, user):
            raise events.StopPropagation

    async def send_message(self, chat_id, text, *, reply_markup=None, **kwargs):
        if reply_markup is not None:
            kwargs["buttons"] = _buttons(reply_markup)
        message = await self.client.send_message(chat_id, text, **native_parse_options(kwargs))
        return BridgedMessage(self, chat_id, message, message.id, message.raw_text)

    async def edit_text(self, message, text, markup, **kwargs):
        return await self.client.edit_message(
            message.chat_id, message.id, text,
            buttons=_buttons(markup) or ReplyInlineMarkup(rows=[]),
            **native_parse_options(kwargs),
        )

    async def edit_reply_markup(self, message, markup):
        return await self.client.edit_message(
            message.chat_id, message.id, buttons=_buttons(markup) or ReplyInlineMarkup(rows=[]),
        )

    async def reply_text(self, message, text):
        return await self.client.send_message(message.chat_id, text, reply_to=message.id)

    async def copy_message(self, message, chat_id):
        return await self.client.send_message(chat_id, message.native)

    async def answer_callback(self, event, text, show_alert):
        return await event.answer(text, alert=show_alert)

    async def delete_messages(self, chat_id, message_ids):
        return await self.client.delete_messages(chat_id, message_ids)

    async def get_chat_member(self, chat_id, user_id):
        result = await self.client(GetParticipantRequest(chat_id, user_id))
        participant = result.participant
        rights = getattr(participant, "banned_rights", None)
        left = (
            isinstance(participant, ChannelParticipantLeft)
            or getattr(participant, "left", False)
            or getattr(rights, "view_messages", False)
        )
        return SimpleNamespace(status="left" if left else "member")

