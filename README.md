# 競合・価格定期モニタリング / Competitor & Price Monitor

前回／今回のスナップショットJSONを比べ、値上げ・値下げ・新規掲載・掲載消滅・在庫切れ・レビュー数変化を検知して、Markdownレポートを生成するデモです。Python標準ライブラリのみ、オフライン実行、APIキー不要。

> サンプルデータはすべて架空です（商品・価格・店舗とも実在しません）。
> All sample data is fictional. No real products, prices, or shops.

## 実行方法 / Usage

```bash
cd competitor-monitor
python3 main.py --before sample/before.json --after sample/after.json --out output/report.md
python3 main.py --threshold 5   # 価格変動アラート閾値を5%に変更（既定10%）
python3 -m unittest discover -s tests -v
```

引数を省略すると `sample/before.json` / `sample/after.json` → `output/report.md` で実行します。

## 入力 / Input

```json
{
  "captured_at": "2026-12-28 09:00 JST",
  "items": [
    {"id": "SKU-001", "name": "商品名", "price": 8980, "currency": "JPY",
     "in_stock": true, "reviews": 124, "rating": 4.3}
  ]
}
```

- `id` が突き合わせキーです（省略時は `name` を使用）。
- `in_stock` の代わりに `stock`（数量）でも可。0なら在庫切れとして扱います。
- トップレベルが配列だけの形式 `[{...}, {...}]` にも対応します。

## 出力 / Output

`output/report.md` に、サマリー／アラート／値上げ／値下げ／新規掲載／掲載消滅／在庫切れ／在庫復活／レビュー数変化の各セクションを出力します。アラート条件は「価格変動が閾値以上」「在庫切れ」「掲載消滅」です。実例は `output/report.md` を参照してください。

## URL取得について / Optional URL fetch

デフォルトは完全オフラインです。`fetch_snapshot.py` は任意の追加機能で、自分が管理している、またはアクセスを許可されたJSONエンドポイントからスナップショットを取得するだけの分離モジュールです。第三者サイトのスクレイピングは含みません。利用する場合は対象サイトの利用規約とrobots.txtを必ず確認してください。

## カスタマイズ範囲 / Customization

納品時に調整できる範囲の例：

- 入力形式の変更（CSV、Googleスプレッドシート、既存システムのエクスポート等）
- 監視項目の追加（送料込み価格、ランキング、クーポン、評価点の変化など）
- アラート条件・閾値の調整、通知先の追加（メール／Slack／LINE等への送信は別途設計）
- レポート形式の変更（HTML、CSV、表計算向け）
- 定期実行の設定（cron等）とスナップショットの履歴保存

## English summary

Offline Python (stdlib only) demo that diffs two competitor/price snapshot JSON files and renders a Markdown report: price increases/decreases, new and removed listings, stock-outs, restocks, and review-count changes, with a configurable alert threshold. Run `python3 main.py` to generate `output/report.md` from the fictional samples, and `python3 -m unittest discover -s tests -v` to run the tests. URL fetching is an optional, separate module (`fetch_snapshot.py`) for endpoints you own or are permitted to access; it is never used by default.
