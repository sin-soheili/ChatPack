"""Packaging invariants: a single version source and a documented API surface."""

import pathlib

import pytest

import chatpack
from chatpack.core.field import BaseField

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent

INTERACTIVE_COMPONENTS = (
    "ContactInput",
    "LanguagePicker",
    "LocationInput",
    "MessagePreview",
    "QuantityStepper",
    "RankingMenu",
    "RepeatableGroup",
    "SupportHandoff",
    "TagInput",
    "VoiceNoteInput",
    "BroadcastSender",
    "ConfirmDialog",
    "JoinChecker",
    "MultiSelectMenu",
    "NestedMenu",
    "PhotoCollector",
    "RatingStars",
    "SelectMenu",
    "TextInput",
)

RUNNERS_AND_UTILITIES = ("BranchingForm", "ChunkSender", "Form", "Option")

READMES = ("readme.md", "PYPI_README.md")


def test_version_matches_the_declared_packaging_version():
    """One version, two places: the package and the packaging metadata."""
    tomllib = pytest.importorskip("tomllib", reason="needs Python 3.11+")
    payload = tomllib.loads((REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8"))

    assert chatpack.__version__ == payload["project"]["version"]


def test_all_is_sorted_and_exactly_the_public_surface():
    assert chatpack.__all__ == sorted(chatpack.__all__)
    assert set(chatpack.__all__) == set(INTERACTIVE_COMPONENTS + RUNNERS_AND_UTILITIES)


def test_every_export_is_importable():
    for name in chatpack.__all__:
        assert getattr(chatpack, name) is not None


def test_interactive_components_extend_base_field():
    for name in INTERACTIVE_COMPONENTS:
        assert issubclass(getattr(chatpack, name), BaseField)


def test_every_interactive_component_exposes_both_invocation_styles():
    """The documented ``ask()`` / ``ask_value()`` pair must exist everywhere."""
    for name in INTERACTIVE_COMPONENTS:
        component = getattr(chatpack, name)
        assert callable(getattr(component, "ask"))
        assert callable(getattr(component, "ask_value"))


@pytest.mark.parametrize("filename", READMES)
def test_readmes_document_every_public_name(filename):
    text = (REPO_ROOT / filename).read_text(encoding="utf-8")
    missing = [name for name in chatpack.__all__ if name not in text]

    assert missing == []
