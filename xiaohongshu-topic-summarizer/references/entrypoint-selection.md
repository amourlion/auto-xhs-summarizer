# Entrypoint Selection

## Goal

Choose the lowest-friction path that can reliably produce a bounded sample for a Xiaohongshu topic.

## Candidate Paths

### Playwright Web Flow

Strengths:

- Easier DOM inspection and selector debugging
- Faster iteration in a desktop browser
- Simpler artifact capture with screenshots and HTML snapshots

Weaknesses:

- Search and detail pages may require login
- Some content or ranking behavior may differ from mobile
- Anti-automation friction may appear earlier

Choose this path when a short probe can:

- Open the site
- Reach search or topic results
- Open at least 3 posts
- Extract text, author, time, and engagement signals

### Local Mobile App Flow

Strengths:

- Closer to the primary user experience
- Some topics or interactions may be easier to access in-app
- Can be a fallback when web selectors or web coverage are poor

Weaknesses:

- Tooling setup is usually heavier
- UI automation is slower and more brittle
- Text extraction may depend on accessibility tree quality or OCR

Choose this path when:

- A controllable app automation path already exists locally
- The web flow fails to surface enough usable posts
- The app exposes a more reliable search or topic page

## Probe Checklist

For each path, collect the same evidence:

1. Openability: Can the browser or app be launched and controlled
2. Reachability: Can the requested topic page or search results be reached
3. Extractability: Can core fields be captured with acceptable effort
4. Stability: Are selectors or UI nodes stable across multiple posts
5. Throughput: Can at least 10 posts be collected without repeated manual rescue

## Decision Rule

Prefer the path with the best combination of:

- Working today on the current machine
- Reliable field extraction
- Lower setup and maintenance cost
- Better topic coverage for the requested query

If neither path is viable, stop after the probe and report what failed.
