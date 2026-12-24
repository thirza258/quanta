"""Academic specialization tracks and career paths (content/authoring/academic_tracks.py).

Every course belongs to exactly one of seven tracks, and every career path is
competency-ordered: no course comes before one of its hard prerequisites or before
an option of each of its any-of sets.
"""

import json

from quanta.core.config import PROJECT_ROOT
from quanta.domain.catalog import CATALOG

TRACKS = json.loads((PROJECT_ROOT / "content/catalog/academic-tracks.json").read_text())
BY_ID = {course["id"]: course for course in CATALOG}


def test_every_course_has_one_primary_track_of_seven():
    assert [t["number"] for t in TRACKS["tracks"]] == list(range(1, 8))
    listed = [course for track in TRACKS["tracks"] for course in track["courses"]]
    assert sorted(listed) == sorted(BY_ID), "the tracks partition the catalogue"
    for track in TRACKS["tracks"]:
        for course in track["courses"]:
            assert BY_ID[course]["academic_track"] == track["id"]
            assert BY_ID[course]["academic_track_number"] == track["number"]
        sequences = [BY_ID[c]["sequence"] for c in track["courses"]]
        assert sequences == sorted(sequences), track["id"]
        for elective in track["electives"]:
            assert elective in BY_ID and elective not in track["courses"]
            assert track["id"] in BY_ID[elective]["elective_in_tracks"]


def test_every_path_is_ordered_by_prerequisites_and_contains_its_goals():
    assert {p["id"] for p in TRACKS["paths"]} >= {
        "quant-developer",
        "quant-researcher",
        "portfolio-analyst",
        "systematic-trader",
    }
    for path in TRACKS["paths"]:
        courses = path["courses"]
        assert set(path["goals"]) <= set(courses), path["id"]
        assert len(courses) == len(set(courses))
        for index, course_id in enumerate(courses):
            before = set(courses[:index])
            course = BY_ID[course_id]
            missing = set(course["prerequisite_course_ids"]) - before
            assert not missing, (path["id"], course_id, missing)
            options = set(course["prerequisite_any_of"])
            assert not options or options & before, (path["id"], course_id, options)
            assert path["id"] in course["career_paths"]
        # Nothing beyond the goals and what they need.
        needed = set(path["goals"])
        for course_id in reversed(courses):
            if course_id in needed:
                needed |= set(BY_ID[course_id]["prerequisite_course_ids"])
                needed |= set(BY_ID[course_id]["prerequisite_any_of"]) & set(courses)
        assert needed >= set(courses), (path["id"], set(courses) - needed)


def test_course_paths_field_matches_the_paths():
    for course_id, course in BY_ID.items():
        expected = [p["id"] for p in TRACKS["paths"] if course_id in p["courses"]]
        assert course["career_paths"] == expected, course_id
