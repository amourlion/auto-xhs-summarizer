#!/usr/bin/env bash
set -euo pipefail

KEYWORD="${1:-宠物烘焙}"
ROOT="/Users/amourlion/workspace/auto-xhs-summarizer"

swift "$ROOT/scripts/ocr_rednote_search.swift" "$KEYWORD" >/tmp/rednote_ocr_stdout.json
LATEST_JSON="$(ls -1t "$ROOT"/artifacts/rednote-ocr/*.json | head -n 1)"

if python3 "$ROOT/scripts/find_text_in_ocr.py" "$LATEST_JSON" "图文" >/tmp/rednote_chip.json; then
  X="$(python3 - <<'PY'
import json
print(json.load(open('/tmp/rednote_chip.json'))['screen_x'])
PY
)"
  Y="$(python3 - <<'PY'
import json
print(json.load(open('/tmp/rednote_chip.json'))['screen_y'])
PY
)"
  swift "$ROOT/scripts/click_screen.swift" "$X" "$Y" >/dev/null
  sleep 1
  swift "$ROOT/scripts/ocr_rednote_search.swift" "$KEYWORD" >/tmp/rednote_ocr_stdout.json
  LATEST_JSON="$(ls -1t "$ROOT"/artifacts/rednote-ocr/*.json | head -n 1)"
  echo "Applied 图文 chip"
else
  echo "图文 chip not found; fallback will skip likely video cards"
fi

python3 "$ROOT/scripts/parse_rednote_ocr.py" "$LATEST_JSON"
