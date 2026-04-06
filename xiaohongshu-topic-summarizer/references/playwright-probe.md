# Playwright Probe

## Goal

Verify the web path before committing to a larger collector.

## Minimal Success Standard

Treat the web path as viable only if a probe can:

1. Open Xiaohongshu home or search pages
2. Reach a topic result page
3. Capture at least a few visible card texts or links
4. Save artifacts for debugging

## Script

Use the workspace script:

```bash
npm run probe:web -- --topic "宠物烘焙"
```

Optional:

```bash
npm run probe:web -- --topic "宠物烘焙" --headful --max-cards 12
```

## Artifacts

Each run writes:

- `artifacts/<topic>-<timestamp>/probe-result.json`
- `artifacts/<topic>-<timestamp>/page.html`
- `artifacts/<topic>-<timestamp>/page.png`

If the probe fails, inspect the saved error JSON and screenshot before changing strategy.
