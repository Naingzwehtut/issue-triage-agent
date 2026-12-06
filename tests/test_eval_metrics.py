from evals.eval_triage import duplicate_scores


def test_duplicate_scores():
    rows = [
        {"dup_pred": 5, "dup_true": 5},
        {"dup_pred": 8, "dup_true": None},
        {"dup_pred": None, "dup_true": 14},
        {"dup_pred": None, "dup_true": None},
    ]
    assert duplicate_scores(rows) == (0.5, 0.5)


def test_duplicate_scores_empty():
    assert duplicate_scores([]) == (1.0, 1.0)
