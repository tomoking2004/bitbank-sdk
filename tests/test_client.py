"""Client: construction, the session it owns, and its public surface."""

import pytest
import requests

import bitbank


def test_credentials_must_come_together(exchange):
    with pytest.raises(ValueError, match="both api_key and api_secret"):
        bitbank.Client("key-only", session=exchange)
    with pytest.raises(ValueError, match="both api_key and api_secret"):
        bitbank.Client(api_secret="secret-only", session=exchange)


def test_default_timeout_is_ten_seconds(exchange):
    exchange.succeed([])

    bitbank.Client(session=exchange).fetch_tickers()

    assert exchange.calls[0].timeout == 10.0


def test_timeout_belongs_to_the_client(exchange):
    exchange.succeed([])
    exchange.succeed([])
    patient = bitbank.Client(session=exchange, timeout=30.0)
    hasty = bitbank.Client(session=exchange, timeout=1.5)

    patient.fetch_tickers()
    hasty.fetch_tickers()

    assert [call.timeout for call in exchange.calls] == [30.0, 1.5]


def test_client_creates_its_own_session():
    first, second = bitbank.Client(), bitbank.Client()

    sessions = [c._transport._session for c in (first, second)]

    assert all(isinstance(s, requests.Session) for s in sessions)
    assert sessions[0] is not sessions[1]


def test_close_closes_the_session(exchange):
    bitbank.Client(session=exchange).close()

    assert exchange.closed


def test_with_block_closes_the_session(exchange):
    with bitbank.Client(session=exchange) as client:
        assert isinstance(client, bitbank.Client)
        assert not exchange.closed

    assert exchange.closed


def test_secret_does_not_appear_in_the_repr(exchange):
    client = bitbank.Client("the-key", "the-secret", session=exchange)

    assert "the-secret" not in repr(client)
