from typing import Any, List, Optional
from pyrogram.types import (
    InlineKeyboardMarkup,
    InlineKeyboardButton,
    CallbackQuery,
    Message,
)
from chatpack.core.field import BaseField


class Option:
    """A single selectable entry of a :class:`MultiSelectMenu`.

    Attributes:
        key (str): The stable identifier handed back to the caller.
        label (str): The human readable caption rendered on the button.
        icon (str): An optional emoji prefix rendered before the label.
    """

    def __init__(self, key: str, label: str, icon: str = ""):
        """Initializes the option with its identifier and display text."""
        self.key = key
        self.label = label
        self.icon = icon

    def render_label(self, is_selected: bool) -> str:
        """Renders the checkbox caption matching the given selection state."""
        check = "✅" if is_selected else "🔲"
        icon_str = f"{self.icon} " if self.icon else ""
        return f"{check} {icon_str}{self.label}"


class MultiSelectMenu(BaseField):
    """A multi-choice checkbox menu committing the batch through a confirm button.

    The user toggles any number of options on a single keyboard and commits the
    selection explicitly, which allows the component to enforce minimum and
    maximum selection limits before the field releases a value.

    Attributes:
        options (List[Option]): The selectable entries, in display order.
        selected_keys (set): The keys currently toggled on by the user.
    """

    def __init__(
        self,
        key: str,
        prompt: str,
        options: List[Option],
        min_selections: int = 0,
        max_selections: Optional[int] = None,
        confirm_text: str = "☑️ Confirm & Continue",
        columns: int = 2,
        select_alert_text: str = "Selected",
        deselect_alert_text: str = "Deselected",
        max_selections_alert_text: str = "You can select at most {max} items.",
        min_selections_alert_text: str = "Please select at least {min} items.",
        confirm_alert_text: str = "Confirmed",
        **kwargs,
    ):
        """Initializes the checkbox grid, its limits, and the alert texts.

        Args:
            key (str): The result key this field writes into the form output.
            prompt (str): The question rendered above the checkbox grid.
            options (List[Option]): The selectable entries in display order.
            min_selections (int, optional): Minimum picks required to confirm.
            max_selections (Optional[int], optional): Hard cap on picks.
            confirm_text (str, optional): Caption of the confirm button.
            columns (int, optional): Buttons rendered per keyboard row.
            select_alert_text (str, optional): Toast shown on a toggle on.
            deselect_alert_text (str, optional): Toast shown on a toggle off.
            max_selections_alert_text (str, optional): Alert when ``max`` is hit.
            min_selections_alert_text (str, optional): Alert when below ``min``.
            confirm_alert_text (str, optional): Toast shown on a valid confirm.
            **kwargs: Additional arguments forwarded to :class:`BaseField`.
        """
        super().__init__(key=key, prompt=prompt, **kwargs)
        self.options = options
        self.options_map = {opt.key: opt for opt in options}
        self.min_selections = min_selections
        self.max_selections = max_selections
        self.confirm_text = confirm_text
        self.columns = max(1, columns)
        self.select_alert_text = select_alert_text
        self.deselect_alert_text = deselect_alert_text
        self.max_selections_alert_text = max_selections_alert_text
        self.min_selections_alert_text = min_selections_alert_text
        self.confirm_alert_text = confirm_alert_text
        self.selected_keys: set = set()

    def selected_in_order(self) -> List[str]:
        """Returns the toggled keys following the declared ``options`` order.

        Set iteration order is not stable between runs, so the display order of
        the configured options is the single source of truth for the value that
        is handed back to the caller.
        """
        return [opt.key for opt in self.options if opt.key in self.selected_keys]

    def _build_keyboard(self) -> InlineKeyboardMarkup:
        """Builds the checkbox grid followed by the confirm row."""
        buttons: List[List[InlineKeyboardButton]] = []
        row: List[InlineKeyboardButton] = []

        for opt in self.options:
            is_selected = opt.key in self.selected_keys
            row.append(
                InlineKeyboardButton(
                    text=opt.render_label(is_selected),
                    callback_data=(
                        f"{self.CALLBACK_PREFIX}:{self.key}:toggle:{opt.key}"
                    ),
                )
            )

            if len(row) == self.columns:
                buttons.append(row)
                row = []

        if row:
            buttons.append(row)

        confirm_label = f"{self.confirm_text} ({len(self.selected_keys)})"
        buttons.append(
            [
                InlineKeyboardButton(
                    text=confirm_label,
                    callback_data=f"{self.CALLBACK_PREFIX}:{self.key}:confirm",
                )
            ]
        )

        return InlineKeyboardMarkup(buttons)

    def _get_kwargs(self, is_retry: bool = False) -> dict:
        """Attaches the checkbox keyboard to the prompt message."""
        return {
            "reply_markup": self._build_keyboard(),
        }

    async def process_response(
        self, update: Message | CallbackQuery, sent_message: Message
    ) -> Any:
        """Handles checkbox toggles and the final confirmation click.

        Returns:
            list[str] | None: The selected keys in option order once confirmed,
            otherwise ``None`` so the field keeps waiting for further input.
        """
        if not isinstance(update, CallbackQuery):
            return None

        segments = self._parse_callback(update.data)
        if segments is None:
            return None

        action = segments[0]
        value = segments[1] if len(segments) > 1 else None

        if action == "toggle" and value in self.options_map:
            if value in self.selected_keys:
                self.selected_keys.remove(value)
                await update.answer(self.deselect_alert_text)
            else:
                if (
                    self.max_selections
                    and len(self.selected_keys) >= self.max_selections
                ):
                    alert_msg = self.max_selections_alert_text.format(
                        max=self.max_selections
                    )
                    await update.answer(alert_msg, show_alert=True)
                    return None

                self.selected_keys.add(value)
                await update.answer(self.select_alert_text)

            await sent_message.edit_reply_markup(
                reply_markup=self._build_keyboard()
            )
            return None

        if action == "confirm":
            if len(self.selected_keys) < self.min_selections:
                alert_msg = self.min_selections_alert_text.format(
                    min=self.min_selections
                )
                await update.answer(alert_msg, show_alert=True)
                return None

            await update.answer(self.confirm_alert_text)
            return self.selected_in_order()

        return None

    async def ask_value(self, client, chat_id: int, timeout: int = 120) -> List[str]:
        """A helper for standalone usage that yields the selected keys."""
        value, _ = await self.ask(client, chat_id, timeout=timeout)
        return value
