# bitbank-sdk

Python SDK for the [bitbank](https://bitbank.cc) REST API.

Market data (ticker, depth, candles, transactions) and trading
(orders, cancellations, trade history) through one typed client, built
to be the base of a bot that trades real funds:

- **Fail loud.** A returned value is always real data. Every failure
  raises, and no method silently returns a default.
- **No automatic retries.** Whether a failed order should be sent again
  is a trading decision; the SDK never sends a request twice, not even
  to follow a redirect.
- **Unknown outcomes are marked.** The error of a failed request tells
  whether the exchange may have acted on it anyway.
- **No floats.** Prices and amounts are `Decimal` in every result, and a
  `float` passed as a price or an amount is refused.
- **No withdrawal endpoints, by design.** Use an API key that may only
  read and trade; then a bot built on this SDK cannot withdraw funds,
  even if it is compromised.

## Installation

```bash
pip install git+https://github.com/tomoking2004/bitbank-sdk.git
```

Requires Python 3.10 or later. The only runtime dependency is
[`requests`](https://requests.readthedocs.io).

## Quick start

```python
import os

from bitbank import Client

# Public methods need no credentials
market = Client()
ticker = market.fetch_ticker("btc_jpy")
print(ticker.last)                     # Decimal

# Chart data: the most recent 200 one-hour candles (the last one is
# normally still in progress)
candles = market.fetch_recent_candles("btc_jpy", "1hour", count=200)
print(candles[-1].close)

# Private methods need an API key and secret
client = Client(
    os.environ["BITBANK_API_KEY"],
    os.environ["BITBANK_API_SECRET"],
)
for asset in client.fetch_assets():
    print(asset.asset, asset.free_amount)
```

Everything above only reads data. The next call places a real order on
your account:

```python
order = client.create_limit_order(
    "btc_jpy", "buy", amount="0.01", price="5000000",
)
print(order.order_id, order.status)
```

A client holds its own credentials, timeout, and HTTP session, so
clients for several API keys can work side by side in one process.

## Error handling

A returned value is always real data. A request that fails raises one of
these:

| Exception | Meaning | `outcome_unknown` |
|-----------|---------|-------------------|
| `BitbankAPIError` | The exchange answered with an error. `.code` holds the bitbank error code (e.g. `60001` insufficient funds, `10009` too many requests), and the message includes its description from `ERROR_CODES`. | `True` for a system error or a timeout (`10001`, `10003`, `10005`, `70001`–`70003`, `70012`) and for a code missing from `ERROR_CODES`; otherwise `False` |
| `BitbankNetworkError` | Connection error, timeout, or a malformed response. | `True` |
| `BitbankCredentialsError` | A private method was called on a client without credentials. Nothing was sent. | `False` |
| `BitbankError` | Base class of all three. | |

When `outcome_unknown` is true after an order or a cancellation, the
exchange may have carried it out. Look the order up before sending the
request again; a blind retry of an order can buy twice:

```python
from bitbank import BitbankAPIError, BitbankError

try:
    order = client.create_market_order("btc_jpy", "buy", "0.01")
except BitbankError as e:
    if e.outcome_unknown:
        # The order may have been placed! Check fetch_active_orders and
        # fetch_trades before deciding what to do.
        ...
    elif isinstance(e, BitbankAPIError) and e.code == 60001:
        ...  # insufficient funds — reduce the amount
    elif isinstance(e, BitbankAPIError) and e.code in (10009, 70011):
        ...  # too many requests / busy — back off, then send again
    else:
        raise
```

A price or an amount is checked before anything is sent: a `float`
raises `TypeError`, and a value that is not a finite decimal number
raises `ValueError`. The other arguments of an order go to the exchange
as given.

## API

`Client(api_key=None, api_secret=None, *, timeout=10.0, session=None)`

Give `api_key` and `api_secret` together, or neither for a client limited
to the public methods. `timeout` is the number of seconds to wait for
the connection, and again for each piece of the response. `session` is a
`requests.Session` to send through (for example one configured with a
proxy); it must not retry on its own. `close()` closes the session, and
so does leaving a `with` block.

Pairs are strings such as `"btc_jpy"`. Prices and amounts are accepted as
`str`, `Decimal`, or `int`.

Timestamps are Unix time in milliseconds, with two exceptions: the
`since` and `end` of `fetch_active_orders`, and the `occurred_at` and
`due_date_at` of `MarginNotice`. For these the exchange does not say
whether the unit is seconds or milliseconds.

The exchange usually allows each user 10 reads and 6 orders or
cancellations per second. It rejects a new order while 30 are active
(error `60011`).

### Public methods

| Method | Returns |
|--------|---------|
| `fetch_ticker(pair)` | `Ticker` — latest prices |
| `fetch_tickers()` | `list[Ticker]` for all pairs |
| `fetch_tickers_jpy()` | `list[Ticker]` for all JPY pairs |
| `fetch_depth(pair)` | `Depth` — order book, with `asks` and `bids` as tuples of `DepthLevel` |
| `fetch_transactions(pair, date=None)` | `list[Transaction]` — market transactions of a past UTC day (oldest first), or the latest 60 (newest first) |
| `fetch_candles(pair, candle_type, date)` | `list[Candle]` of the period containing `date`; error `10000` if the period holds no data |
| `fetch_recent_candles(pair, candle_type, count=100)` | `list[Candle]` — the most recent `count`, spanning periods with one request per period; the last one is normally still in progress |
| `fetch_circuit_break_info(pair)` | `CircuitBreakInfo` — circuit breaker state |
| `fetch_pairs()` | `list[PairInfo]` — trading rules (digits, minimum and maximum amounts, fees) |
| `fetch_pair_statuses()` | `list[PairStatus]` — load state (`NORMAL`, `BUSY`, ...) and the current minimum amount |

`date` is a `datetime.date` in UTC. Candle types (`CandleType`): `1min`,
`5min`, `15min`, `30min`, `1hour` — one period is a day; `4hour`,
`8hour`, `12hour`, `1day`, `1week`, `1month` — one period is a year.

### Private methods

| Method | Returns |
|--------|---------|
| `fetch_assets()` | `list[Asset]` — balances |
| `create_order(pair, side, order_type, *, amount=None, price=None, trigger_price=None, position_side=None, post_only=None)` | `Order` — any order type |
| `create_limit_order(pair, side, amount, price, *, position_side=None, post_only=None)` | `Order` |
| `create_market_order(pair, side, amount, *, position_side=None)` | `Order` |
| `create_stop_order(pair, side, amount, trigger_price, *, position_side=None)` | `Order` — stop market order |
| `create_stop_limit_order(pair, side, amount, price, trigger_price, *, position_side=None)` | `Order` |
| `create_take_profit_order(pair, side, trigger_price, *, position_side=None)` | `Order` |
| `create_stop_loss_order(pair, side, trigger_price, *, position_side=None)` | `Order` |
| `cancel_order(pair, order_id)` | `Order` — the canceled order |
| `cancel_orders(pair, order_ids)` | `list[Order]` — at most 30 orders at once |
| `fetch_order(pair, order_id)` | `Order` |
| `fetch_orders(pair, order_ids)` | `list[Order]` — orders executed or canceled more than 3 months ago are left out |
| `fetch_active_orders(pair=None, *, count=None, from_id=None, end_id=None, since=None, end=None)` | `list[Order]` — active orders |
| `fetch_trades(pair=None, *, count=None, order_id=None, since=None, end=None, sort=None)` | `list[Trade]` — executions of your orders, at most 1000 |
| `fetch_margin_positions()` | `MarginPositions` — `positions` (tuple of `MarginPosition`), `notice` (`MarginNotice`), `payables` (`MarginPayables`), `losscut_threshold` (`LosscutThreshold`) |

`side` is `"buy"` or `"sell"` (`Side`). `order_type` is one of the
`OrderType` values: `limit`, `market`, `stop`, `stop_limit`,
`take_profit`, `stop_loss`, `losscut`. `position_side` is `"long"` or
`"short"` (`PositionSide`) for a margin order; omit it for a spot order.
`sort` is `"asc"` or `"desc"` (`SortOrder`). An order's `status` is one
of the `OrderStatus` values, such as `UNFILLED` or `FULLY_FILLED`.

### Results

Every result is a frozen dataclass; read its fields as attributes
(`order.remaining_amount`, `candle.close`). Fields the exchange names
keep its names, except that `type` is `order_type` and `sequenceId` is
`sequence_id`. A field the exchange may leave out or send as `null` is
typed `... | None`. A response that does not fit its model raises
`BitbankNetworkError` instead of returning partial data.

### Nonces

The exchange requires the nonces of an API key to increase with every
request. All clients of a process draw them from one sequence, so no two
requests share a nonce. Two rules remain with you:

- Give every running process its own API key, because separate
  processes cannot keep one sequence.
- Send the requests of one key one at a time. Of two requests sent at
  once, the one with the later nonce may arrive first, and the exchange
  may then reject the other (error `20039`).

### Not covered

Deposits, withdrawals, and lending are left out by design. The margin
status (`GET /user/margin/status`) and the private stream
(`GET /user/subscribe`) are not implemented.

## Package layout

| Module | Responsibility |
|--------|----------------|
| `bitbank.client` | `Client` — every endpoint as a method |
| `bitbank.models` | Result dataclasses and the `Literal` aliases of the accepted values |
| `bitbank.errors` | Exceptions and the bitbank error-code table (`ERROR_CODES`) |

Everything is re-exported at the top level, so `from bitbank import ...`
is all you need.

## Development

```bash
pip install -e ".[dev]"
pytest
```

The tests put a fake exchange in place of the HTTP session, so they
never contact the exchange and need no credentials.

## License

[MIT](LICENSE) © 2026 tomoking2004
