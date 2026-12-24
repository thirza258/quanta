"""Answer-key positions in the advanced and specialist courses (28.x-43.x).

A course whose keys cluster in one option position rewards guessing that letter. The
builder places every key by a balanced, course-level assignment
(content/authoring/advanced_quant_common.py, balanced_positions).
"""

from collections import Counter

from quanta.domain.catalog import CATALOG


def test_every_advanced_course_balances_its_key_positions():
    """Practice, final and checkpoint keys are each spread evenly over the three option
    positions (counts differ by at most one), so always choosing one letter earns no
    more than a third of the marks (advanced_quant_common.balanced_positions)."""

    for track in CATALOG:
        if track["number"] < 28:
            continue
        uses = {
            "practice": [q["answer"] for m in track["modules"] for q in m.get("exercises", [])],
            "final": [
                q["answer"] for e in track["exams"] if e["kind"] == "final" for q in e["questions"]
            ],
            "checkpoint": [
                q["answer"]
                for e in track["exams"]
                if e["kind"] == "checkpoint"
                for q in e["questions"]
            ],
        }
        for use, answers in uses.items():
            counts = Counter(answers)
            spread = [counts.get(position, 0) for position in range(3)]
            assert max(spread) - min(spread) <= 1, (track["id"], use, spread)
        assert {e["version"] for e in track["exams"]} == {2}, track["id"]
