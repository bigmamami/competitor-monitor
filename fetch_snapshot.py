#!/usr/bin/env python3
"""OPTIONAL add-on: fetch a JSON snapshot from a URL you control.

This is deliberately separate from main.py. The default workflow is
fully offline (local JSON in, Markdown report out). Only use this for
endpoints you own or are permitted to access, and respect the target
site's terms of service and robots.txt. No scraping of third-party
product pages is included in this demo.
"""
from __future__ import annotations

import argparse
import json
import sys
import urllib.request
from pathlib import Path


def fetch(url: str, timeout: float = 15.0) -> dict:
    request = urllib.request.Request(url, headers={"User-Agent": "competitor-monitor-demo/1.0"})
    with urllib.request.urlopen(request, timeout=timeout) as response:  # noqa: S310 (user-supplied URL)
        return json.loads(response.read().decode("utf-8"))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="許可されたJSONエンドポイントからスナップショットを取得（任意機能）")
    parser.add_argument("url", help="スナップショットJSONを返すURL（自分が管理/許可されたもの）")
    parser.add_argument("--out", default="sample/fetched.json")
    args = parser.parse_args(argv)
    data = fetch(args.url)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
