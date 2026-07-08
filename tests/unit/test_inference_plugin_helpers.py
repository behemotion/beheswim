"""Tests for inference plugin helper functions."""

from __future__ import annotations

import re
from pathlib import Path
from unittest.mock import patch

from swim_server.plugins.examples.inference_plugin import (
    _get_available_models,
    _get_current_model,
    _get_model_desc,
)


class TestInferencePluginHelpers:
    """Tests for inference plugin internal helpers."""

    def test_get_current_model_from_conf(self, tmp_path: Path) -> None:
        """Test _get_current_model reads from conf file."""
        conf_content = """# Model configuration
MODEL_QWEN_REPO=qux
DEFAULT_MODEL=QWEN
MODEL_LLAMA_REPO=bar
"""
        conf_file = tmp_path / "llama-model.conf"
        conf_file.write_text(conf_content)

        with patch(
            "swim_server.plugins.examples.inference_plugin.MODEL_CONF_PATH", conf_file
        ):
            model = _get_current_model()
            assert model == "QWEN"

    def test_get_current_model_none_when_not_set(self, tmp_path: Path) -> None:
        """Test _get_current_model returns None when DEFAULT_MODEL not set."""
        conf_content = """# No default model
MODEL_QWEN_REPO=qux
"""
        conf_file = tmp_path / "llama-model.conf"
        conf_file.write_text(conf_content)

        with patch(
            "swim_server.plugins.examples.inference_plugin.MODEL_CONF_PATH", conf_file
        ):
            model = _get_current_model()
            assert model is None

    def test_get_available_models(self, tmp_path: Path) -> None:
        """Test _get_available_models extracts model names."""
        conf_content = """# Model configuration
MODEL_QWEN_REPO=qux
MODEL_LLAMA_REPO=bar
MODEL_GEMINI_REPO=baz
DEFAULT_MODEL=QWEN
"""
        conf_file = tmp_path / "llama-model.conf"
        conf_file.write_text(conf_content)

        with patch(
            "swim_server.plugins.examples.inference_plugin.MODEL_CONF_PATH", conf_file
        ):
            models = _get_available_models()
            assert set(models) == {"QWEN", "LLAMA", "GEMINI"}

    def test_get_model_desc(self, tmp_path: Path) -> None:
        """Test _get_model_desc reads model description."""
        conf_content = """# Model configuration
MODEL_QWEN_REPO=qux
MODEL_QWEN_DESC=Qwen 7B model for coding
DEFAULT_MODEL=QWEN
"""
        conf_file = tmp_path / "llama-model.conf"
        conf_file.write_text(conf_content)

        with patch(
            "swim_server.plugins.examples.inference_plugin.MODEL_CONF_PATH", conf_file
        ):
            desc = _get_model_desc("QWEN")
            assert desc == "Qwen 7B model for coding"

    def test_get_model_desc_unknown_model(self, tmp_path: Path) -> None:
        """Test _get_model_desc returns model name when description not found."""
        conf_content = """# Empty config
"""
        conf_file = tmp_path / "llama-model.conf"
        conf_file.write_text(conf_content)

        with patch(
            "swim_server.plugins.examples.inference_plugin.MODEL_CONF_PATH", conf_file
        ):
            desc = _get_model_desc("UNKNOWN")
            assert desc == "UNKNOWN"

    def test_model_name_pattern(self) -> None:
        """Test model name regex pattern."""
        pattern = r"^MODEL_(\w+)_REPO="
        test_lines = [
            ("MODEL_QWEN_REPO=abc", True),
            ("MODEL_LLAMA_3_REPO=xyz", True),
            ("MODEL_GEMINI123_REPO=def", True),
            ("MODEL_-INVALID_REPO=ghi", False),
        ]

        for line, should_match in test_lines:
            match = re.search(pattern, line)
            if should_match:
                assert match is not None, f"Expected match for {line}"
            else:
                assert match is None, f"Did not expect match for {line}"
