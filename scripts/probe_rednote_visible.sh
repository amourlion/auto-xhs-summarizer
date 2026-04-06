#!/usr/bin/env bash
set -euo pipefail

KEYWORD="${1:-宠物烘焙}"
ROOT="/Users/amourlion/workspace/auto-xhs-summarizer"

swift "$ROOT/scripts/ocr_rednote_search.swift" "$KEYWORD" >/tmp/rednote_ocr_stdout.json

LATEST_JSON="$(ls -1t "$ROOT"/artifacts/rednote-ocr/*.json | head -n 1)"

echo "== OCR =="
cat /tmp/rednote_ocr_stdout.json
echo
echo "== Parsed Cards =="
python3 "$ROOT/scripts/parse_rednote_ocr.py" "$LATEST_JSON"
