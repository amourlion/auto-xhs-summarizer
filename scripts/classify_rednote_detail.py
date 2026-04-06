#!/usr/bin/env python3
"""Best-effort classify current rednote detail page as image/text or video."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("input", help="OCR json path")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    payload = json.loads(Path(args.input).read_text(encoding="utf-8"))
    texts = [line["text"].strip() for line in payload["lines"] if line["confidence"] >= 0.3]
    joined = " ".join(texts).lower()

    video_markers = [
        "倍速", "下一集", "暂停", "播放", "进度", "合集", "vlog", "追更", "原声"
    ]
    image_markers = [
        "评论", "收藏", "赞", "发布于", "编辑于", "共", "张图片", "图文"
    ]

    score = 0
    for marker in video_markers:
        if marker in joined:
            score += 2
    for marker in image_markers:
        if marker in joined:
            score -= 1

    if re.search(r"\b\d{1,2}:\d{2}\b", joined):
        score += 2

    result = {
        "classification": "video" if score >= 2 else "non_video",
        "score": score,
        "texts": texts[:80],
        "screenshot": payload["screenshot"],
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
