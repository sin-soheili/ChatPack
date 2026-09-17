"""Unit tests for the listener registry that routes updates into active flows."""

import asyncio

from conftest import CHAT_ID, make_callback, make_text_message
from chatpack.utils.listener import listener_manager


def _new_future():
    return asyncio.get_running_loop().create_future()


def test_register_places_a_future_under_the_chat_id():
    async def scenario():
        future = _new_future()
        listener_manager.register_listener(CHAT_ID, future)
        assert listener_manager._listeners[CHAT_ID] is future

    asyncio.run(scenario())


def test_resolve_fulfils_the_future_and_frees_the_slot():
    async def scenario():
        future = _new_future()
        listener_manager.register_listener(CHAT_ID, future)

        update = make_text_message("hello")
        assert listener_manager.resolve(CHAT_ID, update) is True
        assert await future is update
        assert CHAT_ID not in listener_manager._listeners

    asyncio.run(scenario())


def test_resolve_returns_false_when_no_flow_is_waiting():
    async def scenario():
        assert listener_manager.resolve(CHAT_ID, make_text_message("hi")) is False

    asyncio.run(scenario())


def test_resolve_returns_false_for_an_already_settled_future():
    async def scenario():
        future = _new_future()
        listener_manager.register_listener(CHAT_ID, future)
        listener_manager.resolve(CHAT_ID, make_text_message("first"))

        assert listener_manager.resolve(CHAT_ID, make_text_message("second")) is False

    asyncio.run(scenario())


def test_callback_updates_are_routed_like_messages():
    async def scenario():
        future = _new_future()
        listener_manager.register_listener(CHAT_ID, future)

        callback = make_callback("cp:gender:male")
        assert listener_manager.resolve(CHAT_ID, callback) is True
        assert await future is callback

    asyncio.run(scenario())


def test_unregister_is_idempotent_and_accepts_unknown_chat_ids():
    async def scenario():
        listener_manager.register_listener(CHAT_ID, _new_future())
        listener_manager.unregister_listener(CHAT_ID)
        listener_manager.unregister_listener(CHAT_ID)
        assert listener_manager._listeners == {}

    asyncio.run(scenario())


def test_the_registry_keeps_only_one_future_per_chat():
    """Documents the known limitation: a second flow overwrites the first."""
    async def scenario():
        first, second = _new_future(), _new_future()
        listener_manager.register_listener(CHAT_ID, first)
        listener_manager.register_listener(CHAT_ID, second)

        assert listener_manager._listeners[CHAT_ID] is second
        assert not first.done()
        assert listener_manager.resolve(CHAT_ID, make_text_message("hi")) is True
        assert second.done()
        assert not first.done()

    asyncio.run(scenario())
