# エラー処理

[English](../errors.md) | 日本語

返ってきた値は、いつも本物のデータです。失敗したリクエストは、次のどれかの
例外になります。

| 例外 | 意味 | `outcome_unknown` |
|------|------|-------------------|
| `BitbankAPIError` | 取引所がエラーを返した。`.code` に bitbank のエラーコード（例：`60001` 残高不足、`10009` リクエスト過多）が入り、メッセージには `ERROR_CODES` にあるその説明が含まれる。 | システムエラーとタイムアウト（`10001`、`10003`、`10005`、`70001`〜`70003`、`70012`）、および `ERROR_CODES` に無いコードでは `True`。それ以外は `False` |
| `BitbankNetworkError` | 接続エラー、タイムアウト、または形式の不正なレスポンス。 | `True` |
| `BitbankCredentialsError` | 認証情報の無いクライアントで、プライベートメソッドを呼んだ。何も送っていない。 | `False` |
| `BitbankError` | 上の三つの基底クラス。 | |

## 結果が分からないとき

注文やキャンセルのあとで `outcome_unknown` が真なら、取引所はその注文や
キャンセルを実行しているかもしれません。送り直す前に、その注文を調べてください。
確かめずに注文を送り直すと、二重に買うことがあります。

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

## 引数の検査

価格と数量は、何かを送る前に検査します。`float` は `TypeError` に、
有限の十進数でない値は `ValueError` になります。注文のそのほかの引数は、
渡されたまま取引所へ送ります。
