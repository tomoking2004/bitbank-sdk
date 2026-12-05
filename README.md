# bitbank-sdk

English | [日本語](README.ja.md)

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

## Documentation

- [Error handling](docs/errors.md) — the exceptions, and what to do when
  the outcome of a request is unknown
- [API reference](docs/api.md) — the client, every method, the result
  types, nonces, and what is not covered

Read the error handling page before placing orders: after a failed
order whose error has `outcome_unknown` set, the exchange may have
placed it anyway, and a blind retry can buy twice.

## Development

```bash
pip install -e ".[dev]"
pytest
```

The tests put a fake exchange in place of the HTTP session, so they
never contact the exchange and need no credentials.

## License

[MIT](LICENSE) © 2026 tomoking2004
