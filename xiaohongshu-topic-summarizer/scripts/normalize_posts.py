#!/usr/bin/env python3
"""Normalize Xiaohongshu post records from multiple entry points into JSONL."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Iterable


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Normalize raw Xiaohongshu post records into canonical JSONL."
    )
    parser.add_argument("input", help="Path to input JSON or JSONL file")
    parser.add_argument(
        "--output",
        help="Path to output JSONL file. Defaults to stdout.",
    )
    parser.add_argument("--topic", required=True, help="Topic label to attach")
    parser.add_argument(
        "--source-entry",
        required=True,
        help="Entrypoint label such as playwright-web or local-ios-app",
    )
    parser.add_argument(
        "--query",
        default="",
        help="Original query term or hashtag variant that surfaced the post",
    )
    return parser.parse_args()


def load_records(path: Path) -> list[dict[str, Any]]:
    text = path.read_text(encoding="utf-8").strip()
    if not text:
        return []
    if path.suffix.lower() == ".jsonl":
        return [json.loads(line) for line in text.splitlines() if line.strip()]
    data = json.loads(text)
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        if isinstance(data.get("items"), list):
            return data["items"]
        return [data]
    raise ValueError(f"Unsupported input format: {path}")


def first_non_empty(*values: Any) -> Any:
    for value in values:
        if value not in (None, "", [], {}):
            return value
    return None


def ensure_int(value: Any) -> int | None:
    if value in (None, ""):
        return None
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, (int, float)):
        return int(value)
    if isinstance(value, str):
        digits = "".join(ch for ch in value if ch.isdigit())
        return int(digits) if digits else None
    return None


def ensure_list(value: Any) -> list[Any]:
    if value is None:
        return []
    if isinstance(value, list):
        return value
    if isinstance(value, str):
        return [item.strip() for item in value.split() if item.strip()]
    return [value]


def normalize_record(
    record: dict[str, Any], *, topic: str, source_entry: str, query: str
) -> dict[str, Any]:
    engagement = first_non_empty(record.get("engagement"), {})
    return {
        "topic": topic,
        "source_entry": source_entry,
        "query": first_non_empty(record.get("query"), query, topic),
        "note_id": first_non_empty(record.get("note_id"), record.get("id")),
        "note_url": first_non_empty(record.get("note_url"), record.get("url")),
        "title": first_non_empty(record.get("title"), record.get("note_title")),
        "author_name": first_non_empty(
            record.get("author_name"),
            record.get("author"),
            record.get("user_name"),
        ),
        "author_id": first_non_empty(
            record.get("author_id"),
            record.get("user_id"),
        ),
        "publish_time": first_non_empty(
            record.get("publish_time"),
            record.get("published_at"),
            record.get("time"),
        ),
        "content_text": first_non_empty(
            record.get("content_text"),
            record.get("text"),
            record.get("desc"),
            record.get("content"),
        ),
        "tags": ensure_list(first_non_empty(record.get("tags"), record.get("hashtags"))),
        "engagement": {
            "likes": ensure_int(
                first_non_empty(
                    record.get("likes"),
                    engagement.get("likes"),
                    engagement.get("like_count"),
                )
            ),
            "comments": ensure_int(
                first_non_empty(
                    record.get("comments"),
                    engagement.get("comments"),
                    engagement.get("comment_count"),
                )
            ),
            "saves": ensure_int(
                first_non_empty(
                    record.get("saves"),
                    engagement.get("saves"),
                    engagement.get("collect_count"),
                )
            ),
        },
        "collected_at": first_non_empty(
            record.get("collected_at"),
            record.get("scraped_at"),
        ),
        "raw": record,
    }


def iter_jsonl(records: Iterable[dict[str, Any]]) -> Iterable[str]:
    for record in records:
        yield json.dumps(record, ensure_ascii=False)


def main() -> int:
    args = parse_args()
    input_path = Path(args.input)
    records = load_records(input_path)
    normalized = [
        normalize_record(
            record,
            topic=args.topic,
            source_entry=args.source_entry,
            query=args.query,
        )
        for record in records
    ]
    output = "\n".join(iter_jsonl(normalized))
    if args.output:
        Path(args.output).write_text(output + ("\n" if output else ""), encoding="utf-8")
    else:
        sys.stdout.write(output)
        if output:
            sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
