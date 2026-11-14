"""Public methods: the URL each one requests and the model it returns."""

import datetime
from decimal import Decimal as D
from types import SimpleNamespace

import pytest

import bitbank
from bitbank import client as client_module
from conftest import API, PUBLIC

TICKER = {
    "sell": "5000100", "buy": "5000000", "high": "5100000", "low": "4900000",
    "open": "4950000", "last": "5000050", "vol": "123.4567",
    "timestamp": 1700000000000,
}
DEPTH = {
    "asks": [["5000100", "0.5"], ["5000200", "1.25"]],
    "bids": [["5000000", "0.3"]],
    "asks_over": "120.9545", "bids_under": "8951.4773",
    "asks_under": "0.0000", "bids_over": "0.0000",
    "ask_market": "0.0000", "bid_market": "0.0000",
    "timestamp": 1700000000000, "sequenceId": "35309841010",
}
TRANSACTION = {
    "transaction_id": 99, "side": "sell", "price": "5000050",
    "amount": "0.0050", "executed_at": 1700000000000,
}
CIRCUIT_BREAK_INFO = {
    "mode": "NONE",
    "estimated_itayose_price": None, "estimated_itayose_amount": None,
    "itayose_upper_price": None, "itayose_lower_price": None,
    "upper_trigger_price": "6000000", "lower_trigger_price": "4000000",
    "fee_type": "NORMAL", "reopen_timestamp": None,
    "timestamp": 1700000000000,
}
PAIR_INFO = {
    "name": "btc_jpy", "base_asset": "btc", "quote_asset": "jpy",
    "maker_fee_rate_base": "0", "taker_fee_rate_base": "0",
    "maker_fee_rate_quote": "-0.0002", "taker_fee_rate_quote": "0.0012",
    "margin_open_maker_fee_rate_quote": "0",
    "margin_open_taker_fee_rate_quote": "0.001",
    "margin_close_maker_fee_rate_quote": "0",
    "margin_close_taker_fee_rate_quote": "0.001",
    "margin_long_interest": "0.0004", "margin_short_interest": "0.0004",
    "margin_current_individual_ratio": "0.5",
    "margin_current_individual_until": 1700000000001,
    "margin_current_company_ratio": "0.0818",
    "margin_current_company_until": 1700000000002,
    "margin_next_individual_ratio": "0.5",
    "margin_next_individual_until": 1700000000003,
    "margin_next_company_ratio": "0.0818",
    "margin_next_company_until": 1700000000004,
    "unit_amount": "0.0001", "limit_max_amount": "1000",
    "market_max_amount": "10", "market_allowance_rate": "0.2",
    "price_digits": 0, "amount_digits": 4,
    "is_enabled": True, "stop_order": False,
    "stop_order_and_cancel": False, "stop_market_order": False,
    "stop_stop_order": False, "stop_stop_limit_order": False,
    "stop_margin_long_order": False, "stop_margin_short_order": True,
    "stop_buy_order": False, "stop_sell_order": False,
}
MARGINLESS = {key: None for key in PAIR_INFO if key.startswith("margin_")}


def _ticker(pair: str) -> bitbank.Ticker:
    return bitbank.Ticker(
        pair=pair, sell=D("5000100"), buy=D("5000000"), high=D("5100000"),
        low=D("4900000"), open=D("4950000"), last=D("5000050"),
        vol=D("123.4567"), timestamp=1700000000000,
    )


def _only_request(exchange) -> str:
    (call,) = exchange.calls
    assert call.method == "GET"
    assert call.headers is None
    assert call.data is None
    return call.url


@pytest.fixture
def market(exchange) -> bitbank.Client:
    """A client without credentials."""
    return bitbank.Client(session=exchange)


def test_fetch_ticker(exchange, market):
    exchange.succeed(TICKER)

    assert market.fetch_ticker("btc_jpy") == _ticker("btc_jpy")
    assert _only_request(exchange) == PUBLIC + "/btc_jpy/ticker"


def test_ticker_without_resting_orders_has_no_sell_or_buy(exchange, market):
    exchange.succeed(TICKER | {"sell": None, "buy": None})

    ticker = market.fetch_ticker("btc_jpy")

    assert (ticker.sell, ticker.buy) == (None, None)


@pytest.mark.parametrize("method, path", [
    ("fetch_tickers", "/tickers"),
    ("fetch_tickers_jpy", "/tickers_jpy"),
])
def test_fetch_all_tickers(exchange, market, method, path):
    exchange.succeed([
        TICKER | {"pair": "btc_jpy"}, TICKER | {"pair": "xrp_jpy"},
    ])

    tickers = getattr(market, method)()

    assert tickers == [_ticker("btc_jpy"), _ticker("xrp_jpy")]
    assert _only_request(exchange) == PUBLIC + path


def test_fetch_depth(exchange, market):
    exchange.succeed(DEPTH)

    assert market.fetch_depth("btc_jpy") == bitbank.Depth(
        asks=(
            bitbank.DepthLevel(price=D("5000100"), amount=D("0.5")),
            bitbank.DepthLevel(price=D("5000200"), amount=D("1.25")),
        ),
        bids=(bitbank.DepthLevel(price=D("5000000"), amount=D("0.3")),),
        asks_over=D("120.9545"), bids_under=D("8951.4773"),
        asks_under=D("0.0000"), bids_over=D("0.0000"),
        ask_market=D("0.0000"), bid_market=D("0.0000"),
        timestamp=1700000000000, sequence_id=35309841010,
    )
    assert _only_request(exchange) == PUBLIC + "/btc_jpy/depth"


@pytest.mark.parametrize("date, path", [
    (None, "/btc_jpy/transactions"),
    (datetime.date(2026, 6, 1), "/btc_jpy/transactions/20260601"),
])
def test_fetch_transactions(exchange, market, date, path):
    exchange.succeed({"transactions": [TRANSACTION]})

    transactions = market.fetch_transactions("btc_jpy", date)

    assert transactions == [bitbank.Transaction(
        transaction_id=99, side="sell", price=D("5000050"),
        amount=D("0.0050"), executed_at=1700000000000,
    )]
    assert _only_request(exchange) == PUBLIC + path


def test_transactions_of_an_unserved_day_raise_not_found(exchange, market):
    exchange.reject(10000)

    with pytest.raises(bitbank.BitbankAPIError) as excinfo:
        market.fetch_transactions("btc_jpy", datetime.date(2026, 6, 1))

    assert excinfo.value.code == 10000


def test_fetch_circuit_break_info(exchange, market):
    exchange.succeed(CIRCUIT_BREAK_INFO)

    assert market.fetch_circuit_break_info("btc_jpy") == (
        bitbank.CircuitBreakInfo(
            mode="NONE",
            estimated_itayose_price=None, estimated_itayose_amount=None,
            itayose_upper_price=None, itayose_lower_price=None,
            upper_trigger_price=D("6000000"),
            lower_trigger_price=D("4000000"),
            fee_type="NORMAL", reopen_timestamp=None,
            timestamp=1700000000000,
        )
    )
    assert _only_request(exchange) == PUBLIC + "/btc_jpy/circuit_break_info"


def test_fetch_pairs(exchange, market):
    exchange.succeed({"pairs": [
        PAIR_INFO, PAIR_INFO | MARGINLESS | {"name": "eth_btc"},
    ]})

    btc_jpy, eth_btc = market.fetch_pairs()

    assert btc_jpy == bitbank.PairInfo(
        name="btc_jpy", base_asset="btc", quote_asset="jpy",
        maker_fee_rate_base=D("0"), taker_fee_rate_base=D("0"),
        maker_fee_rate_quote=D("-0.0002"), taker_fee_rate_quote=D("0.0012"),
        margin_open_maker_fee_rate_quote=D("0"),
        margin_open_taker_fee_rate_quote=D("0.001"),
        margin_close_maker_fee_rate_quote=D("0"),
        margin_close_taker_fee_rate_quote=D("0.001"),
        margin_long_interest=D("0.0004"), margin_short_interest=D("0.0004"),
        margin_current_individual_ratio=D("0.5"),
        margin_current_individual_until=1700000000001,
        margin_current_company_ratio=D("0.0818"),
        margin_current_company_until=1700000000002,
        margin_next_individual_ratio=D("0.5"),
        margin_next_individual_until=1700000000003,
        margin_next_company_ratio=D("0.0818"),
        margin_next_company_until=1700000000004,
        unit_amount=D("0.0001"), limit_max_amount=D("1000"),
        market_max_amount=D("10"), market_allowance_rate=D("0.2"),
        price_digits=0, amount_digits=4,
        is_enabled=True, stop_order=False,
        stop_order_and_cancel=False, stop_market_order=False,
        stop_stop_order=False, stop_stop_limit_order=False,
        stop_margin_long_order=False, stop_margin_short_order=True,
        stop_buy_order=False, stop_sell_order=False,
    )
    assert eth_btc.name == "eth_btc"
    assert eth_btc.margin_long_interest is None
    assert eth_btc.margin_next_company_until is None
    assert _only_request(exchange) == API + "/spot/pairs"


def test_fetch_pair_statuses(exchange, market):
    exchange.succeed({"statuses": [
        {"pair": "btc_jpy", "status": "BUSY", "min_amount": "0.0002"},
    ]})

    assert market.fetch_pair_statuses() == [
        bitbank.PairStatus("btc_jpy", "BUSY", D("0.0002")),
    ]
    assert _only_request(exchange) == API + "/spot/status"


def test_malformed_data_raises_instead_of_returning(exchange, market):
    exchange.succeed({k: v for k, v in TICKER.items() if k != "last"})

    with pytest.raises(bitbank.BitbankNetworkError) as excinfo:
        market.fetch_ticker("btc_jpy")

    assert str(excinfo.value) == (
        "GET /btc_jpy/ticker: malformed response (HTTP 200): "
        "data.last is missing"
    )


def test_price_sent_as_a_bare_number_is_still_exact(exchange, market):
    exchange.respond_text(
        '{"success": 1, "data": {"statuses": [{"pair": "btc_jpy",'
        ' "status": "NORMAL", "min_amount": 0.1}]}}',
    )

    (status,) = market.fetch_pair_statuses()

    assert status.min_amount == D("0.1")


# --- Candles ---


def _candle(n: int) -> list:
    return ["1", "2", "0.5", "1.5", "10.25", n]


def _queue_period(exchange, candles):
    exchange.succeed({
        "candlestick": [{"type": "1hour", "ohlcv": candles}],
        "timestamp": 1700000000000,
    })


def _requested_periods(exchange) -> list[str]:
    return [call.url.rsplit("/", 1)[1] for call in exchange.calls]


def _timestamps(candles) -> list[int]:
    return [candle.timestamp for candle in candles]


@pytest.fixture
def new_year(monkeypatch):
    """Freeze the client's clock at 2026-01-02 00:30 UTC."""

    class FrozenDatetime(datetime.datetime):
        @classmethod
        def now(cls, tz=None):
            assert tz is datetime.timezone.utc
            return cls(2026, 1, 2, 0, 30, tzinfo=datetime.timezone.utc)

    monkeypatch.setattr(client_module, "datetime", SimpleNamespace(
        datetime=FrozenDatetime, date=datetime.date,
        timedelta=datetime.timedelta, timezone=datetime.timezone,
    ))


def test_fetch_candles(exchange, market):
    _queue_period(exchange, [_candle(1), _candle(2)])

    candles = market.fetch_candles(
        "btc_jpy", "1hour", datetime.date(2026, 6, 11),
    )

    assert candles == [
        bitbank.Candle(
            open=D("1"), high=D("2"), low=D("0.5"), close=D("1.5"),
            volume=D("10.25"), timestamp=n,
        )
        for n in (1, 2)
    ]
    assert _only_request(exchange) == (
        PUBLIC + "/btc_jpy/candlestick/1hour/20260611"
    )


@pytest.mark.parametrize("candle_type, period", [
    ("1min", "20260611"), ("5min", "20260611"), ("15min", "20260611"),
    ("30min", "20260611"), ("1hour", "20260611"),
    ("4hour", "2026"), ("8hour", "2026"), ("12hour", "2026"),
    ("1day", "2026"), ("1week", "2026"), ("1month", "2026"),
])
def test_candle_period_is_a_day_or_a_year(
    exchange, market, candle_type, period,
):
    _queue_period(exchange, [_candle(1)])

    market.fetch_candles("btc_jpy", candle_type, datetime.date(2026, 6, 11))

    assert _only_request(exchange) == (
        f"{PUBLIC}/btc_jpy/candlestick/{candle_type}/{period}"
    )


def test_candles_of_a_period_without_data_raise_not_found(exchange, market):
    exchange.reject(10000)

    with pytest.raises(bitbank.BitbankAPIError) as excinfo:
        market.fetch_candles("btc_jpy", "1day", datetime.date(2010, 1, 1))

    assert excinfo.value.code == 10000
    assert excinfo.value.request == "GET /btc_jpy/candlestick/1day/2010"


@pytest.mark.parametrize("data", [
    {"candlestick": []},
    {"candlestick": [{"ohlcv": []}]},
])
def test_candle_response_without_candles_is_malformed(exchange, market, data):
    exchange.succeed(data)

    with pytest.raises(bitbank.BitbankNetworkError) as excinfo:
        market.fetch_candles("btc_jpy", "1day", datetime.date(2026, 6, 11))

    assert str(excinfo.value) == (
        "GET /btc_jpy/candlestick/1day/2026: malformed response (HTTP 200): "
        "data.candlestick holds no candles"
    )


def test_candles_come_from_the_first_series(exchange, market):
    exchange.succeed({"candlestick": [
        {"ohlcv": [_candle(1)]}, {"ohlcv": [_candle(2)]},
    ]})

    candles = market.fetch_candles(
        "btc_jpy", "1hour", datetime.date(2026, 6, 11),
    )

    assert _timestamps(candles) == [1]


def test_recent_candles_walks_back_one_day_at_a_time(
    exchange, market, new_year,
):
    _queue_period(exchange, [_candle(5), _candle(6)])
    _queue_period(exchange, [_candle(3), _candle(4)])
    _queue_period(exchange, [_candle(1), _candle(2)])

    candles = market.fetch_recent_candles("btc_jpy", "1hour", count=5)

    assert _timestamps(candles) == [2, 3, 4, 5, 6]
    assert _requested_periods(exchange) == [
        "20260102", "20260101", "20251231",
    ]
    assert all("/btc_jpy/candlestick/1hour/" in c.url for c in exchange.calls)


def test_recent_candles_walks_back_one_year_at_a_time(
    exchange, market, new_year,
):
    _queue_period(exchange, [_candle(3)])
    _queue_period(exchange, [_candle(2)])
    _queue_period(exchange, [_candle(1)])

    candles = market.fetch_recent_candles("btc_jpy", "1day", count=3)

    assert _timestamps(candles) == [1, 2, 3]
    assert _requested_periods(exchange) == ["2026", "2025", "2024"]


def test_recent_candles_default_count_is_100(exchange, market):
    _queue_period(exchange, [_candle(n) for n in range(150)])

    candles = market.fetch_recent_candles("btc_jpy", "1hour")

    assert _timestamps(candles) == list(range(50, 150))


@pytest.mark.parametrize("count", [0, -5])
def test_recent_candles_refuses_a_count_below_one(exchange, market, count):
    with pytest.raises(ValueError, match="count must be at least 1"):
        market.fetch_recent_candles("btc_jpy", "1hour", count=count)

    assert exchange.calls == []


def test_recent_candles_accepts_a_count_of_one(exchange, market):
    _queue_period(exchange, [_candle(1), _candle(2)])

    candles = market.fetch_recent_candles("btc_jpy", "1hour", count=1)

    assert _timestamps(candles) == [2]


def test_recent_candles_stops_once_the_count_is_reached(exchange, market):
    _queue_period(exchange, [_candle(1), _candle(2), _candle(3)])

    candles = market.fetch_recent_candles("btc_jpy", "1hour", count=2)

    assert _timestamps(candles) == [2, 3]
    assert len(exchange.calls) == 1


def test_recent_candles_skips_a_single_period_without_data(exchange, market):
    exchange.reject(10000)
    _queue_period(exchange, [_candle(1), _candle(2)])

    candles = market.fetch_recent_candles("btc_jpy", "1hour", count=2)

    assert _timestamps(candles) == [1, 2]


def test_recent_candles_counts_only_consecutive_periods_without_data(
    exchange, market,
):
    _queue_period(exchange, [_candle(3)])
    exchange.reject(10000)
    _queue_period(exchange, [_candle(2)])
    exchange.reject(10000)
    _queue_period(exchange, [_candle(1)])

    candles = market.fetch_recent_candles("btc_jpy", "1hour", count=3)

    assert _timestamps(candles) == [1, 2, 3]


def test_recent_candles_returns_fewer_when_history_is_exhausted(
    exchange, market,
):
    _queue_period(exchange, [_candle(1)])
    exchange.reject(10000)
    exchange.reject(10000)

    candles = market.fetch_recent_candles("btc_jpy", "1hour", count=100)

    assert _timestamps(candles) == [1]
    assert len(exchange.calls) == 3


def test_recent_candles_raises_when_no_period_holds_data(exchange, market):
    exchange.reject(10000)
    exchange.reject(10000)

    with pytest.raises(bitbank.BitbankAPIError) as excinfo:
        market.fetch_recent_candles("no_such_pair", "1hour")

    assert excinfo.value.code == 10000
    assert len(exchange.calls) == 2


def test_recent_candles_never_returns_a_silent_gap(exchange, market):
    _queue_period(exchange, [_candle(2)])
    exchange.reject(10009)  # rate limited mid-walk

    with pytest.raises(bitbank.BitbankAPIError) as excinfo:
        market.fetch_recent_candles("btc_jpy", "1hour", count=10)

    assert excinfo.value.code == 10009
    assert len(exchange.calls) == 2


def test_recent_candles_does_not_swallow_a_malformed_period(exchange, market):
    _queue_period(exchange, [_candle(2)])
    exchange.respond_text("Bad Gateway", status=502)

    with pytest.raises(bitbank.BitbankNetworkError):
        market.fetch_recent_candles("btc_jpy", "1hour", count=10)

    assert len(exchange.calls) == 2
