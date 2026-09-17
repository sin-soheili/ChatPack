"""Tests for the plain input components: text, single choice, and yes/no."""

import asyncio

from conftest import (
    CHAT_ID,
    all_button_payloads,
    drive,
    make_callback,
    make_text_message,
    run_field,
)
from chatpack import ConfirmDialog, SelectMenu, TextInput


def test_text_input_returns_the_raw_text(client):
    field = TextInput(key="name", prompt="Name?")

    value, _ = asyncio.run(run_field(field, client, [make_text_message("Ada")]))

    assert value == "Ada"


def test_text_input_ignores_callback_updates(client):
    """A stray button press must not be mistaken for an answer."""
    field = TextInput(key="name", prompt="Name?")

    value, _ = asyncio.run(
        run_field(
            field, client, [make_callback("cp:name:whatever"), make_text_message("Ada")]
        )
    )

    assert value == "Ada"


def test_text_input_ask_value_returns_the_bare_string(client):
    field = TextInput(key="name", prompt="Name?")

    value = asyncio.run(
        drive(field.ask_value(client, CHAT_ID), client, [make_text_message("Ada")])
    )

    assert value == "Ada"


def test_select_menu_payloads_encode_the_field_key(client):
    field = SelectMenu(
        key="gender", prompt="Gender?", options={"male": "Male", "female": "Female"}
    )

    keyboard = field._get_kwargs()["reply_markup"]

    assert all_button_payloads(keyboard) == ["cp:gender:male", "cp:gender:female"]


def test_select_menu_returns_the_option_key_and_edits_the_prompt(client):
    field = SelectMenu(key="gender", prompt="Gender?", options={"female": "Female"})

    value, _ = asyncio.run(run_field(field, client, [make_callback("cp:gender:female")]))

    assert value == "female"
    assert client.edited_texts[-1]["text"] == "Gender?\n\n\u2705 Selected: *Female*"


def test_select_menu_mirrors_a_plain_list_into_keys_and_labels(client):
    field = SelectMenu(key="os", prompt="OS?", options=["Linux", "macOS"])

    assert field.options == {"Linux": "Linux", "macOS": "macOS"}


def test_select_menu_ignores_a_payload_from_another_field(client):
    field = SelectMenu(key="gender", prompt="?", options={"male": "Male"})

    value, _ = asyncio.run(
        run_field(
            field,
            client,
            [make_callback("cp:other:male"), make_callback("cp:gender:male")],
        )
    )

    assert value == "male"


def test_select_menu_ignores_an_option_it_never_offered(client):
    field = SelectMenu(key="gender", prompt="?", options={"male": "Male"})

    value, _ = asyncio.run(
        run_field(
            field,
            client,
            [make_callback("cp:gender:alien"), make_callback("cp:gender:male")],
        )
    )

    assert value == "male"


def test_confirm_dialog_payloads_and_boolean_results(client):
    dialog = ConfirmDialog("Sure?")

    assert all_button_payloads(dialog._get_kwargs()["reply_markup"]) == [
        "cp:confirm:yes",
        "cp:confirm:no",
    ]

    yes = asyncio.run(
        drive(dialog.ask_value(client, CHAT_ID), client, [make_callback("cp:confirm:yes")])
    )
    assert yes is True

    other = ConfirmDialog("Sure?")
    no = asyncio.run(
        drive(other.ask_value(client, CHAT_ID), client, [make_callback("cp:confirm:no")])
    )
    assert no is False


def test_confirm_dialog_fails_closed_on_an_unknown_payload(client):
    """Anything that is not an explicit yes must never approve a risky action."""
    dialog = ConfirmDialog("Sure?")

    result = asyncio.run(
        drive(dialog.ask_value(client, CHAT_ID), client, [make_callback("cp:confirm:maybe")])
    )

    assert result is False


def test_confirm_dialog_ignores_a_payload_from_another_field(client):
    dialog = ConfirmDialog("Sure?")

    result = asyncio.run(
        drive(
            dialog.ask_value(client, CHAT_ID),
            client,
            [make_callback("cp:delete_account:yes"), make_callback("cp:confirm:yes")],
        )
    )

    assert result is True
