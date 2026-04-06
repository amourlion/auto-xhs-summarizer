#!/usr/bin/env python3
"""Open rednote search results and stop on the first non-video detail page."""

from __future__ import annotations

import argparse
import glob
import json
import subprocess
import time
from pathlib import Path


ROOT = Path("/Users/amourlion/workspace/auto-xhs-summarizer")
SCRIPTS = ROOT / "scripts"
SEARCH_OCR = SCRIPTS / "ocr_rednote_search.swift"
WINDOW_OCR = SCRIPTS / "ocr_rednote_window.swift"
PARSE_OCR = SCRIPTS / "parse_rednote_ocr.py"
CLASSIFY = SCRIPTS / "classify_rednote_detail.py"
CLICK = SCRIPTS / "click_screen.swift"
SCROLL = SCRIPTS / "scroll_screen.swift"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("keyword")
    parser.add_argument("--max-pages", type=int, default=4)
    parser.add_argument("--max-cards-per-page", type=int, default=12)
    parser.add_argument("--post-click-wait", type=float, default=2.0)
    parser.add_argument("--post-scroll-wait", type=float, default=2.0)
    return parser.parse_args()


def run(cmd: list[str], *, capture: bool = True) -> str:
    result = subprocess.run(
        cmd,
        cwd=ROOT,
        text=True,
        capture_output=capture,
        check=True,
    )
    return result.stdout


def latest_json(glob_pattern: str) -> Path:
    files = sorted(glob.glob(glob_pattern))
    if not files:
        raise FileNotFoundError(glob_pattern)
    return Path(files[-1])


def open_search(keyword: str) -> Path:
    run(["swift", str(SEARCH_OCR), keyword])
    return latest_json(str(ROOT / "artifacts" / "rednote-ocr" / "*.json"))


def capture_current() -> Path:
    run(["swift", str(WINDOW_OCR)])
    return latest_json(str(ROOT / "artifacts" / "rednote-detail-ocr" / "*.json"))


def parse_cards(path: Path) -> dict:
    return json.loads(run(["python3", str(PARSE_OCR), str(path)]))


def classify_detail(path: Path) -> dict:
    return json.loads(run(["python3", str(CLASSIFY), str(path)]))


def click(x: int, y: int) -> None:
    run(["swift", str(CLICK), str(x), str(y)], capture=False)


def scroll_next(window_rect: list[int]) -> None:
    wx, wy, ww, wh = window_rect
    x = wx + ww // 2
    y = wy + int(wh * 0.72)
    run(["swift", str(SCROLL), str(x), str(y), "-600"], capture=False)


def back_from_detail(window_rect: list[int]) -> None:
    wx, wy, ww, wh = window_rect
    click(wx + 22, wy + 65)


def is_still_search(payload: dict) -> bool:
    texts = [line["text"] for line in payload["lines"]]
    joined = " ".join(texts)
    search_markers = ["搜索", "用户", "商品", "地点", "综合", "最新", "筛选"]
    detail_markers = ["评论", "点赞", "收藏", "分享", "关注", "发布于"]
    search_score = sum(marker in joined for marker in search_markers)
    detail_score = sum(marker in joined for marker in detail_markers)
    return search_score >= 3 and search_score >= detail_score


def recapture_search_state() -> tuple[Path, dict]:
    path = capture_current()
    payload = parse_cards(path)
    return path, payload


def is_clickable_card(card: dict) -> bool:
    if card.get("likely_video"):
        return False
    if card.get("blocked_reason") == "search_suggestion":
        return False
    texts = " ".join(card.get("texts", [])).replace(" ", "")
    blocked_markers = ["大家都在搜", "相关搜索", "热门搜索", "搜索推荐", "猜你想搜"]
    return not any(marker in texts for marker in blocked_markers)


def click_points_for_card(card: dict, window_rect: list[int]) -> list[list[int]]:
    wx, wy, ww, wh = window_rect
    x, top, w, h = card["bbox_norm"]
    cx = x + w / 2
    left = x + min(w * 0.33, 0.12)
    right = x + max(w * 0.67, w - 0.12)
    upper = top + min(h * 0.28, 0.10)
    middle = top + min(h * 0.45, 0.16)
    lower = top + min(h * 0.62, 0.22)

    candidates = [
        [wx + int(cx * ww), wy + int(upper * wh)],
        [wx + int(cx * ww), wy + int(middle * wh)],
        [wx + int(left * ww), wy + int(middle * wh)],
        [wx + int(right * ww), wy + int(middle * wh)],
        [wx + int(cx * ww), wy + int(lower * wh)],
    ]

    deduped: list[list[int]] = []
    seen: set[tuple[int, int]] = set()
    for point in candidates:
        key = (point[0], point[1])
        if key in seen:
            continue
        seen.add(key)
        deduped.append(point)
    return deduped


def main() -> int:
    args = parse_args()
    open_search(args.keyword)
    time.sleep(args.post_click_wait)
    _, parsed = recapture_search_state()

    for page_index in range(args.max_pages):
        cards = parsed["cards"]
        searchable = [card for card in cards if is_clickable_card(card)][: args.max_cards_per_page]
        tried_clicks: set[tuple[int, int]] = set()

        for card_index, card in enumerate(searchable):
            for attempt_index, point in enumerate(click_points_for_card(card, parsed["windowRect"])):
                key = (point[0], point[1])
                if key in tried_clicks:
                    continue
                tried_clicks.add(key)

                click(point[0], point[1])
                time.sleep(args.post_click_wait)

                detail_path = capture_current()
                detail_payload = json.loads(detail_path.read_text(encoding="utf-8"))

                if is_still_search(detail_payload):
                    continue

                classification = classify_detail(detail_path)
                if classification["classification"] == "non_video":
                    print(json.dumps({
                        "keyword": args.keyword,
                        "page_index": page_index,
                        "card_index": card_index,
                        "click_attempt": attempt_index,
                        "click_point": point,
                        "card": card,
                        "detail": classification,
                        "detail_ocr": str(detail_path),
                    }, ensure_ascii=False, indent=2))
                    return 0

                back_from_detail(detail_payload["windowRect"])
                time.sleep(args.post_click_wait)
                _, parsed = recapture_search_state()
                break

        scroll_next(parsed["windowRect"])
        time.sleep(args.post_scroll_wait)
        _, parsed = recapture_search_state()

    print(json.dumps({
        "keyword": args.keyword,
        "status": "not_found",
        "reason": "No non-video card opened within page budget",
    }, ensure_ascii=False, indent=2))
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
