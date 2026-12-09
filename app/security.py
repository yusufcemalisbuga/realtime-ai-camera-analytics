"""Authentication, request throttling, and camera source validation."""
from __future__ import annotations

import hmac
import ipaddress
import os
import socket
import time
from collections import defaultdict, deque
from urllib.parse import urlparse

from fastapi import Header, HTTPException, Request
from starlette import status

_ALLOWED_HOSTS = {
    "www.youtube.com", "youtube.com", "youtu.be",
    "pendelcam.kip.uni-heidelberg.de",
}
_requests: dict[str, deque[float]] = defaultdict(deque)


def require_api_access(
    request: Request, x_api_key: str | None = Header(default=None),
) -> None:
    expected = os.getenv("API_ACCESS_TOKEN", "")
    if not expected:
        # Safe local development default; deployments must configure a token.
        if request.client and request.client.host in {"127.0.0.1", "::1", "testclient"}:
            return
        raise HTTPException(status_code=503, detail="API access token is not configured")
    if not x_api_key or not hmac.compare_digest(x_api_key, expected):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required")


def validate_stream_url(value: str) -> str:
    parsed = urlparse(value)
    host = (parsed.hostname or "").lower()
    if parsed.scheme not in {"http", "https", "rtsp", "rtsps"}:
        raise HTTPException(status_code=422, detail="Unsupported stream protocol")
    if not host or parsed.username or parsed.password or host not in _ALLOWED_HOSTS:
        raise HTTPException(status_code=422, detail="Stream host is not allow-listed")
    try:
        addresses = {item[4][0] for item in socket.getaddrinfo(host, parsed.port or 443)}
        if not addresses or any(not ipaddress.ip_address(ip).is_global for ip in addresses):
            raise HTTPException(status_code=422, detail="Stream host resolves to a non-public address")
    except socket.gaierror as exc:
        raise HTTPException(status_code=422, detail="Stream host could not be resolved") from exc
    return value


def enforce_start_rate_limit(request: Request) -> None:
    key = request.client.host if request.client else "unknown"
    now = time.monotonic()
    events = _requests[key]
    while events and events[0] <= now - 60:
        events.popleft()
    if len(events) >= 5:
        raise HTTPException(status_code=429, detail="Too many stream start requests")
    events.append(now)


def websocket_authorized(websocket) -> bool:
    expected = os.getenv("API_ACCESS_TOKEN", "")
    peer = websocket.client.host if websocket.client else ""
    if not expected:
        return peer in {"127.0.0.1", "::1", "testclient"}
    offered = {
        part.strip()
        for part in websocket.headers.get("sec-websocket-protocol", "").split(",")
    }
    token = next(
        (part[len("bearer."):] for part in offered if part.startswith("bearer.")),
        "",
    )
    return bool(token and hmac.compare_digest(token, expected))
