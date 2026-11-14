"""The bitbank REST API client."""

import datetime
from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal
from types import TracebackType

import requests

from bitbank._transport import Transport
from bitbank.errors import BitbankAPIError
from bitbank.models import (
    Asset,
    Candle,
    CandleType,
    CircuitBreakInfo,
    Depth,
    MarginPositions,
    Order,
    OrderType,
    PairInfo,
    PairStatus,
    PositionSide,
    Side,
    SortOrder,
    Ticker,
    Trade,
    Transaction,
)

# Code the exchange returns for a candle period that holds no data
# (before the pair was listed, in the future, or of an unknown pair).
_NOT_FOUND = 10000

# Candle types the exchange serves one UTC day per request; it serves the
# longer candle types one UTC year per request.
_DAILY_CANDLE_TYPES = frozenset({"1min", "5min", "15min", "30min", "1hour"})


class Client:
    """Client for the bitbank REST API.

    The public methods (market data) work on any client. The private
    methods (account and trading) need *api_key* and *api_secret* and
    raise :class:`bitbank.BitbankCredentialsError` without them.

    A returned value is always real data. A request that fails raises a
    :class:`bitbank.BitbankError`: :class:`bitbank.BitbankAPIError` if the
    exchange answers with an error code, :class:`bitbank.BitbankNetworkError`
    on a connection error, a timeout, or a malformed response. No request
    is ever sent twice: the client neither retries nor follows redirects.
    The error's ``outcome_unknown`` flag tells whether an order or a
    cancellation may have taken effect anyway.

    Prices and amounts are accepted as ``str``, ``Decimal``, or ``int``.
    A ``float`` raises ``TypeError`` and a value that is not a finite
    decimal number raises ``ValueError``, both before anything is sent.
    Timestamps are Unix time in milliseconds, except where a method or a
    model says otherwise.

    The exchange usually allows each user 10 reads and 6 orders or
    cancellations per second and rejects requests beyond that.

    The exchange requires the nonces of an API key to increase with every
    request. All clients of a process draw them from one sequence, so no
    two requests share a nonce. Two rules remain with the caller. Give
    every running process its own API key, because separate processes
    cannot keep one sequence. And send the requests of one key one at a
    time: of two requests sent at once, the one with the later nonce may
    arrive first, and the exchange may then reject the other (error
    ``20039``).

    This SDK deliberately implements no withdrawal endpoint, so an API key
    used with it needs only the permissions to read and to trade.

    Args:
        api_key: API key. Give it together with *api_secret*, or give
            neither for a client limited to the public methods.
        api_secret: API secret.
        timeout: Seconds to wait for the connection, and again for each
            piece of the response, before giving up.
        session: HTTP session to send requests through, for example one
            configured with a proxy. It must not retry on its own. The
            client creates a session by default; either way :meth:`close`
            closes it.
    """

    def __init__(
        self,
        api_key: str | None = None,
        api_secret: str | None = None,
        *,
        timeout: float = 10.0,
        session: requests.Session | None = None,
    ) -> None:
        if (api_key is None) != (api_secret is None):
            raise ValueError("give both api_key and api_secret, or neither")
        credentials = None if api_key is None else (api_key, api_secret)
        if session is None:
            session = requests.Session()
        self._transport = Transport(credentials, timeout, session)

    def close(self) -> None:
        """Close the HTTP session and its connections."""
        self._transport.close()

    def __enter__(self) -> "Client":
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        self.close()

    # --- Public: market data ---

    def fetch_ticker(self, pair: str) -> Ticker:
        """Fetch the latest ticker of *pair* (e.g. ``"btc_jpy"``)."""
        reply = self._transport.get_public(f"/{pair}/ticker")
        return reply.decode(Ticker, pair=pair)

    def fetch_tickers(self) -> list[Ticker]:
        """Fetch the latest tickers of all pairs."""
        return self._transport.get_public("/tickers").decode(list[Ticker])

    def fetch_tickers_jpy(self) -> list[Ticker]:
        """Fetch the latest tickers of all JPY pairs."""
        reply = self._transport.get_public("/tickers_jpy")
        return reply.decode(list[Ticker])

    def fetch_depth(self, pair: str) -> Depth:
        """Fetch the order book of *pair*."""
        return self._transport.get_public(f"/{pair}/depth").decode(Depth)

    def fetch_transactions(
        self, pair: str, date: datetime.date | None = None,
    ) -> list[Transaction]:
        """Fetch the transactions executed on the market of *pair*.

        Args:
            pair: Currency pair.
            date: UTC day whose transactions to fetch. Omit for the latest
                60 transactions.

        Returns:
            The transactions of *date* oldest first, or the latest 60
            newest first.

        Raises:
            BitbankAPIError: With code ``10000`` if the exchange serves no
                transactions for *date*, as for the current UTC day.
        """
        path = f"/{pair}/transactions"
        if date is not None:
            path += f"/{date:%Y%m%d}"
        reply = self._transport.get_public(path)
        return reply.decode(list[Transaction], "transactions")

    def fetch_candles(
        self, pair: str, candle_type: CandleType, date: datetime.date,
    ) -> list[Candle]:
        """Fetch the candles of *pair* for the period containing *date*.

        Args:
            pair: Currency pair.
            candle_type: Candle type (e.g. ``"1hour"``).
            date: Any UTC day of the period. The period is that day for
                candle types up to ``1hour`` and its whole year for
                ``4hour`` and longer.

        Returns:
            The candles in chronological order, at least one.

        Raises:
            BitbankAPIError: With code ``10000`` if the period holds no
                data (it lies before the pair's listing or in the future)
                or the pair does not exist.
        """
        period = f"{date:%Y%m%d}" if _is_daily(candle_type) else f"{date:%Y}"
        reply = self._transport.get_public(
            f"/{pair}/candlestick/{candle_type}/{period}",
        )
        series = reply.decode(list[_CandleSeries], "candlestick")
        if not series or not series[0].ohlcv:
            # The exchange reports a period without data as an error.
            raise reply.malformed("data.candlestick holds no candles")
        return list(series[0].ohlcv)

    def fetch_recent_candles(
        self, pair: str, candle_type: CandleType, count: int = 100,
    ) -> list[Candle]:
        """Fetch the most recent *count* candles, spanning periods.

        Walks backwards from the current UTC date with one
        :meth:`fetch_candles` request per period, joining the results
        until *count* candles are collected or two consecutive periods
        hold no data.

        A period that fails for any reason other than holding no data
        raises at once instead of being skipped.

        Args:
            pair: Currency pair.
            candle_type: Candle type (e.g. ``"1hour"``).
            count: Number of candles to return, at least 1.

        Returns:
            Up to *count* candles in chronological order, at least one;
            fewer than *count* if the pair's history is exhausted. The
            last one is the latest candle of the pair, which is normally
            still in progress.

        Raises:
            BitbankAPIError: With code ``10000`` if no period held data
                (e.g. the pair does not exist).
            ValueError: If *count* is less than 1.
        """
        if count < 1:
            raise ValueError(f"count must be at least 1, not {count}")
        daily = _is_daily(candle_type)
        candles: list[Candle] = []
        cursor = _utc_today()
        misses = 0
        while len(candles) < count and misses < 2:
            try:
                period = self.fetch_candles(pair, candle_type, cursor)
                candles = period + candles
                misses = 0
            except BitbankAPIError as exc:
                if exc.code != _NOT_FOUND:
                    raise
                not_found = exc
                misses += 1
            if daily:
                cursor -= datetime.timedelta(days=1)
            else:
                cursor = datetime.date(cursor.year - 1, 12, 31)
        if not candles:
            raise not_found
        return candles[-count:]

    def fetch_circuit_break_info(self, pair: str) -> CircuitBreakInfo:
        """Fetch the circuit breaker state of *pair*."""
        reply = self._transport.get_public(f"/{pair}/circuit_break_info")
        return reply.decode(CircuitBreakInfo)

    def fetch_pairs(self) -> list[PairInfo]:
        """Fetch the trading rules of all pairs.

        They hold the digits and the minimum and maximum amounts needed to
        build a valid order.
        """
        reply = self._transport.get_unsigned("/spot/pairs")
        return reply.decode(list[PairInfo], "pairs")

    def fetch_pair_statuses(self) -> list[PairStatus]:
        """Fetch the load state of all pairs."""
        reply = self._transport.get_unsigned("/spot/status")
        return reply.decode(list[PairStatus], "statuses")

    # --- Private: account and trading ---

    def fetch_assets(self) -> list[Asset]:
        """Fetch the balance of every asset."""
        reply = self._transport.get_signed("/user/assets")
        return reply.decode(list[Asset], "assets")

    def create_order(
        self,
        pair: str,
        side: Side,
        order_type: OrderType,
        *,
        amount: str | Decimal | int | None = None,
        price: str | Decimal | int | None = None,
        trigger_price: str | Decimal | int | None = None,
        position_side: PositionSide | None = None,
        post_only: bool | None = None,
    ) -> Order:
        """Place a new order.

        If this raises an error whose ``outcome_unknown`` is true, the
        order may have been placed — check :meth:`fetch_active_orders` and
        :meth:`fetch_trades` before sending it again, or it may be placed
        twice.

        While the pair is not in continuous trading (see
        :meth:`fetch_circuit_break_info`), the exchange rejects market
        orders with error ``70020`` and ignores *post_only*. It allows at
        most 30 active orders at a time (error ``60011``).

        Args:
            pair: Currency pair (e.g. ``"btc_jpy"``).
            side: ``"buy"`` or ``"sell"``.
            order_type: Order type (see :data:`bitbank.OrderType`).
            amount: Order amount. Required except for ``take_profit`` and
                ``stop_loss``.
            price: Limit price. Required for ``limit`` and ``stop_limit``.
            trigger_price: Trigger price. Required for ``stop``,
                ``stop_limit``, ``take_profit``, and ``stop_loss``.
            position_side: ``"long"`` or ``"short"`` for a margin order.
                Omit for a spot order.
            post_only: Whether the order must rest in the book as a maker
                (``limit`` orders only; the exchange defaults to
                ``False``).

        Returns:
            The order as placed.

        Raises:
            TypeError: If a price or an amount is a ``float``.
            ValueError: If a price or an amount is not a finite decimal
                number.
        """
        reply = self._transport.post_signed(
            "/user/spot/order",
            pair=pair,
            side=side,
            type=order_type,
            amount=_decimal_string("amount", amount),
            price=_decimal_string("price", price),
            trigger_price=_decimal_string("trigger_price", trigger_price),
            position_side=position_side,
            post_only=post_only,
        )
        return reply.decode(Order)

    def create_limit_order(
        self,
        pair: str,
        side: Side,
        amount: str | Decimal | int,
        price: str | Decimal | int,
        *,
        position_side: PositionSide | None = None,
        post_only: bool | None = None,
    ) -> Order:
        """Place a limit order; see :meth:`create_order`."""
        return self.create_order(
            pair, side, "limit", amount=amount, price=price,
            position_side=position_side, post_only=post_only,
        )

    def create_market_order(
        self,
        pair: str,
        side: Side,
        amount: str | Decimal | int,
        *,
        position_side: PositionSide | None = None,
    ) -> Order:
        """Place a market order; see :meth:`create_order`."""
        return self.create_order(
            pair, side, "market", amount=amount,
            position_side=position_side,
        )

    def create_stop_order(
        self,
        pair: str,
        side: Side,
        amount: str | Decimal | int,
        trigger_price: str | Decimal | int,
        *,
        position_side: PositionSide | None = None,
    ) -> Order:
        """Place a stop market order; see :meth:`create_order`."""
        return self.create_order(
            pair, side, "stop", amount=amount, trigger_price=trigger_price,
            position_side=position_side,
        )

    def create_stop_limit_order(
        self,
        pair: str,
        side: Side,
        amount: str | Decimal | int,
        price: str | Decimal | int,
        trigger_price: str | Decimal | int,
        *,
        position_side: PositionSide | None = None,
    ) -> Order:
        """Place a stop limit order; see :meth:`create_order`."""
        return self.create_order(
            pair, side, "stop_limit", amount=amount, price=price,
            trigger_price=trigger_price, position_side=position_side,
        )

    def create_take_profit_order(
        self,
        pair: str,
        side: Side,
        trigger_price: str | Decimal | int,
        *,
        position_side: PositionSide | None = None,
    ) -> Order:
        """Place a take-profit order; see :meth:`create_order`.

        *side* must close the position (error ``60019`` otherwise).
        """
        return self.create_order(
            pair, side, "take_profit", trigger_price=trigger_price,
            position_side=position_side,
        )

    def create_stop_loss_order(
        self,
        pair: str,
        side: Side,
        trigger_price: str | Decimal | int,
        *,
        position_side: PositionSide | None = None,
    ) -> Order:
        """Place a stop-loss order; see :meth:`create_order`.

        *side* must close the position (error ``60019`` otherwise).
        """
        return self.create_order(
            pair, side, "stop_loss", trigger_price=trigger_price,
            position_side=position_side,
        )

    def cancel_order(self, pair: str, order_id: int) -> Order:
        """Cancel an active order.

        Returns:
            The canceled order.
        """
        reply = self._transport.post_signed(
            "/user/spot/cancel_order", pair=pair, order_id=order_id,
        )
        return reply.decode(Order)

    def cancel_orders(
        self, pair: str, order_ids: Sequence[int],
    ) -> list[Order]:
        """Cancel several active orders of *pair* at once.

        Args:
            pair: Currency pair of all the orders.
            order_ids: At most 30 order IDs.

        Returns:
            The canceled orders.
        """
        reply = self._transport.post_signed(
            "/user/spot/cancel_orders", pair=pair, order_ids=list(order_ids),
        )
        return reply.decode(list[Order], "orders")

    def fetch_order(self, pair: str, order_id: int) -> Order:
        """Fetch one order by ID.

        An order executed or canceled more than 3 months ago is reported
        as not found (error ``50009``).
        """
        reply = self._transport.get_signed(
            "/user/spot/order", pair=pair, order_id=order_id,
        )
        return reply.decode(Order)

    def fetch_orders(
        self, pair: str, order_ids: Sequence[int],
    ) -> list[Order]:
        """Fetch several orders of *pair* by ID.

        Returns:
            The orders found. An order executed or canceled more than 3
            months ago is left out without an error, so the result can be
            shorter than *order_ids*.
        """
        reply = self._transport.post_signed(
            "/user/spot/orders_info", pair=pair, order_ids=list(order_ids),
        )
        return reply.decode(list[Order], "orders")

    def fetch_active_orders(
        self,
        pair: str | None = None,
        *,
        count: int | None = None,
        from_id: int | None = None,
        end_id: int | None = None,
        since: int | None = None,
        end: int | None = None,
    ) -> list[Order]:
        """Fetch the active orders.

        Args:
            pair: Currency pair. Omit for all pairs. Required when
                *from_id* or *end_id* is given.
            count: Maximum number of orders to return.
            from_id: First order ID to return.
            end_id: Last order ID to return.
            since: Start of the time range, as a Unix timestamp. The
                exchange does not say whether the unit is seconds or
                milliseconds.
            end: End of the time range, in the same unit as *since*.
        """
        reply = self._transport.get_signed(
            "/user/spot/active_orders",
            pair=pair, count=count, from_id=from_id, end_id=end_id,
            since=since, end=end,
        )
        return reply.decode(list[Order], "orders")

    def fetch_trades(
        self,
        pair: str | None = None,
        *,
        count: int | None = None,
        order_id: int | None = None,
        since: int | None = None,
        end: int | None = None,
        sort: SortOrder | None = None,
    ) -> list[Trade]:
        """Fetch the executions of the user's orders.

        Args:
            pair: Currency pair. Omit for all pairs. Required when
                *order_id* is given.
            count: Maximum number of trades to return, at most 1000.
            order_id: Order whose trades to return.
            since: Start of the time range (Unix time in milliseconds).
            end: End of the time range (Unix time in milliseconds).
            sort: ``"asc"`` for oldest first or ``"desc"`` for newest
                first (the exchange's default).
        """
        reply = self._transport.get_signed(
            "/user/spot/trade_history",
            pair=pair, count=count, order_id=order_id,
            since=since, end=end, order=sort,
        )
        return reply.decode(list[Trade], "trades")

    def fetch_margin_positions(self) -> MarginPositions:
        """Fetch the margin positions and what is owed on them."""
        reply = self._transport.get_signed("/user/margin/positions")
        return reply.decode(MarginPositions)


@dataclass(frozen=True, slots=True)
class _CandleSeries:
    """One series of a candle response."""

    ohlcv: tuple[Candle, ...]


def _is_daily(candle_type: CandleType) -> bool:
    return candle_type in _DAILY_CANDLE_TYPES


def _utc_today() -> datetime.date:
    return datetime.datetime.now(datetime.timezone.utc).date()


def _decimal_string(
    name: str, value: str | Decimal | int | None,
) -> str | None:
    """Render a price or an amount exactly as the exchange expects it."""
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (str, Decimal, int)):
        raise TypeError(
            f"{name} must be str, Decimal, or int, "
            f"not {type(value).__name__}",
        )
    try:
        number = Decimal(value)
    except ArithmeticError:
        raise ValueError(
            f"{name} is not a decimal number: {value!r}",
        ) from None
    if not number.is_finite():
        raise ValueError(f"{name} is not a finite number: {value!r}")
    # Plain notation: str() would render small values as "1E-8".
    return format(number, "f")
