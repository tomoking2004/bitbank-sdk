"""Transport: signing, nonces, timeouts, and the error contract."""

import hashlib
import hmac
import json
import pickle

import pytest
import requests

import bitbank
from bitbank import _transport
from bitbank._transport import NonceSequence, Transport
from conftest import API, KEY, PUBLIC, SECRET, FakeExchange

# Codes after which the exchange may still have acted on the request.
OUTCOME_UNKNOWN_CODES = [10001, 10003, 10005, 70001, 70002, 70003, 70012]


def _hmac(message: str) -> str:
    return hmac.new(
        SECRET.encode(), message.encode(), hashlib.sha256,
    ).hexdigest()


@pytest.fixture
def transport(exchange) -> Transport:
    return Transport((KEY, SECRET), 10.0, exchange)


@pytest.fixture
def frozen_clock(monkeypatch):
    """Stop the transport's clock at 1_700_000_000.123 s."""
    monkeypatch.setattr(_transport.time, "time", lambda: 1_700_000_000.123)


def test_get_public_sends_no_credentials(exchange, transport):
    exchange.succeed({"last": "1"})

    reply = transport.get_public("/btc_jpy/ticker")

    (call,) = exchange.calls
    assert reply.data == {"last": "1"}
    assert call.method == "GET"
    assert call.url == PUBLIC + "/btc_jpy/ticker"
    assert call.headers is None
    assert call.data is None


def test_get_unsigned_sends_no_credentials(exchange, transport):
    exchange.succeed({})

    transport.get_unsigned("/spot/pairs")

    (call,) = exchange.calls
    assert call.method == "GET"
    assert call.url == API + "/spot/pairs"
    assert call.headers is None


def test_get_signed_signs_nonce_path_and_sorted_query(exchange, transport):
    exchange.succeed({})

    transport.get_signed("/user/spot/order", pair="btc_jpy", order_id=7)

    (call,) = exchange.calls
    query = "?order_id=7&pair=btc_jpy"
    nonce = call.headers["ACCESS-NONCE"]
    assert call.method == "GET"
    assert call.url == API + "/user/spot/order" + query
    assert call.data is None
    assert call.headers == {
        "ACCESS-KEY": KEY,
        "ACCESS-NONCE": nonce,
        "ACCESS-SIGNATURE": _hmac(nonce + "/v1/user/spot/order" + query),
    }


def test_get_signed_without_params_has_no_query(exchange, transport):
    exchange.succeed({})

    transport.get_signed("/user/assets")

    (call,) = exchange.calls
    nonce = call.headers["ACCESS-NONCE"]
    assert call.url == API + "/user/assets"
    assert call.headers["ACCESS-SIGNATURE"] == _hmac(nonce + "/v1/user/assets")


def test_get_signed_omits_none_params(exchange, transport):
    exchange.succeed({})

    transport.get_signed("/user/spot/trade_history", pair=None, count=3)

    (call,) = exchange.calls
    nonce = call.headers["ACCESS-NONCE"]
    assert call.url == API + "/user/spot/trade_history?count=3"
    assert call.headers["ACCESS-SIGNATURE"] == _hmac(
        nonce + "/v1/user/spot/trade_history?count=3",
    )


def test_post_signed_signs_nonce_and_exact_body(exchange, transport):
    exchange.succeed({})

    transport.post_signed(
        "/user/spot/cancel_order", pair="btc_jpy", order_id=7,
    )

    (call,) = exchange.calls
    nonce = call.headers["ACCESS-NONCE"]
    assert call.method == "POST"
    assert call.url == API + "/user/spot/cancel_order"
    assert json.loads(call.data) == {"pair": "btc_jpy", "order_id": 7}
    assert call.headers == {
        "ACCESS-KEY": KEY,
        "ACCESS-NONCE": nonce,
        "ACCESS-SIGNATURE": _hmac(nonce + call.data),
        "Content-Type": "application/json",
    }


def test_post_signed_omits_none_fields(exchange, transport):
    exchange.succeed({})

    transport.post_signed("/user/spot/order", pair="btc_jpy", price=None)

    assert json.loads(exchange.calls[0].data) == {"pair": "btc_jpy"}


@pytest.fixture
def official_sample(exchange, monkeypatch) -> Transport:
    """The secret and nonce of the ACCESS-NONCE samples in rest-api.md."""

    class OfficialNonce:
        def next(self) -> str:
            return "1721121776490"

    monkeypatch.setattr(_transport, "_nonces", OfficialNonce())
    return Transport((KEY, "hoge"), 10.0, exchange)


def test_get_signature_matches_the_official_sample(exchange, official_sample):
    exchange.succeed({})

    official_sample.get_signed("/user/assets")

    assert exchange.calls[0].headers["ACCESS-SIGNATURE"] == (
        "f957817b95c3af6cf5e2e9dfe1503ea8088f46879d4ab73051467fd7b94f1aba"
    )


def test_post_signature_matches_the_official_sample(official_sample):
    # The sample body has irregular spacing that json.dumps cannot
    # reproduce, so it is signed directly.
    body = (
        '{"pair": "xrp_jpy", "price": "20", "amount": "1",'
        '"side": "buy", "type": "limit"}'
    )

    assert official_sample._sign(body)["ACCESS-SIGNATURE"] == (
        "8ef83c2b991765b18c95aade7678471747c06890a23a453c76238345b5c86fb8"
    )


@pytest.mark.parametrize("send", [
    lambda transport: transport.get_signed("/user/assets"),
    lambda transport: transport.post_signed("/user/spot/order", pair="x"),
])
def test_signing_without_credentials_sends_nothing(exchange, send):
    transport = Transport(None, 10.0, exchange)

    with pytest.raises(bitbank.BitbankCredentialsError) as excinfo:
        send(transport)

    assert excinfo.value.outcome_unknown is False
    assert exchange.calls == []


def test_nonce_is_the_clock_in_milliseconds(frozen_clock):
    assert NonceSequence().next() == "1700000000123"


def test_nonce_increases_even_when_the_clock_stands_still(frozen_clock):
    nonces = NonceSequence()

    drawn = [int(nonces.next()) for _ in range(100)]

    assert drawn == list(range(1700000000123, 1700000000223))


def test_nonce_follows_the_clock_once_it_moves_on(monkeypatch):
    now = [1_700_000_000.0]
    monkeypatch.setattr(_transport.time, "time", lambda: now[0])
    nonces = NonceSequence()
    for _ in range(5):
        nonces.next()

    now[0] = 1_700_000_060.0

    assert nonces.next() == "1700000060000"


def test_nonce_never_decreases_when_the_clock_steps_back(monkeypatch):
    now = [1_700_000_000.0]
    monkeypatch.setattr(_transport.time, "time", lambda: now[0])
    nonces = NonceSequence()
    nonces.next()

    now[0] = 1_600_000_000.0

    assert nonces.next() == "1700000000001"


def test_nonce_is_drawn_under_the_lock(monkeypatch):
    class SpyLock:
        held = False
        entries = 0

        def __enter__(self):
            self.held = True
            self.entries += 1

        def __exit__(self, *exc_info):
            self.held = False

    lock = SpyLock()
    held_at_clock_read = []

    def clock():
        held_at_clock_read.append(lock.held)
        return 1_700_000_000.0

    monkeypatch.setattr(_transport.time, "time", clock)
    nonces = NonceSequence()
    nonces._lock = lock

    nonces.next()

    assert lock.entries == 1
    assert held_at_clock_read == [True]


def test_nonces_increase_across_clients_sharing_a_key(frozen_clock):
    exchanges = [FakeExchange(), FakeExchange()]
    clients = [bitbank.Client(KEY, SECRET, session=e) for e in exchanges]

    for _ in range(3):
        for exchange, client in zip(exchanges, clients):
            exchange.succeed({"assets": []})
            client.fetch_assets()

    nonces = [
        int(exchange.calls[n].headers["ACCESS-NONCE"])
        for n in range(3) for exchange in exchanges
    ]
    assert all(a < b for a, b in zip(nonces, nonces[1:]))


def test_each_client_signs_with_its_own_credentials(exchange):
    other = FakeExchange()
    exchange.succeed({"assets": []})
    other.succeed({"assets": []})

    bitbank.Client(KEY, SECRET, session=exchange).fetch_assets()
    bitbank.Client("other-key", "other-secret", session=other).fetch_assets()

    (call,), (other_call,) = exchange.calls, other.calls
    assert call.headers["ACCESS-KEY"] == KEY
    assert call.headers["ACCESS-SIGNATURE"] == _hmac(
        call.headers["ACCESS-NONCE"] + "/v1/user/assets",
    )
    other_message = other_call.headers["ACCESS-NONCE"] + "/v1/user/assets"
    assert other_call.headers["ACCESS-KEY"] == "other-key"
    assert other_call.headers["ACCESS-SIGNATURE"] == hmac.new(
        b"other-secret", other_message.encode(), hashlib.sha256,
    ).hexdigest()


def test_timeout_is_passed_to_every_request(exchange):
    transport = Transport((KEY, SECRET), 2.5, exchange)
    for _ in range(4):
        exchange.succeed({})

    transport.get_public("/tickers")
    transport.get_unsigned("/spot/pairs")
    transport.get_signed("/user/assets")
    transport.post_signed("/user/spot/order", pair="btc_jpy")

    assert [call.timeout for call in exchange.calls] == [2.5] * 4


def test_no_request_follows_a_redirect(exchange, transport):
    for _ in range(4):
        exchange.succeed({})

    transport.get_public("/tickers")
    transport.get_unsigned("/spot/pairs")
    transport.get_signed("/user/assets")
    transport.post_signed("/user/spot/order", pair="btc_jpy")

    assert [call.allow_redirects for call in exchange.calls] == [False] * 4


def test_rejection_raises_api_error_with_code_and_description(
    exchange, transport,
):
    exchange.reject(60001)

    with pytest.raises(bitbank.BitbankAPIError) as excinfo:
        transport.post_signed("/user/spot/order")

    error = excinfo.value
    assert error.code == 60001
    assert error.request == "POST /user/spot/order"
    assert error.outcome_unknown is False
    assert str(error) == (
        "POST /user/spot/order: error 60001: insufficient funds"
    )


def test_error_names_the_request_without_its_query(exchange, transport):
    exchange.reject(50009)

    with pytest.raises(bitbank.BitbankAPIError) as excinfo:
        transport.get_signed("/user/spot/order", pair="btc_jpy", order_id=1)

    assert excinfo.value.request == "GET /user/spot/order"


@pytest.mark.parametrize("payload, code", [
    ({"success": 0, "data": {"code": 99999}}, 99999),
    ({"success": 0, "data": {}}, None),
    ({"success": 0, "data": "oops"}, None),
    ({"success": 0, "data": {"code": "60001"}}, None),
    ({"success": 0, "data": {"code": [60001]}}, None),
    ({"data": {"code": 60001}}, 60001),
    ({"success": "1", "data": {}}, None),
])
def test_anything_but_success_raises_api_error(
    exchange, transport, payload, code,
):
    exchange.respond(payload)

    with pytest.raises(bitbank.BitbankAPIError) as excinfo:
        transport.get_public("/tickers")

    assert excinfo.value.code == code


@pytest.mark.parametrize("code", [99999, None])
def test_rejection_without_a_known_code_is_an_unknown_outcome(
    exchange, transport, code,
):
    exchange.respond({"success": 0, "data": {"code": code}})

    with pytest.raises(bitbank.BitbankAPIError) as excinfo:
        transport.post_signed("/user/spot/order")

    assert excinfo.value.outcome_unknown is True
    assert "unknown error" in str(excinfo.value)


@pytest.mark.parametrize("code", OUTCOME_UNKNOWN_CODES)
def test_system_error_is_an_unknown_outcome(exchange, transport, code):
    exchange.reject(code)

    with pytest.raises(bitbank.BitbankAPIError) as excinfo:
        transport.post_signed("/user/spot/order")

    assert excinfo.value.outcome_unknown is True


def test_every_other_listed_code_is_a_plain_rejection():
    for code in bitbank.ERROR_CODES.keys() - set(OUTCOME_UNKNOWN_CODES):
        assert not bitbank.BitbankAPIError(code, "POST /x").outcome_unknown


@pytest.mark.parametrize("failure", [
    requests.ConnectionError("refused"),
    requests.Timeout("too slow"),
])
def test_transport_failure_raises_network_error(exchange, transport, failure):
    exchange.disconnect(failure)

    with pytest.raises(bitbank.BitbankNetworkError) as excinfo:
        transport.get_public("/tickers")

    assert excinfo.value.__cause__ is failure
    assert excinfo.value.outcome_unknown is True
    assert str(excinfo.value) == f"GET /tickers: {failure}"


@pytest.mark.parametrize("text", [
    "<html>Bad Gateway</html>",
    "",
    '["a", "list"]',
    '"a string"',
    "null",
    '{"success": 1}',
])
def test_malformed_body_raises_network_error(exchange, transport, text):
    exchange.respond_text(text)

    with pytest.raises(
        bitbank.BitbankNetworkError, match="malformed",
    ) as excinfo:
        transport.get_public("/tickers")

    assert excinfo.value.outcome_unknown is True


def test_error_envelope_is_read_whatever_the_http_status(exchange, transport):
    exchange.respond({"success": 0, "data": {"code": 10009}}, status=429)

    with pytest.raises(bitbank.BitbankAPIError) as excinfo:
        transport.get_public("/tickers")

    assert excinfo.value.code == 10009


def test_malformed_body_reports_the_http_status(exchange, transport):
    exchange.respond_text("Bad Gateway", status=502)

    with pytest.raises(bitbank.BitbankNetworkError) as excinfo:
        transport.get_public("/tickers")

    assert str(excinfo.value) == (
        "GET /tickers: malformed response (HTTP 502): not JSON"
    )


def test_reply_decodes_the_value_under_nested_keys(exchange, transport):
    exchange.succeed({"outer": {"inner": ["1", "2"]}})

    reply = transport.get_public("/x")

    assert reply.decode(list[str], "outer", "inner") == ["1", "2"]


@pytest.mark.parametrize("data, detail", [
    ({"outer": {}}, "data.outer.inner is missing"),
    ({"outer": []}, "data.outer.inner is missing"),
    ({"outer": {"inner": "1"}}, "data.outer.inner: expected list, got str"),
    ({"outer": {"inner": [1]}}, "data.outer.inner[0]: expected str, got int"),
])
def test_reply_of_the_wrong_shape_raises_network_error(
    exchange, transport, data, detail,
):
    exchange.succeed(data)
    reply = transport.get_public("/x")

    with pytest.raises(bitbank.BitbankNetworkError) as excinfo:
        reply.decode(list[str], "outer", "inner")

    assert str(excinfo.value) == (
        f"GET /x: malformed response (HTTP 200): {detail}"
    )
    assert excinfo.value.outcome_unknown is True


def test_a_bare_json_number_never_becomes_a_float(exchange, transport):
    exchange.respond_text('{"success": 1, "data": {"price": 0.1}}')

    price = transport.get_public("/x").data["price"]

    assert not isinstance(price, float)
    assert str(price) == "0.1"


def test_api_error_survives_pickling():
    original = bitbank.BitbankAPIError(70001, "POST /x")

    error = pickle.loads(pickle.dumps(original))

    assert (error.code, error.request) == (70001, "POST /x")
    assert error.outcome_unknown is True
    assert str(error) == "POST /x: error 70001: system error"


def test_every_error_shares_the_base_class():
    for error in (
        bitbank.BitbankAPIError,
        bitbank.BitbankNetworkError,
        bitbank.BitbankCredentialsError,
    ):
        assert issubclass(error, bitbank.BitbankError)
