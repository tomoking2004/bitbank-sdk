# API リファレンス

[English](../api.md) | 日本語

## Client

`Client(api_key=None, api_secret=None, *, timeout=10.0, session=None)`

`api_key` と `api_secret` は、両方とも渡すか、どちらも渡さないかにします。
渡さなければ、パブリックメソッドだけを使えるクライアントになります。
`timeout` は、接続を待つ秒数であり、レスポンスの各部分を待つ秒数でも
あります。`session` は、送信に使う `requests.Session` です（たとえば
プロキシを設定したもの）。再送を自動で行わないセッションを渡してください。
`close()` はセッションを閉じます。`with` ブロックを抜けても閉じます。

通貨ペアは `"btc_jpy"` のような文字列です。価格と数量は `str`、
`Decimal`、`int` で受け取ります。

タイムスタンプは、ミリ秒の Unix 時間です。例外は二つで、
`fetch_active_orders` の `since` と `end`、および `MarginNotice` の
`occurred_at` と `due_date_at` です。これらの単位が秒かミリ秒かを、
取引所は示していません。

取引所はふつう、利用者ごとに 1 秒あたり 10 回の参照と、6 回の注文または
キャンセルを許します。有効な注文が 30 件あるあいだは、新しい注文を
拒否します（エラー `60011`）。

## パブリックメソッド

| メソッド | 戻り値 |
|----------|--------|
| `fetch_ticker(pair)` | `Ticker` — 最新の価格 |
| `fetch_tickers()` | 全ペアの `list[Ticker]` |
| `fetch_tickers_jpy()` | 全 JPY ペアの `list[Ticker]` |
| `fetch_depth(pair)` | `Depth` — 板。`asks` と `bids` は `DepthLevel` のタプル |
| `fetch_transactions(pair, date=None)` | `list[Transaction]` — 過去の UTC の一日の市場の約定（古い順）、または最新の 60 件（新しい順） |
| `fetch_candles(pair, candle_type, date)` | `date` を含む期間の `list[Candle]`。その期間にデータが無ければエラー `10000` |
| `fetch_recent_candles(pair, candle_type, count=100)` | `list[Candle]` — 最新の `count` 本。期間をまたぐときは、期間ごとに 1 回リクエストする。最後の 1 本は、ふつうまだ確定していない |
| `fetch_circuit_break_info(pair)` | `CircuitBreakInfo` — サーキットブレーカーの状態 |
| `fetch_pairs()` | `list[PairInfo]` — 取引のルール（桁数、最小・最大の数量、手数料） |
| `fetch_pair_statuses()` | `list[PairStatus]` — 負荷の状態（`NORMAL`、`BUSY` など）と、現在の最小数量 |

`date` は UTC の `datetime.date` です。ローソク足の種類（`CandleType`）は、
`1min`、`5min`、`15min`、`30min`、`1hour` では一期間が一日、`4hour`、
`8hour`、`12hour`、`1day`、`1week`、`1month` では一期間が一年です。

## プライベートメソッド

| メソッド | 戻り値 |
|----------|--------|
| `fetch_assets()` | `list[Asset]` — 残高 |
| `create_order(pair, side, order_type, *, amount=None, price=None, trigger_price=None, position_side=None, post_only=None)` | `Order` — 任意の注文タイプ |
| `create_limit_order(pair, side, amount, price, *, position_side=None, post_only=None)` | `Order` |
| `create_market_order(pair, side, amount, *, position_side=None)` | `Order` |
| `create_stop_order(pair, side, amount, trigger_price, *, position_side=None)` | `Order` — 逆指値の成行注文 |
| `create_stop_limit_order(pair, side, amount, price, trigger_price, *, position_side=None)` | `Order` |
| `create_take_profit_order(pair, side, trigger_price, *, position_side=None)` | `Order` |
| `create_stop_loss_order(pair, side, trigger_price, *, position_side=None)` | `Order` |
| `cancel_order(pair, order_id)` | `Order` — キャンセルした注文 |
| `cancel_orders(pair, order_ids)` | `list[Order]` — 一度に 30 件まで |
| `fetch_order(pair, order_id)` | `Order` |
| `fetch_orders(pair, order_ids)` | `list[Order]` — 約定またはキャンセルから 3 か月を過ぎた注文は含まれない |
| `fetch_active_orders(pair=None, *, count=None, from_id=None, end_id=None, since=None, end=None)` | `list[Order]` — 有効な注文 |
| `fetch_trades(pair=None, *, count=None, order_id=None, since=None, end=None, sort=None)` | `list[Trade]` — 自分の注文の約定。1000 件まで |
| `fetch_margin_positions()` | `MarginPositions` — `positions`（`MarginPosition` のタプル）、`notice`（`MarginNotice`）、`payables`（`MarginPayables`）、`losscut_threshold`（`LosscutThreshold`） |

`side` は `"buy"` か `"sell"` です（`Side`）。`order_type` は `OrderType`
の値のどれかで、`limit`、`market`、`stop`、`stop_limit`、`take_profit`、
`stop_loss`、`losscut` があります。`position_side` は、信用取引の注文では
`"long"` か `"short"`（`PositionSide`）を渡し、現物の注文では省きます。
`sort` は `"asc"` か `"desc"` です（`SortOrder`）。注文の `status` は、
`UNFILLED` や `FULLY_FILLED` など、`OrderStatus` の値のどれかです。

## 結果

結果はすべて、凍結された（frozen）dataclass です。フィールドは属性として
読みます（`order.remaining_amount`、`candle.close`）。取引所が名前を
付けているフィールドは、その名前のままです。ただし `type` は
`order_type`、`sequenceId` は `sequence_id` になります。取引所が省いたり
`null` で送ったりすることのあるフィールドは、型が `... | None` です。
モデルに合わないレスポンスは、欠けたデータを返さずに
`BitbankNetworkError` になります。

## nonce

取引所は、一つの API キーの nonce がリクエストのたびに増えることを
求めます。一つのプロセスの中のクライアントは、すべて同じ一つの列から
nonce を取るので、二つのリクエストが同じ nonce を持つことはありません。
残る二つの決まりは、使う側で守ってください。

- 動かすプロセスごとに、別の API キーを使う。別々のプロセスは、
  一つの列を共有できないためです。
- 一つのキーのリクエストは、一つずつ送る。同時に二つ送ると、nonce の
  大きいほうが先に届くことがあり、取引所がもう一方を拒否することが
  あります（エラー `20039`）。

## 対応していない範囲

入金、出金、貸出は、あえて対象から外しています。信用取引のステータス
（`GET /user/margin/status`）とプライベートストリーム
（`GET /user/subscribe`）は実装していません。

## パッケージ構成

| モジュール | 役割 |
|------------|------|
| `bitbank.client` | `Client` — すべてのエンドポイントをメソッドとして持つ |
| `bitbank.models` | 結果の dataclass と、受け取る値の `Literal` の別名 |
| `bitbank.errors` | 例外と、bitbank のエラーコード表（`ERROR_CODES`） |

すべてトップレベルから再エクスポートしているので、
`from bitbank import ...` だけで足ります。
