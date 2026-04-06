#!/usr/bin/env python3
"""Browse multiple rednote posts for a keyword and save a Markdown summary."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import time
from collections import Counter
from datetime import datetime
from pathlib import Path


ROOT = Path("/Users/amourlion/workspace/auto-xhs-summarizer")
SCRIPTS = ROOT / "scripts"
SEARCH_OCR = SCRIPTS / "ocr_rednote_search.swift"
WINDOW_OCR = SCRIPTS / "ocr_rednote_window.swift"
PARSE_OCR = SCRIPTS / "parse_rednote_ocr.py"
CLASSIFY = SCRIPTS / "classify_rednote_detail.py"
CLICK = SCRIPTS / "click_screen.swift"
SCROLL = SCRIPTS / "scroll_screen.swift"

ARTIFACTS = ROOT / "artifacts"
REPORTS = ARTIFACTS / "reports"


STOPWORDS = {
    "rednote", "关注", "收藏", "评论", "点赞", "分享", "发布于", "编辑于", "说点什么",
    "请输入关键宇", "请输入关键字", "相关搜索", "猜你想搜", "创作者声明", "下载", "昨天",
    "今天", "来自", "作者", "合集", "笔记", "发布", "删除", "全文", "展开", "网页链接",
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("keyword")
    parser.add_argument("--target-posts", type=int, default=5)
    parser.add_argument("--max-pages", type=int, default=6)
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


def open_search(keyword: str) -> None:
    run(["swift", str(SEARCH_OCR), keyword])


def capture_current() -> Path:
    run(["swift", str(WINDOW_OCR)])
    detail_dir = ARTIFACTS / "rednote-detail-ocr"
    return sorted(detail_dir.glob("*.json"))[-1]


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
    return parse_cards(path)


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


def clean_text(text: str) -> str:
    text = re.sub(r"\s+", " ", text).strip()
    text = text.lstrip("Q①L•#")
    return text


def looks_like_metadata(text: str) -> bool:
    if not text:
        return True
    if any(marker in text for marker in STOPWORDS):
        return True
    if re.fullmatch(r"[\d./万盒]+", text):
        return True
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
        return True
    if re.search(r"(昨天|今天)\s*\d{1,2}:\d{2}", text):
        return True
    return False


def normalize_for_dedupe(text: str) -> str:
    return re.sub(r"[^0-9A-Za-z\u4e00-\u9fff]+", "", text).lower()


def extract_post_info(detail_payload: dict, detail_classification: dict, card: dict) -> dict:
    raw_lines = [clean_text(line["text"]) for line in detail_payload["lines"] if line["confidence"] >= 0.3]
    unique_lines: list[str] = []
    seen: set[str] = set()
    for line in raw_lines:
        key = normalize_for_dedupe(line)
        if not key or key in seen:
            continue
        seen.add(key)
        unique_lines.append(line)

    content_lines = [line for line in unique_lines if not looks_like_metadata(line)]
    title = card.get("title")
    if not title:
        title = next((line for line in content_lines if 6 <= len(line) <= 40), card.get("texts", ["未识别标题"])[0])

    body_lines = [line for line in content_lines if line != title][:10]
    if not body_lines and content_lines:
        body_lines = content_lines[:8]

    author = next((line for line in unique_lines if line not in STOPWORDS and 1 < len(line) <= 16), card.get("author"))
    hashtags = [line for line in unique_lines if "#" in line]
    engagement = [line for line in unique_lines if re.fullmatch(r"[\d.]+万?|[\d]+盒", line)]

    return {
        "title": title,
        "author": author,
        "body_lines": body_lines,
        "hashtags": hashtags[:3],
        "engagement": engagement[:4],
        "detail_ocr": detail_classification["screenshot"],
        "all_texts": unique_lines[:60],
    }


def summarize_posts(keyword: str, posts: list[dict]) -> str:
    counter: Counter[str] = Counter()
    for post in posts:
        for line in post["body_lines"]:
            parts = re.findall(r"[\u4e00-\u9fffA-Za-z0-9]{2,}", line)
            for part in parts:
                if part in STOPWORDS or part == keyword:
                    continue
                counter[part] += 1

    common_terms = [term for term, count in counter.most_common(8) if count >= 2]
    lines = [
        f"# 小红书搜索总结：{keyword}",
        "",
        f"- 生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        f"- 浏览帖子数：{len(posts)}",
        "",
        "## 总体观察",
    ]
    if common_terms:
        lines.append(f"- 高频关键词：{', '.join(common_terms)}")
    else:
        lines.append("- 高频关键词暂不明显，帖子内容分散。")

    if posts:
        topic_patterns = []
        for post in posts:
            sample = "；".join(post["body_lines"][:2])
            if sample:
                topic_patterns.append(sample)
        for pattern in topic_patterns[:3]:
            lines.append(f"- 样本主题：{pattern}")

    lines.extend(["", "## 逐帖摘要"])
    for idx, post in enumerate(posts, start=1):
        lines.append(f"### {idx}. {post['title']}")
        lines.append(f"- 作者：{post.get('author') or '未识别'}")
        if post["body_lines"]:
            lines.append(f"- 摘要：{'；'.join(post['body_lines'][:4])}")
        if post["hashtags"]:
            lines.append(f"- 标签：{' '.join(post['hashtags'])}")
        if post["engagement"]:
            lines.append(f"- 可见互动：{' / '.join(post['engagement'])}")
        lines.append("")

    return "\n".join(lines).rstrip() + "\n"


def save_report(keyword: str, posts: list[dict]) -> Path:
    REPORTS.mkdir(parents=True, exist_ok=True)
    slug = re.sub(r"[^\w\u4e00-\u9fff-]+", "-", keyword).strip("-") or "topic"
    timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    path = REPORTS / f"{timestamp}-{slug}.md"
    path.write_text(summarize_posts(keyword, posts), encoding="utf-8")
    return path


def main() -> int:
    args = parse_args()
    open_search(args.keyword)
    time.sleep(args.post_click_wait)
    parsed = recapture_search_state()

    collected: list[dict] = []
    seen_titles: set[str] = set()

    for page_index in range(args.max_pages):
        cards = [card for card in parsed["cards"] if is_clickable_card(card)][: args.max_cards_per_page]
        tried_clicks: set[tuple[int, int]] = set()

        for card_index, card in enumerate(cards):
            if len(collected) >= args.target_posts:
                break
            card_title_key = normalize_for_dedupe(card.get("title") or " ".join(card.get("texts", [])))
            if card_title_key and card_title_key in seen_titles:
                continue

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

                detail_classification = classify_detail(detail_path)
                if detail_classification["classification"] == "video":
                    back_from_detail(detail_payload["windowRect"])
                    time.sleep(args.post_click_wait)
                    parsed = recapture_search_state()
                    break

                post = extract_post_info(detail_payload, detail_classification, card)
                post.update({
                    "page_index": page_index,
                    "card_index": card_index,
                    "click_attempt": attempt_index,
                    "card": card,
                    "detail_json": str(detail_path),
                })
                title_key = normalize_for_dedupe(post["title"])
                if title_key and title_key not in seen_titles:
                    seen_titles.add(title_key)
                    collected.append(post)

                back_from_detail(detail_payload["windowRect"])
                time.sleep(args.post_click_wait)
                parsed = recapture_search_state()
                break

        if len(collected) >= args.target_posts:
            break

        scroll_next(parsed["windowRect"])
        time.sleep(args.post_scroll_wait)
        parsed = recapture_search_state()

    report_path = save_report(args.keyword, collected)
    print(json.dumps({
        "keyword": args.keyword,
        "collected_posts": len(collected),
        "target_posts": args.target_posts,
        "report_path": str(report_path),
        "posts": collected,
    }, ensure_ascii=False, indent=2))
    return 0 if collected else 1


if __name__ == "__main__":
    raise SystemExit(main())
