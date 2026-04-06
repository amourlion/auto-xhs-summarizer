#!/usr/bin/env python3
"""Open rednote posts from agent-provided click points and capture screenshot evidence."""

from __future__ import annotations

import argparse
import json
import subprocess
import time
from datetime import datetime
from pathlib import Path

from PIL import Image, ImageChops, ImageStat


ROOT = Path("/Users/amourlion/workspace/auto-xhs-summarizer")
SCRIPTS = ROOT / "scripts"
WINDOW_CAPTURE = SCRIPTS / "capture_rednote_window.swift"
CLICK = SCRIPTS / "click_screen.swift"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("page_manifest", help="Path to page-XX.json from prepare_rednote_agent_page.py")
    parser.add_argument(
        "--points-json",
        required=True,
        help='JSON string like {"page_index":0,"points":[[x,y],[x,y]]}',
    )
    parser.add_argument("--post-click-wait", type=float, default=2.0)
    parser.add_argument(
        "--detail-diff-threshold",
        type=float,
        default=18.0,
        help="Mean pixel diff threshold used to decide whether a click likely opened a new page",
    )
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


def click(x: int, y: int) -> None:
    run(["swift", str(CLICK), str(x), str(y)], capture=False)


def capture_window() -> dict:
    run(["swift", str(WINDOW_CAPTURE)])
    capture_dir = ROOT / "artifacts" / "rednote-captures"
    latest = sorted(capture_dir.glob("*.json"))[-1]
    payload = json.loads(latest.read_text(encoding="utf-8"))
    payload["_capture_json_path"] = str(latest)
    return payload


def image_diff_score(before_path: str, after_path: str) -> float:
    with Image.open(before_path).convert("RGB") as before, Image.open(after_path).convert("RGB") as after:
        if before.size != after.size:
            after = after.resize(before.size)
        diff = ImageChops.difference(before, after)
        stat = ImageStat.Stat(diff)
        return float(sum(stat.mean) / len(stat.mean))


def back_from_detail(window_rect: list[int]) -> None:
    wx, wy, _, _ = window_rect
    click(wx + 22, wy + 65)


def main() -> int:
    args = parse_args()
    page_manifest = json.loads(Path(args.page_manifest).read_text(encoding="utf-8"))
    points_payload = json.loads(args.points_json)
    run_dir = Path(page_manifest["run_dir"])
    page_screenshot = page_manifest["screenshot"]
    page_window_rect = page_manifest["windowRect"]
    captures: list[dict] = []

    for idx, point in enumerate(points_payload["points"]):
        click(point[0], point[1])
        time.sleep(args.post_click_wait)
        detail_capture = capture_window()
        diff_score = image_diff_score(page_screenshot, detail_capture["screenshot"])
        if diff_score < args.detail_diff_threshold:
            continue

        captures.append(
            {
                "page_index": page_manifest["page_index"],
                "point_index": idx,
                "click_point": point,
                "detail_screenshot": detail_capture["screenshot"],
                "detail_capture_json": detail_capture["_capture_json_path"],
                "page_change_score": round(diff_score, 2),
                "detail_status": "opened_candidate_detail",
                "captured_at": datetime.now().isoformat(timespec="seconds"),
            }
        )

        back_from_detail(detail_capture.get("windowRect", page_window_rect))
        time.sleep(args.post_click_wait)

    output = {
        "keyword": page_manifest["keyword"],
        "page_index": page_manifest["page_index"],
        "source_page_manifest": str(Path(args.page_manifest)),
        "captures": captures,
    }
    out_path = run_dir / f"page-{page_manifest['page_index']:02d}-captures.json"
    out_path.write_text(json.dumps(output, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"captures_path": str(out_path), "captured_posts": len(captures)}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
