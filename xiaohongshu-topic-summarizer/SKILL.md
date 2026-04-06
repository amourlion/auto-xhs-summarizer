---
name: xiaohongshu-topic-summarizer
description: Collect posts for a specific Xiaohongshu topic using the locally installed rednote macOS app workflow, always start with a fresh run unless the user explicitly asks to reuse prior artifacts, browse a user-specified number of posts, capture screenshots as the primary evidence, use the agent's multimodal reasoning to extract information from those screenshots, and produce a structured summary. Use when Codex needs to drive the local app by deep link plus UI automation, gather a bounded sample of topic posts, and return a concise synthesis with evidence and caveats.
---

# Xiaohongshu Topic Summarizer

## Overview

Enable a repeatable workflow for topic-driven Xiaohongshu collection and synthesis in the local `rednote` macOS app.
Use deep links to reach search results, UI automation to open candidate posts, and screenshots as the evidence source for content extraction and summarization.
Do not use OCR output as an input to final post summaries.
Do not reuse old `artifacts/`, `reports/`, or normalized outputs unless the user explicitly asks to continue an existing run.

## Inputs To Confirm

Capture these inputs before collecting data:

- Topic, keywords, or hashtag variants
- Time window such as latest 7 days or latest 100 relevant posts
- Max post count and whether sampling is allowed
- Required output language
- Whether the local macOS app automation path is currently usable on this machine

If the user omits some fields, make a bounded default assumption and state it.
Prefer a small probe first, then expand collection only after the path proves stable.

## Workflow

Default execution mode is the agent-mode workflow:

1. Create a fresh run directory
2. Deep link into the search results page
3. Capture a full search-page screenshot for review
4. Have the agent inspect that screenshot directly and choose click points
5. Click into candidate posts, capture detail screenshots, and return to results
6. Have the agent read the detail screenshots directly and summarize from those screenshots

Do not skip straight to old manifests or old reports unless the user explicitly asked for reuse.

### 1. Verify The Local App Path

Before collecting, verify:

- The app exists at `/Applications/rednote.app`
- Accessibility permission is enabled for the runner
- The deep link into search results still works
- Search results can be opened and at least 3 non-video posts can be entered

Read [references/rednote-mac-automation.md](./references/rednote-mac-automation.md) before running.

Treat the local app as the default path for this skill.
Only mention alternate web automation as historical context, not as the default workflow.

### 2. Start A Fresh Run

Unless the user says otherwise, every invocation must create a fresh timestamped run under `artifacts/runs/`.

Required behavior:

- Do not treat an earlier run as current just because it exists
- Do not summarize from a previously generated markdown report by default
- Do not reuse stale review handoffs or click-point outputs by default
- If you intentionally reuse an older run, state that explicitly and explain why
- A run is not complete unless it produces fresh files inside its own run directory
- The final report must point to the fresh run directory created for this invocation
- If no fresh `manifest.json` or equivalent run-level capture index exists, treat the run as incomplete

### 3. Collect A Bounded Sample

Collect a small but representative sample before scaling up.

Minimum per run:

- 10-20 posts for a first-pass summary
- Expand only if the first sample is too noisy or the user asked for broader coverage

Capture at least:

- Note URL or note identifier
- Title if present
- Author handle or display name
- Publish time
- Main body text and visible tags
- Visible engagement counts
- Topic or query variant that surfaced the post
- Collection timestamp
- Screenshot path for each captured detail page
- Screenshot capture metadata path for each captured detail page when available

Avoid storing more personal data than needed for the summary task.

### 4. Extract From Screenshots First

When detail screenshots are available, the agent should read the screenshots directly and extract:

- post title or headline
- author identity as visible on screen
- main text content
- visible tags
- visible interaction counts
- any obvious content type or source cues such as official notices, reposts, screenshots of documents, or personal experience sharing

If any machine-extracted text conflicts with what is visible in the screenshot, trust the screenshot interpretation.

Do not make OCR a required dependency for this step.
If OCR exists in the workspace, it may be used only for coarse navigation support and never as the authoritative source for post meaning.

### 5. Normalize And Deduplicate

Use `scripts/normalize_posts.py` to convert raw records from either entry point into a common schema.
The script accepts JSON or JSONL and emits canonical JSONL for downstream analysis.

Deduplicate primarily by:

- Note ID
- Canonical URL
- High text overlap when IDs are missing

Read [references/output-schema.md](./references/output-schema.md) for field definitions and output expectations.

### 6. Summarize For Decision-Making

Produce a summary that is useful for a human operator, not just a bag of excerpts.

Use the agent's native multimodal reasoning over captured screenshots as the primary extraction path for post understanding and final summarization.
Do not assume a separately deployed VLM service exists.

Include:

- Topic overview in 3-5 sentences
- Major subthemes
- Repeated claims, pain points, or recommendations
- Representative posts with URLs or identifiers
- Basic quantitative signals such as most common tags or top-engagement posts
- Collection limitations, likely bias, and missing coverage

If the evidence base is small or skewed, say that plainly.

When screenshots are the main evidence, the summary should reflect what is visually confirmed instead of over-committing to OCR-extracted wording.

## Execution Notes

Keep the skill high-level and let the current workspace supply the concrete automation implementation.
If the workspace already contains local `rednote` macOS automation scripts, adapt those instead of recreating them.

The preferred workspace pattern is:

1. `prepare_*` script opens search and captures a page screenshot
2. the agent inspects the screenshot and returns click points
3. `collect_*_from_points.py` clicks those points and captures detail screenshots
4. the agent reads the resulting screenshots and writes the summary

Legacy paths such as standalone files under `artifacts/rednote-detail-ocr/` or `artifacts/reports/` do not by themselves satisfy the skill output contract.
They may exist as debug byproducts, but the skill still must assemble a fresh run-scoped evidence bundle under `artifacts/runs/<timestamp>-<topic>.../`.

When verifying this skill with a minimally informed subagent, success requires proof that the subagent created a fresh run and used newly created artifacts from that run.

When no implementation exists yet, the first useful deliverable is:

1. A probe script for local app availability and permissions
2. A search-page navigation script
3. A raw capture format for detail screenshots
4. A screenshot-first extraction step using the agent's multimodal reasoning
5. A normalized JSONL output
6. A summary report markdown file

## Deliverables

Unless the user asks for a different format, return:

- The local app workflow used
- The sample size and coverage window
- The screenshot artifacts used as evidence
- The evidence bundle path such as `artifacts/runs/<timestamp>-<topic>/manifest.json`
- A concise markdown summary
- A short note on blockers and what would improve coverage next

If any of those run-scoped artifacts are missing, say the run is incomplete instead of presenting it as a successful collection.
