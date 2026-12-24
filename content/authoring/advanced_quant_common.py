"""Shared builder for the eight advanced quantitative courses (lesson namespaces 28.x-35.x).

Each course module supplies its lessons as dictionaries spliced from verified drafts, plus the
course metadata. Every course has eight topic lessons in two units and a capstone lesson in a
third unit: two four-question checkpoints, a nine-question final and a self-assessed capstone.
Worksheets run in the guided Python runtime (or compile as C17, with an exact expected output);
backend/tests/test_course_<slug>.py recomputes their printed figures independently.
"""

import hashlib

from applied_courses import checkpoints_for, study
from book_courses import finish

C_HEADER = (
    "/* Original Quanta C17 worksheet. Compile and run locally. */\n"
    "#include <stdio.h>\n#include <stdint.h>\n#include <inttypes.h>\n#include <stddef.h>\n"
    "#include <stdlib.h>\n#include <string.h>\n#include <math.h>\n\n"
)

PYTHON_LAB = (
    "\n\n### Guided worksheet\n\n"
    "The worksheet beside this lesson reproduces every number in the worked example. Run it, "
    "predict how one output moves before you change an input, and then check the prediction. "
    "The guided runtime is a restricted Python subset with no external libraries, so the "
    "worksheet writes its loops out by hand; the practitioner tools named above are what you "
    "would use on your own computer. All data are fictional unless a source is cited, and no "
    "result here is investment advice."
)

C_LAB = (
    "\n\n### Local C laboratory\n\n"
    "Download the worksheet and compile it with a C17 compiler, for example "
    "`cc -std=c17 -O2 -Wall -Wextra worksheet.c -lm`. Predict the output before you run it, "
    "then compare it with the expected output shown with the worksheet. Change one input and "
    "explain the new result. Timings on your machine will differ; the printed counts and "
    "checksums must not."
)


# The exams of the advanced courses. Version 2 (2026-12-25): every key is placed by a
# balanced, course-level assignment (balanced_positions) instead of a hash of each prompt,
# which had left some courses with most keys in one position. The new option order makes
# attempts on version 1 a different exam, so the version moved. The translated catalogs
# follow the English option order by position: after any change to it, run
# content/scripts/realign_locales.py (frontend/src/i8n/README.md).
EXAM_VERSION = 2


def _rotate(index, rows, positions=None):
    """Place each key. With `positions` (balanced_positions), key i goes to positions[i] and
    the two distractors keep a hash-chosen order; without, a hash of the prompt picks the
    rotation (the validator's single-lesson build)."""
    out = []
    for i, (prompt, correct, wrong1, wrong2, explanation) in enumerate(rows):
        digest = int(hashlib.sha256(prompt.encode()).hexdigest(), 16)
        if positions is None:
            options = [correct, wrong1, wrong2]
            shift = digest % 3
            options = options[shift:] + options[:shift]
        else:
            options = [wrong1, wrong2] if digest % 2 == 0 else [wrong2, wrong1]
            options.insert(positions[i], correct)
        out.append((prompt, options, options.index(correct), explanation))
    return out


def _shuffled(pool, seed):
    """A deterministic Fisher-Yates shuffle keyed by sha256, independent of `random`."""
    pool = list(pool)
    for j in range(len(pool) - 1, 0, -1):
        k = int(hashlib.sha256(f"{seed}:{j}".encode()).hexdigest(), 16) % (j + 1)
        pool[j], pool[k] = pool[k], pool[j]
    return pool


def balanced_positions(course_id, lessons):
    """Key positions for every question of a course, balanced within each use: practice
    (questions 1 and 2 of each lesson), the final (question 3) and the checkpoints
    (question 4). Each use gets an even pool of positions in a seeded order, so the counts
    differ by at most one and the order carries no pattern a learner could exploit."""
    groups = {"practice": [], "final": [], "checkpoint": []}
    for li, spec in enumerate(lessons):
        for qi in range(len(spec["questions"])):
            groups["practice" if qi < 2 else "final" if qi == 2 else "checkpoint"].append((li, qi))
    positions = [[0] * len(spec["questions"]) for spec in lessons]
    for name, slots in groups.items():
        pool = _shuffled([k % 3 for k in range(len(slots))], f"{course_id}:{name}")
        for (li, qi), position in zip(slots, pool):
            positions[li][qi] = position
    return positions


def build_lesson(spec, number, positions=None):
    """Build one study() lesson from a spliced draft dictionary."""
    language = spec.get("language", "python")
    workflow = spec["workflow"] + (C_LAB if language == "c" else PYTHON_LAB)
    item = study(
        spec["id"],
        spec["part"],
        spec["title"],
        spec["objective"],
        spec["principle"],
        spec["case"],
        workflow,
        spec["formula"],
        "" if language == "c" else spec["code"],
        spec["task"],
        spec["solution"],
        _rotate(number, spec["questions"], positions),
        spec["references"],
    )
    if language == "c":
        item["codeLanguage"] = "c"
        item["code"] = C_HEADER + spec["code"].strip() + "\n"
        item["expectedOutput"] = spec["expected"]
    else:
        # study() appended a cash-only strategy stub; keep the sandbox contract but say what it is.
        item["code"] = item["code"].replace(
            "# This worksheet computes the case above. The price sandbox stays in cash.\n"
            "# Its equity curve is not evidence for the model or strategy's performance.",
            "# The sandbox requires strategy(data); this stub stays in cash.\n"
            "# Its equity curve says nothing about the method in this lesson.",
        )
    item["terms"] = [{"term": t, "definition": d} for t, d in spec.get("terms", [])]
    item["minutes"] = 45
    item["reading"] = (
        "45-minute session: 15 minutes reading the model and its assumptions, 15 minutes "
        "working through the example and the worksheet, and 15 minutes on the assignment. "
        "Keep a notebook entry with your calculation, the assumption you trust least and the "
        "check you would run on real data."
    )
    return item


def build_course(meta, lessons):
    """Assemble modules, units, checkpoints and the final for one advanced course."""
    assert len(lessons) == 9, meta["id"]
    positions = balanced_positions(meta["id"], lessons)
    modules = [build_lesson(spec, i, positions[i - 1]) for i, spec in enumerate(lessons, 1)]
    assert [m["part"] for m in modules] == ["1"] * 4 + ["2"] * 4 + ["3"], meta["id"]
    parts = meta["parts"]
    checkpoints = checkpoints_for(modules, parts, 2)
    # The capstone's fourth question is a spare; the final already samples the capstone.
    modules[-1].pop("_checkpoint", None)
    track = {
        "id": meta["id"],
        "number": meta["number"],
        "title": meta["title"],
        "description": meta["description"],
        "source": meta["source"],
        "level": "Advanced",
        "icon": meta["icon"],
        "studyType": "applied",
        "modules": modules,
        "prerequisites": meta["prerequisites"],
        "outcomes": meta["outcomes"],
        "readingGuide": meta["readingGuide"],
        "parts": [{"id": str(i), "title": t, "description": d} for i, (t, d) in enumerate(parts, 1)],
        "references": [{"title": t, "url": u} for t, u in meta["references"]],
        "resources": meta["resources"],
    }
    track = finish(track, checkpoints, version=EXAM_VERSION, checkpoint_version=EXAM_VERSION)
    return track
