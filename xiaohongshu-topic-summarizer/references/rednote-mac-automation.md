# rednote Mac Automation

## Current Findings

- The installed app is `/Applications/rednote.app`
- The bundle identifier is `com.xingin.discover`
- The package is an iOS app running on macOS with `LSRequiresIPhoneOS`
- The app does not expose a classic AppleScript dictionary
- The wrapped app registers URL schemes including `xhsdiscover` and `xhsopen`
- The app bundles App Intents including `SearchIntent(keyword)` and `ControlSearchIntent`

## What This Means

The most promising automation stack is:

1. Launch or route into the app with URL schemes or App Intent-compatible entry points
2. Use Accessibility-based UI scripting only after macOS accessibility access is enabled
3. Fall back to coordinate-based clicks only when the accessibility tree is unavailable or too unstable

## Permission Gate

Before trying UI automation, verify:

```bash
osascript -e 'with timeout of 5 seconds' \
  -e 'tell application "System Events"' \
  -e 'return UI elements enabled' \
  -e 'end tell' \
  -e 'end timeout'
```

If this returns `false`, Terminal or the runner does not currently have the needed accessibility access.

## Probe Script

Use:

```bash
./scripts/probe_rednote_app.sh
```

This captures:

- app presence
- bundle metadata
- accessibility status
- URL schemes
- bundled App Intent hints
- recent app logs

## Practical Recommendation

Treat local app automation as the primary path only if both are true:

- accessibility is enabled
- at least one stable entry path is confirmed: direct deep link to search, or a readable search UI tree

If accessibility is still disabled, stop after the probe and ask the user to enable it before attempting UI scripting.
