"""Exceptions and error-code reference for the bitbank SDK."""

__all__ = [
    "BitbankError",
    "BitbankAPIError",
    "BitbankNetworkError",
    "ERROR_CODES",
]


class BitbankError(Exception):
    """Base class for every error raised by this SDK."""


class BitbankAPIError(BitbankError):
    """The exchange received the request but rejected it.

    Attributes:
        code: bitbank error code (e.g. ``60001``), or ``None`` if the
            response carried no code.
        endpoint: Label of the failed request
            (e.g. ``"POST /user/spot/order"``).
    """

    def __init__(self, code: int | None, endpoint: str) -> None:
        unknown = "unknown error (see bitbank errors.md)"
        detail = unknown if code is None else ERROR_CODES.get(code, unknown)
        super().__init__(f"{endpoint}: error {code}: {detail}")
        self.code = code
        self.endpoint = endpoint


class BitbankNetworkError(BitbankError):
    """Transport failure: connection error, timeout, or non-JSON response.

    The request may or may not have reached the exchange. If an order
    request fails with this error, check active orders before retrying —
    a blind retry can place the order twice.
    """


# Official descriptions from
# https://github.com/bitbankinc/bitbank-api-docs/blob/master/errors.md,
# limited to codes that this SDK's endpoints can return (withdrawal, lending,
# and login-flow codes are omitted, as are the corresponding endpoints).
ERROR_CODES: dict[int, str] = {
    10000: "URL not found",
    10001: "system error",
    10002: "malformed request",
    10003: "system error",
    10005: "timeout waiting for response",
    10007: "system maintenance",
    10008: "server is busy — retry later",
    10009: "too many requests — retry later with decreased requests",
    20001: "authentication failed",
    20002: "invalid ACCESS-KEY",
    20003: "ACCESS-KEY not found",
    20004: "ACCESS-NONCE not found",
    20005: "invalid ACCESS-SIGNATURE",
    20039: "invalid ACCESS-NONCE",
    30001: "missing order quantity",
    30006: "missing order id",
    30007: "missing order id array",
    30012: "missing order price",
    30013: "missing side",
    30015: "missing order type",
    30101: "missing trigger price",
    40001: "invalid order quantity",
    40006: "invalid count",
    40007: "invalid end param",
    40008: "invalid end_id",
    40009: "invalid from_id",
    40013: "invalid order id",
    40014: "invalid order id array",
    40015: "too many orders are specified",
    40020: "invalid order price",
    40021: "invalid order side",
    40024: "invalid order type",
    40112: "invalid trigger price",
    40113: "invalid post_only",
    40114: "post_only cannot be specified with such order type",
    40164: "invalid position side",
    40165: "cannot be margin trading with such pair",
    40200: "stop open orders cannot be accepted",
    50003: "account is restricted",
    50004: "account is provisional",
    50005: "account is blocked",
    50006: "account is blocked",
    50008: "identity verification is not finished",
    50009: "order not found",
    50010: "order cannot be canceled",
    50011: "API not found",
    50026: "order has already been canceled",
    50027: "order has already been executed",
    50058: "margin trading review has not been completed",
    50059: "temporarily restricting new margin orders — retry after a while",
    50060: "temporarily restricting new margin orders — retry after a while",
    50061: "exceeds available balance for open order",
    50062: "exceeds total margin position",
    50072: "buy orders cannot be used in spot transactions",
    50073: "sell orders cannot be used in spot transactions",
    50078: "open orders cannot be used in margin trading",
    50079: "close orders cannot be used in margin trading",
    50080: "open orders cannot be used in margin trading",
    50081: "close orders cannot be used in margin trading",
    60001: "insufficient amount",
    60002: "market buy order quantity has exceeded the upper limit",
    60003: "order quantity has exceeded the limit",
    60004: "order quantity has exceeded the lower threshold",
    60005: "order price has exceeded the upper limit",
    60006: "order price has exceeded the lower limit",
    60011: "too many simultaneous orders (limit: 30)",
    60016: "trigger price has exceeded the upper limit",
    60018: "trigger price that triggers immediately cannot be specified",
    60019: "take-profit/stop-loss side must be in the close direction",
    70001: "system error",
    70002: "system error",
    70003: "system error",
    70004: "orders are restricted during suspension of transactions",
    70005: "buy orders are temporarily restricted",
    70006: "sell orders are temporarily restricted",
    70009: "market orders are temporarily restricted — use a limit order",
    70010: "minimum order quantity is temporarily increased",
    70011: "system is busy — try again",
    70012: "system error",
    70013: "orders and cancels are temporarily restricted",
    70017: "orders on this pair are suspended",
    70018: "orders and cancels on this pair are suspended",
    70019: "order cancel request is in process",
    70020: "market orders are temporarily restricted",
    70021: "limit order price is over the threshold",
    70022: "stop limit orders are temporarily restricted",
    70023: "stop orders are temporarily restricted",
    70024: "long open orders are temporarily restricted",
    70025: "short open orders are temporarily restricted",
    70026: "orders are temporarily restricted",
}
"""bitbank error code → human-readable description."""
