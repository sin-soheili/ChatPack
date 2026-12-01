from pyrogram.types import Message

from chatpack.components._inline import InlineField


class TagInput(InlineField):
    """Collect ordered, distinct tags. Each text message adds one tag."""

    def __init__(
        self, key, prompt, min_tags=0, max_tags=10, *, done_text="Done",
        remove_text="Remove {tag}", **kwargs,
    ):
        super().__init__(key, prompt, **kwargs)
        if (
            type(min_tags) is not int or type(max_tags) is not int
            or not 0 <= min_tags <= max_tags <= 50
        ):
            raise ValueError("Require 0 <= min_tags <= max_tags <= 50.")
        self.min_tags, self.max_tags = min_tags, max_tags
        self.done_text, self.remove_text = done_text, remove_text

    def _reset(self):
        self._tags = {}
        self._next_id = 0

    def _buttons(self):
        rows = [
            [(self.remove_text.format(tag=tag), f"remove:{index}")]
            for index, tag in self._tags.items()
        ]
        return self._keyboard([*rows, [(self.done_text, "done")]])

    async def process_response(self, update, sent_message):
        if isinstance(update, Message) and update.text:
            tag = update.text.strip()
            if (
                len(self._tags) < self.max_tags and 0 < len(tag) <= 32
                and len(tag.splitlines()) == 1
                and tag.casefold() not in {value.casefold() for value in self._tags.values()}
            ):
                self._tags[str(self._next_id)] = tag
                self._next_id += 1
                await sent_message.edit_reply_markup(reply_markup=self._buttons())
            return None

        action = self._segments(update, sent_message)
        if action == ["done"]:
            if len(self._tags) < self.min_tags:
                await update.answer(self.error_message, show_alert=True)
                return None
            await update.answer()
            await self._finish(sent_message)
            return list(self._tags.values())
        if action and len(action) == 2 and action[0] == "remove":
            await update.answer()
            if self._tags.pop(action[1], None) is not None:
                await sent_message.edit_reply_markup(reply_markup=self._buttons())
        return None

