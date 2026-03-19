"""TLS certificate generation for swims.

Provides utilities for generating self-signed TLS certificates.
"""

from __future__ import annotations

import subprocess
from pathlib import Path


def generate_tls_cert(
    cert_path: Path,
    key_path: Path,
    days: int = 365,
    country: str = "US",
    organization: str = "Swim",
) -> None:
    """Generate a self-signed TLS certificate.

    Args:
        cert_path: Path to write the certificate.
        key_path: Path to write the private key.
        days: Certificate validity in days (default 365).
        country: Country code for certificate (default US).
        organization: Organization name for certificate (default Swim).

    Raises:
        RuntimeError: If certificate generation fails.
    """
    cmd = [
        "openssl",
        "req",
        "-x509",
        "-newkey",
        "rsa:4096",
        "-keyout",
        str(key_path),
        "-out",
        str(cert_path),
        "-days",
        str(days),
        "-nodes",
        "-subj",
        f"/C={country}/O={organization}/CN=localhost",
    ]

    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"Failed to generate certificate: {result.stderr}")

    # Set secure permissions on private key
    key_path.chmod(0o600)


def validate_tls_cert(cert_path: Path, key_path: Path) -> bool:
    """Validate TLS certificate and key match.

    Args:
        cert_path: Path to certificate file.
        key_path: Path to private key file.

    Returns:
        True if certificate and key are valid and match.
    """
    try:
        # Check certificate moduli match
        cert_result = subprocess.run(
            ["openssl", "x509", "-noout", "-modulus", "-in", str(cert_path)],
            capture_output=True,
            text=True,
        )
        key_result = subprocess.run(
            ["openssl", "rsa", "-noout", "-modulus", "-in", str(key_path)],
            capture_output=True,
            text=True,
        )

        return (
            cert_result.returncode == 0
            and key_result.returncode == 0
            and cert_result.stdout == key_result.stdout
        )
    except Exception:
        return False
