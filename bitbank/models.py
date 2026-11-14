"""Values the bitbank SDK accepts and returns.

Every model is a frozen dataclass built from an exchange response.
Prices, amounts, and rates are :class:`~decimal.Decimal` — never
``float``. Timestamps are ``int`` Unix time in milliseconds, except
those of :class:`MarginNotice`. Fields typed ``... | None`` are ``None``
when the exchange sends ``null`` or leaves them out. Fields of the
response that are not listed here are dropped.

The ``Literal`` aliases list the values documented by the exchange. A
value it introduces later arrives unchanged, so compare against the
values you handle instead of assuming the list is closed.
"""

__all__ = [
    "Side",
    "PositionSide",
    "OrderType",
    "OrderStatus",
    "CandleType",
    "SortOrder",
    "Ticker",
    "DepthLevel",
    "Depth",
    "Transaction",
    "Candle",
    "CircuitBreakInfo",
    "PairInfo",
    "PairStatus",
    "Asset",
    "Order",
    "Trade",
    "MarginPosition",
    "MarginNotice",
    "MarginPayables",
    "LosscutThreshold",
    "MarginPositions",
]

from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any, Literal, TypeAlias

Side: TypeAlias = Literal["buy", "sell"]
"""Order side."""

PositionSide: TypeAlias = Literal["long", "short"]
"""Margin position side."""

OrderType: TypeAlias = Literal[
    "limit", "market", "stop", "stop_limit", "take_profit", "stop_loss",
    "losscut",
]
"""Order type."""

OrderStatus: TypeAlias = Literal[
    "INACTIVE", "UNFILLED", "PARTIALLY_FILLED", "FULLY_FILLED",
    "CANCELED_UNFILLED", "CANCELED_PARTIALLY_FILLED", "REJECTED",
]
"""Order status."""

CandleType: TypeAlias = Literal[
    "1min", "5min", "15min", "30min", "1hour",
    "4hour", "8hour", "12hour", "1day", "1week", "1month",
]
"""Candle type: the length of one candle."""

SortOrder: TypeAlias = Literal["asc", "desc"]
"""Sort direction of a listing."""


def _key(name: str) -> Any:
    """Declare a field the exchange sends under a different *name*."""
    return field(metadata={"key": name})


@dataclass(frozen=True, slots=True)
class Ticker:
    """Latest prices of one pair.

    Outside continuous trading (see :class:`CircuitBreakInfo`), ``sell``
    may be at or below ``buy``.
    """

    pair: str
    sell: Decimal | None
    """Lowest price of the sell orders; ``None`` if there is none."""
    buy: Decimal | None
    """Highest price of the buy orders; ``None`` if there is none."""
    high: Decimal
    """Highest price in the last 24 hours."""
    low: Decimal
    """Lowest price in the last 24 hours."""
    open: Decimal
    """Price 24 hours ago."""
    last: Decimal
    """Latest executed price."""
    vol: Decimal
    """Trading volume in the last 24 hours."""
    timestamp: int


@dataclass(frozen=True, slots=True)
class DepthLevel:
    """One price level of the order book."""

    price: Decimal
    amount: Decimal


@dataclass(frozen=True, slots=True)
class Depth:
    """Order book of one pair, at most 200 levels a side from the best.

    Outside continuous trading (see :class:`CircuitBreakInfo`), once the
    exchange has an estimated price, the levels surround that price
    instead, and ``asks`` and ``bids`` may cross.
    """

    asks: tuple[DepthLevel, ...]
    bids: tuple[DepthLevel, ...]
    asks_over: Decimal
    """Amount of the asks above the highest listed ask."""
    bids_under: Decimal
    """Amount of the bids below the lowest listed bid."""
    asks_under: Decimal
    """Amount of the asks below the lowest listed ask."""
    bids_over: Decimal
    """Amount of the bids above the highest listed bid."""
    ask_market: Decimal
    """Amount of the market sell orders."""
    bid_market: Decimal
    """Amount of the market buy orders."""
    timestamp: int
    sequence_id: int = _key("sequenceId")
    """Increases with every update, not always by one."""


@dataclass(frozen=True, slots=True)
class Transaction:
    """One transaction executed on the market."""

    transaction_id: int
    side: Side
    """The taker's side."""
    price: Decimal
    amount: Decimal
    executed_at: int


@dataclass(frozen=True, slots=True)
class Candle:
    """One OHLCV candle."""

    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    volume: Decimal
    timestamp: int
    """Start of the candle."""


@dataclass(frozen=True, slots=True)
class CircuitBreakInfo:
    """Circuit breaker state of one pair."""

    mode: str
    """``NONE`` (continuous trading), ``CIRCUIT_BREAK``,
    ``FULL_RANGE_CIRCUIT_BREAK``, ``RESUMPTION``, or ``LISTING``.
    """
    estimated_itayose_price: Decimal | None
    estimated_itayose_amount: Decimal | None
    itayose_upper_price: Decimal | None
    itayose_lower_price: Decimal | None
    upper_trigger_price: Decimal | None
    """``None`` unless ``mode`` is ``NONE``."""
    lower_trigger_price: Decimal | None
    """``None`` unless ``mode`` is ``NONE``."""
    fee_type: str
    """``NORMAL``, ``SELL_MAKER``, ``BUY_MAKER``, or ``DYNAMIC``."""
    reopen_timestamp: int | None
    timestamp: int


@dataclass(frozen=True, slots=True)
class PairInfo:
    """Trading rules of one pair.

    Round the price of an order to ``price_digits`` and its amount to
    ``amount_digits``. Keep the amount between ``unit_amount`` and the
    maximum for the order type. While the exchange is busy the minimum is
    :attr:`PairStatus.min_amount` instead.

    All ``margin_*`` fields are ``None`` for a pair without margin
    trading. The ``margin_next_*`` fields can be ``None`` for a pair with
    margin trading as well.
    """

    name: str
    """Pair identifier (e.g. ``"btc_jpy"``)."""
    base_asset: str
    quote_asset: str
    maker_fee_rate_base: Decimal
    taker_fee_rate_base: Decimal
    maker_fee_rate_quote: Decimal
    taker_fee_rate_quote: Decimal
    margin_open_maker_fee_rate_quote: Decimal | None
    margin_open_taker_fee_rate_quote: Decimal | None
    margin_close_maker_fee_rate_quote: Decimal | None
    margin_close_taker_fee_rate_quote: Decimal | None
    margin_long_interest: Decimal | None
    """Interest on a long position per day."""
    margin_short_interest: Decimal | None
    """Interest on a short position per day."""
    margin_current_individual_ratio: Decimal | None
    margin_current_individual_until: int | None
    margin_current_company_ratio: Decimal | None
    margin_current_company_until: int | None
    margin_next_individual_ratio: Decimal | None
    margin_next_individual_until: int | None
    margin_next_company_ratio: Decimal | None
    margin_next_company_until: int | None
    unit_amount: Decimal
    """Minimum order amount."""
    limit_max_amount: Decimal
    """Maximum amount of a limit order."""
    market_max_amount: Decimal
    """Maximum amount of a market order."""
    market_allowance_rate: Decimal
    price_digits: int
    """Decimal places of a price."""
    amount_digits: int
    """Decimal places of an amount."""
    is_enabled: bool
    stop_order: bool
    """Orders are suspended."""
    stop_order_and_cancel: bool
    """Orders and cancellations are suspended."""
    stop_market_order: bool
    stop_stop_order: bool
    stop_stop_limit_order: bool
    stop_margin_long_order: bool
    """Opening long positions is suspended."""
    stop_margin_short_order: bool
    """Opening short positions is suspended."""
    stop_buy_order: bool
    stop_sell_order: bool


@dataclass(frozen=True, slots=True)
class PairStatus:
    """Load state of one pair."""

    pair: str
    status: str
    """``NORMAL``, ``BUSY``, ``VERY_BUSY``, or ``HALT``."""
    min_amount: Decimal
    """Minimum order amount right now; it rises as the exchange gets
    busier.
    """


@dataclass(frozen=True, slots=True)
class Asset:
    """Balance of one asset.

    The withdrawal fee and network details of the response are not
    modeled.
    """

    asset: str
    """Asset identifier (e.g. ``"jpy"``, ``"btc"``)."""
    free_amount: Decimal
    onhand_amount: Decimal
    locked_amount: Decimal
    withdrawing_amount: Decimal
    """Part of ``locked_amount`` that is being withdrawn."""
    amount_precision: int
    stop_deposit: bool
    stop_withdrawal: bool
    collateral_ratio: Decimal | None


@dataclass(frozen=True, slots=True)
class Order:
    """State of one order."""

    order_id: int
    pair: str
    side: Side
    position_side: PositionSide | None
    """Set for margin orders only."""
    order_type: OrderType = _key("type")
    start_amount: Decimal | None
    """Amount when the order was placed."""
    remaining_amount: Decimal | None
    """Amount not yet executed."""
    executed_amount: Decimal
    price: Decimal | None
    """Limit price (``limit`` and ``stop_limit`` orders only)."""
    post_only: bool | None
    """Set for ``limit`` orders only."""
    user_cancelable: bool
    average_price: Decimal
    """Average executed price."""
    ordered_at: int
    expire_at: int | None
    canceled_at: int | None
    triggered_at: int | None
    trigger_price: Decimal | None
    """Set for ``stop``, ``stop_limit``, ``take_profit``, and
    ``stop_loss`` orders only.
    """
    status: OrderStatus


@dataclass(frozen=True, slots=True)
class Trade:
    """One execution of the user's order."""

    trade_id: int
    pair: str
    order_id: int
    side: Side
    position_side: PositionSide | None
    """Set for margin trades only."""
    order_type: OrderType = _key("type")
    amount: Decimal
    price: Decimal
    maker_taker: str
    """``maker`` or ``taker``."""
    fee_amount_base: Decimal
    fee_amount_quote: Decimal
    fee_occurred_amount_quote: Decimal | None
    """Quote-asset fee collected later; equals ``fee_amount_quote`` for
    spot trades.
    """
    profit_loss: Decimal | None
    """Realized profit and loss (margin trades only)."""
    interest: Decimal | None
    """Interest paid (margin trades only)."""
    executed_at: int


@dataclass(frozen=True, slots=True)
class MarginPosition:
    """One open margin position."""

    pair: str
    position_side: PositionSide
    open_amount: Decimal
    locked_amount: Decimal
    """Amount reserved by the active orders that close this position."""
    product: Decimal
    """Value of the position in the quote asset."""
    average_price: Decimal
    """Average executed price (``product`` / ``open_amount``)."""
    unrealized_fee_amount: Decimal
    unrealized_interest_amount: Decimal


@dataclass(frozen=True, slots=True)
class MarginNotice:
    """Margin call, debt, or settlement notice.

    Every field is ``None`` while there is no notice. For the two
    timestamps the exchange does not say whether the unit is seconds or
    milliseconds.
    """

    what: str | None
    """``margin_call``, ``debt``, or ``settled``."""
    occurred_at: int | None
    amount: Decimal | None
    """Amount in JPY; ``None`` when ``what`` is ``settled``."""
    due_date_at: int | None
    """Due date; ``None`` when ``what`` is ``settled``."""


@dataclass(frozen=True, slots=True)
class MarginPayables:
    """Amount payable to the exchange."""

    amount: Decimal


@dataclass(frozen=True, slots=True)
class LosscutThreshold:
    """Thresholds of forced liquidation (losscut)."""

    individual: Decimal
    company: Decimal


@dataclass(frozen=True, slots=True)
class MarginPositions:
    """The user's margin account: positions and what is owed on them."""

    notice: MarginNotice
    payables: MarginPayables
    positions: tuple[MarginPosition, ...]
    losscut_threshold: LosscutThreshold
