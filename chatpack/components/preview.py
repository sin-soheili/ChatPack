from pyrogram.enums import ParseMode
from pyrogram.types import Message

from chatpack.components._inline import InlineField


class MessagePreview(InlineField):
    """Review a plain-text draft, edit it, or discard it."""

    def __init__(
        self, key, prompt, draft, *, approve_text="Approve", edit_text="Edit",
        discard_text="Discard", back_text="Back", edit_prompt="Send the replacement text.",
        max_length=3000, **kwargs,
    ):
        super().__init__(key, prompt, **kwargs)
        if type(max_length) is not int or not 1 <= max_length <= 3000:
            raise ValueError("max_length must be an integer from 1 to 3000.")
        self.max_length = max_length
        if not self._fits(draft):
            raise ValueError("The draft must be nonempty and fit in the Telegram preview.")
        self.draft = draft
        self.approve_text, self.edit_text, self.discard_text = approve_text, edit_text, discard_text
        self.back_text, self.edit_prompt = back_text, edit_prompt

    def _fits(self, draft):
        return (
            isinstance(draft, str) and bool(draft.strip()) and len(draft) <= self.max_length
            and len(f"{self.prompt}\n\n{draft}".encode("utf-16-le")) // 2 <= 4096
        )

    def _reset(self):
        self._draft = self.draft
        self._editing = False
        self._shown_error = False

    def _display(self):
        return self.edit_prompt if self._editing else f"{self.prompt}\n\n{self._draft}"

    def _buttons(self):
        actions = (
            [(self.back_text, "back")]
            if self._editing else [(self.approve_text, "approve"), (self.edit_text, "edit")]
        )
        return self._keyboard([actions, [(self.discard_text, "discard")]])

    async def process_response(self, update, sent_message):
        if self._editing and isinstance(update, Message) and update.text:
            if self._fits(update.text):
                self._draft = update.text
                self._editing = False
                await self._refresh(sent_message)
            elif not self._shown_error:
                self._shown_error = True
                await sent_message.edit_text(
                    f"{self.error_message}\n\n{self.edit_prompt}",
                    reply_markup=self._buttons(), parse_mode=ParseMode.DISABLED,
                )
            return None

        action = self._segments(update, sent_message)
        if action == ["discard"] or (action == ["approve"] and not self._editing):
            await update.answer()
            await self._finish(sent_message)
            if action == ["discard"]:
                return {"action": "discarded", "text": None}
            return {"action": "approved", "text": self._draft}
        if action == ["edit"] and not self._editing:
            await update.answer()
            self._editing = True
            self._shown_error = False
            await self._refresh(sent_message)
        elif action == ["back"] and self._editing:
            await update.answer()
            self._editing = False
            await self._refresh(sent_message)
        return None

