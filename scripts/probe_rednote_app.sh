#!/usr/bin/env bash
set -euo pipefail

APP_PATH="/Applications/rednote.app"
WRAPPED_APP="$APP_PATH/Wrapper/discover.app"
INFO_PLIST="$WRAPPED_APP/Info.plist"
OUT_DIR="${1:-$(pwd)/artifacts/rednote-app-probe}"

mkdir -p "$OUT_DIR"

{
  echo "== rednote app probe =="
  date
  echo

  if [[ ! -d "$APP_PATH" ]]; then
    echo "app_found=false"
    exit 0
  fi

  echo "app_found=true"
  echo "app_path=$APP_PATH"
  echo "bundle_id=$(/usr/libexec/PlistBuddy -c 'Print :CFBundleIdentifier' \"$INFO_PLIST\" 2>/dev/null || true)"
  echo "version=$(/usr/libexec/PlistBuddy -c 'Print :CFBundleShortVersionString' \"$INFO_PLIST\" 2>/dev/null || true)"
  echo "platform=LSRequiresIPhoneOS"
  echo

  echo "== accessibility =="
  osascript \
    -e 'with timeout of 5 seconds' \
    -e 'tell application "System Events"' \
    -e 'return UI elements enabled' \
    -e 'end tell' \
    -e 'end timeout'
  echo

  echo "== url schemes =="
  /usr/libexec/PlistBuddy -c 'Print :CFBundleURLTypes' "$INFO_PLIST" 2>/dev/null || true
  echo

  echo "== app intents =="
  strings -a "$WRAPPED_APP/Metadata.appintents/extract.actionsdata" 2>/dev/null | \
    rg 'ControlSearchIntent|SearchIntent|keyword|SearchKeywordEntity' || true
  echo

  echo "== deep link symbols =="
  strings -a "$WRAPPED_APP/discover" 2>/dev/null | \
    rg 'searchResultNotes|deeplinkURL|searchBar|searchTextField|note_id|keyword' || true
  echo

  echo "== recent discover logs =="
  /usr/bin/log show --last 2m --predicate 'process == "discover"' --style compact | tail -n 80 || true
} | tee "$OUT_DIR/probe.txt"
