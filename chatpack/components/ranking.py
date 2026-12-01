from chatpack.components._inline import InlineField


class RankingMenu(InlineField):
    """Return choice keys in the order the user ranks them."""

    def __init__(self, key, prompt, options, count=None, *, undo_text="Undo last", **kwargs):
        super().__init__(key, prompt, **kwargs)
        self.options = tuple(options.items()) if isinstance(options, dict) else tuple(
            (label, label) for label in options
        )
        self.count = len(self.options) if count is None else count
        if type(self.count) is not int or not 1 <= self.count <= len(self.options) <= 99:
            raise ValueError("Provide up to 99 options and a count within their range.")
        if len({key for key, _ in self.options}) != len(self.options):
            raise ValueError("Ranking option keys must be unique.")
        self.undo_text = undo_text

    def _reset(self):
        self._ranking = []

    def _display(self):
        if not self._ranking:
            return self.prompt
        label = self.options[self._ranking[-1]][1]
        return f"{self.prompt}\n\n{len(self._ranking)}/{self.count} · {label}"

    def _buttons(self):
        rows = [
            [(label, f"rank:{index}")]
            for index, (_, label) in enumerate(self.options)
            if index not in self._ranking
        ]
        if self._ranking:
            rows.append([(self.undo_text, "undo")])
        return self._keyboard(rows)

    async def process_response(self, update, sent_message):
        action = self._segments(update, sent_message)
        if action == ["undo"] and self._ranking:
            await update.answer()
            self._ranking.pop()
            await self._refresh(sent_message)
        elif action and len(action) == 2 and action[0] == "rank":
            try:
                index = int(action[1])
            except ValueError:
                return None
            if not 0 <= index < len(self.options) or index in self._ranking:
                await update.answer()
                return None
            await update.answer()
            self._ranking.append(index)
            if len(self._ranking) == self.count:
                await self._finish(sent_message)
                return [self.options[item][0] for item in self._ranking]
            await self._refresh(sent_message)
        return None

