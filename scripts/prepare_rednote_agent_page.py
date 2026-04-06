#!/usr/bin/env python3
"""Prepare a single rednote search-result page for agent-guided point selection."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import time
from datetime import datetime
from pathlib import Path


ROOT = Path("/Users/amourlion/workspace/auto-xhs-summarizer")
SCRIPTS = ROOT / "scripts"
SEARCH_OCR = SCRIPTS / "ocr_rednote_search.swift"
WINDOW_CAPTURE = SCRIPTS / "capture_rednote_window.swift"
SCROLL = SCRIPTS / "scroll_screen.swift"

ARTIFACTS = ROOT / "artifacts"
RUNS = ARTIFACTS / "runs"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("keyword")
    parser.add_argument("--page-index", type=int, default=0)
    parser.add_argument("--scroll-wait", type=float, default=2.0)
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


def open_search(keyword: str) -> None:
    run(["swift", str(SEARCH_OCR), keyword])


def capture_window() -> dict:
    run(["swift", str(WINDOW_CAPTURE)])
    capture_dir = ARTIFACTS / "rednote-captures"
    latest = sorted(capture_dir.glob("*.json"))[-1]
    return json.loads(latest.read_text(encoding="utf-8"))


def scroll_next(window_rect: list[int]) -> None:
    wx, wy, ww, wh = window_rect
    x = wx + ww // 2
    y = wy + int(wh * 0.72)
    run(["swift", str(SCROLL), str(x), str(y), "-600"], capture=False)


def build_run_dir(keyword: str) -> Path:
    timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    slug = re.sub(r"[^\w\u4e00-\u9fff-]+", "-", keyword).strip("-") or "topic"
    run_dir = RUNS / f"{timestamp}-{slug}-agent"
    run_dir.mkdir(parents=True, exist_ok=True)
    return run_dir


def write_review(run_dir: Path, keyword: str, page_index: int, capture: dict) -> Path:
    review_path = run_dir / f"page-{page_index:02d}-review.md"
    screenshot = capture["screenshot"]
    window_rect = capture["windowRect"]
    wx, wy, ww, wh = window_rect
    text = "\n".join(
        [
            f"# Rednote Search Page Review: {keyword}",
            "",
            f"- Page index: {page_index}",
            f"- Screenshot: {screenshot}",
            f"- Window rect: {window_rect}",
            "",
            "## Agent Task",
            "",
            "Read the screenshot directly and return 4 candidate click points for real post cards on this page.",
            "Avoid the top search bar, tabs, filter chips, and the `大家都在搜` module.",
            "Prefer image/text note cards, not video cards if they are visually obvious.",
            "Return absolute screen coordinates `[x, y]`, not normalized coordinates.",
            "",
            "## Heuristic Reminders",
            "",
            f"- The visible window spans x from {wx} to {wx + ww} and y from {wy} to {wy + wh}.",
            "- Good click points are usually inside the upper-middle area of a card cover, not on text overlays or action icons.",
            "",
            "## Output Format",
            "",
            "Return JSON only:",
            "",
            "```json",
            '{',
            '  "page_index": 0,',
            '  "points": [[x1, y1], [x2, y2], [x3, y3], [x4, y4]],',
            '  "notes": ["short note 1", "short note 2"]',
            '}',
            "```",
            "",
        ]
    )
    review_path.write_text(text, encoding="utf-8")
    return review_path


def main() -> int:
    args = parse_args()
    run_dir = build_run_dir(args.keyword)

    open_search(args.keyword)
    time.sleep(args.scroll_wait)
    capture = capture_window()

    for _ in range(args.page_index):
        scroll_next(capture["windowRect"])
        time.sleep(args.scroll_wait)
        capture = capture_window()

    review_path = write_review(run_dir, args.keyword, args.page_index, capture)
    manifest = {
        "keyword": args.keyword,
        "page_index": args.page_index,
        "run_dir": str(run_dir),
        "screenshot": capture["screenshot"],
        "windowRect": capture["windowRect"],
        "review_path": str(review_path),
    }
    manifest_path = run_dir / f"page-{args.page_index:02d}.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(manifest, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
