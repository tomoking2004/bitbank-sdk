# bitbank-sdk

[English](README.md) | 日本語

[bitbank](https://bitbank.cc) の REST API のための Python SDK です。

マーケットデータ（ティッカー、板、ローソク足、市場の約定）と取引
（注文、キャンセル、自分の約定履歴）を、型の付いた一つのクライアントで扱えます。
実際の資金を動かすボットの土台になるように作っています。

- **失敗は必ず例外になる。** 返ってきた値は、いつも本物のデータです。
  失敗はすべて例外になり、既定値を黙って返すメソッドはありません。
- **自動で再送しない。** 失敗した注文を送り直すかどうかは、取引の判断です。
  SDK は同じリクエストを二度送りません。リダイレクトも追いません。
- **結果が分からないときは、そう伝える。** 失敗したリクエストのエラーから、
  取引所がそれでも処理したかもしれないかどうかが分かります。
- **float を使わない。** 結果の価格と数量はすべて `Decimal` で、
  価格や数量に `float` を渡すと拒否します。
- **出金のエンドポイントは、あえて持たない。** 参照と取引だけを許可した
  API キーを使ってください。そうすれば、この SDK の上に作ったボットは、
  たとえ乗っ取られても出金できません。

## インストール

```bash
pip install git+https://github.com/tomoking2004/bitbank-sdk.git
```

Python 3.10 以降が必要です。実行時の依存は
[`requests`](https://requests.readthedocs.io) だけです。

## クイックスタート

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

ここまでは、データを読むだけです。次の呼び出しは、あなたの口座で
実際に注文を出します。

```python
order = client.create_limit_order(
    "btc_jpy", "buy", amount="0.01", price="5000000",
)
print(order.order_id, order.status)
```

クライアントは、認証情報・タイムアウト・HTTP セッションをそれぞれ自分で
持ちます。そのため、複数の API キーのクライアントを一つのプロセスで
並べて使えます。

## ドキュメント

- [エラー処理](docs/ja/errors.md) — 例外の種類と、リクエストの結果が
  分からないときの対処
- [API リファレンス](docs/ja/api.md) — クライアント、すべてのメソッド、
  結果の型、nonce、対応していない範囲

注文を出す前に、エラー処理のページを読んでください。注文が失敗し、その
エラーの `outcome_unknown` が真のとき、取引所は注文を受け付けているかも
しれません。確かめずに送り直すと、二重に買うことがあります。

## 開発

```bash
pip install -e ".[dev]"
pytest
```

テストは、HTTP セッションを偽の取引所に差し替えて走ります。取引所には
接続せず、認証情報も要りません。

## ライセンス

[MIT](LICENSE) © 2026 tomoking2004
