#!/usr/bin/env python3
"""Parse OCR output from rednote search screenshots into visible cards."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path


NAV_WORDS = {
    "rednote",
    "<",
    "搜索",
    "全部一",
    "全部",
    "用户",
    "商品",
    "地点",
    "群聊",
    "综合",
    "最新",
    "行业现状",
    "教程",
    "营业执照",
    "日常",
    "前期",
    "新手",
    "宠物烘焙",
}

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$|^\d{2}-\d{2}$")
LIKE_RE = re.compile(r"^\d{2,}$")
SEARCH_SUGGESTION_MARKERS = [
    "大家都在搜",
    "相关搜索",
    "热门搜索",
    "搜索推荐",
    "猜你想搜",
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Parse rednote OCR JSON into card groups")
    parser.add_argument("input", help="Path to OCR JSON")
    return parser.parse_args()


def top_of(line: dict) -> float:
    x, y, w, h = line["bbox"]
    return 1 - (y + h)


def center_x(line: dict) -> float:
    x, y, w, h = line["bbox"]
    return x + w / 2


def normalize_text(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def likely_content(line: dict) -> bool:
    text = normalize_text(line["text"])
    if not text or text in NAV_WORDS:
        return False
    if line["confidence"] < 0.3:
        return False
    top = top_of(line)
    if top < 0.22:
        return False
    return True


def is_search_suggestion_text(text: str) -> bool:
    normalized = normalize_text(text).replace(" ", "")
    return any(marker in normalized for marker in SEARCH_SUGGESTION_MARKERS)


def is_search_suggestion_card(texts: list[str]) -> bool:
    joined = " ".join(texts)
    compact = joined.replace(" ", "")
    if any(marker in compact for marker in SEARCH_SUGGESTION_MARKERS):
        return True
    if any(text.endswith("怎么考") or text.endswith("是什么") for text in texts):
        return any("搜索" in text or "大家都在搜" in compact or "相关搜索" in compact for text in texts + [compact])
    return False


def cluster_column(lines: list[dict]) -> list[list[dict]]:
    lines = sorted(lines, key=top_of)
    clusters: list[list[dict]] = []
    current: list[dict] = []
    last_top: float | None = None
    for line in lines:
        current_top = top_of(line)
        if current and last_top is not None and current_top - last_top > 0.10:
            clusters.append(current)
            current = []
        current.append(line)
        last_top = current_top
    if current:
        clusters.append(current)
    return clusters


def parse_card(lines: list[dict], col: int) -> dict:
    texts = [normalize_text(line["text"]) for line in lines]
    min_x = min(line["bbox"][0] for line in lines)
    min_top = min(top_of(line) for line in lines)
    max_x = max(line["bbox"][0] + line["bbox"][2] for line in lines)
    max_bottom = max(top_of(line) + line["bbox"][3] for line in lines)
    date = next((text for text in texts if DATE_RE.match(text)), None)
    likes = next((text for text in reversed(texts) if LIKE_RE.match(text)), None)
    author_candidates = [
        text
        for text in texts
        if text not in {date, likes}
        and len(text) <= 18
        and not text.startswith("Vlog")
        and not text.startswith("欢迎收看")
        and not text.endswith("搜索")
        and not DATE_RE.match(text or "")
        and not LIKE_RE.match(text or "")
    ]
    author = author_candidates[-1] if author_candidates else None

    title_parts = [
        text
        for text in texts
        if text not in {date, likes, author}
        and "..." not in text
        and not text.startswith("Vlog")
        and len(text) >= 4
    ]
    title = " ".join(title_parts[:3]).strip()
    joined = " ".join(texts).lower()
    likely_video = any(
        marker in joined
        for marker in ["vlog", "video", "视频", "沉浸式", "开箱", "合集"]
    )
    blocked = is_search_suggestion_card(texts)

    return {
        "column": col,
        "top": round(min_top, 4),
        "bbox_norm": [
            round(min_x, 4),
            round(min_top, 4),
            round(max_x - min_x, 4),
            round(max_bottom - min_top, 4),
        ],
        "texts": texts,
        "title": title or None,
        "author": author,
        "date": date,
        "likes": likes,
        "likely_video": likely_video,
        "blocked_reason": "search_suggestion" if blocked else None,
    }


def main() -> int:
    args = parse_args()
    payload = json.loads(Path(args.input).read_text(encoding="utf-8"))
    lines = [line for line in payload["lines"] if likely_content(line)]

    left = [line for line in lines if center_x(line) < 0.5]
    right = [line for line in lines if center_x(line) >= 0.5]

    cards = []
    for col, column_lines in enumerate([left, right]):
        for cluster in cluster_column(column_lines):
            if len(cluster) < 2:
                continue
            cards.append(parse_card(cluster, col))

    cards.sort(key=lambda card: (card["top"], card["column"]))
    wx, wy, ww, wh = payload["windowRect"]
    for card in cards:
        x, top, w, h = card["bbox_norm"]
        click_x = wx + int((x + w / 2) * ww)
        click_y = wy + int((top + min(h * 0.35, 0.12)) * wh)
        card["click"] = [click_x, click_y]
    output = {
        "keyword": payload.get("keyword", ""),
        "screenshot": payload["screenshot"],
        "windowRect": payload["windowRect"],
        "cards": cards,
    }
    print(json.dumps(output, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
