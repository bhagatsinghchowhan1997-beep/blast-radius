from agent.demo import SCENARIOS
from agent.rca import draft_rca, write_rca
from agent.verdict import Evidence, decide


def test_draft_has_evidence_impact_and_review_section():
    evidence = SCENARIOS["Bad release"]
    text = draft_rca(evidence, decide(evidence))
    for part in ("our change", "UpdateFunctionConfiguration", "40 payments failed", "RCA v2"):
        assert part in text


def test_healthy_writes_nothing(tmp_path):
    path = tmp_path / "rca.md"
    assert write_rca(Evidence(), decide(Evidence()), path) is False
    assert not path.exists()
