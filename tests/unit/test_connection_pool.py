"""Tests for SSH connection pooling."""

from __future__ import annotations

from swim.core.connection_pool import SSHConnectionPool


class TestSSHConnectionPool:
    """Tests for SSH connection pool."""

    def test_pool_initialization(self) -> None:
        """Test pool initializes with defaults."""
        pool = SSHConnectionPool()
        assert pool.max_size == 10
        assert pool.timeout == 30.0

    def test_pool_custom_settings(self) -> None:
        """Test pool with custom settings."""
        pool = SSHConnectionPool(max_size=5, timeout=60.0)
        assert pool.max_size == 5
        assert pool.timeout == 60.0

    def test_pool_close_all(self) -> None:
        """Test closing all connections doesn't error."""
        pool = SSHConnectionPool()
        # Should not raise even with no connections
        pool.close_all()


class TestDefaultPool:
    """Tests for default connection pool."""

    def test_get_default_pool(self) -> None:
        """Test getting default pool."""
        from swim.core.connection_pool import get_default_pool

        pool1 = get_default_pool()
        pool2 = get_default_pool()

        # Should be the same instance
        assert pool1 is pool2

    def test_close_default_pool(self) -> None:
        """Test closing default pool."""
        from swim.core.connection_pool import (
            _default_pool_lock,
            close_default_pool,
            get_default_pool,
        )

        # Get the pool to initialize it
        pool = get_default_pool()
        assert pool is not None

        # Close it
        close_default_pool()

        # Should be reset
        with _default_pool_lock:
            from swim.core.connection_pool import _default_pool

            assert _default_pool is None
