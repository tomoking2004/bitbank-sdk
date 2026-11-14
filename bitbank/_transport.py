"""HTTP transport and request signing for the bitbank REST API (internal)."""

import hashlib
import hmac
import json
import threading
import time
from dataclasses import dataclass
from decimal import Decimal
from typing import Any
from urllib.parse import urlencode

import requests

from bitbank._decoding import MalformedData, decode
from bitbank.errors import (
    BitbankAPIError,
    BitbankCredentialsError,
    BitbankNetworkError,
)

_PUBLIC_BASE = "https://public.bitbank.cc"
_API_BASE = "https://api.bitbank.cc"
_API_PREFIX = "/v1"


class NonceSequence:
    """Strictly increasing nonces that follow the clock.

    The exchange requires the nonce to increase with every request of an
    API key. A bare millisecond timestamp would repeat on rapid successive
    calls, so each nonce is the current time in milliseconds or the
    previous nonce plus one, whichever is greater.
    """

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._last = 0

    def next(self) -> str:
        """Draw the next nonce."""
        with self._lock:
            self._last = max(int(time.time() * 1000), self._last + 1)
            return str(self._last)


# One sequence for the whole process: nonces that increase across every
# client also increase for each API key, however many clients share it.
_nonces = NonceSequence()


@dataclass(frozen=True, slots=True)
class Reply:
    """The ``data`` of a successful response, not yet checked for shape."""

    request: str
    status: int
    data: Any

    def decode(self, tp: Any, *keys: str, **known: Any) -> Any:
        """Convert the data, or the value under nested *keys*, into *tp*.

        *known* adds fields the response leaves out because the request
        already named them.

        Raises:
            BitbankNetworkError: If the data does not have the shape of
                *tp*.
        """
        try:
            value, where = self.data, "data"
            for key in keys:
                if not isinstance(value, dict) or key not in value:
                    raise MalformedData(f"{where}.{key} is missing")
                value, where = value[key], f"{where}.{key}"
            if known:
                value = {**decode(dict, value, where), **known}
            return decode(tp, value, where)
        except MalformedData as exc:
            raise self.malformed(str(exc)) from None

    def malformed(self, detail: str) -> BitbankNetworkError:
        """Build the error for data that is not what the request implies."""
        return _malformed(self.request, self.status, detail)


class Transport:
    """Sends requests for one client and unwraps the response envelope.

    A request returns the :class:`Reply` of a successful response. It
    raises :class:`BitbankAPIError` if the exchange answers with an error.
    It raises :class:`BitbankNetworkError` if no usable answer arrives. A
    signed request raises :class:`BitbankCredentialsError` when the client
    has no credentials. No request is ever sent twice.
    """

    def __init__(
        self,
        credentials: tuple[str, str] | None,
        timeout: float,
        session: requests.Session,
    ) -> None:
        self._credentials = credentials
        self._timeout = timeout
        self._session = session

    def close(self) -> None:
        """Close the HTTP session."""
        self._session.close()

    def get_public(self, path: str) -> Reply:
        """GET on public.bitbank.cc."""
        return self._send("GET", _PUBLIC_BASE, path)

    def get_unsigned(self, path: str) -> Reply:
        """GET on api.bitbank.cc that needs no credentials."""
        return self._send("GET", _API_BASE + _API_PREFIX, path)

    def get_signed(self, path: str, **params: Any) -> Reply:
        """Signed GET on api.bitbank.cc; ``None`` parameters are omitted."""
        params = _without_none(params)
        query = ("?" + urlencode(sorted(params.items()))) if params else ""
        return self._send(
            "GET", _API_BASE + _API_PREFIX, path + query,
            headers=self._sign(_API_PREFIX + path + query),
        )

    def post_signed(self, path: str, **body: Any) -> Reply:
        """Signed POST on api.bitbank.cc; ``None`` fields are omitted."""
        data = json.dumps(_without_none(body))
        return self._send(
            "POST", _API_BASE + _API_PREFIX, path,
            headers={**self._sign(data), "Content-Type": "application/json"},
            data=data,
        )

    def _sign(self, message: str) -> dict[str, str]:
        if self._credentials is None:
            raise BitbankCredentialsError(
                "this request needs credentials: "
                "create the client with api_key and api_secret",
            )
        api_key, api_secret = self._credentials
        nonce = _nonces.next()
        signature = hmac.new(
            api_secret.encode(), (nonce + message).encode(), hashlib.sha256,
        ).hexdigest()
        return {
            "ACCESS-KEY": api_key,
            "ACCESS-NONCE": nonce,
            "ACCESS-SIGNATURE": signature,
        }

    def _send(
        self,
        method: str,
        base: str,
        path: str,
        headers: dict[str, str] | None = None,
        data: str | None = None,
    ) -> Reply:
        request = f"{method} {path.partition('?')[0]}"
        try:
            response = self._session.request(
                method, base + path,
                headers=headers, data=data, timeout=self._timeout,
                # Following a redirect would send the request again.
                allow_redirects=False,
            )
        except requests.RequestException as exc:
            raise BitbankNetworkError(f"{request}: {exc}") from exc
        status = response.status_code
        try:
            # parse_float keeps a bare JSON number from becoming a float.
            payload = response.json(parse_float=Decimal)
        except ValueError:
            raise _malformed(request, status, "not JSON") from None
        if not isinstance(payload, dict) or "data" not in payload:
            raise _malformed(request, status, "no data envelope")
        if payload.get("success") != 1:
            error = payload["data"]
            code = error.get("code") if isinstance(error, dict) else None
            if isinstance(code, bool) or not isinstance(code, int):
                code = None
            raise BitbankAPIError(code, request)
        return Reply(request, status, payload["data"])


def _without_none(fields: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in fields.items() if v is not None}


def _malformed(request: str, status: int, detail: str) -> BitbankNetworkError:
    return BitbankNetworkError(
        f"{request}: malformed response (HTTP {status}): {detail}",
    )
