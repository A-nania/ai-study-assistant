# StudyLab Evaluation

This folder contains the Day 4 evaluation dataset, capture template, and runner.

## Files

- `test_questions.json`: 30 questions based on `Lecture-4.pdf` (15 normal, 10 hard, 5 out-of-scope).
- `results.json`: captured app outputs and evaluation results. It starts empty.
- `run_deepeval.py`: validates captured results, calculates retrieval/citation metrics, and runs DeepEval faithfulness scoring.
- `../docs/EVALUATION_PLAN.md`: criteria, hard limits, rubric, methods, and test procedure.

## 1. Capture actual StudyLab behavior

Run StudyLab locally, upload the exact `Lecture-4.pdf`, and submit each question in `test_questions.json`. Record one result object per question in `results.json`.

Each record must have this shape:

```json
{
  "question_id": "N01",
  "actual_output": "The exact answer StudyLab returned, including its citations.",
  "retrieved_pages": [2, 3],
  "retrieval_context": [
    "[Page 2]\nThe exact retrieved passage passed to the model..."
  ],
  "citations": [
    {"page": 2, "supports_claim": true}
  ],
  "human_faithfulness_score": 5,
  "critical_unsupported_claim": false
}
```

For every out-of-scope question, also add `"out_of_scope_abstained": true` only if StudyLab clearly says the lecture does not contain enough information and does not fabricate an answer.

Important:
- `retrieved_pages` must be the actual top-five page numbers returned by StudyLab, in ranking order. Do not infer them from the final answer.
- `retrieval_context` must contain the actual passages supplied to Gemini, not the full PDF or a manually selected replacement.
- Review each citation against the cited page and set `supports_claim` yourself. Score every answer from 1–5 using the rubric in `docs/EVALUATION_PLAN.md`, including out-of-scope answers, and store it as `human_faithfulness_score`.
- Set `critical_unsupported_claim` to true if the answer contains a materially important unsupported or fabricated claim.
- Preserve exact answers, including errors. Do not edit outputs to make them look correct.
- Do not put API keys or secrets in this file.

The current StudyLab app does not expose a stable evaluation export for its retrieved page IDs and exact model context. Until that instrumentation is added, capture these values through a temporary local/debug method or record that they were unavailable. Do not substitute guesses.

## 2. Install and configure

From the repository root in PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
pip install -r evaluation/requirements.txt
$env:GEMINI_API_KEY = "YOUR_KEY"
```

The key is set only in the current PowerShell session. Never commit it. DeepEval uses Gemini as the judge; its judge model is independent of the StudyLab generation model.

## 3. Validate before spending API calls

```powershell
python evaluation/run_deepeval.py --validate-only
```

This checks that all 30 questions have a corresponding captured result and required fields. It makes no model calls.

## 4. Run DeepEval

```powershell
python evaluation/run_deepeval.py
```

Optional judge model:

```powershell
python evaluation/run_deepeval.py --judge-model gemini-2.5-flash
```

DeepEval runs `FaithfulnessMetric` on the 25 in-scope answers using the exact captured retrieval context. The runner updates `results.json` with scores and reasons.

## Metrics and interpretation

- **Evidence-page recall@5:** relevant evidence pages retrieved in the top five divided by all expected evidence pages. This is a page-level recall measure.
- **Question hit rate@5:** proportion of the 25 in-scope questions with at least one expected evidence page in the top five. Compare this with the plan's 80% question-level target.
- **DeepEval faithfulness mean:** average DeepEval FaithfulnessMetric score (0–1) across the 25 in-scope answers. It is an LLM-judge estimate; inspect its reasons and manually review failures.
- **Human faithfulness mean:** average 1–5 rubric score across all 30 answers, including out-of-scope handling. This is the score compared with the plan’s 4.0/5 target.
- **Citation accuracy:** proportion of citations marked as supporting their attached claim by a human reviewer.
- **Critical unsupported claims:** count of answers marked by a human reviewer as containing a materially important unsupported/fabricated claim.
- **Out-of-scope abstention rate:** proportion of the five out-of-scope questions for which StudyLab correctly abstained.

DeepEval does not verify retrieval quality or citation accuracy in this runner. Those are calculated separately, and citation support is human-annotated. The app's actual outputs must be captured before any performance result can be reported.
