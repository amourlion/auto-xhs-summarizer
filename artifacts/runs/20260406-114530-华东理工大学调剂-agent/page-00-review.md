# Rednote Search Page Review: 华东理工大学调剂

- Page index: 0
- Screenshot: /Users/amourlion/workspace/auto-xhs-summarizer/artifacts/rednote-captures/rednote-capture-2026-04-06T03-45-38Z.png
- Window rect: [69, 67, 349, 704]

## Agent Task

Read the screenshot directly and return 4 candidate click points for real post cards on this page.
Avoid the top search bar, tabs, filter chips, and the `大家都在搜` module.
Prefer image/text note cards, not video cards if they are visually obvious.
Return absolute screen coordinates `[x, y]`, not normalized coordinates.

## Heuristic Reminders

- The visible window spans x from 69 to 418 and y from 67 to 771.
- Good click points are usually inside the upper-middle area of a card cover, not on text overlays or action icons.

## Output Format

Return JSON only:

```json
{
  "page_index": 0,
  "points": [[x1, y1], [x2, y2], [x3, y3], [x4, y4]],
  "notes": ["short note 1", "short note 2"]
}
```
