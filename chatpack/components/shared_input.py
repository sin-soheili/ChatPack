import logging
import re
from unicodedata import decimal

from pyrogram.types import KeyboardButton, Message, ReplyKeyboardMarkup, ReplyKeyboardRemove

from chatpack.core.field import BaseField

logger = logging.getLogger(__name__)


class SharedInput(BaseField):
    def __init__(self, key, prompt, share_text, close_text, **kwargs):
        super().__init__(key, prompt, **kwargs)
        self.share_text, self.close_text = share_text, close_text

    def _get_kwargs(self, is_retry=False):
        button = KeyboardButton(self.share_text, **self.request)
        return {"reply_markup": ReplyKeyboardMarkup(
            [[button]], resize_keyboard=True, one_time_keyboard=True
        )}

    async def ask(self, client, chat_id, timeout=120, tracked_ids=None):
        ids = tracked_ids if tracked_ids is not None else []
        seen = len(ids)
        try:
            return await super().ask(client, chat_id, timeout, ids)
        finally:
            if len(ids) > seen:
                try:
                    closed = await client.send_message(
                        chat_id, self.close_text, reply_markup=ReplyKeyboardRemove()
                    )
                    ids.append(closed.id)
                except Exception:
                    logger.warning(
                        "Could not remove the reply keyboard for %s", self.key, exc_info=True
                    )


class LocationInput(SharedInput):
    """Accept shared coordinates or a typed address."""

    request = {"request_location": True}

    def __init__(
        self, key, prompt, *, share_text="Share location", close_text="Location input closed.",
        **kwargs,
    ):
        super().__init__(key, prompt, share_text, close_text, **kwargs)

    async def process_response(self, update, sent_message):
        if not isinstance(update, Message):
            return None
        if update.location is not None:
            return {"latitude": update.location.latitude, "longitude": update.location.longitude}
        if update.text and update.text.strip():
            return {"address": update.text.strip()}
        return None


class ContactInput(SharedInput):
    """Accept a contact or typed phone number and normalize its digits."""

    request = {"request_contact": True}

    def __init__(
        self, key, prompt, *, share_text="Share phone number", close_text="Phone input closed.",
        **kwargs,
    ):
        super().__init__(key, prompt, share_text, close_text, **kwargs)

    async def process_response(self, update, sent_message):
        if not isinstance(update, Message):
            return None
        number = update.contact.phone_number if update.contact is not None else update.text
        if number is None:
            return None
        number = re.sub(r"[\s().-]", "", number)
        prefix = "+" if number.startswith("+") else ""
        digits = number[len(prefix):]
        if not 7 <= len(digits) <= 15 or not digits.isdecimal():
            return ""
        return prefix + "".join(str(decimal(digit)) for digit in digits)

    def _validate(self, value):
        return bool(value) and super()._validate(value)

