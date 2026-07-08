"""Tests for semantic version comparison."""

from __future__ import annotations

import pytest

from swim.core.version import (
    Version,
    VersionError,
    check_min_version,
    check_version_compatibility,
)


class TestVersionParsing:
    """Tests for Version parsing."""

    def test_parse_standard_version(self) -> None:
        """Test parsing standard semver."""
        v = Version.parse("1.2.3")
        assert v.major == 1
        assert v.minor == 2
        assert v.patch == 3
        assert v.prerelease == ""

    def test_parse_version_with_prerelease(self) -> None:
        """Test parsing version with prerelease tag."""
        v = Version.parse("2.0.0-alpha")
        assert v.major == 2
        assert v.minor == 0
        assert v.patch == 0
        assert v.prerelease == "alpha"

    def test_parse_invalid_version(self) -> None:
        """Test parsing invalid version raises error."""
        with pytest.raises(VersionError):
            Version.parse("invalid")

    def test_parse_version_string(self) -> None:
        """Test version string conversion."""
        v = Version.parse("1.2.3")
        assert str(v) == "1.2.3"

    def test_parse_version_with_prerelease_string(self) -> None:
        """Test version string with prerelease."""
        v = Version.parse("2.0.0-beta.1")
        assert str(v) == "2.0.0-beta.1"


class TestVersionComparison:
    """Tests for Version comparison operators."""

    def test_version_equal(self) -> None:
        """Test version equality."""
        v1 = Version.parse("1.2.3")
        v2 = Version.parse("1.2.3")
        assert v1 == v2

    def test_version_less_than(self) -> None:
        """Test version less than."""
        v1 = Version.parse("1.2.3")
        v2 = Version.parse("1.2.4")
        assert v1 < v2

    def test_version_greater_than(self) -> None:
        """Test version greater than."""
        v1 = Version.parse("2.0.0")
        v2 = Version.parse("1.9.9")
        assert v1 > v2

    def test_prerelease_less_than_release(self) -> None:
        """Test prerelease is less than release."""
        v1 = Version.parse("2.0.0-alpha")
        v2 = Version.parse("2.0.0")
        assert v1 < v2


class TestVersionCompatibility:
    """Tests for version compatibility checking."""

    def test_compatible_versions(self) -> None:
        """Test compatible versions (same major.minor)."""
        compatible, msg = check_version_compatibility("1.2.3", "1.2.9")
        assert compatible
        assert "Compatible" in msg

    def test_major_mismatch(self) -> None:
        """Test major version mismatch."""
        compatible, msg = check_version_compatibility("2.0.0", "1.0.0")
        assert not compatible
        assert "Major version mismatch" in msg

    def test_minor_mismatch(self) -> None:
        """Test minor version mismatch."""
        compatible, msg = check_version_compatibility("1.3.0", "1.2.0")
        assert not compatible
        assert "Minor version mismatch" in msg

    def test_invalid_version(self) -> None:
        """Test invalid version handling."""
        compatible, msg = check_version_compatibility("invalid", "1.0.0")
        assert not compatible
        assert "Invalid version" in msg


class TestMinVersionCheck:
    """Tests for minimum version checking."""

    def test_meets_requirement(self) -> None:
        """Test version meets requirement."""
        meets, msg = check_min_version("1.0.0", "1.2.3")
        assert meets
        assert "meets requirement" in msg

    def test_exceeds_requirement(self) -> None:
        """Test version exceeds requirement."""
        meets, msg = check_min_version("1.0.0", "2.0.0")
        assert meets

    def test_below_requirement(self) -> None:
        """Test version below requirement."""
        meets, msg = check_min_version("2.0.0", "1.5.0")
        assert not meets
        assert "does not meet" in msg

    def test_exact_requirement(self) -> None:
        """Test version exactly meets requirement."""
        meets, msg = check_min_version("1.2.3", "1.2.3")
        assert meets
