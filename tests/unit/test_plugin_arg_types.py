"""Tests for CommandArgument type validation including enum/choices."""
from swim_server.plugins.base import CommandArgument


def test_enum_valid_choice():
    arg = CommandArgument(name="model", type="enum", choices=["a", "b", "c"])
    ok, msg = arg.validate("a")
    assert ok is True


def test_enum_invalid_choice():
    arg = CommandArgument(name="model", type="enum", choices=["a", "b"])
    ok, msg = arg.validate("z")
    assert ok is False
    assert "z" in msg
    assert "a, b" in msg


def test_enum_required_missing():
    arg = CommandArgument(name="model", type="enum", required=True, choices=["a"])
    ok, msg = arg.validate(None)
    assert ok is False
    assert "Missing required" in msg


def test_enum_to_dict_includes_choices():
    arg = CommandArgument(name="x", type="enum", choices=["p", "q"])
    d = arg.to_dict()
    assert d["choices"] == ["p", "q"]
    assert d["type"] == "enum"


def test_string_to_dict_no_choices():
    arg = CommandArgument(name="x", type="string")
    d = arg.to_dict()
    assert "choices" not in d


def test_unknown_type_still_fails():
    arg = CommandArgument(name="x", type="badtype")
    ok, msg = arg.validate("anything")
    assert ok is False
