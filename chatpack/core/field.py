import asyncio
from typing import Callable, Any, Protocol
from pyrogram.types import Message
from chatpack.utils.listener import listener_manager


class FieldClient(Protocol):
    async def send_message(self, chat_id: int, text: str, **kwargs) -> Message:
        ...

    async def delete_messages(self, chat_id: int, message_ids: list[int]) -> Any:
        ...


class BaseField:
    """The foundational building block for all interactive chatpack fields.

    It manages the lifecycle of prompting, awaiting asynchronous updates,
    input validation, timeout handling, and tracking message IDs for cleanup.
    """

    #: Namespace prefix every component uses for its callback payloads
    #: (``cp:<field key>:<action>[:<value>]``).
    CALLBACK_PREFIX = "cp"

    def __init__(
        self,
        key: str,
        prompt: str,
        validators: list[Callable[[Any], bool]] = None,
        error_message: str = "Invalid input, please try again.",
        timeout_message: str = "⏱ Session timed out due to inactivity.",
    ):
        """Initializes the base field state and tracking attributes."""
        self.key = key
        self.prompt = prompt
        self.validators = validators or []
        self.error_message = error_message
        self.timeout_message = timeout_message

    def _validate(self, value: Any) -> bool:
        """Runs the collected validators against the extracted value."""
        for validator in self.validators:
            if not validator(value):
                return False
        return True

    def _parse_callback(self, data: str | bytes | None) -> list[str] | None:
        """Extracts the payload segments of a callback owned by this field.

        Buttons are namespaced as ``cp:<field key>:<action>[:<value>]`` so a
        stale or foreign keyboard cannot be mistaken for the current flow.

        Args:
            data (str | bytes | None): The raw ``callback_data`` of the update.

        Returns:
            list[str] | None: The segments after the namespace (for example
            ``["set", "4"]``), or ``None`` when the payload is missing or does
            not belong to this field.
        """
        if not isinstance(data, str):
            return None

        parts = data.split(":")
        if len(parts) < 3 or parts[0] != self.CALLBACK_PREFIX:
            return None
        if parts[1] != self.key:
            return None
        return parts[2:]

    def _get_kwargs(self, is_retry: bool = False) -> dict:
        """Hook to append extra arguments like reply_markup to the prompt message."""
        return {}

    def _prompt_text(self) -> str:
        return self.prompt

    async def ask_value(self, client: FieldClient, chat_id: int, timeout: int = 120) -> Any:
        value, _ = await self.ask(client, chat_id, timeout=timeout)
        return value

    async def ask(
        self,
        client: FieldClient,
        chat_id: int,
        timeout: int = 120,
        tracked_ids: list[int] | None = None,
    ) -> tuple[Any, list[int]]:
        """Orchestrates the message request/response loop within a secure chat lock.

        Args:
            client: A Pyrogram client, AiogramAdapter, or TelethonAdapter.
            chat_id (int): The target Telegram chat ID.
            timeout (int, optional): Seconds to wait for each user answer.
            tracked_ids (list[int] | None, optional): An accumulator owned by the
                caller. When supplied, every prompt and answer ID is appended to
                it, so the IDs survive the ``TimeoutError`` / ``CancelledError``
                that a form still has to clean up after. Without it the field
                keeps its own private list.

        Returns:
            tuple[Any, list[int]]: The validated value and the tracked IDs.
        """
        listener = getattr(client, "_chatpack_listener", listener_manager)
        current_prompt = self._prompt_text()
        is_retry = False
        tracked_message_ids = tracked_ids if tracked_ids is not None else []

        while True:
            extra_kwargs = self._get_kwargs(is_retry=is_retry)
            sent_message = await client.send_message(
                chat_id, current_prompt, **extra_kwargs
            )
            tracked_message_ids.append(sent_message.id)

            while True:
                loop = asyncio.get_running_loop()
                future = loop.create_future()

                listener.register_listener(chat_id, future, sent_message.id)

                try:
                    update = await asyncio.wait_for(future, timeout=timeout)

                    if isinstance(update, Message):
                        tracked_message_ids.append(update.id)
                        if update.text == "/cancel":
                            raise asyncio.CancelledError(
                                "Flow cancelled by user."
                            )

                    value = await self.process_response(update, sent_message)

                    if value is None:
                        continue

                    if self._validate(value):
                        return value, tracked_message_ids

                    is_retry = True
                    current_prompt = f"⚠️ {self.error_message}\n\n{self._prompt_text()}"
                    break

                except asyncio.TimeoutError:
                    await client.send_message(chat_id, self.timeout_message)
                    raise asyncio.TimeoutError("Flow timed out.")

                finally:
                    listener.unregister_listener(chat_id, future)
