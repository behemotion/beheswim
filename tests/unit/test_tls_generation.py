"""Tests for TLS certificate generation."""

from __future__ import annotations

import tempfile
from pathlib import Path

from swim.core.tls import generate_tls_cert


class TestTLSCertificateGeneration:
    """Tests for TLS certificate generation."""

    def test_generate_cert_creates_files(self) -> None:
        """Test generate_cert creates certificate and key files."""
        with tempfile.TemporaryDirectory() as tmpdir:
            cert_path = Path(tmpdir) / "cert.pem"
            key_path = Path(tmpdir) / "key.pem"

            # Run with minimal days for testing
            generate_tls_cert(cert_path, key_path, days=1)

            assert cert_path.exists()
            assert key_path.exists()

    def test_generate_cert_key_permissions(self) -> None:
        """Test generate_cert sets key file to 600 permissions."""
        with tempfile.TemporaryDirectory() as tmpdir:
            cert_path = Path(tmpdir) / "cert.pem"
            key_path = Path(tmpdir) / "key.pem"

            generate_tls_cert(cert_path, key_path, days=1)

            # Key should be 600
            key_mode = key_path.stat().st_mode & 0o777
            assert key_mode == 0o600

    def test_generate_cert_with_custom_organization(self) -> None:
        """Test generate_cert accepts custom organization."""
        with tempfile.TemporaryDirectory() as tmpdir:
            cert_path = Path(tmpdir) / "cert.pem"
            key_path = Path(tmpdir) / "key.pem"

            # Should not raise
            generate_tls_cert(cert_path, key_path, days=1, organization="Test Org")

            assert cert_path.exists()
            assert key_path.exists()

    def test_generate_cert_with_custom_country(self) -> None:
        """Test generate_cert accepts custom country."""
        with tempfile.TemporaryDirectory() as tmpdir:
            cert_path = Path(tmpdir) / "cert.pem"
            key_path = Path(tmpdir) / "key.pem"

            generate_tls_cert(cert_path, key_path, days=1, country="CA")

            assert cert_path.exists()
            assert key_path.exists()
