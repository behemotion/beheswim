"""Tests for swims HTTP bearer token auth and rate limiting."""
from unittest.mock import MagicMock


def _make_handler(token: str = ""):
    """Create a SwimsRequestHandler instance wired to a server with given token."""
    from swim_server.api.routes import SwimsRequestHandler
    from swim_server.api.server import SwimsHTTPServer

    server = MagicMock(spec=SwimsHTTPServer)
    server.token = token
    server.registry = MagicMock()
    server.registry.run_all_health_checks.return_value = []
    server.registry.plugins = {}

    handler = SwimsRequestHandler.__new__(SwimsRequestHandler)
    handler.server = server
    handler.headers = {}
    handler._responses = []

    def send_response(code):
        handler._responses.append(code)

    def send_header(k, v):
        pass

    def end_headers():
        pass

    def _send_json(code, body):
        handler._responses.append(code)
        handler._last_body = body

    handler.send_response = send_response
    handler.send_header = send_header
    handler.end_headers = end_headers
    handler._send_json = _send_json
    handler._send_error = lambda code, err, msg: handler._responses.append(code)
    return handler


def test_auth_disabled_when_token_empty():
    """No auth required when token is empty string."""
    handler = _make_handler(token="")
    handler.headers = {}
    assert handler._check_auth() is True


def test_auth_passes_with_correct_token():
    handler = _make_handler(token="secret123")
    handler.headers = {"Authorization": "Bearer secret123"}
    assert handler._check_auth() is True


def test_auth_fails_with_wrong_token():
    handler = _make_handler(token="secret123")
    handler.headers = {"Authorization": "Bearer wrongtoken"}
    assert handler._check_auth() is False


def test_auth_fails_with_no_header():
    handler = _make_handler(token="secret123")
    handler.headers = {}
    assert handler._check_auth() is False


def test_swims_client_stores_token():
    """SwimsClient stores the token field."""
    from swim.core.swims_client import SwimsClient
    client = SwimsClient(host="localhost", port=8018, token="mytoken")
    assert client.token == "mytoken"
