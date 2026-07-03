"""Shared type aliases for the bitbank SDK."""

from typing import Literal, TypeAlias

__all__ = ["Pair", "Side", "OrderType", "PositionSide", "CandleType"]

Pair: TypeAlias = str
"""Currency pair identifier (e.g. ``"btc_jpy"``)."""

Side: TypeAlias = Literal["buy", "sell"]
"""Order side."""

OrderType: TypeAlias = Literal[
    "limit", "market", "stop", "stop_limit", "take_profit", "stop_loss",
]
"""Order type."""

PositionSide: TypeAlias = Literal["long", "short"]
"""Margin position side."""

CandleType: TypeAlias = Literal[
    "1min", "5min", "15min", "30min", "1hour",
    "4hour", "8hour", "12hour", "1day", "1week", "1month",
]
"""Candlestick interval."""
