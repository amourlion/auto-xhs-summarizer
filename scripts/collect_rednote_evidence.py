#!/usr/bin/env python3
"""Collect rednote post evidence for later multimodal review."""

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
WINDOW_OCR = SCRIPTS / "ocr_rednote_window.swift"
WINDOW_CAPTURE = SCRIPTS / "capture_rednote_window.swift"
CLASSIFY = SCRIPTS / "classify_rednote_detail.py"
CLICK = SCRIPTS / "click_screen.swift"
SCROLL = SCRIPTS / "scroll_screen.swift"

ARTIFACTS = ROOT / "artifacts"
RUNS = ARTIFACTS / "runs"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("keyword")
    parser.add_argument("--target-posts", type=int, default=5)
    parser.add_argument("--max-pages", type=int, default=6)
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


def open_search(keyword: str) -> None:
    run(["swift", str(SEARCH_OCR), keyword])


def capture_current() -> Path:
    run(["swift", str(WINDOW_OCR)])
    detail_dir = ARTIFACTS / "rednote-detail-ocr"
    return sorted(detail_dir.glob("*.json"))[-1]


def capture_window_screenshot() -> Path:
    run(["swift", str(WINDOW_CAPTURE)])
    capture_dir = ARTIFACTS / "rednote-captures"
    return sorted(capture_dir.glob("*.json"))[-1]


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
    wx, wy, _, _ = window_rect
    click(wx + 22, wy + 65)


def is_still_search(payload: dict) -> bool:
    texts = [line["text"] for line in payload["lines"]]
    joined = " ".join(texts)
    search_markers = ["搜索", "用户", "商品", "地点", "综合", "最新", "筛选"]
    detail_markers = ["评论", "点赞", "收藏", "分享", "关注", "发布于"]
    search_score = sum(marker in joined for marker in search_markers)
    detail_score = sum(marker in joined for marker in detail_markers)
    return search_score >= 3 and search_score >= detail_score


def recapture_search_state() -> dict:
    path = capture_current()
    return json.loads(path.read_text(encoding="utf-8"))


def heuristic_click_points(window_rect: list[int]) -> list[list[int]]:
    wx, wy, ww, wh = window_rect
    return [
        [wx + int(ww * 0.26), wy + int(wh * 0.30)],
        [wx + int(ww * 0.74), wy + int(wh * 0.30)],
        [wx + int(ww * 0.26), wy + int(wh * 0.56)],
        [wx + int(ww * 0.74), wy + int(wh * 0.56)],
    ]


def build_run_dir(keyword: str) -> Path:
    timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    slug = re.sub(r"[^\w\u4e00-\u9fff-]+", "-", keyword).strip("-") or "topic"
    run_dir = RUNS / f"{timestamp}-{slug}"
    run_dir.mkdir(parents=True, exist_ok=True)
    return run_dir


def extract_evidence(detail_json: Path, *, page_index: int, slot_index: int, click_point: list[int]) -> dict:
    capture_json = capture_window_screenshot()
    capture_payload = json.loads(capture_json.read_text(encoding="utf-8"))
    screenshot = Path(capture_payload["screenshot"])
    detail_classification = classify_detail(detail_json)
    return {
        "page_index": page_index,
        "slot_index": slot_index,
        "click_point": click_point,
        "click_strategy": "heuristic_slot",
        "detail_screenshot": str(screenshot),
        "detail_capture_json": str(capture_json),
        "detail_classification": detail_classification["classification"],
        "captured_at": datetime.now().isoformat(timespec="seconds"),
    }


def write_review_markdown(run_dir: Path, manifest: dict) -> Path:
    path = run_dir / "review.md"
    lines = [
        f"# Rednote Evidence Review: {manifest['keyword']}",
        "",
        f"- Run directory: `{run_dir}`",
        f"- Requested posts: {manifest['target_posts']}",
        f"- Captured posts: {len(manifest['posts'])}",
        "- Summary policy: Use screenshots as the only review evidence in this handoff.",
        "",
        "## Agent Task",
        "",
        "Read the screenshots directly and extract each post's visible title, author, main content, tags, and interaction signals.",
        "Do not rely on OCR text in this handoff.",
        "Trust only what is visibly confirmed in the screenshot.",
        "",
        "## Captured Posts",
    ]

    for idx, post in enumerate(manifest["posts"], start=1):
        lines.extend([
            f"",
            f"### {idx}. Candidate Post",
            f"- Screenshot: {post['detail_screenshot']}",
            f"- Click strategy: {post['click_strategy']}",
            f"- Click point: {post['click_point']}",
        ])

    path.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")
    return path


def main() -> int:
    args = parse_args()
    run_dir = build_run_dir(args.keyword)

    open_search(args.keyword)
    time.sleep(args.post_click_wait)
    current_state = recapture_search_state()

    collected: list[dict] = []

    for page_index in range(args.max_pages):
        for slot_index, point in enumerate(heuristic_click_points(current_state["windowRect"])):
            if len(collected) >= args.target_posts:
                break

            click(point[0], point[1])
            time.sleep(args.post_click_wait)

            detail_json = capture_current()
            detail_payload = json.loads(detail_json.read_text(encoding="utf-8"))
            if is_still_search(detail_payload):
                continue

            detail_classification = classify_detail(detail_json)
            if detail_classification["classification"] == "video":
                back_from_detail(detail_payload["windowRect"])
                time.sleep(args.post_click_wait)
                current_state = recapture_search_state()
                continue

            evidence = extract_evidence(
                detail_json,
                page_index=page_index,
                click_point=point,
                slot_index=slot_index,
            )
            collected.append(evidence)

            back_from_detail(detail_payload["windowRect"])
            time.sleep(args.post_click_wait)
            current_state = recapture_search_state()

        if len(collected) >= args.target_posts:
            break

        scroll_next(current_state["windowRect"])
        time.sleep(args.post_scroll_wait)
        current_state = recapture_search_state()

    manifest = {
        "keyword": args.keyword,
        "target_posts": args.target_posts,
        "captured_posts": len(collected),
        "collected_at": datetime.now().isoformat(timespec="seconds"),
        "run_dir": str(run_dir),
        "posts": collected,
    }
    manifest_path = run_dir / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    review_path = write_review_markdown(run_dir, manifest)

    print(json.dumps({
        "keyword": args.keyword,
        "run_dir": str(run_dir),
        "manifest_path": str(manifest_path),
        "review_path": str(review_path),
        "captured_posts": len(collected),
        "target_posts": args.target_posts,
    }, ensure_ascii=False, indent=2))
    return 0 if collected else 1


if __name__ == "__main__":
    raise SystemExit(main())
