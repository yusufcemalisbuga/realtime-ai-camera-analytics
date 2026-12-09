import socket

import pytest
from fastapi import HTTPException

from app.security import require_api_access, validate_stream_url


class Client:
    host = "127.0.0.1"


class Request:
    client = Client()


def test_local_development_access_without_token(monkeypatch):
    monkeypatch.delenv("API_ACCESS_TOKEN", raising=False)
    assert require_api_access(Request(), None) is None


def test_missing_token_rejected_for_remote_client(monkeypatch):
    monkeypatch.delenv("API_ACCESS_TOKEN", raising=False)
    request = Request()
    request.client.host = "203.0.113.5"
    with pytest.raises(HTTPException) as error:
        require_api_access(request, None)
    assert error.value.status_code == 503


def test_stream_url_rejects_unlisted_host():
    with pytest.raises(HTTPException) as error:
        validate_stream_url("http://127.0.0.1/admin")
    assert error.value.status_code == 422


def test_stream_url_rejects_non_public_resolution(monkeypatch):
    monkeypatch.setattr(
        socket, "getaddrinfo",
        lambda *args, **kwargs: [(None, None, None, None, ("127.0.0.1", 443))],
    )
    with pytest.raises(HTTPException):
        validate_stream_url("https://www.youtube.com/watch?v=test")
