# Error handling

English | [日本語](ja/errors.md)

A returned value is always real data. A request that fails raises one of
these:

| Exception | Meaning | `outcome_unknown` |
|-----------|---------|-------------------|
| `BitbankAPIError` | The exchange answered with an error. `.code` holds the bitbank error code (e.g. `60001` insufficient funds, `10009` too many requests), and the message includes its description from `ERROR_CODES`. | `True` for a system error or a timeout (`10001`, `10003`, `10005`, `70001`–`70003`, `70012`) and for a code missing from `ERROR_CODES`; otherwise `False` |
| `BitbankNetworkError` | Connection error, timeout, or a malformed response. | `True` |
| `BitbankCredentialsError` | A private method was called on a client without credentials. Nothing was sent. | `False` |
| `BitbankError` | Base class of all three. | |

## Unknown outcomes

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

## Argument checks

A price or an amount is checked before anything is sent: a `float`
raises `TypeError`, and a value that is not a finite decimal number
raises `ValueError`. The other arguments of an order go to the exchange
as given.
