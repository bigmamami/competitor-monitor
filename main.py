#!/usr/bin/env python3
"""Competitor / price snapshot diff monitor (offline by default).

Reads two snapshot JSON files (previous / current) and writes a Markdown
diff report: price up/down, new items, removed items, stock-outs and
review-count changes, with an alert threshold on price-change percent.

Standard library only. No network access in the default path.
Optional URL fetching lives in fetch_snapshot.py and is never invoked
by this module.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def load_snapshot(path: str | Path) -> dict:
    """Load a snapshot. Accepts {"captured_at": ..., "items": [...]}
    or a bare list of items. Returns {"captured_at": str, "items": {id: item}}."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if isinstance(data, list):
        captured_at, items = "", data
    else:
        captured_at = str(data.get("captured_at", ""))
        items = data.get("items", [])
    by_id: dict[str, dict] = {}
    for item in items:
        item_id = str(item.get("id") or item.get("name", "")).strip()
        if not item_id:
            continue
        by_id[item_id] = {
            "id": item_id,
            "name": str(item.get("name", item_id)),
            "price": _to_float(item.get("price")),
            "currency": str(item.get("currency", "")),
            "in_stock": _to_bool(item.get("in_stock", item.get("stock"))),
            "reviews": _to_int(item.get("reviews")),
            "rating": _to_float(item.get("rating")),
        }
    return {"captured_at": captured_at, "items": by_id}


def _to_float(value) -> float | None:
    try:
        return float(value) if value is not None else None
    except (TypeError, ValueError):
        return None


def _to_int(value) -> int | None:
    try:
        return int(value) if value is not None else None
    except (TypeError, ValueError):
        return None


def _to_bool(value) -> bool | None:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value > 0
    if isinstance(value, str):
        low = value.strip().lower()
        if low in {"true", "yes", "in_stock", "available", "在庫あり"}:
            return True
        if low in {"false", "no", "out_of_stock", "sold_out", "在庫なし", "0"}:
            return False
    return None


def diff_snapshots(before: dict, after: dict, threshold_pct: float = 10.0) -> dict:
    """Compute the diff. Pure function, no I/O."""
    b, a = before["items"], after["items"]
    result = {
        "new": [a[i] for i in sorted(a.keys() - b.keys())],
        "removed": [b[i] for i in sorted(b.keys() - a.keys())],
        "price_up": [],
        "price_down": [],
        "stock_out": [],
        "restocked": [],
        "review_changes": [],
        "alerts": [],
        "unchanged": 0,
    }
    for item_id in sorted(a.keys() & b.keys()):
        old, new = b[item_id], a[item_id]
        changed = False
        if old["price"] is not None and new["price"] is not None and old["price"] != new["price"]:
            changed = True
            pct = (new["price"] - old["price"]) / old["price"] * 100 if old["price"] else 0.0
            entry = {**new, "old_price": old["price"], "pct": round(pct, 1)}
            (result["price_up"] if pct > 0 else result["price_down"]).append(entry)
            if abs(pct) >= threshold_pct:
                result["alerts"].append(
                    f"価格変動 {pct:+.1f}%: {new['name']} "
                    f"({old['price']:,.0f} → {new['price']:,.0f} {new['currency']})"
                )
        if old["in_stock"] is True and new["in_stock"] is False:
            changed = True
            result["stock_out"].append(new)
            result["alerts"].append(f"在庫切れ: {new['name']}")
        elif old["in_stock"] is False and new["in_stock"] is True:
            changed = True
            result["restocked"].append(new)
        if old["reviews"] is not None and new["reviews"] is not None and old["reviews"] != new["reviews"]:
            changed = True
            result["review_changes"].append(
                {**new, "old_reviews": old["reviews"], "delta": new["reviews"] - old["reviews"]}
            )
        if not changed:
            result["unchanged"] += 1
    for item in result["removed"]:
        result["alerts"].append(f"掲載消滅: {item['name']}")
    return result


def _fmt_price(item: dict, price: float | None = None) -> str:
    value = item["price"] if price is None else price
    if value is None:
        return "-"
    return f"{value:,.0f} {item['currency']}".strip()


def render_report(before: dict, after: dict, diff: dict, threshold_pct: float) -> str:
    lines = [
        "# 競合・価格モニタリングレポート / Competitor Monitor Report",
        "",
        f"- 前回スナップショット: {before['captured_at'] or '(日時なし)'}（{len(before['items'])}件）",
        f"- 今回スナップショット: {after['captured_at'] or '(日時なし)'}（{len(after['items'])}件）",
        f"- アラート閾値: 価格変動 ±{threshold_pct:g}% 以上、在庫切れ、掲載消滅",
        "- 注記: サンプルデータはすべて架空です。/ All sample data is fictional.",
        "",
        "## サマリー / Summary",
        "",
        f"- 値上げ: {len(diff['price_up'])}件 / 値下げ: {len(diff['price_down'])}件",
        f"- 新規掲載: {len(diff['new'])}件 / 掲載消滅: {len(diff['removed'])}件",
        f"- 在庫切れ: {len(diff['stock_out'])}件 / 在庫復活: {len(diff['restocked'])}件",
        f"- レビュー数変化: {len(diff['review_changes'])}件 / 変化なし: {diff['unchanged']}件",
        "",
        "## アラート / Alerts",
        "",
    ]
    lines += [f"- ⚠ {alert}" for alert in diff["alerts"]] or ["- なし / None"]
    lines += ["", "## 値上げ / Price increases", ""]
    lines += [
        f"- {i['name']}: {_fmt_price(i, i['old_price'])} → {_fmt_price(i)}（{i['pct']:+.1f}%）"
        for i in diff["price_up"]
    ] or ["- なし"]
    lines += ["", "## 値下げ / Price decreases", ""]
    lines += [
        f"- {i['name']}: {_fmt_price(i, i['old_price'])} → {_fmt_price(i)}（{i['pct']:+.1f}%）"
        for i in diff["price_down"]
    ] or ["- なし"]
    lines += ["", "## 新規掲載 / New items", ""]
    lines += [f"- {i['name']}: {_fmt_price(i)}" for i in diff["new"]] or ["- なし"]
    lines += ["", "## 掲載消滅 / Removed items", ""]
    lines += [f"- {i['name']}: {_fmt_price(i)}" for i in diff["removed"]] or ["- なし"]
    lines += ["", "## 在庫切れ / Stock-outs", ""]
    lines += [f"- {i['name']}: {_fmt_price(i)}" for i in diff["stock_out"]] or ["- なし"]
    lines += ["", "## 在庫復活 / Restocked", ""]
    lines += [f"- {i['name']}: {_fmt_price(i)}" for i in diff["restocked"]] or ["- なし"]
    lines += ["", "## レビュー数変化 / Review changes", ""]
    lines += [
        f"- {i['name']}: {i['old_reviews']} → {i['reviews']}（{i['delta']:+d}）"
        for i in diff["review_changes"]
    ] or ["- なし"]
    lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="競合・価格スナップショット差分レポート生成（オフライン）")
    parser.add_argument("--before", default="sample/before.json", help="前回スナップショットJSON")
    parser.add_argument("--after", default="sample/after.json", help="今回スナップショットJSON")
    parser.add_argument("--out", default="output/report.md", help="出力Markdownパス")
    parser.add_argument("--threshold", type=float, default=10.0,
                        help="価格変動アラート閾値（%%、既定10）")
    args = parser.parse_args(argv)

    before = load_snapshot(args.before)
    after = load_snapshot(args.after)
    diff = diff_snapshots(before, after, args.threshold)
    report = render_report(before, after, diff, args.threshold)
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(report, encoding="utf-8")
    print(f"wrote {out_path} "
          f"(alerts={len(diff['alerts'])}, up={len(diff['price_up'])}, "
          f"down={len(diff['price_down'])}, new={len(diff['new'])}, "
          f"removed={len(diff['removed'])}, stock_out={len(diff['stock_out'])})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
