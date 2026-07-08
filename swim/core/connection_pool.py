"""SSH connection pooling for batch operations.

Provides a connection pool to reuse SSH connections across multiple operations,
improving performance for batch commands.
"""

from __future__ import annotations

import logging
from collections.abc import Generator
from contextlib import contextmanager
from dataclasses import dataclass, field
from queue import Empty, Queue
from threading import Lock

import paramiko

logger = logging.getLogger(__name__)


class ConnectionPoolError(Exception):
    """Raised when connection pool operations fail."""

    pass


@dataclass
class PooledConnection:
    """Wrapper for a pooled SSH connection."""

    host: str
    user: str
    port: int = 22
    _connection: paramiko.SSHClient | None = field(default=None, repr=False)
    _in_use: bool = field(default=False, repr=False)


class SSHConnectionPool:
    """Connection pool for SSH connections.

    Reuses connections across multiple operations to improve performance
    for batch operations.
    """

    def __init__(
        self,
        max_size: int = 10,
        timeout: float = 30.0,
    ) -> None:
        """Initialize the connection pool.

        Args:
            max_size: Maximum number of connections in the pool.
            timeout: Connection timeout in seconds.
        """
        self.max_size = max_size
        self.timeout = timeout
        self._pool: Queue[PooledConnection] = Queue(maxsize=max_size)
        self._lock = Lock()
        self._active_connections: set[PooledConnection] = set()

    def get_connection(
        self,
        host: str,
        user: str,
        port: int = 22,
        password: str | None = None,
        key_file: str | None = None,
    ) -> PooledConnection:
        """Get a connection from the pool.

        Args:
            host: Target host.
            user: SSH username.
            port: SSH port (default 22).
            password: SSH password (optional).
            key_file: Path to SSH key file (optional).

        Returns:
            PooledConnection wrapper.

        Raises:
            ConnectionPoolError: If pool is exhausted or connection fails.
        """
        # Try to get existing connection from pool
        try:
            pooled = self._pool.get_nowait()
            # Check if connection is still alive
            if pooled._connection and pooled._connection.get_transport():
                pooled._connection.set_timeout(self.timeout)
                return pooled
            # Connection dead, close and create new one
            if pooled._connection:
                pooled._connection.close()
        except Empty:
            pass

        # Create new connection
        with self._lock:
            if len(self._active_connections) >= self.max_size:
                raise ConnectionPoolError(
                    f"Connection pool exhausted (max {self.max_size})"
                )

        pooled = PooledConnection(host=host, user=user, port=port)
        pooled._connection = self._create_connection(
            host, user, port, password, key_file
        )
        self._active_connections.add(pooled)

        return pooled

    def return_connection(self, pooled: PooledConnection) -> None:
        """Return a connection to the pool.

        Args:
            pooled: The pooled connection to return.
        """
        pooled._in_use = False
        try:
            self._pool.put_nowait(pooled)
        except Empty:
            # Pool full, close the connection
            if pooled._connection:
                pooled._connection.close()
            self._active_connections.discard(pooled)

    def close_all(self) -> None:
        """Close all connections in the pool."""
        while not self._pool.empty():
            try:
                pooled = self._pool.get_nowait()
                if pooled._connection:
                    pooled._connection.close()
            except Empty:
                break

        for pooled in list(self._active_connections):
            if pooled._connection:
                pooled._connection.close()
        self._active_connections.clear()

    def _create_connection(
        self,
        host: str,
        user: str,
        port: int,
        password: str | None = None,
        key_file: str | None = None,
    ) -> paramiko.SSHClient:
        """Create a new SSH connection.

        Args:
            host: Target host.
            user: SSH username.
            port: SSH port.
            password: SSH password (optional).
            key_file: Path to SSH key file (optional).

        Returns:
            Configured SSHClient instance.
        """
        client = paramiko.SSHClient()
        client.set_missing_host_key_policy(paramiko.AutoAddPolicy())

        connect_kwargs: dict = {
            "hostname": host,
            "username": user,
            "port": port,
            "timeout": self.timeout,
        }

        if password:
            connect_kwargs["password"] = password
        elif key_file:
            connect_kwargs["key_filename"] = key_file

        client.connect(**connect_kwargs)
        client.set_timeout(self.timeout)

        logger.debug(f"Created SSH connection to {user}@{host}:{port}")
        return client

    @contextmanager
    def connection(
        self,
        host: str,
        user: str,
        port: int = 22,
        password: str | None = None,
        key_file: str | None = None,
    ) -> Generator[paramiko.SSHClient]:
        """Context manager for getting and returning connections.

        Args:
            host: Target host.
            user: SSH username.
            port: SSH port (default 22).
            password: SSH password (optional).
            key_file: Path to SSH key file (optional).

        Yields:
            Configured SSHClient instance.
        """
        pooled = self.get_connection(host, user, port, password, key_file)
        try:
            if pooled._connection is None:
                raise ConnectionPoolError("Connection not established")
            yield pooled._connection
        finally:
            self.return_connection(pooled)


# Global default pool
_default_pool: SSHConnectionPool | None = None
_default_pool_lock = Lock()


def get_default_pool() -> SSHConnectionPool:
    """Get the default connection pool.

    Returns:
        Global default SSHConnectionPool instance.
    """
    global _default_pool
    with _default_pool_lock:
        if _default_pool is None:
            _default_pool = SSHConnectionPool()
        return _default_pool


def close_default_pool() -> None:
    """Close the default connection pool."""
    global _default_pool
    with _default_pool_lock:
        if _default_pool:
            _default_pool.close_all()
            _default_pool = None
