"""Package surface: exports, the error-code table, and docs agreement."""

import dataclasses
import inspect
import re
import typing
from pathlib import Path

import pytest

import bitbank
from bitbank import errors, models

ROOT = Path(__file__).parents[1]
# The documentation in each language: the README, then the pages it links to.
DOCS = {
    "en": ("README.md", "docs/errors.md", "docs/api.md"),
    "ja": ("README.ja.md", "docs/ja/errors.md", "docs/ja/api.md"),
}

METHODS = {
    name: member
    for name, member in inspect.getmembers(bitbank.Client, inspect.isfunction)
    if not name.startswith("_")
}
MODELS = [
    getattr(bitbank, name) for name in models.__all__
    if dataclasses.is_dataclass(getattr(bitbank, name))
]


def _signature(name: str, function) -> str:
    """Render *function* the way the docs write a signature."""
    parameters = []
    keyword_only = False
    for parameter in inspect.signature(function).parameters.values():
        if parameter.name == "self":
            continue
        if parameter.kind is parameter.KEYWORD_ONLY and not keyword_only:
            parameters.append("*")
            keyword_only = True
        if parameter.default is parameter.empty:
            parameters.append(parameter.name)
        else:
            parameters.append(f"{parameter.name}={parameter.default!r}")
    return f"{name}({', '.join(parameters)})"


def _read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def _examples(text: str) -> list[str]:
    return re.findall(r"```python\n(.*?)```", text, re.S)


@pytest.fixture(params=DOCS)
def docs(request) -> str:
    """The whole documentation of one language as a single text."""
    return "\n".join(_read(path) for path in DOCS[request.param])


def test_every_export_resolves_and_is_listed_once():
    assert len(set(bitbank.__all__)) == len(bitbank.__all__)
    for name in bitbank.__all__:
        assert hasattr(bitbank, name), name


def test_top_level_reexports_every_module():
    assert set(bitbank.__all__) == {
        "Client", *errors.__all__, *models.__all__,
    }


def test_client_has_the_expected_methods():
    assert sorted(METHODS) == [
        "cancel_order", "cancel_orders", "close",
        "create_limit_order", "create_market_order", "create_order",
        "create_stop_limit_order", "create_stop_loss_order",
        "create_stop_order", "create_take_profit_order",
        "fetch_active_orders", "fetch_assets", "fetch_candles",
        "fetch_circuit_break_info", "fetch_depth", "fetch_margin_positions",
        "fetch_order", "fetch_orders", "fetch_pair_statuses", "fetch_pairs",
        "fetch_recent_candles", "fetch_ticker", "fetch_tickers",
        "fetch_tickers_jpy", "fetch_trades", "fetch_transactions",
    ]


def test_no_withdrawal_deposit_or_lending_is_exposed():
    names = [*bitbank.__all__, *METHODS]
    for banned in ("withdraw", "deposit", "lend"):
        assert not [n for n in names if banned in n.lower()], banned


def test_no_model_field_is_a_float():
    for model in MODELS:
        for name, hint in typing.get_type_hints(model).items():
            assert float not in (hint, *typing.get_args(hint)), (model, name)


@pytest.mark.parametrize("model", MODELS)
def test_models_are_frozen(model):
    assert model.__dataclass_params__.frozen


def test_error_codes_are_five_digit_ints_with_descriptions():
    assert len(bitbank.ERROR_CODES) == 90
    for code, description in bitbank.ERROR_CODES.items():
        assert isinstance(code, int) and 10000 <= code <= 99999, code
        assert isinstance(description, str) and description, code


def test_error_codes_cannot_be_changed():
    with pytest.raises(TypeError):
        bitbank.ERROR_CODES[60001] = "fine"


def test_docs_name_every_public_name(docs):
    for name in [*bitbank.__all__, *METHODS]:
        assert re.search(rf"\b{name}\b", docs), name


def test_docs_name_only_methods_that_exist(docs):
    mentioned = set(re.findall(r"\b(?:fetch|create|cancel)_\w+", docs))
    assert mentioned == set(METHODS) - {"close"}


def test_docs_signatures_match_the_code(docs):
    documented = set(re.findall(
        r"^\| `((?:fetch|create|cancel)_\w+\(.*?\))` \|", docs, re.M,
    ))
    assert documented == {
        _signature(name, method)
        for name, method in METHODS.items() if name != "close"
    }
    assert f"`{_signature('Client', bitbank.Client)}`" in docs


def test_docs_list_every_accepted_value(docs):
    for alias in ("CandleType", "OrderType", "Side", "PositionSide",
                  "SortOrder"):
        for value in typing.get_args(getattr(bitbank, alias)):
            assert re.search(rf"[`\"]{value}[`\"]", docs), (alias, value)


def test_docs_examples_are_valid_python(docs):
    examples = _examples(docs)
    assert len(examples) == 3
    for example in examples:
        compile(example, "docs", "exec")


def test_docs_error_table_matches_the_unknown_outcome_codes(docs):
    row = re.search(r"^\| `BitbankAPIError` \|.*$", docs, re.M).group()
    listed = {int(code) for code in re.findall(r"`(\d{5})`", row)}
    unknown = {
        code for code in bitbank.ERROR_CODES
        if bitbank.BitbankAPIError(code, "x").outcome_unknown
    }
    # The row writes 70001–70003 as a range and cites two plain rejections.
    assert listed | {70002} == unknown | {60001, 10009}


def test_translations_keep_the_examples_of_the_english_pages():
    for english, japanese in zip(DOCS["en"], DOCS["ja"]):
        assert _examples(_read(japanese)) == _examples(_read(english)), japanese


def test_version_is_a_release_number():
    assert bitbank.__version__ == "0.2.0"
