"""Public market-data endpoints — no authentication required.

Every function raises :class:`bitbank.BitbankAPIError` if the exchange
rejects the request and :class:`bitbank.BitbankNetworkError` on transport
failure, so a returned value is always real data.
"""

from datetime import datetime, timedelta, timezone

from bitbank._http import api_get, public_get
from bitbank.errors import BitbankAPIError
from bitbank.types import CandleType, Pair

__all__ = [
    "fetch_ticker",
    "fetch_tickers",
    "fetch_tickers_jpy",
    "fetch_depth",
    "fetch_transactions",
    "fetch_candlestick",
    "fetch_recent_candles",
    "fetch_circuit_break_info",
    "fetch_pairs",
    "fetch_spot_status",
]

# Candle types whose date path segment is YYYYMMDD (one day of data per
# request); the longer intervals use YYYY (one year of data per request).
_DAILY_CANDLE_TYPES = frozenset({"1min", "5min", "15min", "30min", "1hour"})


def fetch_ticker(pair: Pair) -> dict:
    """Fetch the latest ticker for *pair*.

    Returns:
        Dict with keys ``sell``, ``buy``, ``high``, ``low``,
        ``open``, ``last``, ``vol``, and ``timestamp``.
    """
    return public_get(f"/{pair}/ticker")


def fetch_tickers() -> list[dict]:
    """Fetch tickers for all pairs.

    Returns:
        List of ticker dicts (each with a ``pair`` key).
    """
    return public_get("/tickers")


def fetch_tickers_jpy() -> list[dict]:
    """Fetch tickers for all JPY pairs.

    Returns:
        List of ticker dicts (each with a ``pair`` key).
    """
    return public_get("/tickers_jpy")


def fetch_depth(pair: Pair) -> dict:
    """Fetch the order book for *pair*.

    Returns:
        Dict with ``asks`` and ``bids`` lists.
    """
    return public_get(f"/{pair}/depth")


def fetch_transactions(pair: Pair, yyyymmdd: str | None = None) -> list[dict]:
    """Fetch executed trades for *pair*.

    Args:
        pair: Currency pair.
        yyyymmdd: UTC date string (e.g. ``"20260611"``). Omit for the most
            recent transactions.

    Returns:
        List of transaction dicts (``transaction_id``, ``side``, ``price``,
        ``amount``, ``executed_at``).
    """
    endpoint = f"/{pair}/transactions" + (f"/{yyyymmdd}" if yyyymmdd else "")
    return public_get(endpoint)["transactions"]


def fetch_candlestick(
    pair: Pair, candle_type: CandleType, date: str,
) -> list[list]:
    """Fetch OHLCV candles for *pair* over one date period.

    Args:
        pair: Currency pair.
        candle_type: Candle interval (e.g. ``"1hour"``).
        date: ``"YYYYMMDD"`` (UTC) for intervals up to ``1hour``,
            ``"YYYY"`` for ``4hour`` and longer.

    Returns:
        List of ``[open, high, low, close, volume, timestamp]`` entries
        (prices/volume as strings, timestamp in ms). Empty if the period
        holds no data.
    """
    candlestick = public_get(
        f"/{pair}/candlestick/{candle_type}/{date}",
    )["candlestick"]
    return candlestick[0]["ohlcv"] if candlestick else []


def fetch_recent_candles(
    pair: Pair, candle_type: CandleType, limit: int = 100,
) -> list[list]:
    """Fetch the most recent *limit* candles, spanning date boundaries.

    Walks backwards from the current UTC date, concatenating
    :func:`fetch_candlestick` results until *limit* candles are collected.

    Returns:
        Up to *limit* ``[open, high, low, close, volume, timestamp]`` entries
        in chronological order. Fewer if the pair's history is exhausted.

    Raises:
        BitbankAPIError: If no period could be fetched at all
            (e.g. unknown pair).
    """
    daily = candle_type in _DAILY_CANDLE_TYPES
    candles: list[list] = []
    cursor = datetime.now(timezone.utc)
    misses = 0
    last_error: BitbankAPIError | None = None
    while len(candles) < limit and misses < 2:
        date = cursor.strftime("%Y%m%d" if daily else "%Y")
        try:
            ohlcv = fetch_candlestick(pair, candle_type, date)
        except BitbankAPIError as exc:
            ohlcv, last_error = [], exc
        if ohlcv:
            candles = ohlcv + candles
            misses = 0
        else:
            misses += 1
        if daily:
            cursor -= timedelta(days=1)
        else:
            cursor = datetime(cursor.year - 1, 12, 31, tzinfo=timezone.utc)
    if not candles and last_error is not None:
        raise last_error
    return candles[-limit:]


def fetch_circuit_break_info(pair: Pair) -> dict:
    """Fetch circuit breaker status for *pair*.

    Returns:
        Dict with ``mode``, upper/lower trigger prices, and reopen timestamps.
    """
    return public_get(f"/{pair}/circuit_break_info")


def fetch_pairs() -> list[dict]:
    """Fetch definitions for all tradable pairs.

    Includes amount/price digit counts and minimum/maximum order amounts —
    needed to round order sizes correctly.

    Returns:
        List of pair definition dicts.
    """
    return api_get("/spot/pairs")["pairs"]


def fetch_spot_status() -> list[dict]:
    """Fetch trading status for all pairs.

    Returns:
        List of dicts with ``pair``, ``status`` (``NORMAL``, ``BUSY``, ...)
        and ``min_amount``.
    """
    return api_get("/spot/status")["statuses"]
