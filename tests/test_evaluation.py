from evaluation.build_questions import questions
from evaluation.run import evaluate


def test_evaluation_denominators(service):
    cases = questions()
    assert len(cases) == 50 and sum(c["metadata"]["kind"] == "no_match" for c in cases) == 10
    _, result = evaluate(service.engine, cases)
    assert 0 <= result["recall_at_1"] <= result["recall_at_3"] <= result["recall_at_5"] <= 1
    assert result["filter_correctness"] == 1
