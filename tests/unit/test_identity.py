"""The project is distributed as ``beheswim``; its CLIs stay ``swim`` / ``swims``.

The distribution name decides two things at runtime: the name
``importlib.metadata`` resolves the version from, and the wheel file name that
``swim deploy`` picks up from ``dist/``.
"""

from __future__ import annotations

import importlib
from importlib.metadata import PackageNotFoundError
from pathlib import Path
from unittest.mock import patch

import pytest

import swim
import swim_server
from swim.commands.deploy import _find_wheel


def _only_beheswim(name: str) -> str:
    if name == "beheswim":
        return "9.9.9"
    raise PackageNotFoundError(name)


@pytest.mark.parametrize("module", [swim, swim_server])
def test_version_resolves_from_beheswim_distribution(module) -> None:
    try:
        with patch("importlib.metadata.version", side_effect=_only_beheswim):
            importlib.reload(module)
            assert module.__version__ == "9.9.9"
    finally:
        importlib.reload(module)


def test_find_wheel_picks_beheswim_over_legacy_swim_wheels(tmp_path: Path) -> None:
    (tmp_path / "swim-0.3.0-py3-none-any.whl").touch()
    current = tmp_path / "beheswim-0.3.1-py3-none-any.whl"
    current.touch()

    with patch("swim.commands.deploy.Path.__truediv__", return_value=tmp_path):
        assert _find_wheel() == current


def test_find_wheel_ignores_legacy_swim_wheels(tmp_path: Path) -> None:
    (tmp_path / "swim-0.3.0-py3-none-any.whl").touch()

    with patch("swim.commands.deploy.Path.__truediv__", return_value=tmp_path):
        assert _find_wheel() is None
