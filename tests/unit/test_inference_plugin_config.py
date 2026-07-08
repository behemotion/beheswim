"""Tests for inference plugin configure function."""

from __future__ import annotations

from unittest.mock import patch

from swim_server.plugins.examples.inference_plugin import configure


class TestInferencePluginConfigure:
    """Tests for inference plugin configure function."""

    def test_configure_sets_llama_port(self) -> None:
        """Test configure sets llama port."""
        with patch("swim_server.plugins.examples.inference_plugin._llama_port", 0):
            configure({"llama_port": 9999, "model_conf": "/tmp/test.conf"})
            from swim_server.plugins.examples.inference_plugin import _llama_port

            assert _llama_port == 9999

    def test_configure_sets_llama_url(self) -> None:
        """Test configure sets llama URL."""
        configure({"llama_port": 8888, "model_conf": "/tmp/test.conf"})
        from swim_server.plugins.examples.inference_plugin import LLAMA_URL

        assert LLAMA_URL == "http://localhost:8888"

    def test_configure_sets_model_conf_path(self) -> None:
        """Test configure sets model conf path."""
        configure({"llama_port": 3340, "model_conf": "/custom/path.conf"})
        from swim_server.plugins.examples.inference_plugin import MODEL_CONF_PATH

        assert str(MODEL_CONF_PATH) == "/custom/path.conf"


class TestTLSCertificateGeneration:
    """Tests for TLS certificate generation."""

    def test_generate_cert_command_structure(self) -> None:
        """Test TLS generate command has correct structure."""
        import inspect

        from swim.core.tls import generate_tls_cert

        sig = inspect.signature(generate_tls_cert)
        params = list(sig.parameters.keys())

        assert "cert_path" in params
        assert "key_path" in params
        assert "days" in params

    def test_tls_generate_default_days(self) -> None:
        """Test TLS generate default days is 365."""
        import inspect

        from swim.core.tls import generate_tls_cert

        sig = inspect.signature(generate_tls_cert)
        assert sig.parameters["days"].default == 365
