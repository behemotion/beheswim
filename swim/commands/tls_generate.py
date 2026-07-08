"""TLS certificate generation command for Swim CLI."""

from __future__ import annotations

from pathlib import Path

import click

from swim.core.tls import generate_tls_cert
from swim.ui import error, success


@click.command("tls-generate")
@click.argument("cert_path", type=click.Path())
@click.argument("key_path", type=click.Path())
@click.option("--days", default=365, help="Certificate validity in days")
@click.option("--country", default="US", help="Country code for certificate")
@click.option("--organization", default="Swim", help="Organization name")
def tls_generate_cmd(
    cert_path: str,
    key_path: str,
    days: int,
    country: str,
    organization: str,
) -> None:
    """Generate TLS certificate for swims.

    Generates a self-signed RSA 4096-bit certificate and private key.

    Examples:

        \b
        swim tls-generate ~/.config/swim/cert.pem ~/.config/swim/key.pem
        swim tls-generate cert.pem key.pem --days 730
    """
    try:
        generate_tls_cert(
            cert_path=Path(cert_path),
            key_path=Path(key_path),
            days=days,
            country=country,
            organization=organization,
        )
        success(f"Certificate generated: {cert_path}")
        success(f"Private key generated: {key_path}")
        success("Key permissions set to 600 (owner read/write only)")
    except RuntimeError as e:
        error(f"Failed to generate certificate: {e}")
        raise SystemExit(1) from e
