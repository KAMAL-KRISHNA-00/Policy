from backend.conflicts import numeric_candidate
from backend.schemas import Clause


def clause(clause_id, value, unit):
    return Clause(clause_id=clause_id, source=f"{clause_id}.pdf", page=1,
                  doc_type="policy", topic="claim_deadline", quote="Claims apply.",
                  plain_summary="Claim timing applies.", value=value, unit=unit,
                  applies_to="insured")


def test_numeric_comparator_converts_months_to_days():
    assert numeric_candidate(clause("a", 1, "months"), clause("b", 45, "days"))
    assert not numeric_candidate(clause("a", 1, "months"), clause("b", 30, "days"))
    assert numeric_candidate(clause("a", 1, "years"), clause("b", 12, "months"))

