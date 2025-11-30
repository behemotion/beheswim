"""Unit tests for Config module."""

from __future__ import annotations

from pathlib import Path

import pytest

from swim.core.config import (
    DEFAULT_SWIMS_PORT,
    Config,
    Project,
    Server,
    get_config_path,
    load_config,
    resolve_swims_port,
    save_config,
)


class TestGetConfigPath:
    """Tests for config path resolution."""

    def test_returns_default_path(self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
        """Should return default config path when no env var set."""
        monkeypatch.setenv("HOME", str(tmp_path))
        monkeypatch.delenv("SWIM_CONFIG", raising=False)

        path = get_config_path()

        assert path == tmp_path / ".config" / "swim" / "config.toml"

    def test_respects_swim_config_env_var(self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
        """Should use SWIM_CONFIG env var when set."""
        custom_path = tmp_path / "custom" / "config.toml"
        monkeypatch.setenv("SWIM_CONFIG", str(custom_path))

        path = get_config_path()

        assert path == custom_path


class TestServer:
    """Tests for Server dataclass."""

    def test_server_creation_with_required_fields(self) -> None:
        """Server should be created with required fields."""
        server = Server(
            alias="web-01",
            address="192.168.1.10",
            user="admin",
        )

        assert server.alias == "web-01"
        assert server.address == "192.168.1.10"
        assert server.user == "admin"
        assert server.port == 22  # default

    def test_server_with_custom_port(self) -> None:
        """Server should support custom port."""
        server = Server(
            alias="web-01",
            address="192.168.1.10",
            user="admin",
            port=2222,
        )

        assert server.port == 2222

    def test_server_with_ssh_key(self) -> None:
        """Server should support SSH key path."""
        server = Server(
            alias="web-01",
            address="192.168.1.10",
            user="admin",
            ssh_key="~/.ssh/id_rsa",
        )

        assert server.ssh_key == "~/.ssh/id_rsa"


class TestProject:
    """Tests for Project dataclass."""

    def test_project_creation(self) -> None:
        """Project should be created with name."""
        project = Project(name="hosts")

        assert project.name == "hosts"
        assert project.servers == {}

    def test_project_with_servers(self) -> None:
        """Project should contain servers."""
        server = Server(alias="web-01", address="192.168.1.10", user="admin")
        project = Project(name="hosts", servers={"web-01": server})

        assert "web-01" in project.servers
        assert project.servers["web-01"].address == "192.168.1.10"


class TestConfig:
    """Tests for Config dataclass."""

    def test_config_creation(self) -> None:
        """Config should be created with default project."""
        config = Config(default_project="hosts")

        assert config.default_project == "hosts"
        assert config.projects == {}

    def test_config_with_projects(self) -> None:
        """Config should contain projects."""
        project = Project(name="hosts")
        config = Config(default_project="hosts", projects={"hosts": project})

        assert "hosts" in config.projects


class TestLoadConfig:
    """Tests for loading configuration."""

    def test_load_empty_config_creates_default(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        """Loading non-existent config should create default."""
        config_file = tmp_path / "config.toml"
        monkeypatch.setenv("SWIM_CONFIG", str(config_file))

        config = load_config()

        assert config.default_project == "hosts"
        assert "hosts" in config.projects

    def test_load_existing_config(self, temp_config_file: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        """Should load existing config file."""
        monkeypatch.setenv("SWIM_CONFIG", str(temp_config_file))

        config = load_config()

        assert config.default_project == "hosts"
        assert "hosts" in config.projects
        assert "web-01" in config.projects["hosts"].servers

    def test_load_config_preserves_server_data(self, temp_config_file: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        """Should preserve all server fields."""
        monkeypatch.setenv("SWIM_CONFIG", str(temp_config_file))

        config = load_config()
        server = config.projects["hosts"].servers["web-01"]

        assert server.address == "192.168.1.10"
        assert server.port == 22
        assert server.user == "admin"


class TestSaveConfig:
    """Tests for saving configuration."""

    def test_save_config_creates_file(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        """Saving config should create file."""
        config_file = tmp_path / "config.toml"
        monkeypatch.setenv("SWIM_CONFIG", str(config_file))

        config = Config(
            default_project="hosts",
            projects={"hosts": Project(name="hosts")},
        )
        save_config(config)

        assert config_file.exists()

    def test_save_config_creates_parent_dirs(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        """Saving config should create parent directories."""
        config_file = tmp_path / "deep" / "nested" / "config.toml"
        monkeypatch.setenv("SWIM_CONFIG", str(config_file))

        config = Config(
            default_project="hosts",
            projects={"hosts": Project(name="hosts")},
        )
        save_config(config)

        assert config_file.exists()

    def test_save_config_is_atomic(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        """Saving config should be atomic (temp file + rename)."""
        config_file = tmp_path / "config.toml"
        monkeypatch.setenv("SWIM_CONFIG", str(config_file))

        # Create initial config
        config = Config(
            default_project="hosts",
            projects={"hosts": Project(name="hosts")},
        )
        save_config(config)

        # Save again - should work without corruption
        server = Server(alias="web-01", address="10.0.0.1", user="admin")
        config.projects["hosts"].servers["web-01"] = server
        save_config(config)

        # Reload and verify
        loaded = load_config()
        assert "web-01" in loaded.projects["hosts"].servers

    def test_save_and_load_roundtrip(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        """Config should survive save/load roundtrip."""
        config_file = tmp_path / "config.toml"
        monkeypatch.setenv("SWIM_CONFIG", str(config_file))

        original = Config(
            default_project="production",
            projects={
                "production": Project(
                    name="production",
                    servers={
                        "api-01": Server(
                            alias="api-01",
                            address="10.0.1.5",
                            user="deploy",
                            port=2222,
                            ssh_key="~/.ssh/prod_key",
                        )
                    },
                )
            },
        )

        save_config(original)
        loaded = load_config()

        assert loaded.default_project == "production"
        server = loaded.projects["production"].servers["api-01"]
        assert server.address == "10.0.1.5"
        assert server.port == 2222
        assert server.ssh_key == "~/.ssh/prod_key"


class TestServerSwimsPort:
    """Tests for Server.swims_port field."""

    def test_server_swims_port_defaults_to_none(self) -> None:
        """swims_port should default to None."""
        server = Server(
            alias="web-01",
            address="192.168.1.10",
            user="admin",
        )
        assert server.swims_port is None

    def test_server_with_custom_swims_port(self) -> None:
        """Server should support custom swims_port."""
        server = Server(
            alias="web-01",
            address="192.168.1.10",
            user="admin",
            swims_port=9000,
        )
        assert server.swims_port == 9000


class TestConfigSwimsPortParsing:
    """Tests for swims_port parsing."""

    def test_load_config_with_swims_port(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        """Should parse swims_port from config file."""
        config_file = tmp_path / "config.toml"
        config_file.write_text('''
[settings]
default_project = "hosts"

[settings.swims]
port = 8018

[projects.hosts.servers.web-01]
address = "192.168.1.10"
port = 22
user = "admin"
swims_port = 9000
''')
        monkeypatch.setenv("SWIM_CONFIG", str(config_file))

        config = load_config()
        server = config.projects["hosts"].servers["web-01"]

        assert server.swims_port == 9000

    def test_load_config_without_swims_port(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        """swims_port should default to None when not in config."""
        config_file = tmp_path / "config.toml"
        config_file.write_text('''
[settings]
default_project = "hosts"

[settings.swims]
port = 8018

[projects.hosts.servers.web-01]
address = "192.168.1.10"
port = 22
user = "admin"
''')
        monkeypatch.setenv("SWIM_CONFIG", str(config_file))

        config = load_config()
        server = config.projects["hosts"].servers["web-01"]

        assert server.swims_port is None


class TestConfigSwimsPortSerialization:
    """Tests for swims_port serialization."""

    def test_save_and_load_roundtrip_with_swims_port(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        """swims_port should survive save/load roundtrip."""
        config_file = tmp_path / "config.toml"
        monkeypatch.setenv("SWIM_CONFIG", str(config_file))

        original = Config(
            default_project="hosts",
            projects={
                "hosts": Project(
                    name="hosts",
                    servers={
                        "web-01": Server(
                            alias="web-01",
                            address="10.0.1.5",
                            user="admin",
                            swims_port=9000,
                        )
                    },
                )
            },
        )

        save_config(original)
        loaded = load_config()

        server = loaded.projects["hosts"].servers["web-01"]
        assert server.swims_port == 9000

    def test_swims_port_none_not_serialized(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        """swims_port=None should not appear in TOML."""
        config_file = tmp_path / "config.toml"
        monkeypatch.setenv("SWIM_CONFIG", str(config_file))

        config = Config(
            default_project="hosts",
            projects={
                "hosts": Project(
                    name="hosts",
                    servers={
                        "web-01": Server(
                            alias="web-01",
                            address="10.0.1.5",
                            user="admin",
                            swims_port=None,
                        )
                    },
                )
            },
        )

        save_config(config)
        content = config_file.read_text()

        assert "swims_port" not in content


class TestResolveSwimsPort:
    """Tests for resolve_swims_port helper function."""

    def test_returns_server_swims_port_when_set(self) -> None:
        """Should return server's swims_port when set."""
        server = Server(
            alias="web-01",
            address="192.168.1.10",
            user="admin",
            swims_port=9000,
        )
        config = Config()

        result = resolve_swims_port(server, config)

        assert result == 9000

    def test_returns_global_port_when_server_port_none(self) -> None:
        """Should return global swims port when server port is None."""
        server = Server(
            alias="web-01",
            address="192.168.1.10",
            user="admin",
            swims_port=None,
        )
        config = Config()
        config.settings.swims.port = 8500

        result = resolve_swims_port(server, config)

        assert result == 8500

    def test_returns_default_when_both_default(self) -> None:
        """Should return DEFAULT_SWIMS_PORT when both use defaults."""
        server = Server(
            alias="web-01",
            address="192.168.1.10",
            user="admin",
            swims_port=None,
        )
        config = Config()  # Uses default swims.port = DEFAULT_SWIMS_PORT

        result = resolve_swims_port(server, config)

        assert result == DEFAULT_SWIMS_PORT
