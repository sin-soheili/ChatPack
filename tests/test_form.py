"""Tests for the sequential ``Form`` runner and the ``BaseField`` input loop."""

import asyncio

import pytest

from conftest import (
    CHAT_ID,
    drive,
    make_callback,
    make_text_message,
    run_field,
    run_form,
)
from chatpack import Form, SelectMenu, TextInput
from chatpack.utils.listener import listener_manager


def test_form_collects_text_and_callback_fields_in_order(client):
    form = Form(
        [
            TextInput(key="name", prompt="Your name?"),
            SelectMenu(
                key="gender",
                prompt="Gender?",
                options={"male": "Male", "female": "Female"},
            ),
        ]
    )

    data = asyncio.run(
        run_form(
            form,
            client,
            [make_text_message("Ada"), make_callback("cp:gender:female")],
        )
    )

    assert data == {"name": "Ada", "gender": "female"}
    assert client.all_texts() == ["Your name?", "Gender?"]


def test_empty_form_returns_an_empty_mapping(client):
    assert asyncio.run(Form([]).run(client, CHAT_ID)) == {}


def test_ask_returns_the_value_and_the_tracked_message_ids(client):
    field = TextInput(key="name", prompt="Your name?")

    value, tracked = asyncio.run(run_field(field, client, [make_text_message("Ada")]))

    assert value == "Ada"
    assert len(tracked) == 2  # the prompt message plus the answer message
    assert listener_manager._listeners == {}


def test_ask_value_wrapper_returns_the_bare_scalar(client):
    field = TextInput(key="name", prompt="Name?")

    value = asyncio.run(
        drive(field.ask_value(client, CHAT_ID), client, [make_text_message("Ada")])
    )

    assert value == "Ada"


def test_invalid_input_reprompts_with_the_error_message(client):
    def is_adult(value):
        return value.isdigit() and int(value) >= 18

    field = TextInput(
        key="age",
        prompt="Your age?",
        validators=[is_adult],
        error_message="Too young.",
    )

    value, _ = asyncio.run(
        run_field(field, client, [make_text_message("12"), make_text_message("30")])
    )

    assert value == "30"
    assert client.all_texts() == [
        "Your age?",
        "\u26a0\ufe0f Too young.\n\nYour age?",
    ]


def test_validators_receive_the_extracted_scalar(client):
    seen = []

    def record(value):
        seen.append(value)
        return True

    field = TextInput(key="name", prompt="Name?", validators=[record])

    asyncio.run(run_field(field, client, [make_text_message("Ada")]))

    assert seen == ["Ada"]


def test_timeout_sends_the_timeout_message_and_frees_the_listener(client):
    async def scenario():
        field = TextInput(key="name", prompt="Your name?")
        with pytest.raises(asyncio.TimeoutError):
            await run_field(field, client, [], timeout=0.01)

    asyncio.run(scenario())

    assert client.all_texts() == [
        "Your name?",
        "\u23f1 Session timed out due to inactivity.",
    ]
    assert listener_manager._listeners == {}


def test_cancel_command_returns_none(client):
    form = Form([TextInput(key="name", prompt="Your name?")])

    assert asyncio.run(run_form(form, client, [make_text_message("/cancel")])) is None


def test_cleanup_deletes_every_tracked_message_on_success(client):
    form = Form([TextInput(key="name", prompt="Your name?")], cleanup=True)

    data = asyncio.run(run_form(form, client, [make_text_message("Ada")]))

    assert data == {"name": "Ada"}
    assert len(client.deleted) == 1
    assert client.deleted[0]["chat_id"] == CHAT_ID
    assert len(client.deleted[0]["ids"]) == 2  # the prompt plus the answer


def test_cleanup_runs_when_the_flow_is_cancelled(client):
    form = Form([TextInput(key="name", prompt="Your name?")], cleanup=True)

    result = asyncio.run(run_form(form, client, [make_text_message("/cancel")]))

    assert result is None
    assert len(client.deleted) == 1
    assert len(client.deleted[0]["ids"]) == 2


def test_cleanup_runs_when_a_field_times_out(client):
    form = Form(
        [TextInput(key="name", prompt="Your name?")],
        cleanup=True,
        timeout_per_field=0.01,
    )

    result = asyncio.run(run_form(form, client, []))

    assert result is None
    assert len(client.deleted) == 1
    assert len(client.deleted[0]["ids"]) == 1  # the prompt already sent


def test_cleanup_is_skipped_by_default(client):
    form = Form([TextInput(key="name", prompt="Your name?")])

    asyncio.run(run_form(form, client, [make_text_message("Ada")]))

    assert client.deleted == []


def test_colliding_keys_keep_the_last_value(client):
    """Documents current behaviour: a later field overwrites an earlier one."""
    form = Form([TextInput(key="x", prompt="First?"), TextInput(key="x", prompt="2nd?")])

    data = asyncio.run(
        run_form(form, client, [make_text_message("1"), make_text_message("2")])
    )

    assert data == {"x": "2"}


def test_parse_callback_scopes_payloads_to_the_owning_field():
    field = TextInput(key="name", prompt="?")

    assert field._parse_callback("cp:name:value") == ["value"]
    assert field._parse_callback("cp:name:toggle:elevator") == ["toggle", "elevator"]
    assert field._parse_callback("cp:other:value") is None
    assert field._parse_callback("multiselect_toggle:elevator") is None
    assert field._parse_callback("cp") is None
    assert field._parse_callback(None) is None
