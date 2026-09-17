"""Tests for the multi-step menus: checkboxes, star ratings, nested trees."""

import asyncio

from conftest import CHAT_ID, all_button_payloads, drive, make_callback, run_field
from chatpack import MultiSelectMenu, NestedMenu, Option, RatingStars

AMENITIES = [
    Option(key="elevator", label="Elevator"),
    Option(key="parking", label="Parking"),
    Option(key="pool", label="Swimming Pool"),
]

CATALOG = {
    "Python": {"FastAPI": "course_fastapi", "Django": "course_django"},
    "Linux": "course_linux",
}


def _amenities_menu(**kwargs):
    return MultiSelectMenu(
        key="amenities", prompt="Select amenities", options=list(AMENITIES), **kwargs
    )


def test_multi_select_payloads_are_namespaced_by_field_key():
    payloads = all_button_payloads(_amenities_menu()._get_kwargs()["reply_markup"])

    assert payloads == [
        "cp:amenities:toggle:elevator",
        "cp:amenities:toggle:parking",
        "cp:amenities:toggle:pool",
        "cp:amenities:confirm",
    ]


def test_multi_select_returns_the_selection_in_option_order(client):
    """Click order must not leak into the result; option order is the contract."""
    menu = _amenities_menu()

    value, _ = asyncio.run(
        run_field(
            menu,
            client,
            [
                make_callback("cp:amenities:toggle:pool"),
                make_callback("cp:amenities:toggle:elevator"),
                make_callback("cp:amenities:confirm"),
            ],
        )
    )

    assert value == ["elevator", "pool"]


def test_multi_select_repaints_the_keyboard_on_every_toggle(client):
    menu = _amenities_menu()

    asyncio.run(
        run_field(
            menu,
            client,
            [
                make_callback("cp:amenities:toggle:parking"),
                make_callback("cp:amenities:toggle:parking"),
                make_callback("cp:amenities:confirm"),
            ],
        )
    )

    assert len(client.reply_markups) == 2
    first_labels = [
        button.text
        for row in client.reply_markups[0]["reply_markup"].inline_keyboard
        for button in row
    ]
    assert first_labels[-1] == f"{menu.confirm_text} (1)"
    assert any("Parking" in label and label.startswith("\u2705") for label in first_labels)


def test_multi_select_toggling_off_removes_the_key(client):
    menu = _amenities_menu()

    value, _ = asyncio.run(
        run_field(
            menu,
            client,
            [
                make_callback("cp:amenities:toggle:pool"),
                make_callback("cp:amenities:toggle:pool"),
                make_callback("cp:amenities:confirm"),
            ],
        )
    )

    assert value == []
    assert menu.selected_keys == set()


def test_multi_select_enforces_the_maximum_with_an_alert(client):
    menu = _amenities_menu(max_selections=1)

    value, _ = asyncio.run(
        run_field(
            menu,
            client,
            [
                make_callback("cp:amenities:toggle:elevator"),
                make_callback("cp:amenities:toggle:pool"),
                make_callback("cp:amenities:confirm"),
            ],
        )
    )

    assert value == ["elevator"]
    blocked = [answer for answer in client.answered if answer["show_alert"]]
    assert len(blocked) == 1
    assert "1" in blocked[0]["text"]


def test_multi_select_enforces_the_minimum_before_confirming(client):
    menu = _amenities_menu(min_selections=2)

    value, _ = asyncio.run(
        run_field(
            menu,
            client,
            [
                make_callback("cp:amenities:toggle:pool"),
                make_callback("cp:amenities:confirm"),
                make_callback("cp:amenities:toggle:elevator"),
                make_callback("cp:amenities:confirm"),
            ],
        )
    )

    assert value == ["elevator", "pool"]
    blocked = [answer for answer in client.answered if answer["show_alert"]]
    assert len(blocked) == 1
    assert "2" in blocked[0]["text"]


def test_multi_select_ignores_unknown_and_foreign_payloads(client):
    menu = _amenities_menu()

    value, _ = asyncio.run(
        run_field(
            menu,
            client,
            [
                make_callback("cp:amenities:toggle:ghost"),
                make_callback("cp:other:toggle:pool"),
                make_callback("cp:amenities:confirm"),
            ],
        )
    )

    assert value == []


def test_multi_select_result_is_a_copy_of_the_live_buffer(client):
    menu = _amenities_menu()

    value, _ = asyncio.run(
        run_field(
            menu,
            client,
            [
                make_callback("cp:amenities:toggle:pool"),
                make_callback("cp:amenities:confirm"),
            ],
        )
    )

    value.append("tampered")
    assert menu.selected_keys == {"pool"}


def test_multi_select_columns_wrap_is_never_zero():
    assert _amenities_menu(columns=0).columns == 1


def test_rating_stars_payloads_and_score(client):
    field = RatingStars(key="rating", prompt="Rate us", max_stars=3)

    payloads = all_button_payloads(field._get_kwargs()["reply_markup"])
    assert payloads == [
        "cp:rating:set:1",
        "cp:rating:set:2",
        "cp:rating:set:3",
        "cp:rating:submit",
    ]

    value, _ = asyncio.run(
        run_field(
            field,
            client,
            [make_callback("cp:rating:set:2"), make_callback("cp:rating:submit")],
        )
    )

    assert value == 2
    assert "2" in client.edited_texts[-1]["text"]


def test_rating_stars_ignores_a_non_numeric_score(client):
    field = RatingStars(key="rating", prompt="Rate us", max_stars=5)

    value, _ = asyncio.run(
        run_field(
            field,
            client,
            [
                make_callback("cp:rating:set:abc"),
                make_callback("cp:rating:set:4"),
                make_callback("cp:rating:submit"),
            ],
        )
    )

    assert value == 4


def test_rating_stars_ignores_another_fields_payload(client):
    field = RatingStars(key="rating", prompt="Rate us")

    value, _ = asyncio.run(
        run_field(
            field,
            client,
            [make_callback("cp:other:set:5"), make_callback("cp:rating:submit")],
        )
    )

    assert value == 0


def test_nested_menu_descends_to_a_leaf_value(client):
    field = NestedMenu(key="catalog", prompt="Pick", menu_data=CATALOG)

    value, _ = asyncio.run(
        run_field(
            field,
            client,
            [
                make_callback("cp:catalog:go:Python"),
                make_callback("cp:catalog:go:FastAPI"),
            ],
        )
    )

    assert value == "course_fastapi"


def test_nested_menu_resolves_a_top_level_leaf_immediately(client):
    field = NestedMenu(key="catalog", prompt="Pick", menu_data=CATALOG)

    value, _ = asyncio.run(
        run_field(field, client, [make_callback("cp:catalog:go:Linux")])
    )

    assert value == "course_linux"


def test_nested_menu_back_and_main_navigation(client):
    field = NestedMenu(key="catalog", prompt="Pick", menu_data=CATALOG)

    value, _ = asyncio.run(
        run_field(
            field,
            client,
            [
                make_callback("cp:catalog:go:Python"),
                make_callback("cp:catalog:back"),
                make_callback("cp:catalog:go:Python"),
                make_callback("cp:catalog:go:Django"),
            ],
        )
    )

    assert value == "course_django"
    assert field.current_path == ["Python", "Django"]


def test_nested_menu_home_resets_the_path(client):
    field = NestedMenu(key="catalog", prompt="Pick", menu_data=CATALOG)

    value, _ = asyncio.run(
        run_field(
            field,
            client,
            [
                make_callback("cp:catalog:go:Python"),
                make_callback("cp:catalog:main"),
                make_callback("cp:catalog:go:Linux"),
            ],
        )
    )

    assert value == "course_linux"


def test_nested_menu_ignores_a_stale_node_from_another_level(client):
    """A button left over from a different level must not navigate anywhere."""
    field = NestedMenu(key="catalog", prompt="Pick", menu_data=CATALOG)

    value, _ = asyncio.run(
        run_field(
            field,
            client,
            [
                make_callback("cp:catalog:go:Django"),
                make_callback("cp:catalog:go:Linux"),
            ],
        )
    )

    assert value == "course_linux"
    assert field.current_path == ["Linux"]


def test_multi_select_ask_value_returns_the_selection(client):
    menu = _amenities_menu()

    value = asyncio.run(
        drive(
            menu.ask_value(client, CHAT_ID),
            client,
            [
                make_callback("cp:amenities:toggle:elevator"),
                make_callback("cp:amenities:confirm"),
            ],
        )
    )

    assert value == ["elevator"]


def test_rating_stars_ask_value_returns_the_score(client):
    field = RatingStars(key="rating", prompt="Rate us")

    value = asyncio.run(
        drive(
            field.ask_value(client, CHAT_ID),
            client,
            [make_callback("cp:rating:set:5"), make_callback("cp:rating:submit")],
        )
    )

    assert value == 5


def test_nested_menu_ask_value_returns_the_leaf(client):
    field = NestedMenu(key="catalog", prompt="Pick", menu_data=CATALOG)

    value = asyncio.run(
        drive(
            field.ask_value(client, CHAT_ID),
            client,
            [make_callback("cp:catalog:go:Linux")],
        )
    )

    assert value == "course_linux"
