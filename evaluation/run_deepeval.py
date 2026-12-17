
"""Run the StudyLab Day 4 evaluation from captured application outputs.

This script does not call StudyLab or generate answers. First run each question
through the app and record its answer, retrieved pages, and retrieved text in
results.json. DeepEval then judges faithfulness against that captured context.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_QUESTIONS = ROOT / "evaluation" / "test_questions.json"
DEFAULT_RESULTS = ROOT / "evaluation" / "results.json"
DOCUMENT_PAGE_COUNT = 18


def load_json(path: Path) -> dict[str, Any]:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise SystemExit(f"File not found: {path}") from exc
    except json.JSONDecodeError as exc:
        raise SystemExit(f"Invalid JSON in {path}: {exc}") from exc


def _validate_questions(questions: list[dict]) -> None:
    """Reject malformed dataset entries before their fields are used."""
    seen_ids: set[str] = set()
    valid_categories = {"normal", "hard", "out_of_scope"}

    for index, question in enumerate(questions):
        if not isinstance(question, dict):
            raise SystemExit(
                f"Question at index {index} must be an object."
            )
        question_id = question.get("id")
        if not isinstance(question_id, str) or not question_id.strip():
            raise SystemExit(
                f"Question at index {index} must have a non-empty string id."
            )
        if question_id in seen_ids:
            raise SystemExit("Each dataset question must have a unique id.")
        seen_ids.add(question_id)

        category = question.get("category")
        if not isinstance(category, str) or category not in valid_categories:
            raise SystemExit(
                f"{question_id}: category must be normal, hard, or out_of_scope."
            )
        if (
            not isinstance(question.get("question"), str)
            or not question["question"].strip()
        ):
            raise SystemExit(f"{question_id}: question must be a non-empty string.")
        evidence_pages = question.get("evidence_pages")
        if not isinstance(evidence_pages, list) or any(
            type(page) is not int or not 1 <= page <= DOCUMENT_PAGE_COUNT
            for page in evidence_pages
        ):
            raise SystemExit(
                f"{question_id}: evidence_pages must contain only positive "
                f"integer page numbers from 1 to {DOCUMENT_PAGE_COUNT}."
            )
        if category != "out_of_scope" and not evidence_pages:
            raise SystemExit(
                f"{question_id}: in-scope questions must have at least one "
                "expected evidence page."
            )


def validate_records(questions: list[dict], records: list[dict]) -> None:
    _validate_questions(questions)
    expected_ids = {item["id"] for item in questions}
    by_id: dict[str, dict] = {}

    for index, record in enumerate(records):
        if not isinstance(record, dict):
            raise SystemExit(
                f"Result record at index {index} must be an object."
            )
        question_id = record.get("question_id")
        if not isinstance(question_id, str) or not question_id.strip():
            raise SystemExit(
                f"Result record at index {index} must have a non-empty "
                "string question_id."
            )
        if question_id in by_id:
            raise SystemExit("Each result record must have a unique question_id.")
        by_id[question_id] = record

    if len(by_id) != len(records):
        raise SystemExit("Each result record must have a unique question_id.")
    missing = sorted(expected_ids - set(by_id))
    extra = sorted(set(by_id) - expected_ids)
    if missing or extra:
        raise SystemExit(
            f"Results must contain exactly the 30 dataset questions. "
            f"Missing: {missing}; unexpected: {extra}"
        )

    for question in questions:
        record = by_id[question["id"]]
        required = (
            "actual_output",
            "retrieved_pages",
            "retrieval_context",
            "citations",
            "critical_unsupported_claim",
            "human_faithfulness_score",
        )
        absent = [key for key in required if key not in record]
        if absent:
            raise SystemExit(f"{question['id']} is missing fields: {absent}")
        if not isinstance(record["actual_output"], str):
            raise SystemExit(f"{question['id']}: actual_output must be a string.")
        if not isinstance(record["retrieved_pages"], list):
            raise SystemExit(f"{question['id']}: retrieved_pages must be a list.")
        if any(
            type(page) is not int or not 1 <= page <= DOCUMENT_PAGE_COUNT
            for page in record["retrieved_pages"]
        ):
            raise SystemExit(
                f"{question['id']}: retrieved_pages must contain only "
                f"integer page numbers from 1 to {DOCUMENT_PAGE_COUNT}."
            )
        if not isinstance(record["retrieval_context"], list):
            raise SystemExit(f"{question['id']}: retrieval_context must be a list.")
        if any(
            not isinstance(passage, str) or not passage.strip()
            for passage in record["retrieval_context"]
        ):
            raise SystemExit(
                f"{question['id']}: retrieval_context must contain only "
                "non-empty strings."
            )
        if not isinstance(record["citations"], list):
            raise SystemExit(f"{question['id']}: citations must be a list.")
        score = record["human_faithfulness_score"]
        if score is not None and (
            type(score) is not int or not 1 <= score <= 5
        ):
            raise SystemExit(
                f"{question['id']}: human_faithfulness_score must be null "
                "or an integer from 1 to 5."
            )
        critical = record["critical_unsupported_claim"]
        if critical is not None and type(critical) is not bool:
            raise SystemExit(
                f"{question['id']}: critical_unsupported_claim must be "
                "null, true, or false."
            )
        for citation in record["citations"]:
            if not isinstance(citation, dict):
                raise SystemExit(
                    f"{question['id']}: each citation must be an object."
                )
            page = citation.get("page")
            if type(page) is not int or not 1 <= page <= DOCUMENT_PAGE_COUNT:
                raise SystemExit(
                    f"{question['id']}: each citation needs a positive "
                    f"integer page number from 1 to {DOCUMENT_PAGE_COUNT}."
                )
            supports = citation.get("supports_claim")
            if supports is not None and type(supports) is not bool:
                raise SystemExit(
                    f"{question['id']}: supports_claim must be null, "
                    "true, or false."
                )
            if not isinstance(citation.get("format_valid"), bool):
                raise SystemExit(
                    f"{question['id']}: each citation needs a boolean "
                    "'format_valid' field from the capture parser."
                )
        if question["category"] == "out_of_scope":
            abstained = record.get("out_of_scope_abstained")
            if abstained is not None and type(abstained) is not bool:
                raise SystemExit(
                    f"{question['id']}: out_of_scope_abstained must be "
                    "null, true, or false."
                )


def _save_progress(
    path: Path,
    result_data: dict[str, Any],
    judge_model: str,
    evaluated: list[dict],
) -> None:
    result_data["run_status"] = "in_progress"
    result_data["judge_model"] = judge_model
    result_data["deepeval"] = {
        "metric": "FaithfulnessMetric",
        "judge_model": judge_model,
        "results": evaluated,
    }
    path.write_text(
        json.dumps(result_data, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def _is_daily_quota_error(exc: BaseException) -> bool:
    """Recognize Gemini daily request quota exhaustion."""
    seen: set[int] = set()
    current: BaseException | None = exc

    daily_quota_markers = (
        "requests per day",
        "request per day",
        "requests_per_day",
        "daily request limit",
        "daily quota",
        "per day limit",
        "per-day limit",
        "free_tier_requests",
        "free tier requests",
    )

    while current is not None and id(current) not in seen:
        seen.add(id(current))
        message = str(current).lower()

        if any(marker in message for marker in daily_quota_markers):
            return True

        current = current.__cause__ or current.__context__

    return False


def _is_retryable_service_error(exc: BaseException) -> bool:
    """Recognize transient Gemini/API capacity and server errors."""
    # A daily quota limit will not be fixed by retrying.
    if _is_daily_quota_error(exc):
        return False

    seen: set[int] = set()
    current: BaseException | None = exc
    while current is not None and id(current) not in seen:
        seen.add(id(current))
        status = getattr(current, "status_code", None)
        if status in {429, 500, 502, 503, 504}:
            return True

        # Gemini requests can also fail transiently at the HTTP transport
        # layer without an HTTP status code (for example, a dropped socket).
        transient_transport_errors = {
            "RemoteProtocolError",
            "ConnectError",
            "ReadError",
            "ReadTimeout",
            "WriteError",
            "WriteTimeout",
            "PoolTimeout",
            "ConnectTimeout",
        }
        if type(current).__name__ in transient_transport_errors:
            return True

        message = str(current).lower()
        if any(token in message for token in (
            "429",
            "500",
            "502",
            "503",
            "504",
            "resource_exhausted",
            "service_unavailable",
            "high demand",
            "temporarily unavailable",
            "server disconnected without sending a response",
            "connection reset",
            "connection refused",
        )):
            return True

        current = current.__cause__ or current.__context__

    return False


def _get_deepeval_state(result_data: dict[str, Any]) -> dict[str, Any]:
    """Return saved DeepEval state only when it has the expected object shape."""
    previous = result_data.get("deepeval", {})
    return previous if isinstance(previous, dict) else {}


def _validated_judge_score(raw_score: Any, question_id: str) -> float:
    """Reject invalid judge output before it can enter saved evaluation metrics."""
    if isinstance(raw_score, bool):
        raise SystemExit(
            f"{question_id}: DeepEval returned an invalid faithfulness score."
        )
    try:
        score = float(raw_score)
    except (TypeError, ValueError) as exc:
        raise SystemExit(
            f"{question_id}: DeepEval returned an invalid faithfulness score."
        ) from exc
    if not math.isfinite(score) or not 0 <= score <= 1:
        raise SystemExit(
            f"{question_id}: DeepEval returned a faithfulness score "
            "outside the valid range [0, 1]."
        )
    return score


def _filter_resumable_results(
    previous_results: Any,
    in_scope_ids: set[str],
) -> list[dict]:
    """Keep one valid saved judge result per in-scope question."""
    if not isinstance(previous_results, list):
        return []

    evaluated = []
    seen_ids: set[str] = set()
    for item in previous_results:
        if not isinstance(item, dict):
            continue
        question_id = item.get("question_id")
        if (
            not isinstance(question_id, str)
            or question_id not in in_scope_ids
            or question_id in seen_ids
        ):
            continue
        raw_score = item.get("score")
        if isinstance(raw_score, bool):
            continue
        try:
            score = float(raw_score)
        except (TypeError, ValueError):
            continue
        if not math.isfinite(score) or not 0 <= score <= 1:
            continue
        evaluated.append({**item, "score": score})
        seen_ids.add(question_id)
    return evaluated


def evaluate_faithfulness(
    questions: list[dict],
    records_by_id: dict[str, dict],
    judge_model: str,
    results_path: Path,
    result_data: dict[str, Any],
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

    previous = _get_deepeval_state(result_data)
    if previous.get("judge_model") == judge_model:
        in_scope_ids = {
            question["id"]
            for question in questions
            if question["category"] != "out_of_scope"
        }
        evaluated = _filter_resumable_results(
            previous.get("results", []), in_scope_ids
        )
    else:
        evaluated = []
        for record in records_by_id.values():
            for key in (
                "faithfulness_score",
                "faithfulness_reason",
                "faithfulness_pass",
            ):
                record.pop(key, None)

    completed_ids = {item["question_id"] for item in evaluated}
    scores: list[float] = []
    for item in evaluated:
        try:
            scores.append(float(item["score"]))
        except (KeyError, TypeError, ValueError):
            pass

    total = sum(
        question["category"] != "out_of_scope" for question in questions
    )
    print(
        f"Resuming: {len(completed_ids)}/{total} in-scope questions already "
        f"evaluated with {judge_model}."
    )

    for question in questions:
        if (
            question["category"] == "out_of_scope"
            or question["id"] in completed_ids
        ):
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

        # DeepEval already retries internally. This outer retry is deliberately
        # small and only handles transient API capacity/server failures.
        for attempt in range(2):
            try:
                metric.measure(test_case)
                break
            except Exception as exc:
                if _is_daily_quota_error(exc):
                    _save_progress(
                        results_path,
                        result_data,
                        judge_model,
                        evaluated,
                    )
                    raise SystemExit(
                        f"Gemini's daily free-tier request quota is exhausted "
                        f"while evaluating {question['id']}. "
                        f"{len(evaluated)} questions have been evaluated. "
                        f"Progress saved to {results_path}. "
                        f"Wait for the quota to reset before running again."
                    ) from exc

                if not _is_retryable_service_error(exc) or attempt == 1:
                    _save_progress(
                        results_path,
                        result_data,
                        judge_model,
                        evaluated,
                    )
                    if _is_retryable_service_error(exc):
                        raise SystemExit(
                            f"Gemini is still unavailable while evaluating "
                            f"{question['id']}. Progress for {len(evaluated)} "
                            f"questions has been saved to {results_path}. "
                            f"Run the same command later to resume."
                        ) from exc
                    raise

                delay = 20
                print(
                    f"{question['id']}: temporary Gemini/API failure. "
                    f"Retrying once in {delay} seconds..."
                )
                time.sleep(delay)

        score = _validated_judge_score(metric.score, question["id"])
        passed = bool(metric.is_successful())
        scores.append(score)
        record["faithfulness_score"] = round(score, 4)
        record["faithfulness_reason"] = metric.reason
        record["faithfulness_pass"] = passed
        evaluated.append({
            "question_id": question["id"],
            "score": round(score, 4),
            "passed": passed,
            "reason": metric.reason,
        })
        completed_ids.add(question["id"])
        _save_progress(results_path, result_data, judge_model, evaluated)
        print(
            f"{question['id']}: faithfulness={score:.3f} pass={passed} "
            f"({len(evaluated)}/{total} saved)"
        )

    mean = sum(scores) / len(scores) if scores else None
    return mean, evaluated



def _human_review_metrics(
    questions: list[dict],
    records_by_id: dict[str, dict],
    records: list[dict],
) -> dict[str, Any]:
    """Calculate human-review completion using only applicable annotations."""
    # The evaluation plan requires a human faithfulness score for every
    # answer, including the five out-of-scope cases.
    reviewed_scores = [
        record["human_faithfulness_score"]
        for record in records
        if type(record.get("human_faithfulness_score")) is int
    ]
    faithfulness_complete = len(reviewed_scores) == len(records)
    human_mean = (
        sum(reviewed_scores) / len(reviewed_scores)
        if reviewed_scores and faithfulness_complete else None
    )

    reviewed_critical = [
        record["critical_unsupported_claim"]
        for record in records
        if type(record.get("critical_unsupported_claim")) is bool
    ]
    critical_complete = len(reviewed_critical) == len(records)
    critical_count = (
        sum(reviewed_critical) if critical_complete else None
    )

    all_citations = [
        citation for record in records for citation in record["citations"]
    ]
    reviewed_citations = [
        citation for citation in all_citations
        if type(citation.get("supports_claim")) is bool
    ]
    citation_complete = len(reviewed_citations) == len(all_citations)

    out_of_scope_records = [
        records_by_id[q["id"]]
        for q in questions
        if q["category"] == "out_of_scope"
    ]
    abstention_checks = [
        record.get("out_of_scope_abstained")
        for record in out_of_scope_records
    ]
    abstention_complete = all(type(value) is bool for value in abstention_checks)

    complete = (
        faithfulness_complete
        and critical_complete
        and citation_complete
        and abstention_complete
    )
    return {
        "complete": complete,
        "human_faithfulness_mean": human_mean,
        "critical_count": critical_count,
        "abstention_checks": abstention_checks,
        "abstention_complete": abstention_complete,
        "reviewed_scores": reviewed_scores,
        "reviewed_critical": reviewed_critical,
        "reviewed_citations": reviewed_citations,
        "all_citations": all_citations,
        "progress": {
            "faithfulness_scores_reviewed": len(reviewed_scores),
            "faithfulness_scores_total": len(records),
            "records_total": len(records),
            "critical_claim_reviews_completed": len(reviewed_critical),
            "citation_support_reviews_completed": len(reviewed_citations),
            "citations_total": len(all_citations),
            "out_of_scope_reviews_completed": sum(
                type(value) is bool for value in abstention_checks
            ),
            "out_of_scope_total": len(out_of_scope_records),
        },
    }

def _stored_deepeval_mean(
    questions: list[dict],
    deepeval_data: dict[str, Any],
) -> float | None:
    """Return a judge mean only when every in-scope question has a valid score."""
    expected_ids = {
        question["id"]
        for question in questions
        if question["category"] != "out_of_scope"
    }
    results = deepeval_data.get("results", [])
    if not isinstance(results, list):
        raise SystemExit("deepeval.results must be a list.")

    scores_by_id: dict[str, float] = {}
    for item in results:
        if not isinstance(item, dict):
            continue
        question_id = item.get("question_id")
        if (
            not isinstance(question_id, str)
            or question_id not in expected_ids
            or question_id in scores_by_id
        ):
            continue
        raw_score = item.get("score")
        if isinstance(raw_score, bool):
            continue
        try:
            score = float(raw_score)
        except (TypeError, ValueError):
            continue
        if math.isfinite(score) and 0 <= score <= 1:
            scores_by_id[question_id] = score

    if set(scores_by_id) != expected_ids:
        return None
    return sum(scores_by_id.values()) / len(scores_by_id) if scores_by_id else None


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
    parser.add_argument(
        "--report-only",
        action="store_true",
        help=(
            "Calculate and save deterministic metrics from captured and "
            "reviewed data without calling Gemini. DeepEval mean is reported "
            "only when all 25 in-scope judge scores already exist."
        ),
    )
    args = parser.parse_args()

    if args.validate_only and args.report_only:
        parser.error("--validate-only and --report-only cannot be used together.")

    dataset = load_json(args.questions)
    result_data = load_json(args.results)
    if not isinstance(dataset, dict):
        raise SystemExit("Questions file must contain a JSON object.")
    if not isinstance(result_data, dict):
        raise SystemExit("Results file must contain a JSON object.")

    questions = dataset.get("questions")
    if not isinstance(questions, list):
        raise SystemExit("Questions file must contain a 'questions' list.")
    records = result_data.get("records")
    if not isinstance(records, list):
        raise SystemExit("Results file must contain a 'records' list.")

    validate_records(questions, records)
    records_by_id = {item["question_id"]: item for item in records}

    if args.validate_only:
        print(f"Validated {len(records)} result records. No model calls made.")
        return 0

    if args.report_only:
        deepeval_data = result_data.get("deepeval", {})
        if not isinstance(deepeval_data, dict):
            raise SystemExit("deepeval must be an object.")
        judge_results = deepeval_data.get("results", [])
        mean = _stored_deepeval_mean(questions, deepeval_data)
        effective_judge_model = (
            deepeval_data.get("judge_model")
            or result_data.get("judge_model")
            or args.judge_model
        )
    else:
        mean, judge_results = evaluate_faithfulness(
            questions,
            records_by_id,
            args.judge_model,
            args.results,
            result_data,
        )
        effective_judge_model = args.judge_model

    in_scope = [
        q for q in questions if q["category"] != "out_of_scope"
    ]
    retrieval_hits = 0
    relevant_total = 0
    for question in in_scope:
        expected = set(question["evidence_pages"])
        retrieved = set(
            records_by_id[question["id"]]["retrieved_pages"][:5]
        )
        relevant_total += len(expected)
        retrieval_hits += len(expected & retrieved)

    retrieval_recall = (
        retrieval_hits / relevant_total if relevant_total else None
    )
    question_hit_rate = (
        sum(
            bool(
                set(question["evidence_pages"])
                & set(
                    records_by_id[question["id"]]["retrieved_pages"][:5]
                )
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
    reviewed_citations = [
        item for item in all_citations
        if type(item.get("supports_claim")) is bool
    ]
    citation_review_complete = len(reviewed_citations) == len(all_citations)
    citation_accuracy = (
        sum(item["supports_claim"] for item in reviewed_citations)
        / len(reviewed_citations)
        if reviewed_citations and citation_review_complete else None
    )
    citation_format_pass_rate = (
        sum(item["format_valid"] for item in all_citations)
        / len(all_citations)
        if all_citations else None
    )

    human_metrics = _human_review_metrics(
        questions, records_by_id, records
    )
    human_review_complete = human_metrics["complete"]
    human_faithfulness_mean = human_metrics["human_faithfulness_mean"]
    critical_count = human_metrics["critical_count"]
    abstention_checks = human_metrics["abstention_checks"]
    abstention_review_complete = human_metrics["abstention_complete"]
    reviewed_scores = human_metrics["reviewed_scores"]

    result_data["human_review_status"] = (
        "complete" if human_review_complete else "pending"
    )
    result_data["human_review_progress"] = human_metrics["progress"]

    deepeval_complete = mean is not None
    if human_review_complete and deepeval_complete:
        result_data["run_status"] = "completed"
    elif human_review_complete:
        result_data["run_status"] = "human_review_completed_deepeval_pending"
    elif deepeval_complete:
        result_data["run_status"] = "deepeval_completed_human_review_pending"
    else:
        result_data["run_status"] = "in_progress"

    result_data["run_date"] = datetime.now(UTC).isoformat()
    result_data["judge_model"] = effective_judge_model
    result_data["summary"] = {
        "retrieval_recall_at_5": (
            round(retrieval_recall, 4)
            if retrieval_recall is not None else None
        ),
        "question_hit_rate_at_5": (
            round(question_hit_rate, 4)
            if question_hit_rate is not None else None
        ),
        "deepeval_faithfulness_mean": (
            round(mean, 4) if mean is not None else None
        ),
        "human_faithfulness_mean": (
            round(human_faithfulness_mean, 4)
            if human_faithfulness_mean is not None else None
        ),
        "critical_unsupported_claims": critical_count,
        "citation_accuracy": (
            round(citation_accuracy, 4)
            if citation_accuracy is not None else None
        ),
        "citation_format_pass_rate": (
            round(citation_format_pass_rate, 4)
            if citation_format_pass_rate is not None else None
        ),
        "out_of_scope_abstention_rate": (
            round(
                sum(abstention_checks) / len(abstention_checks),
                4,
            )
            if abstention_checks and abstention_review_complete else None
        ),
    }
    if not args.report_only:
        result_data["deepeval"] = {
            "metric": "FaithfulnessMetric",
            "judge_model": effective_judge_model,
            "results": judge_results,
        }
    result_data["notes"] = (
        "Retrieval and citation fields are calculated from captured outputs. "
        "Citation supports_claim, human_faithfulness_score, "
        "critical_unsupported_claim, and out_of_scope_abstained are manual "
        "human annotations. Human metrics remain null until their required "
        "reviews are complete. Citation format validity is parser-derived. "
        "DeepEval faithfulness is an LLM-judge estimate, not ground truth. "
        "Review reasons and manually inspect failures."
    )
    args.results.write_text(
        json.dumps(result_data, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    print("\nEvaluation summary")
    print(
        f"Evidence-page recall@5: {retrieval_recall:.1%}"
        if retrieval_recall is not None
        else "Evidence-page recall@5: n/a"
    )
    print(
        f"Question hit rate@5: {question_hit_rate:.1%}"
        if question_hit_rate is not None
        else "Question hit rate@5: n/a"
    )
    print(
        f"DeepEval faithfulness mean: {mean:.3f}"
        if mean is not None
        else "DeepEval faithfulness mean: n/a"
    )
    print(
        f"Human faithfulness mean: {human_faithfulness_mean:.2f}/5"
        if human_faithfulness_mean is not None
        else "Human faithfulness mean: pending human review"
    )
    print(
        f"Citation accuracy (human annotated): {citation_accuracy:.1%}"
        if citation_accuracy is not None
        else "Citation accuracy: n/a"
    )
    print(
        f"Citation format pass rate: {citation_format_pass_rate:.1%}"
        if citation_format_pass_rate is not None
        else "Citation format pass rate: n/a"
    )
    print(
        f"Critical unsupported claims: {critical_count}"
        if critical_count is not None
        else "Critical unsupported claims: pending human review"
    )
    print(
        f"Out-of-scope abstention: "
        f"{sum(abstention_checks)}/{len(abstention_checks)}"
        if abstention_review_complete
        else "Out-of-scope abstention: pending human review"
    )
    print(
        f"Human review status: {result_data['human_review_status']} "
        f"({len(reviewed_scores)}/{human_metrics['progress']['faithfulness_scores_total']} faithfulness scores)"
    )
    if args.report_only and mean is None:
        print(
            "DeepEval status: pending (report-only mode does not call Gemini; "
            "all 25 in-scope judge scores are not present)"
        )
    print(f"Updated {args.results}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
