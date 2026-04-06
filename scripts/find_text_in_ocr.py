#!/usr/bin/env python3
"""Find text in OCR JSON and print clickable screen coordinates."""

from __future__ import annotations

import argparse
import json
from pathlib import Path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("input", help="OCR json path")
    parser.add_argument("target", help="Target text substring")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    payload = json.loads(Path(args.input).read_text(encoding="utf-8"))
    wx, wy, ww, wh = payload["windowRect"]
    target = args.target.strip()

    for line in payload["lines"]:
        text = line["text"].strip()
        if target not in text:
            continue
        x, y, w, h = line["bbox"]
        cx = wx + int((x + w / 2) * ww)
        cy = wy + int((1 - (y + h / 2)) * wh)
        print(json.dumps({
            "text": text,
            "screen_x": cx,
            "screen_y": cy,
            "bbox": line["bbox"],
            "confidence": line["confidence"],
        }, ensure_ascii=False))
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
