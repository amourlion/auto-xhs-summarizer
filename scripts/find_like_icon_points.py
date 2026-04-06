#!/usr/bin/env python3
"""Find hollow-like icon matches in a screenshot and suggest click points above them."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import cv2
import numpy as np


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("screenshot", help="Path to screenshot image")
    parser.add_argument(
        "--template",
        help="Path to template image crop containing only the icon",
    )
    parser.add_argument(
        "--template-box",
        nargs=4,
        type=int,
        metavar=("X1", "Y1", "X2", "Y2"),
        help="Crop the template from the screenshot itself",
    )
    parser.add_argument("--threshold", type=float, default=0.45)
    parser.add_argument("--top-k", type=int, default=8)
    parser.add_argument("--click-offset-y", type=int, default=180)
    parser.add_argument("--search-x-min", type=float, default=0.0)
    parser.add_argument("--search-x-max", type=float, default=1.0)
    parser.add_argument("--search-y-min", type=float, default=0.0)
    parser.add_argument("--search-y-max", type=float, default=1.0)
    return parser.parse_args()


def load_gray(path: Path) -> np.ndarray:
    image = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE)
    if image is None:
        raise FileNotFoundError(path)
    return image


def edge_map(image: np.ndarray) -> np.ndarray:
    blurred = cv2.GaussianBlur(image, (3, 3), 0)
    return cv2.Canny(blurred, 60, 140)


def dedupe_hits(hits: list[dict], *, radius: int) -> list[dict]:
    deduped: list[dict] = []
    for hit in sorted(hits, key=lambda item: item["score"], reverse=True):
        hx, hy = hit["icon_center"]
        if any(abs(hx - dx) <= radius and abs(hy - dy) <= radius for dx, dy in (d["icon_center"] for d in deduped)):
            continue
        deduped.append(hit)
    return deduped


def main() -> int:
    args = parse_args()
    screenshot_path = Path(args.screenshot)
    screen = load_gray(screenshot_path)
    height, width = screen.shape[:2]

    if args.template:
        template = load_gray(Path(args.template))
    elif args.template_box:
        x1, y1, x2, y2 = args.template_box
        template = screen[y1:y2, x1:x2]
    else:
        raise SystemExit("Provide --template or --template-box")

    sx1 = int(width * args.search_x_min)
    sx2 = int(width * args.search_x_max)
    sy1 = int(height * args.search_y_min)
    sy2 = int(height * args.search_y_max)
    search = screen[sy1:sy2, sx1:sx2]

    search_edges = edge_map(search)
    template_edges = edge_map(template)
    th, tw = template_edges.shape[:2]

    res = cv2.matchTemplate(search_edges, template_edges, cv2.TM_CCOEFF_NORMED)
    locations = np.where(res >= args.threshold)
    hits: list[dict] = []
    for y, x in zip(*locations):
        score = float(res[y, x])
        icon_center = [int(sx1 + x + tw / 2), int(sy1 + y + th / 2)]
        click_point = [icon_center[0], max(0, icon_center[1] - args.click_offset_y)]
        hits.append(
            {
                "score": round(score, 4),
                "match_top_left": [int(sx1 + x), int(sy1 + y)],
                "icon_center": icon_center,
                "click_above": click_point,
                "template_size": [int(tw), int(th)],
            }
        )

    hits = dedupe_hits(hits, radius=max(tw, th))
    output = {
        "screenshot": str(screenshot_path),
        "search_region": [sx1, sy1, sx2, sy2],
        "template_size": [int(tw), int(th)],
        "threshold": args.threshold,
        "matches": hits[: args.top_k],
    }
    print(json.dumps(output, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
