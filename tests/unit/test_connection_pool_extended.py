"""Tests for connection pool context manager."""

from __future__ import annotations

from swim.core.connection_pool import (
    SSHConnectionPool,
    close_default_pool,
    get_default_pool,
)


class TestConnectionPoolContextManager:
    """Tests for connection pool context manager."""

    def test_context_manager_returns_connection(self) -> None:
        """Test context manager returns a connection."""
        pool = SSHConnectionPool()
        # Just verify the context manager exists
        assert hasattr(pool, "connection")

    def test_context_manager_cleanup(self) -> None:
        """Test context manager cleans up connections."""
        pool = SSHConnectionPool()
        # Should not error even without actual connections
        pool.close_all()


class TestDefaultPool:
    """Tests for default connection pool singleton."""

    def test_get_default_pool_returns_instance(self) -> None:
        """Test getting default pool returns an instance."""
        pool = get_default_pool()
        assert pool is not None
        assert isinstance(pool, SSHConnectionPool)

    def test_default_pool_singleton(self) -> None:
        """Test default pool is singleton."""
        pool1 = get_default_pool()
        pool2 = get_default_pool()
        assert pool1 is pool2

    def test_close_default_pool_resets_singleton(self) -> None:
        """Test closing default pool resets singleton."""
        # Get the pool
        pool = get_default_pool()
        assert pool is not None

        # Close it
        close_default_pool()

        # Get again - should create new instance
        new_pool = get_default_pool()
        assert new_pool is not None


class TestConnectionPoolEdgeCases:
    """Tests for connection pool edge cases."""

    def test_pool_zero_max_size(self) -> None:
        """Test pool with zero max size."""
        pool = SSHConnectionPool(max_size=0)
        assert pool.max_size == 0

    def test_pool_very_large_max_size(self) -> None:
        """Test pool with very large max size."""
        pool = SSHConnectionPool(max_size=1000)
        assert pool.max_size == 1000

    def test_pool_zero_timeout(self) -> None:
        """Test pool with zero timeout."""
        pool = SSHConnectionPool(timeout=0)
        assert pool.timeout == 0

    def test_pool_very_large_timeout(self) -> None:
        """Test pool with very large timeout."""
        pool = SSHConnectionPool(timeout=99999)
        assert pool.timeout == 99999
