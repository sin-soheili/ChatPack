from chatpack.components.select import SelectMenu
from chatpack.core.field import BaseField


class RepeatableGroup(BaseField):
    """Run a fresh group of fields for each entry and return the collected rows."""

    def __init__(
        self, key, fields_factory, *, prompt="Add an entry?", min_entries=1, max_entries=10,
        add_text="Add entry", done_text="Done", **kwargs,
    ):
        super().__init__(key, prompt, **kwargs)
        if not key or ":" in key or len(key.encode()) > 40:
            raise ValueError("A repeatable group key must be 1–40 UTF-8 bytes without colons.")
        if not callable(fields_factory):
            raise TypeError("fields_factory must create a new sequence of fields.")
        if (
            type(min_entries) is not int or type(max_entries) is not int
            or not 0 <= min_entries <= max_entries or max_entries == 0
        ):
            raise ValueError("Require 0 <= min_entries <= max_entries and max_entries > 0.")
        self.fields_factory = fields_factory
        self.min_entries, self.max_entries = min_entries, max_entries
        self.add_text, self.done_text = add_text, done_text

    async def ask(self, client, chat_id, timeout=120, tracked_ids=None):
        ids = tracked_ids if tracked_ids is not None else []
        while True:
            entries = []
            while len(entries) < self.max_entries:
                if len(entries) >= self.min_entries:
                    gate = SelectMenu(
                        self.key, self.prompt, {"add": self.add_text, "done": self.done_text}
                    )
                    choice, _ = await gate.ask(client, chat_id, timeout, ids)
                    if choice == "done":
                        break
                fields = list(self.fields_factory())
                if not fields or len({field.key for field in fields}) != len(fields):
                    raise ValueError("Each repeated entry needs one or more uniquely keyed fields.")
                entry = {}
                for field in fields:
                    entry[field.key], _ = await field.ask(client, chat_id, timeout, ids)
                entries.append(entry)

            if self._validate(entries):
                return entries, ids
            prompt = await client.send_message(chat_id, self.error_message)
            ids.append(prompt.id)

