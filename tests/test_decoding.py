"""Decoding: JSON values become models strictly, or not at all."""

from dataclasses import dataclass, field
from decimal import Decimal
from typing import Literal

import pytest

from bitbank._decoding import MalformedData, decode


@dataclass(frozen=True)
class Level:
    price: Decimal
    amount: Decimal


@dataclass(frozen=True)
class Book:
    levels: tuple[Level, ...]
    sequence_id: int = field(metadata={"key": "sequenceId"})
    note: str | None
    side: Literal["buy", "sell"]
    halted: bool


BOOK = {
    "levels": [["100", "0.5"], {"price": "101", "amount": "2"}],
    "sequenceId": "35309841010",
    "note": None,
    "side": "buy",
    "halted": False,
}


def test_model_is_built_from_objects_and_arrays():
    assert decode(Book, BOOK) == Book(
        levels=(
            Level(Decimal("100"), Decimal("0.5")),
            Level(Decimal("101"), Decimal("2")),
        ),
        sequence_id=35309841010,
        note=None,
        side="buy",
        halted=False,
    )


def test_fields_the_model_does_not_declare_are_dropped():
    assert decode(Book, BOOK | {"added_later": 1}) == decode(Book, BOOK)


def test_missing_nullable_field_is_none():
    data = {k: v for k, v in BOOK.items() if k != "note"}

    assert decode(Book, data).note is None


@pytest.mark.parametrize("key, where", [
    ("levels", "data.levels"),
    ("sequenceId", "data.sequenceId"),
    ("side", "data.side"),
    ("halted", "data.halted"),
])
def test_missing_required_field_is_malformed(key, where):
    data = {k: v for k, v in BOOK.items() if k != key}

    with pytest.raises(MalformedData, match=f"^{where} is missing$"):
        decode(Book, data)


def test_array_shorter_than_the_model_is_malformed():
    with pytest.raises(MalformedData, match=r"^data\[1\] is missing$"):
        decode(Level, ["100"])


def test_literal_passes_a_value_added_later_unchanged():
    assert decode(Book, BOOK | {"side": "auction"}).side == "auction"


@pytest.mark.parametrize("value, expected", [
    ("0.00010000", Decimal("0.00010000")),
    ("-12.5", Decimal("-12.5")),
    (5000000, Decimal("5000000")),
    (Decimal("0.1"), Decimal("0.1")),
])
def test_decimal_keeps_every_digit(value, expected):
    decoded = decode(Decimal, value)

    assert decoded == expected
    assert str(decoded) == str(expected)


@pytest.mark.parametrize("tp, value, message", [
    (Decimal, 0.1, "data: expected a decimal number, got float"),
    (Decimal, "abc", "data: expected a decimal number, got str"),
    (Decimal, "", "data: expected a decimal number, got str"),
    (Decimal, True, "data: expected a decimal number, got bool"),
    (Decimal, None, "data: expected a decimal number, got NoneType"),
    (Decimal, "NaN", "data: expected a finite number, got str"),
    (Decimal, "Infinity", "data: expected a finite number, got str"),
    (int, 1.0, "data: expected an integer, got float"),
    (int, "1.5", "data: expected an integer, got str"),
    (int, "-1", "data: expected an integer, got str"),
    (int, True, "data: expected an integer, got bool"),
    (bool, 1, "data: expected bool, got int"),
    (str, 1, "data: expected str, got int"),
    (Literal["buy", "sell"], 1, "data: expected str, got int"),
    (list[str], {"a": 1}, "data: expected list, got dict"),
    (list[str], ["a", 2], "data[1]: expected str, got int"),
    (tuple[int, ...], "12", "data: expected list, got str"),
    (Level, "100", "data: expected an object or an array, got str"),
    (Level, {"price": "1", "amount": None},
     "data.amount: expected a decimal number, got NoneType"),
    (Book, BOOK | {"levels": [["1", "x"]]},
     "data.levels[0][1]: expected a decimal number, got str"),
])
def test_wrong_shape_is_malformed(tp, value, message):
    with pytest.raises(MalformedData) as excinfo:
        decode(tp, value)

    assert str(excinfo.value) == message


def test_optional_value_is_decoded_when_present():
    assert decode(Decimal | None, "1.5") == Decimal("1.5")
    assert decode(Decimal | None, None) is None
    assert decode(Literal["a"] | None, None) is None


def test_list_and_tuple_keep_their_kind():
    assert decode(list[int], [1, "2"]) == [1, 2]
    assert decode(tuple[int, ...], [1, "2"]) == (1, 2)
