# Historical evaluation captures

Files here are kept exactly as exported. Do not edit them, even to fix
mistakes: they are the record of what StudyLab actually produced.

## 2026-12-17_capture_pre_pr10.json

- Original name: `studylab_evaluation_capture_final.json`, exported from the
  Agent Mode capture panel on 2026-12-17.
- SHA-256: `5032a405d34fda8ec94d80eb04bbd83ba3c498167dec95f8c1e7dab7cbccd522`
- 30 records (N01–N15, H01–H10, O01–O05), no duplicates,
  `run_status: capture_complete`. Human-review fields are unset.

What is known about it, and how:

- **Code version (inferred, not recorded).** The file has no `model`,
  `prompt_version` or source-document stamp. Its shape (citations with
  `format_valid`, a computed `run_status`, no `tool_calls` or `trace`) matches
  the capture code between commits `a5cdb36` and `fdf5518`, so it predates the
  prompt and retrieval changes merged in PR 10.
- **Out-of-scope retrieval.** For O01–O04 the recorded pages are
  `[1, 3, 6, 9, 12, 15, 18]`. These are not search hits: the retriever of that
  version spread samples across the document when no page matched the query.
  Current code returns no passages in that case.
- **Page numbers.** Citations use 1-based PDF page order. The slides' printed
  footer numbers are one higher than the PDF page (PDF page 3 is printed as 4),
  so check citations against the PDF page, not the printed number.

Because the run is not stamped, a fresh capture with the current code is needed
before reporting results for the current version of StudyLab.
