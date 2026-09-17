import asyncio
from typing import List, Dict, Any, Callable, Union, Optional
from pyrogram import Client
from chatpack.core.field import BaseField


class BranchingForm:
    """A graph-based form manager supporting conditional navigation and dynamic field routing.

    Executes fields non-linearly based on user inputs or explicitly provided decision routes,
    while inheriting history tracking, timeouts, and automatic cleanup mechanics.
    """

    def __init__(
        self,
        fields: List[BaseField],
        routes: Optional[
            Dict[str, Union[str, Callable[[Any, Dict[str, Any]], Optional[str]]]]
        ] = None,
        start_key: Optional[str] = None,
        timeout_per_field: int = 120,
        cleanup: bool = False,
    ):
        """Initializes the BranchingForm configuration with graph-based field routing."""
        self.fields_map: Dict[str, BaseField] = {
            field.key: field for field in fields
        }
        self.routes = routes or {}
        self.start_key = start_key or (fields[0].key if fields else None)
        self.timeout_per_field = timeout_per_field
        self.cleanup = cleanup

    async def run(self, client: Client, chat_id: int) -> Optional[Dict[str, Any]]:
        """Executes the branching sequence until a terminal node is reached.

        As in :class:`~chatpack.core.form.Form`, every field appends its message
        IDs to one shared list so cancellation and timeout paths can still clean
        up the whole UI.
        """
        if not self.start_key or self.start_key not in self.fields_map:
            raise ValueError(
                "Invalid or missing starting field key for BranchingForm."
            )

        results: Dict[str, Any] = {}
        all_tracked_ids: List[int] = []
        current_key: Optional[str] = self.start_key

        try:
            while current_key:
                field = self.fields_map.get(current_key)
                if not field:
                    break

                value, _ = await field.ask(
                    client,
                    chat_id,
                    timeout=self.timeout_per_field,
                    tracked_ids=all_tracked_ids,
                )
                results[field.key] = value

                current_key = self._get_next_key(current_key, value, results)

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

    def _get_next_key(
        self,
        current_key: str,
        current_value: Any,
        all_results: Dict[str, Any],
    ) -> Optional[str]:
        """Resolves the key for the next field based on defined routing rules."""
        route = self.routes.get(current_key)

        if route is None:
            return None

        if callable(route):
            return route(current_value, all_results)

        return route
