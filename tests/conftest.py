"""Shared fixtures: a fake exchange that stands in for the HTTP session."""

import json
from dataclasses import dataclass
from typing import Any

import pytest

import bitbank

KEY, SECRET = "test-key", "test-secret"

PUBLIC = "https://public.bitbank.cc"
API = "https://api.bitbank.cc/v1"


@dataclass
class Call:
    """One HTTP request the SDK attempted."""

    method: str
    url: str
    headers: dict | None
    data: str | None
    timeout: float
    allow_redirects: bool


class FakeResponse:
    """Minimal stand-in for ``requests.Response``."""

    def __init__(self, text: str, status_code: int) -> None:
        self.text = text
        self.status_code = status_code

    def json(self, **kwargs: Any) -> Any:
        return json.loads(self.text, **kwargs)


@dataclass
class _Disconnect:
    exc: Exception


class FakeExchange:
    """Records every request and answers from a queue of scripted replies.

    It takes the place of the client's ``requests.Session``. A request
    that finds the queue empty fails the test.
    """

    def __init__(self) -> None:
        self.calls: list[Call] = []
        self.closed = False
        self._replies: list[FakeResponse | _Disconnect] = []

    def succeed(self, data: Any) -> None:
        """Queue a successful response carrying *data*."""
        self.respond({"success": 1, "data": data})

    def reject(self, code: int) -> None:
        """Queue an error response carrying bitbank error *code*."""
        self.respond({"success": 0, "data": {"code": code}})

    def respond(self, payload: Any, status: int = 200) -> None:
        """Queue *payload* as the JSON body of a response."""
        self.respond_text(json.dumps(payload), status)

    def respond_text(self, text: str, status: int = 200) -> None:
        """Queue a response with the raw body *text*."""
        self._replies.append(FakeResponse(text, status))

    def disconnect(self, exc: Exception) -> None:
        """Queue a transport failure raised by the session itself."""
        self._replies.append(_Disconnect(exc))

    def request(
        self,
        method: str,
        url: str,
        headers: dict | None = None,
        data: str | None = None,
        timeout: float | None = None,
        allow_redirects: bool = True,
    ) -> FakeResponse:
        self.calls.append(
            Call(method, url, headers, data, timeout, allow_redirects),
        )
        assert self._replies, f"unexpected request: {method} {url}"
        reply = self._replies.pop(0)
        if isinstance(reply, _Disconnect):
            raise reply.exc
        return reply

    def close(self) -> None:
        self.closed = True


@pytest.fixture
def exchange() -> FakeExchange:
    """The fake exchange behind :func:`client`; nothing reaches a network."""
    return FakeExchange()


@pytest.fixture
def client(exchange: FakeExchange) -> bitbank.Client:
    """A client with credentials whose requests go to the fake exchange."""
    return bitbank.Client(KEY, SECRET, session=exchange)


def order_data(**changes: Any) -> dict:
    """An order as the exchange sends it, with *changes* applied."""
    return {
        "order_id": 7,
        "pair": "btc_jpy",
        "side": "buy",
        "type": "limit",
        "start_amount": "0.0100",
        "remaining_amount": "0.0040",
        "executed_amount": "0.0060",
        "price": "5000000",
        "post_only": False,
        "user_cancelable": True,
        "average_price": "4999000",
        "ordered_at": 1700000000000,
        "expire_at": None,
        "status": "PARTIALLY_FILLED",
    } | changes
