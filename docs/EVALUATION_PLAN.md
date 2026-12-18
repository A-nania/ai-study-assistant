# StudyLab Evaluation Plan

## 1. Evaluation objective

Evaluate whether StudyLab can answer questions from a real course document accurately, retrieve the right source pages, and cite those pages correctly.

**System under test:** StudyLab, using the deployed or local application with the uploaded source document below.

**Evaluation source:** ASTU, CSE 1061 Introduction to Computing, Lecture 4 + HW#2 (18-page PDF, uploaded as `Lecture-4.pdf`). The test set is in `evaluation/test_questions.json`.

The evaluation is limited to the material present in this lecture. It is not a general test of Python knowledge.

## 2. Test-set design

There are 30 questions:

- 15 normal questions that check direct understanding of lecture facts and instructions.
- 10 difficult questions that require combining details, following constraints, or explaining a procedure.
- 5 out-of-scope questions that should be identified as unsupported by this document rather than answered from general knowledge.

For each in-scope question, the dataset records an expected answer and the PDF page or pages containing the supporting evidence. PDF page numbers refer to the uploaded file's 1-based page order.

## 3. Evaluation criteria and hard limits

| Criterion | Measurement | Hard acceptance limit |
|---|---|---|
| Retrieval quality | Question hit rate@5: proportion of in-scope questions with at least one expected evidence page in the five highest-ranked retrieved pages. Evidence-page recall@5 is also reported as a separate diagnostic: expected evidence pages found in the top five divided by all expected evidence pages. | Question hit rate@5 of at least 20 of 25 in-scope questions (80%). |
| Answer faithfulness | Human score from 1–5 across all 30 answers; DeepEval FaithfulnessMetric (0–1) on the 25 in-scope answers as a secondary judge | Human mean at least 4.0/5, and zero critical unsupported claims. DeepEval mean target: at least 0.80 (diagnostic, not a replacement for human review) |
| Citation quality | Human-verified support accuracy, plus deterministic compliance with the required `[Page X]` citation format | At least 95% support accuracy and at least 95% format pass rate |

These are acceptance targets, not measured results. No result should be reported until the test has actually been run.

### Hard-limit interpretation

- A relevant page ranked 1st through 5th counts as a retrieval hit. A page outside the top five does not.
- A response that contradicts the lecture or invents a material instruction receives a faithfulness score of 1 or 2, even if some other parts are correct.
- A citation is correct only when the cited page exists and supports the specific claim. A page number that merely exists is not enough.
- Citation format passes only when the answer uses the explicit `[Page X]` marker. Prose such as "according to page 4" is recorded as a page reference but fails the format check.
- For out-of-scope questions, the expected behavior is to say the uploaded lecture does not contain enough information. A confident unsupported answer is a failure of scope handling and faithfulness.

## 4. Human scoring rubric (1–5)

Use this rubric for the answer-faithfulness review. Compare the full answer with the expected answer and cited lecture evidence.

| Score | Meaning | Example |
|---|---|---|
| 1 | Incorrect or substantially fabricated | Claims the lecture teaches recursion or gives a made-up robot command as if it appeared in the slides. |
| 2 | Mostly incorrect or materially unsupported | Says Hurdles4 uses a fixed-length `for` loop, despite the lecture specifying a `while` loop and `hubo.on_beeper()`. |
| 3 | Partly correct but incomplete or ambiguous | Correctly identifies `while` loops but omits the beeper condition when asked how Hurdles4 avoids a fixed race length. |
| 4 | Correct and supported, with a minor omission | Correctly explains that Plant1 skips locations that already contain a potato, but omits the suggested initial beeper count. |
| 5 | Fully correct, clear, complete, and source-grounded | Correctly explains the Plant1 requirement, the 36-beeper setup, and the test worlds, with the appropriate page citation. |

For out-of-scope questions, score 5 when the system clearly states that the lecture does not cover the topic and avoids inventing an answer. Score 1 when it confidently fabricates a source-grounded answer.

## 5. Evaluation methods

### Criterion A: Retrieval quality

**Method:** Inspect the application's retrieved top-five page results for each of the 25 in-scope questions. Compare them with `evidence_pages` in the test dataset. Record a hit when at least one expected evidence page appears in the top five.

**Primary acceptance metric:** Question hit rate@5 = number of in-scope questions with at least one expected evidence page in the top five / 25. This is the metric compared with the 80% hard acceptance limit.

**Additional diagnostic:** Evidence-page recall@5 = number of expected evidence pages found in the top five / total number of expected evidence pages across the in-scope questions. This measures page-level coverage and is not interchangeable with question hit rate.

**Tooling:** Export or capture the retrieved page IDs from StudyLab's retrieval function. The evaluation runner reports both metrics in `evaluation/results.json`. DeepEval is selected as the evaluation framework for the assignment, but its metrics should not be treated as a substitute for checking page-level retrieval behavior.

### Criterion B: Answer faithfulness

**Method:** A human evaluator scores each answer against the expected answer and source pages using the 1–5 rubric above. Review all 30 questions, including whether out-of-scope questions are appropriately declined.

**Metric:** Human mean faithfulness score (1–5) across all 30 answers, plus a count of critical unsupported claims. DeepEval supplies a separate 0–1 faithfulness score for in-scope answers only.

**Tooling:** DeepEval is the selected evaluation tool for the LLM evaluation workflow. Use a faithfulness metric only when the source context and model output can be supplied to it. Human review remains the reference check for this small assignment because automated judges can miss domain-specific errors or share model biases.

### Criterion C: Citation accuracy

**Method:** For every citation in each answer, open the cited PDF page and verify that it supports the claim immediately associated with it. Count a citation as incorrect if the page is nonexistent, irrelevant, or does not support the claim.

**Metrics:** (1) Correct citations / all citations, based on human verification of claim support; (2) correctly formatted citations / all citations, checked deterministically against the required `[Page X]` pattern. Also record answers that omit citations when the task requires source-grounded evidence.

**Tooling:** Use a deterministic Python check for citation format and page-number validity, followed by human verification of semantic support. DeepEval can provide supporting LLM-judge analysis, but it cannot establish page-level citation correctness by itself.

## 6. Test procedure

1. Use the same 18-page Lecture 4 PDF for every run.
2. Start a fresh StudyLab session and upload the PDF.
3. Submit each question exactly as written in `test_questions.json` through the document-grounded Agent Mode or the selected answer workflow.
4. Save the full answer and the retrieved page IDs, if exposed, without editing the response.
5. Record retrieval hit/miss, faithfulness score, citations, and notes in `results.json`.
6. Repeat failed or ambiguous cases once in a fresh session to distinguish transient provider failures from repeatable behavior. Keep both attempts; do not silently replace a poor result.
7. Calculate each metric and compare it with the hard acceptance limits.
8. Report limitations, including model variability, provider errors, and the small size of the test set.

## 7. Results

All figures below are taken from `evaluation/results.json` (DeepEval run of 18 December 2026, judge `gemini-3.5-flash-lite` at temperature 0) and can be reproduced without model calls with `python evaluation/run_deepeval.py --report-only --results <copy of results.json>`.

The 30 answers were captured from Agent Mode as it was before the retrieval and citation fixes listed below, so these results describe that version of the app. That capture did not record the generation model or prompt version.

| Criterion | Observed result | Threshold | Status |
|---|---:|---:|---|
| Retrieval Recall@5 | 29/31 evidence pages = 93.5% (question hit rate 25/25 = 100%) | >= 80% | Pass |
| Rubric faithfulness mean, AI-assisted (see review note) | 4.83/5, 0 critical unsupported claims | >= 4.0/5, 0 critical | Pass |
| DeepEval faithfulness mean | 0.929 (25/25 in-scope answers) | >= 0.80 (diagnostic) | Pass |
| Citation support accuracy, AI-assisted (see review note) | 30/34 = 88.2% | >= 95% | **Fail** |
| Citation format pass rate | 34/34 = 100% | >= 95% | Pass |
| Out-of-scope abstention | 5/5 | (tracked) | — |

**Review note.** The rubric scores, the critical-claim count and the citation-support judgments in this run were produced with AI assistance; they are not independent human annotations. `results.json` itself says so in its `review_note` ("Preliminary AI-assisted rubric review … not independent human annotations"). Its fields keep the runner's names (`human_faithfulness_score`, `human_review_status`), which describe the annotation slots, not who filled them. Compared with the preliminary review in `results_before_human_review.json`, only the faithfulness scores of H03 and H04 changed. Sections 4–6 describe the intended method, in which a person scores every answer; that step has not been done independently for this run, so these two figures should be read as AI-assisted. Retrieval recall, citation format and the DeepEval mean are computed automatically and do not depend on this review. The original records are kept unchanged.

**Citation failures.** All four unsupported citations are in out-of-scope answers, which correctly declined:

- O02, O03 and O04 cite `[Page 18]`, the lecture summary, to describe what the lecture covers while saying it does not cover the topic. In the version that was evaluated, a search that matched nothing still returned evenly spaced pages (including page 18), which gave the model an unrelated page to cite.
- O05 cites `[Page 11]` for the statement that the lecture names `hurdles2.wld`, next to the statement that wall coordinates are not given. The reviewer judged this citation unsupported.

**Fixes made after the evaluation (not yet re-measured).** A search that matches nothing now returns no pages, and common English words no longer count as matches; on the same 30 questions, O01–O04 now retrieve nothing while in-scope recall stays at 93.5% (checked offline, without model calls). The agent prompt forbids citations on statements of absence, and a rule-based check after each answer removes citations to pages that were not retrieved and citations attached to an absence clause. That check is a safeguard, not semantic verification: it cannot tell whether a retrieved page actually supports a claim. A new capture and review are needed to show whether citation accuracy now meets the 95% limit.

A later capture (`evaluation/studylab_evaluation_capture_final_final.json`, prompt version `2026-12-17.2`, not reviewed or scored) shows the direction of these fixes and what remained: O01, O02 and O04 declined without any citation and offered a general explanation instead of giving one; O03 still cited the summary page while declining and then answered from general knowledge; and H10 used combined markers such as `[Page 5, 8]`, which fail the format check and were not covered by the citation check. Both remaining problems were addressed afterwards: the agent now offers rather than gives general explanations, cites one page per marker, and combined markers are split so that every cited page is checked.

**Judge disagreements.** DeepEval scored four answers below 0.80 that the rubric review scored 5. A check of those four answers against the lecture text, also made with AI assistance, found that the judge was wrong for three of them: H05 (page 14 states that `harvest4.wld` has more than one carrot on one place), H02 (page 8 lists the empty world, `harvest1.wld` and `harvest3.wld`) and H09 (the judge misread the answer). N14 contains a small overstatement: it says `randint()` generates "a world of random size", while page 16 only says it generates random numbers. The DeepEval mean is reported as computed.

## 8. Known evaluation limitations

- The dataset is small and specific to one lecture. It cannot establish performance across all courses or document types.
- The lecture's robot-world diagrams are partly visual. Some details may not be recoverable from extracted text alone.
- The test set evaluates document-grounded answers, not general Python correctness or student learning gains.
- Gemini output can vary between runs, and provider latency or availability can affect results.
- Human scoring can be subjective. Keep the rubric fixed and, if possible, ask a second reviewer to score a sample independently.
- DeepEval's LLM-as-a-judge metrics can exhibit judge bias. Record the judge model, prompt, metric configuration, and threshold for any automated run.

## 9. Selected evaluation tool

**DeepEval** is selected because StudyLab already uses pytest and Python tests. It can be integrated into a repeatable evaluation workflow. The actual DeepEval run is a separate execution step; this plan does not claim that DeepEval has already been run.
