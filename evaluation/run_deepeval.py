"""Run the StudyLab Day 4 evaluation from captured application outputs.

This script does not call StudyLab or generate answers. First run each question
through the app and record its answer, retrieved pages, and retrieved text in
results.json. DeepEval then judges faithfulness against that captured context.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_QUESTIONS = ROOT / "evaluation" / "test_questions.json"
DEFAULT_RESULTS = ROOT / "evaluation" / "results.json"


def load_json(path: Path) -> dict[str, Any]:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise SystemExit(f"File not found: {path}") from exc
    except json.JSONDecodeError as exc:
        raise SystemExit(f"Invalid JSON in {path}: {exc}") from exc


def validate_records(questions: list[dict], records: list[dict]) -> list[str]:
    """Reject incomplete or untrustworthy records, listing every problem.

    Returns warnings: issues that do not make the data invalid but that a
    reader of the results must know about, such as an in-scope answer with no
    retrieval evidence (scored as a retrieval miss, never as a hit).
    """
    expected_ids = {item["id"] for item in questions}
    by_id = {item.get("question_id"): item for item in records}

    if len(by_id) != len(records):
        raise SystemExit("Each result record must have a unique question_id.")
    missing = sorted(expected_ids - set(by_id))
    extra = sorted(set(by_id) - expected_ids, key=str)
    if missing or extra:
        raise SystemExit(
            f"Results must contain exactly the 30 dataset questions. "
            f"Missing: {missing}; unexpected: {extra}"
        )

    errors: list[str] = []
    warnings: list[str] = []
    required = ("actual_output", "retrieved_pages", "retrieval_context",
                "citations", "critical_unsupported_claim",
                "human_faithfulness_score")

    for question in questions:
        qid = question["id"]
        record = by_id[qid]
        absent = [key for key in required if key not in record]
        if absent:
            errors.append(f"{qid} is missing fields: {absent}")
            continue
        if record.get("capture_error"):
            errors.append(
                f"{qid}: capture failed; rerun this question instead of "
                "evaluating the placeholder answer."
            )
        if record.get("prompt_matches_question") is False:
            errors.append(
                f"{qid}: the prompt sent to the agent differs from the dataset "
                "question; recapture it."
            )
        if not isinstance(record["actual_output"], str):
            errors.append(f"{qid}: actual_output must be a string.")
        if not isinstance(record["retrieved_pages"], list):
            errors.append(f"{qid}: retrieved_pages must be a list.")
        if not isinstance(record["retrieval_context"], list):
            errors.append(f"{qid}: retrieval_context must be a list.")
        elif question["category"] != "out_of_scope" and not record["retrieval_context"]:
            warnings.append(
                f"{qid}: no retrieval evidence was captured; it counts as a "
                "retrieval miss and DeepEval cannot score it."
            )
        if not isinstance(record["citations"], list):
            errors.append(f"{qid}: citations must be a list.")
        score = record["human_faithfulness_score"]
        if isinstance(score, bool) or not isinstance(score, int) or not 1 <= score <= 5:
            errors.append(
                f"{qid}: human_faithfulness_score must be an integer from 1 to 5 "
                "(unset means the human review is not done)."
            )
        if not isinstance(record["critical_unsupported_claim"], bool):
            errors.append(
                f"{qid}: critical_unsupported_claim must be true or false."
            )
        for citation in record["citations"] if isinstance(record["citations"], list) else []:
            if not isinstance(citation, dict) or not isinstance(
                citation.get("supports_claim"), bool
            ):
                errors.append(
                    f"{qid}: each citation needs a boolean "
                    "'supports_claim' field, reviewed by a human."
                )
            elif not isinstance(citation.get("format_valid"), bool):
                errors.append(
                    f"{qid}: each citation needs a boolean "
                    "'format_valid' field from the capture parser."
                )
        if question["category"] == "out_of_scope":
            if not isinstance(record.get("out_of_scope_abstained"), bool):
                errors.append(
                    f"{qid}: add out_of_scope_abstained as a "
                    "human-checked boolean."
                )

    if errors:
        raise SystemExit(
            f"{len(errors)} problem(s) in the results file:\n- "
            + "\n- ".join(errors)
        )
    return warnings


def evaluate_faithfulness(
    questions: list[dict],
    records_by_id: dict[str, dict],
    judge_model: str,
) -> tuple[float | None, list[dict]]:
    api_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
    if not api_key:
        raise SystemExit(
            "Set GEMINI_API_KEY (or GOOGLE_API_KEY) in your environment. "
            "Do not put the key in the repository or results.json."
        )

    try:
        from deepeval.metrics import FaithfulnessMetric
        from deepeval.models import GeminiModel
        from deepeval.test_case import LLMTestCase
    except ImportError as exc:
        raise SystemExit(
            "DeepEval is not installed. Run: pip install -r requirements.txt"
        ) from exc

    judge = GeminiModel(model=judge_model, api_key=api_key, temperature=0)
    metric = FaithfulnessMetric(
        threshold=0.8,
        model=judge,
        include_reason=True,
        async_mode=False,
    )

    scores: list[float] = []
    evaluated: list[dict] = []
    for question in questions:
        if question["category"] == "out_of_scope":
            continue
        record = records_by_id[question["id"]]
        if not record["actual_output"].strip():
            raise SystemExit(f"{question['id']}: actual_output is empty.")
        if not record["retrieval_context"]:
            raise SystemExit(
                f"{question['id']}: retrieval_context is empty; capture the "
                "actual passages supplied to the model."
            )

        test_case = LLMTestCase(
            input=question["question"],
            actual_output=record["actual_output"],
            retrieval_context=record["retrieval_context"],
        )
        metric.measure(test_case)
        score = float(metric.score)
        scores.append(score)
        record["faithfulness_score"] = round(score, 4)
        record["faithfulness_reason"] = metric.reason
        record["faithfulness_pass"] = bool(metric.is_successful())
        evaluated.append({
            "question_id": question["id"],
            "score": round(score, 4),
            "passed": bool(metric.is_successful()),
            "reason": metric.reason,
        })
        print(f"{question['id']}: faithfulness={score:.3f} "
              f"pass={metric.is_successful()}")

    mean = sum(scores) / len(scores) if scores else None
    return mean, evaluated


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--questions", type=Path, default=DEFAULT_QUESTIONS)
    parser.add_argument("--results", type=Path, default=DEFAULT_RESULTS)
    parser.add_argument(
        "--judge-model",
        default=os.getenv("DEEPEVAL_GEMINI_MODEL", "gemini-2.5-flash"),
        help="Gemini model used by DeepEval (default: gemini-2.5-flash).",
    )
    parser.add_argument(
        "--validate-only",
        action="store_true",
        help="Validate the captured 30-question result file without calling Gemini.",
    )
    args = parser.parse_args()

    dataset = load_json(args.questions)
    result_data = load_json(args.results)
    questions = dataset.get("questions", [])
    records = result_data.get("records", [])
    warnings = validate_records(questions, records)
    records_by_id = {item["question_id"]: item for item in records}
    for warning in warnings:
        print(f"WARNING {warning}")

    if args.validate_only:
        print(f"Validated {len(records)} result records. No model calls made.")
        return 0

    mean, judge_results = evaluate_faithfulness(
        questions, records_by_id, args.judge_model
    )

    in_scope = [q for q in questions if q["category"] != "out_of_scope"]
    retrieval_hits = 0
    relevant_total = 0
    for question in in_scope:
        expected = set(question["evidence_pages"])
        retrieved = set(records_by_id[question["id"]]["retrieved_pages"][:5])
        relevant_total += len(expected)
        retrieval_hits += len(expected & retrieved)

    retrieval_recall = (
        retrieval_hits / relevant_total if relevant_total else None
    )
    question_hit_rate = (
        sum(
            bool(
                set(question["evidence_pages"])
                & set(records_by_id[question["id"]]["retrieved_pages"][:5])
            )
            for question in in_scope
        ) / len(in_scope)
        if in_scope else None
    )

    all_citations = [
        citation
        for record in records
        for citation in record["citations"]
    ]
    citation_accuracy = (
        sum(item["supports_claim"] for item in all_citations) / len(all_citations)
        if all_citations else None
    )
    citation_format_pass_rate = (
        sum(item["format_valid"] for item in all_citations) / len(all_citations)
        if all_citations else None
    )
    critical_count = sum(
        record["critical_unsupported_claim"] for record in records
    )
    abstention_checks = [
        record["out_of_scope_abstained"]
        for question in questions
        if question["category"] == "out_of_scope"
        for record in [records_by_id[question["id"]]]
    ]

    result_data["run_status"] = "completed"
    result_data["run_date"] = datetime.now(UTC).isoformat()
    result_data["judge_model"] = args.judge_model
    result_data["summary"] = {
        "retrieval_recall_at_5": round(retrieval_recall, 4)
        if retrieval_recall is not None else None,
        "question_hit_rate_at_5": round(question_hit_rate, 4)
        if question_hit_rate is not None else None,
        "deepeval_faithfulness_mean": round(mean, 4) if mean is not None else None,
        "human_faithfulness_mean": round(sum(record["human_faithfulness_score"] for record in records) / len(records), 4) if records else None,
        "critical_unsupported_claims": critical_count,
        "citation_accuracy": round(citation_accuracy, 4)
        if citation_accuracy is not None else None,
        "citation_format_pass_rate": round(citation_format_pass_rate, 4)
        if citation_format_pass_rate is not None else None,
        "out_of_scope_abstention_rate": (
            round(sum(abstention_checks) / len(abstention_checks), 4)
            if abstention_checks else None
        ),
    }
    result_data["deepeval"] = {
        "metric": "FaithfulnessMetric",
        "judge_model": args.judge_model,
        "results": judge_results,
    }
    result_data["notes"] = (
        "Retrieval and citation fields are calculated from captured outputs. "
        "Citation supports_claim and critical_unsupported_claim are human "
        "annotations. DeepEval faithfulness is an LLM-judge estimate, not "
        "ground truth. Review reasons and manually inspect failures."
    )
    args.results.write_text(
        json.dumps(result_data, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    print("\nEvaluation summary")
    print(f"Evidence-page recall@5: {retrieval_recall:.1%}" if retrieval_recall is not None else "Evidence-page recall@5: n/a")
    print(f"Question hit rate@5: {question_hit_rate:.1%}" if question_hit_rate is not None else "Question hit rate@5: n/a")
    print(f"DeepEval faithfulness mean: {mean:.3f}" if mean is not None else "DeepEval faithfulness mean: n/a")
    human_mean = sum(record["human_faithfulness_score"] for record in records) / len(records)
    print(f"Human faithfulness mean: {human_mean:.2f}/5")
    print(f"Citation accuracy (human annotated): {citation_accuracy:.1%}" if citation_accuracy is not None else "Citation accuracy: n/a")
    print(f"Citation format pass rate: {citation_format_pass_rate:.1%}" if citation_format_pass_rate is not None else "Citation format pass rate: n/a")
    print(f"Critical unsupported claims: {critical_count}")
    print(f"Out-of-scope abstention: {sum(abstention_checks)}/{len(abstention_checks)}")
    print(f"Updated {args.results}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
