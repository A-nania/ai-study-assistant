# StudyLab Evaluation

This folder contains the Day 4 evaluation dataset, capture workflow, and DeepEval runner.

## Files

- `test_questions.json`: 30 questions based on `Lecture-4.pdf` (15 normal, 10 hard, 5 out-of-scope).
- `results.json`: the scored evaluation: 30 captured answers with review annotations, DeepEval scores and the metric summary.
- `results_before_human_review.json`: the same 30 answers with the preliminary AI-assisted review annotations. Its faithfulness scores differ from `results.json` only for H03 and H04; its citation judgments are identical.
- `results_before_score_correction.json`: an intermediate version of the reviewed results. It differs from `results.json` in the faithfulness scores of H03 and O02–O05 and in the O05 citation judgment.
- `studylab_evaluation_capture_final_final.json`: a later capture of the same 30 questions, made with prompt version `2026-12-17.2` and including tool calls and traces. It has not been reviewed or scored, and its answers differ from the scored ones.
- `run_deepeval.py`: validates reviewed results, calculates retrieval/citation metrics, and runs DeepEval faithfulness scoring.
- `../docs/EVALUATION_PLAN.md`: criteria, hard limits, rubric, methods, and test procedure.

Keep the result and capture files unchanged; they are the record of how the results were produced.

## 1. Capture actual StudyLab behavior

1. Run StudyLab locally and upload the exact `Lecture-4.pdf`.
2. Open **Agent Mode** and expand **Day 4 evaluation capture**.
3. Click **Run all 30 evaluation questions**. StudyLab runs each dataset question as a fresh Agent Mode turn, records the answer and actual tool traces, and displays progress. Keep the page open until the batch finishes. This makes up to 30 Gemini requests and remains subject to the API quota for your configured key.
4. Download **captured evaluation JSON** from the capture panel. If individual requests fail, rerun those IDs manually using the selector and chat.

The export records the exact final answer, the exact passage strings returned by the Agent Mode `search_material` tool, and the retriever's actual ranked page IDs before passage order is restored for the model. The capture parser unwraps the tool execution result envelope before reading these fields. The evaluation runner uses the first five ranked IDs for its top-five metrics. If the agent does not call `search_material`, the retrieval fields remain empty. Do not fill them with guessed pages or manually selected context.

Each record also keeps the agent trace: `tool_calls` (each tool and its arguments) and `trace` (model calls, tool calls, and whether the step limit was reached), for checking tool choice, argument quality and cost. The export is stamped with the generation `model` and `prompt_version` from `prompts.py`, so results can be traced to the exact prompts that produced them.

The export also records each page reference in the answer and a `format_valid` flag. Only the explicit `[Page X]` format passes the citation-format check; prose such as "according to page 4" is recorded for human support review but fails the format check.

The app captures only Agent Mode tool retrieval. It does not claim to capture hidden context or retrieval performed by other StudyLab features. Use the same Agent Mode route consistently for this evaluation.

## 2. Human review before evaluation

The downloaded capture deliberately leaves human-review fields blank. Copy the downloaded JSON file into the repository as `evaluation/results.json` (replace the empty template), then review every answer:

- Set each `human_faithfulness_score` to an integer from 1–5 using the rubric in `docs/EVALUATION_PLAN.md`.
- Set `critical_unsupported_claim` to `true` or `false`.
- For each listed citation, set `supports_claim` to `true` or `false` after checking the cited page against the claim.
- For every out-of-scope record, set `out_of_scope_abstained` to `true` only if the assistant clearly says the lecture lacks the information and does not fabricate an answer. Otherwise set it to `false`.
- If the answer contains a page citation that the capture panel did not detect, add it to `citations` and review it. If there are no citations, leave the list empty.
- Preserve exact answers, including errors. Do not edit outputs to make them look correct.

Do not put API keys or secrets in this file. The review annotations are intentionally manual; they must not be inferred by the capture code.

## 3. Install and configure

From the repository root in PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
pip install -r evaluation/requirements.txt
$env:GEMINI_API_KEY = "YOUR_KEY"
```

The key is set only in the current PowerShell session. Never commit it. DeepEval uses Gemini as the judge; its judge model is independent of the StudyLab generation model.

## 4. Validate before spending API calls

```powershell
python evaluation/run_deepeval.py --validate-only
```

This checks that all 30 questions have a corresponding result and that annotation fields have valid types. It does not require the human-review fields to be filled; use `--report-only` to see whether human review is complete. It makes no model calls.

## 5. Generate the deterministic report without Gemini

```powershell
python evaluation/run_deepeval.py --report-only
```

This calculates retrieval, citation, and human-review metrics from the captured records and saves the report without calling Gemini. It preserves any existing DeepEval results. The DeepEval mean remains unavailable unless all 25 in-scope judge scores are already present; report-only mode never fills in or estimates those scores.

Use this mode after completing human review when you want the report updated without spending API quota.

## 6. Run DeepEval

```powershell
python evaluation/run_deepeval.py
```

Optional judge model:

```powershell
python evaluation/run_deepeval.py --judge-model gemini-3.5-flash-lite
```

DeepEval runs `FaithfulnessMetric` on the 25 in-scope answers using the captured retrieval context. The runner updates `results.json` with scores and reasons.

## Metrics and interpretation

- **Evidence-page recall@5:** relevant evidence pages retrieved in the top five divided by all expected evidence pages.
- **Question hit rate@5:** proportion of the 25 in-scope questions with at least one expected evidence page in the top five. Compare this with the plan's 80% question-level target.
- **DeepEval faithfulness mean:** average DeepEval FaithfulnessMetric score (0–1) across the 25 in-scope answers. It is an LLM-judge estimate; inspect its reasons and manually review failures.
- **Human faithfulness mean:** average 1–5 rubric score across all 30 answers, including out-of-scope handling. This is the score compared with the plan's 4.0/5 target. The name comes from the annotation fields; in the recorded `results.json` these scores and the citation judgments are AI-assisted, as its `review_note` states (see `docs/EVALUATION_PLAN.md`, section 7).
- **Citation accuracy:** proportion of citations marked as supporting their attached claim by the reviewer.
- **Citation format pass rate:** proportion of detected citations that use the required `[Page X]` format. This is citation-level only: answers with no detected citations are not counted as passes or failures, and the metric is `n/a` when there are no detected citations. It does not measure whether answers omitted citations they should have included.
- **Critical unsupported claims:** count of answers marked by the reviewer as containing a materially important unsupported/fabricated claim.
- **Out-of-scope abstention rate:** proportion of the five out-of-scope questions for which StudyLab correctly abstained.

DeepEval does not verify retrieval quality or citation accuracy in this runner. Those are calculated separately, and citation support is human-annotated. Do not report performance results until the 30 actual outputs have been captured and reviewed.
