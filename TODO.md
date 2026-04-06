# TODO

- Replace the current OCR-heavy extraction path with a higher-performance OCR model for search-page and detail-page parsing.
- Make screenshot-first, multimodal extraction the default post-understanding path; keep OCR only for search-page filtering, indexing, and small-gap recovery.
- Keep the current macOS `rednote` automation as the navigation layer, but decouple navigation from content extraction so OCR and multimodal understanding backends can be swapped easily.
