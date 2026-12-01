from chatpack.components._inline import InlineField


class QuantityStepper(InlineField):
    """Adjust a bounded integer with inline buttons and confirm the result."""

    def __init__(
        self, key, prompt, minimum=0, maximum=100, initial=None, step=1,
        *, minus_text="−", plus_text="+", confirm_text="Confirm", **kwargs,
    ):
        super().__init__(key, prompt, **kwargs)
        initial = minimum if initial is None else initial
        if any(type(value) is not int for value in (minimum, maximum, initial, step)):
            raise ValueError("Quantity bounds, initial value, and step must be integers.")
        if minimum > initial or initial > maximum or step < 1:
            raise ValueError("Require minimum <= initial <= maximum and step > 0.")
        self.minimum, self.maximum, self.initial, self.step = minimum, maximum, initial, step
        self.minus_text, self.plus_text = minus_text, plus_text
        self.confirm_text = confirm_text

    def _reset(self):
        self._value = self.initial

    def _display(self):
        return f"{self.prompt}\n\n{self._value}"

    def _buttons(self):
        return self._keyboard([
            [(self.minus_text, "minus"), (str(self._value), "value"), (self.plus_text, "plus")],
            [(self.confirm_text, "confirm")],
        ])

    async def process_response(self, update, sent_message):
        action = self._segments(update, sent_message)
        if not action:
            return None
        if action == ["confirm"]:
            await update.answer()
            await self._finish(sent_message)
            return self._value
        if action in (["minus"], ["plus"], ["value"]):
            await update.answer()
        if action == ["minus"]:
            value = max(self.minimum, self._value - self.step)
        elif action == ["plus"]:
            value = min(self.maximum, self._value + self.step)
        else:
            return None
        if value != self._value:
            self._value = value
            await self._refresh(sent_message)
        return None

