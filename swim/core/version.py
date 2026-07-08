"""Semantic version comparison for plugin compatibility checking."""

from __future__ import annotations

import re
from dataclasses import dataclass


class VersionError(Exception):
    """Raised when version parsing or comparison fails."""

    pass


@dataclass
class Version:
    """Semantic version representation."""

    major: int
    minor: int
    patch: int
    prerelease: str = ""

    @classmethod
    def parse(cls, version_str: str) -> Version:
        """Parse a version string into a Version object.

        Args:
            version_str: Version string (e.g., "1.2.3", "2.0.0-alpha").

        Returns:
            Parsed Version object.

        Raises:
            VersionError: If version string is invalid.
        """
        pattern = r"^(\d+)\.(\d+)\.(\d+)(?:-([a-zA-Z0-9.-]+))?$"
        match = re.match(pattern, version_str)
        if not match:
            raise VersionError(f"Invalid version format: {version_str}")

        return cls(
            major=int(match.group(1)),
            minor=int(match.group(2)),
            patch=int(match.group(3)),
            prerelease=match.group(4) or "",
        )

    def __str__(self) -> str:
        """Convert version to string."""
        base = f"{self.major}.{self.minor}.{self.patch}"
        if self.prerelease:
            base += f"-{self.prerelease}"
        return base

    def __lt__(self, other: Version) -> bool:
        """Compare versions (<)."""
        if (self.major, self.minor, self.patch) != (
            other.major,
            other.minor,
            other.patch,
        ):
            return (self.major, self.minor, self.patch) < (
                other.major,
                other.minor,
                other.patch,
            )
        # Prerelease versions are less than release versions
        if not self.prerelease and other.prerelease:
            return False
        if self.prerelease and not other.prerelease:
            return True
        return self.prerelease < other.prerelease

    def __le__(self, other: Version) -> bool:
        """Compare versions (<=)."""
        return self == other or self < other

    def __gt__(self, other: Version) -> bool:
        """Compare versions (>)."""
        return not self <= other

    def __ge__(self, other: Version) -> bool:
        """Compare versions (>=)."""
        return not self < other

    def __eq__(self, other: object) -> bool:
        """Compare versions (==)."""
        if not isinstance(other, Version):
            return False
        return (
            self.major == other.major
            and self.minor == other.minor
            and self.patch == other.patch
            and self.prerelease == other.prerelease
        )

    def __hash__(self) -> int:
        """Hash the version."""
        return hash((self.major, self.minor, self.patch, self.prerelease))

    def compatible_with(self, other: Version) -> bool:
        """Check if versions are compatible (same major.minor)."""
        return self.major == other.major and self.minor == other.minor


def check_version_compatibility(
    client_version: str,
    server_version: str,
) -> tuple[bool, str]:
    """Check if client and server versions are compatible.

    Args:
        client_version: Client version string.
        server_version: Server version string.

    Returns:
        Tuple of (is_compatible, message).
    """
    try:
        client = Version.parse(client_version)
        server = Version.parse(server_version)
    except VersionError as e:
        return False, f"Invalid version: {e}"

    if client.major != server.major:
        return (
            False,
            f"Major version mismatch: client {client_version} vs server {server_version}",
        )

    if client.minor != server.minor:
        return (
            False,
            f"Minor version mismatch: client {client_version} vs server {server_version}",
        )

    return True, f"Compatible: client {client_version}, server {server_version}"


def check_min_version(required: str, actual: str) -> tuple[bool, str]:
    """Check if actual version meets minimum requirement.

    Args:
        required: Minimum required version.
        actual: Actual version to check.

    Returns:
        Tuple of (meets_requirement, message).
    """
    try:
        required_ver = Version.parse(required)
        actual_ver = Version.parse(actual)
    except VersionError as e:
        return False, f"Invalid version: {e}"

    if actual_ver >= required_ver:
        return True, f"Version {actual} meets requirement {required}"
    else:
        return (
            False,
            f"Version {actual} does not meet minimum requirement {required}",
        )
