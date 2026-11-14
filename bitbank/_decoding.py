"""Strict conversion of decoded JSON into the SDK's models (internal)."""

import dataclasses
import types
import typing
from decimal import Decimal, InvalidOperation
from functools import lru_cache
from typing import Any

_NONE = type(None)


class MalformedData(ValueError):
    """A JSON value does not have the shape its model declares."""


def decode(tp: Any, value: Any, where: str = "data") -> Any:
    """Convert JSON *value* into an instance of the type *tp*.

    *tp* is a model (a dataclass), ``Decimal``, ``int``, ``bool``, ``str``,
    ``dict``, a ``Literal``, ``list[X]``, ``tuple[X, ...]``, or
    ``X | None``. A ``Literal`` only requires a string, so that a value
    the exchange adds later passes through unchanged.

    Raises:
        MalformedData: If *value* does not fit *tp*; the message names the
            offending place, starting from *where*.
    """
    origin = typing.get_origin(tp)
    if origin in (typing.Union, types.UnionType):
        if value is None:
            return None
        (tp,) = (arg for arg in typing.get_args(tp) if arg is not _NONE)
        return decode(tp, value, where)
    if origin is list or origin is tuple:
        item = typing.get_args(tp)[0]
        items = _expect(list, value, where)
        return origin(
            decode(item, v, f"{where}[{i}]") for i, v in enumerate(items)
        )
    if origin is typing.Literal:
        return _expect(str, value, where)
    if dataclasses.is_dataclass(tp):
        return _decode_model(tp, value, where)
    if tp is Decimal:
        return _decode_decimal(value, where)
    if tp is int:
        return _decode_int(value, where)
    return _expect(tp, value, where)


def _decode_model(model: Any, value: Any, where: str) -> Any:
    # The exchange sends a record either as an object or, for compact
    # records such as candles, as an array in field order.
    hints = _hints(model)
    kwargs = {}
    for index, field in enumerate(dataclasses.fields(model)):
        tp = hints[field.name]
        if isinstance(value, dict):
            key = field.metadata.get("key", field.name)
            place = f"{where}.{key}"
            present = key in value
            item = value.get(key)
        elif isinstance(value, list):
            place = f"{where}[{index}]"
            present = index < len(value)
            item = value[index] if present else None
        else:
            raise _mismatch(where, "an object or an array", value)
        if not present and _NONE not in typing.get_args(tp):
            raise MalformedData(f"{place} is missing")
        kwargs[field.name] = decode(tp, item, place)
    return model(**kwargs)


@lru_cache(maxsize=None)
def _hints(model: Any) -> dict[str, Any]:
    return typing.get_type_hints(model)


def _decode_decimal(value: Any, where: str) -> Decimal:
    # Never through float: the exchange sends decimal strings, and the
    # transport parses a JSON number with a fraction or an exponent as
    # Decimal.
    if isinstance(value, Decimal):
        number = value
    elif isinstance(value, str) or _is_int(value):
        try:
            number = Decimal(value)
        except InvalidOperation:
            raise _mismatch(where, "a decimal number", value) from None
    else:
        raise _mismatch(where, "a decimal number", value)
    if not number.is_finite():
        raise _mismatch(where, "a finite number", value)
    return number


def _decode_int(value: Any, where: str) -> int:
    # The exchange sends some integers (e.g. sequenceId) as digit strings.
    if _is_int(value):
        return value
    if isinstance(value, str) and value.isascii() and value.isdigit():
        return int(value)
    raise _mismatch(where, "an integer", value)


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _expect(tp: type, value: Any, where: str) -> Any:
    if not isinstance(value, tp):
        raise _mismatch(where, tp.__name__, value)
    return value


def _mismatch(where: str, expected: str, value: Any) -> MalformedData:
    return MalformedData(
        f"{where}: expected {expected}, got {type(value).__name__}",
    )
