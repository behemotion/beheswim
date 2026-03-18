"""Unit tests for Keyring module."""

from __future__ import annotations

from swim.core.keyring_manager import (
    delete_credential,
    delete_sudo_credential,
    get_credential,
    get_sudo_credential,
    make_composite_key,
    set_credential,
    set_sudo_credential,
)


class TestMakeCompositeKey:
    """Tests for composite key generation."""

    def test_creates_correct_format(self) -> None:
        """Composite key should use project:alias:user format."""
        key = make_composite_key("hosts", "web-01", "admin")

        assert key == "hosts:web-01:admin"

    def test_handles_special_characters(self) -> None:
        """Should handle aliases with allowed special chars."""
        key = make_composite_key("my-project", "server_01", "admin-user")

        assert key == "my-project:server_01:admin-user"


class TestGetCredential:
    """Tests for retrieving credentials."""

    def test_returns_stored_password(self, mock_keyring: dict[str, str]) -> None:
        """Should return password from keyring."""
        # Pre-populate mock keyring
        mock_keyring["swim:hosts:web-01:admin"] = "secret123"

        password = get_credential("hosts", "web-01", "admin")

        assert password == "secret123"

    def test_returns_none_when_not_found(self, mock_keyring: dict[str, str]) -> None:
        """Should return None when credential doesn't exist."""
        password = get_credential("hosts", "unknown", "admin")

        assert password is None

    def test_uses_swim_service_name(self, mock_keyring: dict[str, str]) -> None:
        """Should use 'swim' as the keyring service name."""
        mock_keyring["swim:hosts:web-01:admin"] = "secret"

        # This should work because we use 'swim' service
        password = get_credential("hosts", "web-01", "admin")

        assert password == "secret"


class TestSetCredential:
    """Tests for storing credentials."""

    def test_stores_password_in_keyring(self, mock_keyring: dict[str, str]) -> None:
        """Should store password in keyring."""
        set_credential("hosts", "web-01", "admin", "newpassword")

        assert mock_keyring["swim:hosts:web-01:admin"] == "newpassword"

    def test_overwrites_existing_password(self, mock_keyring: dict[str, str]) -> None:
        """Should overwrite existing password."""
        mock_keyring["swim:hosts:web-01:admin"] = "oldpassword"

        set_credential("hosts", "web-01", "admin", "newpassword")

        assert mock_keyring["swim:hosts:web-01:admin"] == "newpassword"


class TestDeleteCredential:
    """Tests for deleting credentials."""

    def test_removes_password_from_keyring(self, mock_keyring: dict[str, str]) -> None:
        """Should remove password from keyring."""
        mock_keyring["swim:hosts:web-01:admin"] = "secret"

        delete_credential("hosts", "web-01", "admin")

        assert "swim:hosts:web-01:admin" not in mock_keyring

    def test_does_not_error_on_missing_credential(
        self, mock_keyring: dict[str, str]
    ) -> None:
        """Should not raise error when deleting non-existent credential."""
        # Should not raise
        delete_credential("hosts", "unknown", "admin")


class TestSudoCredentials:
    """Tests for sudo password operations."""

    def test_get_sudo_credential(self, mock_keyring: dict[str, str]) -> None:
        """Should retrieve sudo password with :sudo suffix."""
        import json
        from datetime import datetime

        data = {
            "password": "sudopass",
            "saved_at": datetime.now().isoformat(),
        }
        mock_keyring["swim:hosts:web-01:admin:sudo"] = json.dumps(data)

        password = get_sudo_credential("hosts", "web-01", "admin")

        assert password == "sudopass"

    def test_set_sudo_credential(self, mock_keyring: dict[str, str]) -> None:
        """Should store sudo password with :sudo suffix."""
        import json
        from datetime import datetime

        set_sudo_credential("hosts", "web-01", "admin", "sudopass")

        stored = mock_keyring["swim:hosts:web-01:admin:sudo"]
        data = json.loads(stored)
        assert data["password"] == "sudopass"
        assert "saved_at" in data

    def test_delete_sudo_credential(self, mock_keyring: dict[str, str]) -> None:
        """Should delete sudo password."""
        mock_keyring["swim:hosts:web-01:admin:sudo"] = "sudopass"

        delete_sudo_credential("hosts", "web-01", "admin")

        assert "swim:hosts:web-01:admin:sudo" not in mock_keyring

    def test_sudo_and_regular_credentials_are_separate(
        self, mock_keyring: dict[str, str]
    ) -> None:
        """Regular and sudo credentials should be stored separately."""
        set_credential("hosts", "web-01", "admin", "sshpass")
        set_sudo_credential("hosts", "web-01", "admin", "sudopass")

        assert get_credential("hosts", "web-01", "admin") == "sshpass"
        assert get_sudo_credential("hosts", "web-01", "admin") == "sudopass"
