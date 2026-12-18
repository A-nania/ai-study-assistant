from evaluation.run_deepeval import _human_review_metrics


def _review_data(missing_score_id=None):
    questions = []
    records = []
    records_by_id = {}

    for index in range(1, 31):
        if index <= 15:
            question_id, category = f"N{index:02d}", "normal"
        elif index <= 25:
            question_id, category = f"H{index - 15:02d}", "hard"
        else:
            question_id, category = f"O{index - 25:02d}", "out_of_scope"

        questions.append({"id": question_id, "category": category})
        record = {
            "question_id": question_id,
            "human_faithfulness_score": (
                None if question_id == missing_score_id else 5
            ),
            "critical_unsupported_claim": False,
            "citations": [
                {"supports_claim": False if category == "out_of_scope" else True}
            ],
            "out_of_scope_abstained": True if category == "out_of_scope" else None,
        }
        records.append(record)
        records_by_id[question_id] = record

    return questions, records_by_id, records


def test_human_faithfulness_mean_includes_all_30_answers():
    questions, records_by_id, records = _review_data()

    result = _human_review_metrics(questions, records_by_id, records)

    assert result["complete"] is True
    assert result["human_faithfulness_mean"] == 5
    assert result["progress"]["faithfulness_scores_reviewed"] == 30
    assert result["progress"]["faithfulness_scores_total"] == 30
    assert result["progress"]["out_of_scope_reviews_completed"] == 5


def test_missing_in_scope_faithfulness_score_keeps_review_pending():
    questions, records_by_id, records = _review_data(missing_score_id="H03")

    result = _human_review_metrics(questions, records_by_id, records)

    assert result["complete"] is False
    assert result["human_faithfulness_mean"] is None
    assert result["progress"]["faithfulness_scores_reviewed"] == 29
    assert result["progress"]["faithfulness_scores_total"] == 30


def test_missing_out_of_scope_faithfulness_score_keeps_review_pending():
    questions, records_by_id, records = _review_data(missing_score_id="O03")

    result = _human_review_metrics(questions, records_by_id, records)

    assert result["complete"] is False
    assert result["human_faithfulness_mean"] is None
    assert result["progress"]["faithfulness_scores_reviewed"] == 29
    assert result["progress"]["faithfulness_scores_total"] == 30
