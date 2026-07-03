"""Private account and trading endpoints — API key and secret required.

Every function raises :class:`bitbank.BitbankAPIError` if the exchange
rejects the request (the exception's ``code`` tells why — e.g. ``60001``
insufficient funds, ``70009`` market orders restricted) and
:class:`bitbank.BitbankNetworkError` on transport failure, so a returned
value is always real data.

This SDK deliberately implements no withdrawal endpoints; an API key used
with it only needs the "info" and "trade" permissions.
"""

from typing import Literal

from bitbank._http import private_get, private_post
from bitbank.types import OrderType, Pair, PositionSide, Side

__all__ = [
    "fetch_assets",
    "create_order",
    "create_limit_order",
    "create_market_order",
    "create_stop_order",
    "create_stop_limit_order",
    "create_take_profit_order",
    "create_stop_loss_order",
    "cancel_order",
    "cancel_orders",
    "fetch_order",
    "fetch_orders_info",
    "fetch_active_orders",
    "fetch_trade_history",
    "fetch_margin_positions",
]


def fetch_assets(api_key: str, api_secret: str) -> list[dict]:
    """Fetch current asset balances.

    Returns:
        List of asset dicts (``asset``, ``free_amount``, ``locked_amount``,
        ``onhand_amount``, ...).
    """
    return private_get(api_key, api_secret, "/user/assets")["assets"]


def create_order(
    api_key: str,
    api_secret: str,
    pair: Pair,
    side: Side,
    type_: OrderType,
    amount: str | None = None,
    price: str | None = None,
    position_side: PositionSide | None = None,
    post_only: bool | None = None,
    trigger_price: str | None = None,
) -> dict:
    """Place a new order.

    If this raises :class:`bitbank.BitbankNetworkError`, the order may still
    have reached the exchange — check :func:`fetch_active_orders` before
    retrying, or the retry may place the order twice.

    Args:
        pair: Currency pair (e.g. ``"btc_jpy"``).
        side: ``"buy"`` or ``"sell"``.
        type_: Order type — ``"limit"``, ``"market"``, ``"stop"``,
            ``"stop_limit"``, ``"take_profit"``, or ``"stop_loss"``.
        amount: Order quantity. Required except for
            ``take_profit``/``stop_loss``.
        price: Limit price. Required for ``limit`` and ``stop_limit``.
        position_side: ``"long"`` or ``"short"`` (margin trading only).
        post_only: Maker-only flag (``limit`` orders only).
        trigger_price: Trigger price for stop orders.

    Returns:
        Order data dict (``order_id``, ``status``, ...).
    """
    body = {k: v for k, v in {
        "pair": pair, "side": side, "type": type_,
        "amount": amount, "price": price,
        "position_side": position_side,
        "post_only": post_only,
        "trigger_price": trigger_price,
    }.items() if v is not None}
    return private_post(api_key, api_secret, "/user/spot/order", body)


def create_limit_order(
    api_key: str, api_secret: str, pair: Pair,
    side: Side, amount: str, price: str, post_only: bool | None = None,
) -> dict:
    """Place a limit order."""
    return create_order(api_key, api_secret, pair, side, "limit",
                        amount=amount, price=price, post_only=post_only)


def create_market_order(
    api_key: str, api_secret: str, pair: Pair, side: Side, amount: str,
) -> dict:
    """Place a market order."""
    return create_order(api_key, api_secret, pair, side, "market",
                        amount=amount)


def create_stop_order(
    api_key: str, api_secret: str, pair: Pair,
    side: Side, amount: str, trigger_price: str,
) -> dict:
    """Place a stop market order."""
    return create_order(api_key, api_secret, pair, side, "stop",
                        amount=amount, trigger_price=trigger_price)


def create_stop_limit_order(
    api_key: str, api_secret: str, pair: Pair,
    side: Side, amount: str, price: str, trigger_price: str,
) -> dict:
    """Place a stop limit order."""
    return create_order(api_key, api_secret, pair, side, "stop_limit",
                        amount=amount, price=price,
                        trigger_price=trigger_price)


def create_take_profit_order(
    api_key: str, api_secret: str, pair: Pair, side: Side, trigger_price: str,
) -> dict:
    """Place a take-profit order (margin positions)."""
    return create_order(api_key, api_secret, pair, side, "take_profit",
                        trigger_price=trigger_price)


def create_stop_loss_order(
    api_key: str, api_secret: str, pair: Pair, side: Side, trigger_price: str,
) -> dict:
    """Place a stop-loss order (margin positions)."""
    return create_order(api_key, api_secret, pair, side, "stop_loss",
                        trigger_price=trigger_price)


def cancel_order(
    api_key: str, api_secret: str, pair: Pair, order_id: int,
) -> dict:
    """Cancel an open order.

    Returns:
        Cancelled order data.
    """
    return private_post(api_key, api_secret, "/user/spot/cancel_order",
                        {"pair": pair, "order_id": order_id})


def cancel_orders(
    api_key: str, api_secret: str, pair: Pair, order_ids: list[int],
) -> list[dict]:
    """Cancel multiple open orders at once.

    Returns:
        List of cancelled order dicts.
    """
    return private_post(api_key, api_secret, "/user/spot/cancel_orders",
                        {"pair": pair, "order_ids": order_ids})["orders"]


def fetch_order(
    api_key: str, api_secret: str, pair: Pair, order_id: int,
) -> dict:
    """Fetch a single order by ID.

    Returns:
        Order dict (``status``, ``executed_amount``, ``average_price``, ...).
    """
    return private_get(api_key, api_secret, "/user/spot/order",
                       {"pair": pair, "order_id": order_id})


def fetch_orders_info(
    api_key: str, api_secret: str, pair: Pair, order_ids: list[int],
) -> list[dict]:
    """Fetch multiple orders by ID.

    Returns:
        List of order dicts.
    """
    return private_post(api_key, api_secret, "/user/spot/orders_info",
                        {"pair": pair, "order_ids": order_ids})["orders"]


def fetch_active_orders(
    api_key: str,
    api_secret: str,
    pair: Pair | None = None,
    count: int | None = None,
    from_id: int | None = None,
    end_id: int | None = None,
    since: int | None = None,
    end: int | None = None,
) -> list[dict]:
    """Fetch open orders.

    Args:
        pair: Filter by currency pair. Omit to return all pairs.
        count: Maximum number of orders to return.
        from_id: Return orders with ID >= this value.
        end_id: Return orders with ID <= this value.
        since: Return orders placed at or after this Unix timestamp (ms).
        end: Return orders placed at or before this Unix timestamp (ms).

    Returns:
        List of order dicts.
    """
    params = {k: v for k, v in {
        "pair": pair, "count": count, "from_id": from_id,
        "end_id": end_id, "since": since, "end": end,
    }.items() if v is not None}
    return private_get(
        api_key, api_secret, "/user/spot/active_orders", params,
    )["orders"]


def fetch_trade_history(
    api_key: str,
    api_secret: str,
    pair: Pair | None = None,
    count: int | None = None,
    order_id: int | None = None,
    since: int | None = None,
    end: int | None = None,
    order: Literal["asc", "desc"] | None = None,
) -> list[dict]:
    """Fetch the user's executed trades.

    Args:
        pair: Filter by currency pair. Omit to return all pairs.
        count: Maximum number of trades to return.
        order_id: Filter by order ID.
        since: Return trades executed at or after this Unix timestamp (ms).
        end: Return trades executed at or before this Unix timestamp (ms).
        order: Sort order by trade ID (``"asc"`` or ``"desc"``).

    Returns:
        List of trade dicts (``price``, ``amount``, ``fee_amount_quote``,
        ``executed_at``, ...).
    """
    params = {k: v for k, v in {
        "pair": pair, "count": count, "order_id": order_id,
        "since": since, "end": end, "order": order,
    }.items() if v is not None}
    return private_get(
        api_key, api_secret, "/user/spot/trade_history", params,
    )["trades"]


def fetch_margin_positions(api_key: str, api_secret: str) -> dict:
    """Fetch open margin positions.

    Returns:
        Dict with ``positions``, ``payables``, ``losscut_threshold``, and
        ``notice``.
    """
    return private_get(api_key, api_secret, "/user/margin/positions")
