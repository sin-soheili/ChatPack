"""Tests for conditional ``BranchingForm`` routing."""

import asyncio

import pytest

from conftest import CHAT_ID, make_callback, make_text_message, run_form
from chatpack import BranchingForm, SelectMenu, TextInput
from chatpack.utils.listener import listener_manager


def test_callable_route_receives_value_and_partial_results(client):
    """A callable route is handed the current value plus the results so far."""
    seen = {}

    def route_request_type(current_value, all_results):
        seen["value"] = current_value
        seen["results"] = dict(all_results)
        return "phone" if current_value == "sell" else "budget"

    form = BranchingForm(
        fields=[
            SelectMenu(
                key="request_type",
                prompt="Type?",
                options={"buy": "Buy", "sell": "Sell"},
            ),
            TextInput(key="budget", prompt="Budget?"),
            TextInput(key="phone", prompt="Phone?"),
        ],
        routes={
            "request_type": route_request_type,
            "budget": "phone",
            "phone": None,
        },
        start_key="request_type",
    )

    data = asyncio.run(
        run_form(
            form,
            client,
            [make_callback("cp:request_type:sell"), make_text_message("555-0100")],
        )
    )

    assert data == {"request_type": "sell", "phone": "555-0100"}
    assert "budget" not in data
    assert seen == {"value": "sell", "results": {"request_type": "sell"}}


def test_static_routes_walk_the_graph_in_order(client):
    form = BranchingForm(
        fields=[
            TextInput(key="a", prompt="A?"),
            TextInput(key="b", prompt="B?"),
            TextInput(key="c", prompt="C?"),
        ],
        routes={"a": "b", "b": "c", "c": None},
        start_key="a",
    )

    data = asyncio.run(
        run_form(
            form,
            client,
            [
                make_text_message("1"),
                make_text_message("2"),
                make_text_message("3"),
            ],
        )
    )

    assert data == {"a": "1", "b": "2", "c": "3"}
    assert len(client.sent) == 3


def test_terminal_field_after_the_first_step_ends_the_flow(client):
    form = BranchingForm(
        fields=[TextInput(key="only", prompt="Only?")],
        routes={"only": None},
        start_key="only",
    )

    assert asyncio.run(run_form(form, client, [make_text_message("done")])) == {
        "only": "done"
    }


def test_unknown_route_target_ends_the_flow_with_partial_results(client):
    """Documents current behaviour: a dangling route stops instead of raising."""
    form = BranchingForm(
        fields=[TextInput(key="a", prompt="A?"), TextInput(key="b", prompt="B?")],
        routes={"a": "missing"},
        start_key="a",
    )

    assert asyncio.run(run_form(form, client, [make_text_message("1")])) == {"a": "1"}


def test_missing_start_key_raises_value_error(client):
    async def scenario():
        form = BranchingForm(fields=[TextInput(key="a", prompt="A?")], start_key="nope")
        with pytest.raises(ValueError):
            await form.run(client, CHAT_ID)

    asyncio.run(scenario())


def test_cancellation_returns_none_and_cleans_up(client):
    form = BranchingForm(
        fields=[TextInput(key="a", prompt="A?")],
        routes={"a": None},
        start_key="a",
        cleanup=True,
    )

    result = asyncio.run(run_form(form, client, [make_text_message("/cancel")]))

    assert result is None
    assert len(client.deleted) == 1
    assert client.deleted[0]["chat_id"] == CHAT_ID
    assert len(client.deleted[0]["ids"]) == 2  # the prompt plus the /cancel message


def test_timeout_returns_none_and_reports_it(client):
    async def scenario():
        form = BranchingForm(
            fields=[TextInput(key="a", prompt="A?")],
            routes={"a": None},
            start_key="a",
            timeout_per_field=0.01,
        )
        return await form.run(client, CHAT_ID)

    assert asyncio.run(scenario()) is None
    assert client.last_text() == "\u23f1 Session timed out due to inactivity."
    assert listener_manager._listeners == {}
