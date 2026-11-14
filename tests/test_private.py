"""Private methods: the exact request each one sends and what it returns.

Orders and cancellations are verified by their request bodies against a
fake exchange, so the suite places no real orders.
"""

import json
from decimal import Decimal as D

import pytest
import requests

import bitbank
from conftest import API, KEY, order_data

ASSET = {
    "asset": "btc", "free_amount": "0.5", "amount_precision": 8,
    "onhand_amount": "0.75", "locked_amount": "0.25",
    "withdrawing_amount": "0.05",
    "withdrawal_fee": {"min": "0.0006", "max": "0.0006"},
    "stop_deposit": False, "stop_withdrawal": True,
    "network_list": [{"asset": "btc", "network": "btc"}],
    "collateral_ratio": "0.5",
}
TRADE = {
    "trade_id": 3, "pair": "btc_jpy", "order_id": 7, "side": "buy",
    "type": "limit", "amount": "0.0060", "price": "4999000",
    "maker_taker": "maker", "fee_amount_base": "0",
    "fee_amount_quote": "-5.9988", "fee_occurred_amount_quote": "-5.9988",
    "executed_at": 1700000001000,
}
MARGIN_POSITIONS = {
    "notice": {
        "what": None, "occurred_at": None, "amount": None,
        "due_date_at": None,
    },
    "payables": {"amount": "0"},
    "positions": [{
        "pair": "btc_jpy", "position_side": "long", "open_amount": "0.02",
        "locked_amount": "0.01", "product": "100000",
        "average_price": "5000000", "unrealized_fee_amount": "100",
        "unrealized_interest_amount": "40",
    }],
    "losscut_threshold": {"individual": "0.5", "company": "0.0818"},
}

ORDER = bitbank.Order(
    order_id=7, pair="btc_jpy", side="buy", position_side=None,
    order_type="limit", start_amount=D("0.0100"),
    remaining_amount=D("0.0040"), executed_amount=D("0.0060"),
    price=D("5000000"), post_only=False, user_cancelable=True,
    average_price=D("4999000"), ordered_at=1700000000000, expire_at=None,
    canceled_at=None, triggered_at=None, trigger_price=None,
    status="PARTIALLY_FILLED",
)


def _only_call(exchange, method: str, url: str):
    (call,) = exchange.calls
    assert (call.method, call.url) == (method, url)
    assert call.headers["ACCESS-KEY"] == KEY
    return call


def _body(exchange, path: str) -> dict:
    return json.loads(_only_call(exchange, "POST", API + path).data)


@pytest.mark.parametrize("place, body", [
    (lambda c: c.create_order("btc_jpy", "buy", "limit",
                              amount="0.01", price="5000000"),
     {"pair": "btc_jpy", "side": "buy", "type": "limit",
      "amount": "0.01", "price": "5000000"}),
    (lambda c: c.create_order("btc_jpy", "sell", "limit",
                              amount="0.01", price="5000000",
                              position_side="short", post_only=False),
     {"pair": "btc_jpy", "side": "sell", "type": "limit",
      "amount": "0.01", "price": "5000000",
      "position_side": "short", "post_only": False}),
    (lambda c: c.create_order("btc_jpy", "sell", "stop_limit",
                              amount="0.01", price="3900000",
                              trigger_price="4000000"),
     {"pair": "btc_jpy", "side": "sell", "type": "stop_limit",
      "amount": "0.01", "price": "3900000", "trigger_price": "4000000"}),
    (lambda c: c.create_limit_order("btc_jpy", "buy", "0.01", "5000000"),
     {"pair": "btc_jpy", "side": "buy", "type": "limit",
      "amount": "0.01", "price": "5000000"}),
    (lambda c: c.create_limit_order("btc_jpy", "buy", "0.01", "5000000",
                                    post_only=True, position_side="long"),
     {"pair": "btc_jpy", "side": "buy", "type": "limit",
      "amount": "0.01", "price": "5000000",
      "post_only": True, "position_side": "long"}),
    (lambda c: c.create_market_order("btc_jpy", "sell", "0.01"),
     {"pair": "btc_jpy", "side": "sell", "type": "market",
      "amount": "0.01"}),
    (lambda c: c.create_market_order("btc_jpy", "sell", "0.01",
                                     position_side="short"),
     {"pair": "btc_jpy", "side": "sell", "type": "market",
      "amount": "0.01", "position_side": "short"}),
    (lambda c: c.create_stop_order("btc_jpy", "sell", "0.01", "4000000"),
     {"pair": "btc_jpy", "side": "sell", "type": "stop",
      "amount": "0.01", "trigger_price": "4000000"}),
    (lambda c: c.create_stop_order("btc_jpy", "sell", "0.01", "4000000",
                                   position_side="long"),
     {"pair": "btc_jpy", "side": "sell", "type": "stop",
      "amount": "0.01", "trigger_price": "4000000",
      "position_side": "long"}),
    (lambda c: c.create_stop_limit_order("btc_jpy", "sell", "0.01",
                                         "3900000", "4000000"),
     {"pair": "btc_jpy", "side": "sell", "type": "stop_limit",
      "amount": "0.01", "price": "3900000", "trigger_price": "4000000"}),
    (lambda c: c.create_stop_limit_order("btc_jpy", "buy", "0.01",
                                         "6100000", "6000000",
                                         position_side="short"),
     {"pair": "btc_jpy", "side": "buy", "type": "stop_limit",
      "amount": "0.01", "price": "6100000", "trigger_price": "6000000",
      "position_side": "short"}),
    (lambda c: c.create_take_profit_order("btc_jpy", "sell", "6000000"),
     {"pair": "btc_jpy", "side": "sell", "type": "take_profit",
      "trigger_price": "6000000"}),
    (lambda c: c.create_take_profit_order("btc_jpy", "sell", "6000000",
                                          position_side="long"),
     {"pair": "btc_jpy", "side": "sell", "type": "take_profit",
      "trigger_price": "6000000", "position_side": "long"}),
    (lambda c: c.create_stop_loss_order("btc_jpy", "sell", "4000000"),
     {"pair": "btc_jpy", "side": "sell", "type": "stop_loss",
      "trigger_price": "4000000"}),
    (lambda c: c.create_stop_loss_order("btc_jpy", "buy", "6000000",
                                        position_side="short"),
     {"pair": "btc_jpy", "side": "buy", "type": "stop_loss",
      "trigger_price": "6000000", "position_side": "short"}),
])
def test_order_request(exchange, client, place, body):
    exchange.succeed(order_data())

    assert place(client) == ORDER
    assert _body(exchange, "/user/spot/order") == body


@pytest.mark.parametrize("value, sent", [
    ("0.0100", "0.0100"),
    (D("0.0100"), "0.0100"),
    (D("1E-8"), "0.00000001"),
    (D("5E+6"), "5000000"),
    (5000000, "5000000"),
])
def test_price_and_amount_are_sent_as_plain_decimal_strings(
    exchange, client, value, sent,
):
    exchange.succeed(order_data())

    client.create_order(
        "btc_jpy", "buy", "stop_limit",
        amount=value, price=value, trigger_price=value,
    )

    body = _body(exchange, "/user/spot/order")
    assert (body["amount"], body["price"], body["trigger_price"]) == (
        sent, sent, sent,
    )


@pytest.mark.parametrize("field", ["amount", "price", "trigger_price"])
@pytest.mark.parametrize("value, error", [
    (0.01, TypeError),
    (True, TypeError),
    ("abc", ValueError),
    ("", ValueError),
    (D("NaN"), ValueError),
    ("Infinity", ValueError),
])
def test_invalid_price_or_amount_is_refused_before_sending(
    exchange, client, field, value, error,
):
    with pytest.raises(error, match=f"^{field} "):
        client.create_order("btc_jpy", "buy", "limit", **{field: value})

    assert exchange.calls == []


def test_order_response_is_decoded_in_full(exchange, client):
    exchange.succeed(order_data(
        type="stop_limit", position_side="long", post_only=None,
        start_amount=None, remaining_amount=None, expire_at=1700000009000,
        canceled_at=1700000002000, triggered_at=1700000001000,
        trigger_price="4000000", status="CANCELED_UNFILLED",
    ))

    assert client.fetch_order("btc_jpy", 7) == bitbank.Order(
        order_id=7, pair="btc_jpy", side="buy", position_side="long",
        order_type="stop_limit", start_amount=None, remaining_amount=None,
        executed_amount=D("0.0060"), price=D("5000000"), post_only=None,
        user_cancelable=True, average_price=D("4999000"),
        ordered_at=1700000000000, expire_at=1700000009000,
        canceled_at=1700000002000, triggered_at=1700000001000,
        trigger_price=D("4000000"), status="CANCELED_UNFILLED",
    )


def test_cancel_order(exchange, client):
    exchange.succeed(order_data(canceled_at=1700000002000))

    order = client.cancel_order("btc_jpy", 7)

    assert order.canceled_at == 1700000002000
    assert _body(exchange, "/user/spot/cancel_order") == {
        "pair": "btc_jpy", "order_id": 7,
    }


def test_cancel_orders(exchange, client):
    exchange.succeed({"orders": [order_data(), order_data(order_id=8)]})

    orders = client.cancel_orders("btc_jpy", (7, 8))

    assert [order.order_id for order in orders] == [7, 8]
    assert _body(exchange, "/user/spot/cancel_orders") == {
        "pair": "btc_jpy", "order_ids": [7, 8],
    }


def test_fetch_orders(exchange, client):
    exchange.succeed({"orders": [order_data()]})

    assert client.fetch_orders("btc_jpy", [7, 8]) == [ORDER]
    assert _body(exchange, "/user/spot/orders_info") == {
        "pair": "btc_jpy", "order_ids": [7, 8],
    }


@pytest.mark.parametrize("fetch, path, data, expected", [
    (lambda c: c.fetch_assets(),
     "/user/assets", {"assets": [ASSET]},
     [bitbank.Asset(
         asset="btc", free_amount=D("0.5"), onhand_amount=D("0.75"),
         locked_amount=D("0.25"), withdrawing_amount=D("0.05"),
         amount_precision=8, stop_deposit=False, stop_withdrawal=True,
         collateral_ratio=D("0.5"),
     )]),
    (lambda c: c.fetch_order("btc_jpy", 7),
     "/user/spot/order?order_id=7&pair=btc_jpy", order_data(), ORDER),
    (lambda c: c.fetch_active_orders(),
     "/user/spot/active_orders", {"orders": []}, []),
    (lambda c: c.fetch_active_orders(
        "btc_jpy", count=5, from_id=1, end_id=9, since=100, end=200),
     "/user/spot/active_orders"
     "?count=5&end=200&end_id=9&from_id=1&pair=btc_jpy&since=100",
     {"orders": [order_data()]}, [ORDER]),
    (lambda c: c.fetch_trades(),
     "/user/spot/trade_history", {"trades": []}, []),
    (lambda c: c.fetch_trades(
        "btc_jpy", count=3, order_id=7, since=100, end=200, sort="asc"),
     "/user/spot/trade_history"
     "?count=3&end=200&order=asc&order_id=7&pair=btc_jpy&since=100",
     {"trades": [TRADE]},
     [bitbank.Trade(
         trade_id=3, pair="btc_jpy", order_id=7, side="buy",
         position_side=None, order_type="limit", amount=D("0.0060"),
         price=D("4999000"), maker_taker="maker", fee_amount_base=D("0"),
         fee_amount_quote=D("-5.9988"),
         fee_occurred_amount_quote=D("-5.9988"), profit_loss=None,
         interest=None, executed_at=1700000001000,
     )]),
    (lambda c: c.fetch_margin_positions(),
     "/user/margin/positions", MARGIN_POSITIONS,
     bitbank.MarginPositions(
         notice=bitbank.MarginNotice(None, None, None, None),
         payables=bitbank.MarginPayables(D("0")),
         positions=(bitbank.MarginPosition(
             pair="btc_jpy", position_side="long", open_amount=D("0.02"),
             locked_amount=D("0.01"), product=D("100000"),
             average_price=D("5000000"), unrealized_fee_amount=D("100"),
             unrealized_interest_amount=D("40"),
         ),),
         losscut_threshold=bitbank.LosscutThreshold(D("0.5"), D("0.0818")),
     )),
])
def test_read_request(exchange, client, fetch, path, data, expected):
    exchange.succeed(data)

    assert fetch(client) == expected
    assert _only_call(exchange, "GET", API + path).data is None


def test_margin_trade_carries_its_profit_and_interest(exchange, client):
    exchange.succeed({"trades": [TRADE | {
        "position_side": "short", "profit_loss": "-12.5", "interest": "0.4",
    }]})

    (trade,) = client.fetch_trades()

    assert (trade.position_side, trade.profit_loss, trade.interest) == (
        "short", D("-12.5"), D("0.4"),
    )


@pytest.mark.parametrize("call", [
    lambda c: c.fetch_assets(),
    lambda c: c.create_market_order("btc_jpy", "buy", "0.01"),
    lambda c: c.cancel_order("btc_jpy", 7),
    lambda c: c.cancel_orders("btc_jpy", [7]),
    lambda c: c.fetch_order("btc_jpy", 7),
    lambda c: c.fetch_orders("btc_jpy", [7]),
    lambda c: c.fetch_active_orders(),
    lambda c: c.fetch_trades(),
    lambda c: c.fetch_margin_positions(),
])
def test_private_method_without_credentials_sends_nothing(exchange, call):
    market = bitbank.Client(session=exchange)

    with pytest.raises(bitbank.BitbankCredentialsError):
        call(market)

    assert exchange.calls == []


def test_rejected_order_raises_instead_of_returning(exchange, client):
    exchange.reject(60001)

    with pytest.raises(bitbank.BitbankAPIError) as excinfo:
        client.create_market_order("btc_jpy", "buy", "0.01")

    assert excinfo.value.code == 60001
    assert excinfo.value.outcome_unknown is False
    assert len(exchange.calls) == 1  # no automatic retry


def test_order_is_not_resent_after_a_transport_failure(exchange, client):
    exchange.disconnect(requests.Timeout("too slow"))

    with pytest.raises(bitbank.BitbankNetworkError) as excinfo:
        client.create_market_order("btc_jpy", "buy", "0.01")

    assert excinfo.value.outcome_unknown is True
    assert len(exchange.calls) == 1


def test_order_is_not_resent_after_a_system_error(exchange, client):
    exchange.reject(70001)

    with pytest.raises(bitbank.BitbankAPIError) as excinfo:
        client.create_market_order("btc_jpy", "buy", "0.01")

    assert excinfo.value.outcome_unknown is True
    assert len(exchange.calls) == 1


@pytest.mark.parametrize("cancel", [
    lambda c: c.cancel_order("btc_jpy", 7),
    lambda c: c.cancel_orders("btc_jpy", [7, 8]),
])
def test_cancellation_is_not_resent_after_a_failure(exchange, client, cancel):
    exchange.disconnect(requests.ConnectionError("reset"))

    with pytest.raises(bitbank.BitbankNetworkError) as excinfo:
        cancel(client)

    assert excinfo.value.outcome_unknown is True
    assert len(exchange.calls) == 1


def test_unreadable_order_response_is_an_unknown_outcome(exchange, client):
    exchange.succeed({k: v for k, v in order_data().items() if k != "status"})

    with pytest.raises(bitbank.BitbankNetworkError) as excinfo:
        client.create_market_order("btc_jpy", "buy", "0.01")

    assert excinfo.value.outcome_unknown is True
    assert str(excinfo.value) == (
        "POST /user/spot/order: malformed response (HTTP 200): "
        "data.status is missing"
    )
    assert len(exchange.calls) == 1
