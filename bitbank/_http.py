"""HTTP transport and request signing for the bitbank REST API (internal)."""

import hashlib
import hmac
import json
import threading
import time
from typing import Any
from urllib.parse import urlencode

import requests

from bitbank.errors import BitbankAPIError, BitbankNetworkError

TIMEOUT = 10.0
"""HTTP timeout in seconds applied to every request. Set via set_timeout()."""

_PUBLIC_BASE = "https://public.bitbank.cc"
_API_BASE = "https://api.bitbank.cc/v1"

_session = requests.Session()

_nonce_lock = threading.Lock()
_last_nonce = 0


def set_timeout(seconds: float) -> None:
    """Set the HTTP timeout in seconds applied to every subsequent request."""
    global TIMEOUT
    TIMEOUT = seconds


def _nonce() -> str:
    # The API requires nonces to increase with every request, so a bare
    # millisecond timestamp would collide on rapid successive calls.
    global _last_nonce
    with _nonce_lock:
        _last_nonce = max(int(time.time() * 1000), _last_nonce + 1)
        return str(_last_nonce)


def _sign(api_secret: str, message: str) -> str:
    return hmac.new(
        api_secret.encode(),
        message.encode(),
        hashlib.sha256,
    ).hexdigest()


def _request(
    method: str,
    url: str,
    label: str,
    headers: dict | None = None,
    data: str | None = None,
) -> Any:
    try:
        resp = _session.request(
            method, url, headers=headers, data=data, timeout=TIMEOUT,
        )
    except requests.RequestException as exc:
        raise BitbankNetworkError(f"{label}: {exc}") from exc
    try:
        payload = resp.json()
    except ValueError as exc:
        raise BitbankNetworkError(
            f"{label}: HTTP {resp.status_code} with non-JSON body",
        ) from exc
    if payload.get("success") != 1:
        body = payload.get("data")
        code = body.get("code") if isinstance(body, dict) else None
        raise BitbankAPIError(code, label)
    return payload["data"]


def public_get(endpoint: str) -> Any:
    """GET on public.bitbank.cc."""
    return _request("GET", _PUBLIC_BASE + endpoint, f"GET {endpoint}")


def api_get(endpoint: str) -> Any:
    """GET on api.bitbank.cc that requires no authentication."""
    return _request("GET", _API_BASE + endpoint, f"GET {endpoint}")


def private_get(
    api_key: str, api_secret: str, endpoint: str, params: dict | None = None,
) -> Any:
    """Authenticated GET on api.bitbank.cc."""
    qs = ("?" + urlencode(sorted(params.items()))) if params else ""
    nonce = _nonce()
    headers = {
        "ACCESS-KEY": api_key,
        "ACCESS-NONCE": nonce,
        "ACCESS-SIGNATURE": _sign(api_secret, nonce + "/v1" + endpoint + qs),
    }
    return _request(
        "GET", _API_BASE + endpoint + qs, f"GET {endpoint}", headers=headers,
    )


def private_post(
    api_key: str, api_secret: str, endpoint: str, body: dict,
) -> Any:
    """Authenticated POST on api.bitbank.cc."""
    body_str = json.dumps(body)
    nonce = _nonce()
    headers = {
        "ACCESS-KEY": api_key,
        "ACCESS-NONCE": nonce,
        "ACCESS-SIGNATURE": _sign(api_secret, nonce + body_str),
        "Content-Type": "application/json",
    }
    return _request(
        "POST", _API_BASE + endpoint, f"POST {endpoint}",
        headers=headers, data=body_str,
    )
