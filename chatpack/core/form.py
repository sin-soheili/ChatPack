import asyncio
from typing import List, Any
from chatpack.core.field import FieldClient


class Form:
    """A collection manager responsible for sequencing multiple chatpack fields.

    It handles executing individual fields in order, aggregate collected form results,
    manages timeouts collectively, and optionally flushes the chat UI history.
    """

    def __init__(
        self, fields: List[Any], timeout_per_field: int = 120, cleanup: bool = False
    ):
        """Initializes the Form configuration with targeted sequential fields."""
        self.fields = fields
        self.timeout_per_field = timeout_per_field
        self.cleanup = cleanup

    async def run(self, client: FieldClient, chat_id: int) -> dict | None:
        """Executes the fields in order and compiles the gathered response dataset.

        Every field appends its prompt/answer message IDs to one shared list, so
        the cleanup routine still deletes the whole UI when a flow ends by
        timeout or by ``/cancel`` instead of by a valid answer.
        """
        results = {}
        all_tracked_ids = []

        try:
            for field in self.fields:
                value, _ = await field.ask(
                    client,
                    chat_id,
                    timeout=self.timeout_per_field,
                    tracked_ids=all_tracked_ids,
                )
                results[field.key] = value

            if self.cleanup and all_tracked_ids:
                asyncio.create_task(
                    client.delete_messages(chat_id, all_tracked_ids)
                )

            return results

        except (asyncio.TimeoutError, asyncio.CancelledError):
            if self.cleanup and all_tracked_ids:
                asyncio.create_task(
                    client.delete_messages(chat_id, all_tracked_ids)
                )
            return None
