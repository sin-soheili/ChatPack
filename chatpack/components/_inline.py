from copy import copy

from pyrogram.enums import ParseMode
from pyrogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup

from chatpack.core.field import BaseField


class InlineField(BaseField):
    """Common callback encoding and per-run state for interactive keyboards."""

    def __init__(self, key, prompt, **kwargs):
        if not key or ":" in key or len(key.encode()) > 40:
            raise ValueError("An inline field key must be 1–40 UTF-8 bytes without colons.")
        super().__init__(key, prompt, **kwargs)

    async def ask(self, client, chat_id, timeout=120, tracked_ids=None):
        field = copy(self)
        field._reset()
        return await super(InlineField, field).ask(client, chat_id, timeout, tracked_ids)

    def _reset(self):
        pass

    def _segments(self, update, message):
        if not isinstance(update, CallbackQuery):
            return None
        origin = update.message
        if origin is not None and origin.id != message.id:
            return None
        return self._parse_callback(update.data)

    def _keyboard(self, rows):
        return InlineKeyboardMarkup([
            [
                InlineKeyboardButton(label, callback_data=f"cp:{self.key}:{action}")
                for label, action in row
            ]
            for row in rows
        ])

    def _display(self):
        return self.prompt

    def _prompt_text(self):
        return self._display()

    def _get_kwargs(self, is_retry=False):
        return {"reply_markup": self._buttons(), "parse_mode": ParseMode.DISABLED}

    async def _refresh(self, message):
        await message.edit_text(
            self._display(), reply_markup=self._buttons(), parse_mode=ParseMode.DISABLED
        )

    async def _finish(self, message):
        await message.edit_reply_markup(reply_markup=None)

