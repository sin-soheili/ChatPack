from typing import Any, List, Optional
from pyrogram.types import (
    InlineKeyboardMarkup,
    InlineKeyboardButton,
    CallbackQuery,
    Message,
)
from chatpack.core.field import BaseField


class PhotoCollector(BaseField):
    """A field component that gathers multiple photos sent one after another.

    The user uploads any number of photos to the same chat and presses the
    inline finish button to commit the batch, while the component enforces an
    optional upload ceiling and a required minimum before committing.

    Attributes:
        collected_photos (List[str]): The ``file_id`` of every accepted photo.
    """

    def __init__(
        self,
        key: str,
        prompt: str,
        min_photos: int = 1,
        max_photos: Optional[int] = None,
        confirm_text: str = "☑️ Done Uploading",
        min_photos_alert: str = "Please send at least {min} photo(s).",
        max_photos_alert: str = "Maximum limit of {max} photos reached.",
        confirm_alert: str = "Upload finalized!",
        **kwargs,
    ):
        """Initializes the collector limits and its localized alert texts.

        Args:
            key (str): The result key this field writes into the form output.
            prompt (str): The instruction message shown above the finish button.
            min_photos (int, optional): Photos required before finishing.
            max_photos (Optional[int], optional): Hard cap on accepted photos.
            confirm_text (str, optional): Caption of the finish button.
            min_photos_alert (str, optional): Alert shown when finishing early.
            max_photos_alert (str, optional): Alert shown on exceeding ``max``.
            confirm_alert (str, optional): Toast shown on a valid finish.
            **kwargs: Additional arguments forwarded to :class:`BaseField`.
        """
        super().__init__(key=key, prompt=prompt, **kwargs)
        self.min_photos = min_photos
        self.max_photos = max_photos
        self.confirm_text = confirm_text
        self.min_photos_alert = min_photos_alert
        self.max_photos_alert = max_photos_alert
        self.confirm_alert = confirm_alert
        self.collected_photos: List[str] = []

    def _build_keyboard(self) -> InlineKeyboardMarkup:
        """Builds the finish row labelled with the running photo count."""
        count = len(self.collected_photos)
        btn_text = f"{self.confirm_text} ({count})"
        return InlineKeyboardMarkup(
            [
                [
                    InlineKeyboardButton(
                        text=btn_text,
                        callback_data=f"{self.CALLBACK_PREFIX}:{self.key}:done",
                    )
                ]
            ]
        )

    def _get_kwargs(self, is_retry: bool = False) -> dict:
        """Attaches the finish button to the prompt message."""
        return {
            "reply_markup": self._build_keyboard(),
        }

    async def process_response(
        self, update: Message | CallbackQuery, sent_message: Message
    ) -> Any:
        """Stores incoming photos and finalizes the batch on the finish click.

        Returns:
            list[str] | None: A copy of the collected ``file_id`` list once the
            user finishes, otherwise ``None`` so the field keeps waiting.
        """
        if isinstance(update, Message):
            if update.photo:
                if (
                    self.max_photos
                    and len(self.collected_photos) >= self.max_photos
                ):
                    alert = self.max_photos_alert.format(max=self.max_photos)
                    await update.reply_text(f"⚠️ {alert}")
                    return None

                self.collected_photos.append(update.photo.file_id)

                if sent_message:
                    await sent_message.edit_reply_markup(
                        reply_markup=self._build_keyboard()
                    )

                return None

            return None

        if isinstance(update, CallbackQuery):
            segments = self._parse_callback(update.data)
            if segments is None or segments[0] != "done":
                return None

            if len(self.collected_photos) < self.min_photos:
                alert = self.min_photos_alert.format(min=self.min_photos)
                await update.answer(alert, show_alert=True)
                return None

            await update.answer(self.confirm_alert)
            return list(self.collected_photos)

        return None

    async def ask_value(self, client, chat_id: int, timeout: int = 120) -> List[str]:
        """A helper for standalone usage that yields the collected file IDs."""
        value, _ = await self.ask(client, chat_id, timeout=timeout)
        return value
