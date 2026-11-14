"""Exceptions and the error-code table of the bitbank SDK.

Every request that fails raises a :class:`BitbankError`. Its
``outcome_unknown`` flag tells whether the exchange may have acted on the
request anyway.
"""

__all__ = [
    "BitbankError",
    "BitbankAPIError",
    "BitbankNetworkError",
    "BitbankCredentialsError",
    "ERROR_CODES",
]

from collections.abc import Mapping
from types import MappingProxyType


class BitbankError(Exception):
    """Base class of the errors a failed request raises.

    Attributes:
        outcome_unknown: ``True`` if the exchange may have acted on the
            request although it failed. After such a failure of an order
            or a cancellation, look the order up
            (:meth:`bitbank.Client.fetch_active_orders`,
            :meth:`bitbank.Client.fetch_trades`) before sending the
            request again — a blind retry of an order can place it twice.
            ``False`` means the exchange plainly rejected the request, or
            nothing was sent.
    """

    outcome_unknown: bool


class BitbankAPIError(BitbankError):
    """The exchange answered the request with an error code.

    ``outcome_unknown`` is ``False`` for a plain rejection (e.g. ``60001``
    insufficient funds) and ``True`` for a system error or a timeout
    (``10001``, ``10003``, ``10005``, ``70001``–``70003``, ``70012``) and
    for a code missing from :data:`ERROR_CODES`.

    Attributes:
        code: bitbank error code (e.g. ``60001``), or ``None`` if the
            response carried no integer code.
        request: The failed request (e.g. ``"POST /user/spot/order"``).
    """

    def __init__(self, code: int | None, request: str) -> None:
        detail = ERROR_CODES.get(code, "unknown error (see bitbank errors.md)")
        super().__init__(f"{request}: error {code}: {detail}")
        self.code = code
        self.request = request
        self.outcome_unknown = (
            code not in ERROR_CODES or code in _OUTCOME_UNKNOWN_CODES
        )

    def __reduce__(self) -> tuple:
        # Lets the error cross process boundaries (pickle) intact.
        return type(self), (self.code, self.request)


class BitbankNetworkError(BitbankError):
    """No usable answer: connection error, timeout, or malformed response.

    The request may or may not have reached the exchange, so
    ``outcome_unknown`` is always ``True``.
    """

    outcome_unknown = True


class BitbankCredentialsError(BitbankError):
    """A private method was called on a client without credentials.

    Nothing was sent, so ``outcome_unknown`` is always ``False``.
    """

    outcome_unknown = False


# Descriptions condensed from the official list at
# https://github.com/bitbankinc/bitbank-api-docs/blob/master/errors.md,
# limited to codes that this SDK's requests can return. The omitted ones
# belong to features it does not use, such as withdrawals, deposits,
# lending, login flows, and the ACCESS-TIME-WINDOW method.
ERROR_CODES: Mapping[int, str] = MappingProxyType({
    10000: "URL not found",
    10001: "system error",
    10002: "malformed request",
    10003: "system error",
    10005: "timeout waiting for response",
    10007: "system maintenance",
    10008: "server is busy — retry later",
    10009: "too many requests — retry later with decreased requests",
    20001: "API authorization failed",
    20002: "invalid ACCESS-KEY",
    20003: "ACCESS-KEY not found",
    20004: "ACCESS-NONCE not found",
    20005: "invalid ACCESS-SIGNATURE",
    20039: "invalid ACCESS-NONCE",
    30001: "missing order amount",
    30006: "missing order id",
    30007: "missing order id array",
    30012: "missing order price",
    30013: "missing side",
    30015: "missing order type",
    30101: "missing trigger price",
    40001: "invalid order amount",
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
    40167: "cannot be margin trading with such pair",
    40202: "stop open orders cannot be accepted",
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
    50075: "spot buy orders are not available",
    50076: "spot sell orders are not available",
    50081: "margin sell orders to open positions are not available",
    50082: "margin sell orders to close positions are not available",
    50083: "margin buy orders to open positions are not available",
    50084: "margin buy orders to close positions are not available",
    60001: "insufficient funds",
    60002: "market buy order amount has exceeded the upper limit",
    60003: "order amount has exceeded the limit",
    60004: "order amount has exceeded the lower threshold",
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
    70010: "minimum order amount is temporarily increased",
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
})
"""bitbank error code → human-readable description (read-only)."""

# Codes after which the exchange may still have acted on the request.
_OUTCOME_UNKNOWN_CODES = frozenset({
    10001, 10003, 10005, 70001, 70002, 70003, 70012,
})
