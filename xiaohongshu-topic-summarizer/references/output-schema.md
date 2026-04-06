# Output Schema

## Canonical Post Record

Use this schema after normalization:

```json
{
  "topic": "宠物烘焙",
  "source_entry": "playwright-web",
  "query": "宠物烘焙",
  "note_id": "66f0abc123",
  "note_url": "https://www.xiaohongshu.com/explore/66f0abc123",
  "title": "自制宠物蛋糕避坑",
  "author_name": "某某烘焙日记",
  "author_id": "user-123",
  "publish_time": "2026-04-01T10:30:00+08:00",
  "content_text": "......",
  "tags": ["宠物蛋糕", "狗狗生日"],
  "evidence": {
    "detail_screenshot": "/abs/path/to/detail.png",
    "detail_capture_json": "/abs/path/to/detail-capture.json"
  },
  "engagement": {
    "likes": 120,
    "comments": 18,
    "saves": 75
  },
  "collected_at": "2026-04-05T23:10:00+08:00",
  "raw": {}
}
```

## Required Fields

- `topic`
- `source_entry`
- `query`
- `collected_at`
- `raw`

## Strongly Recommended Fields

- `note_id`
- `note_url`
- `author_name`
- `publish_time`
- `content_text`
- `evidence.detail_screenshot`
- `engagement`

## Screenshot-First Rule

When screenshots exist, treat them as the primary evidence for extraction and summarization.
Do not require OCR JSON in the canonical output.
If OCR artifacts exist in legacy runs, treat them as non-authoritative debug artifacts rather than core evidence.

## Summary Report Structure

Prefer a markdown report with these sections:

1. Collection Scope
2. Entrypoint Choice
3. High-Level Findings
4. Recurring Themes
5. Representative Posts
6. Quant Signals
7. Caveats

## File Conventions

- Raw capture: `data/raw/<entrypoint>/<topic>-<timestamp>.jsonl`
- Normalized output: `data/normalized/<topic>-<timestamp>.jsonl`
- Summary report: `reports/<topic>-<timestamp>.md`
- Evidence bundle: `artifacts/runs/<timestamp>-<topic>/manifest.json`
- Agent review handoff: `artifacts/runs/<timestamp>-<topic>/review.md`
