"""Practical exercises for the four labs (PRD §16 and §17; labs M13).

The exercises are content, kept in `content/labs/exercises.json` and validated here on
load. `Catalogue` is the schema: `content/labs/exercises.schema.json` is generated from
it (`python -m quanta.services.lab_exercises`) and a test keeps the two equal.

Every exercise has learning objectives, prerequisite lessons (ids of
`content/catalog/curriculum.json`), dataset requirements (the labelled synthetic
fixtures only), steps naming the API endpoints or web pages, expected outputs,
objective evaluation criteria, common failure modes and references (sections and
citations of the repository's own docs). Each lab offers the three modes of PRD §16:
guided, research (it names what to vary) and challenge (it names the constraints).

The tests (`tests/test_lab_exercises.py`) check that every lesson id, endpoint, page
and citation exists, and run one guided exercise per lab end to end against the API.
"""

from __future__ import annotations

import json
from functools import lru_cache
from typing import Annotated, Literal

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, model_validator

from quanta.core.config import EXERCISES_PATH

LABS = ("market-simulator", "research-workbench", "risk-lab", "data-lab")
MODES = ("guided", "research", "challenge")
Lab = Literal["market-simulator", "research-workbench", "risk-lab", "data-lab"]
Mode = Literal["guided", "research", "challenge"]
METHODS = r"(GET|POST|PATCH|PUT|DELETE)"
ENDPOINT = rf"^{METHODS} /api/v1/[A-Za-z0-9_\-/{{}}]+$"
PAGE = r"^/[A-Za-z0-9\-/:]*$"
SLUG = r"^[a-z0-9]+(-[a-z0-9]+)*$"
LESSON = r"^[0-9]+\.[0-9]+$"
TEST = r"^backend/tests/test_[a-z0-9_]+\.py::test_[a-z0-9_]+$"
Text = Field(min_length=3, max_length=1200)
Line = Annotated[str, Field(min_length=3, max_length=1200)]
LessonId = Annotated[str, Field(pattern=LESSON)]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Reference(_Strict):
    """A source cited in the repository: `cite` appears verbatim in `doc`."""

    doc: str = Field(pattern=r"^docs/[A-Z_]+\.md$")
    cite: str = Field(min_length=3, max_length=300)
    note: str = Field("", max_length=300)


class DatasetRequirement(_Strict):
    """A labelled synthetic input and the request that loads or generates it."""

    name: str = Text
    synthetic: Literal[True] = True
    endpoint: str = Field(pattern=ENDPOINT)
    body: dict | None = None
    # A small synthetic file given in full, uploaded as the request body (CSV text).
    content: str | None = Field(None, min_length=1, max_length=4000)
    note: str = Field("", max_length=600)


class Step(_Strict):
    """One instruction, with the endpoint it calls or the page it opens, if any."""

    text: str = Text
    endpoint: str | None = Field(None, pattern=ENDPOINT)
    page: str | None = Field(None, pattern=PAGE)
    body: dict | None = None
    query: dict | None = None

    @model_validator(mode="after")
    def one_target(self):
        if self.endpoint and self.page:
            raise ValueError("A step names an endpoint or a page, not both.")
        if (self.body is not None or self.query is not None) and not self.endpoint:
            raise ValueError("Only a step with an endpoint has a body or a query.")
        return self


# A path into a linked result's JSON: dotted keys, each optionally followed by [n],
# [*] (every item) or [field=value] (the items whose field has that value).
PATH = r"^[A-Za-z0-9_]+(\[(\*|[0-9]+|[A-Za-z0-9_]+=[^\]]+)\])?(\.[A-Za-z0-9_]+(\[(\*|[0-9]+|[A-Za-z0-9_]+=[^\]]+)\])?)*$"
Source = Literal["simulation", "run", "risk_report"]
CheckOp = Literal[
    "le",
    "ge",
    "eq",
    "is_null",
    "exists",
    "count_ge",
    "gt_path",
    "sum_close",
    "same",
    "distinct",
    "differ_only_in",
    "disjoint",
]


class Check(_Strict):
    """A criterion's automatic test against the learner's linked results (PRD §16
    challenge mode; services/lab_grading.py). `role` limits it to links given that role.

    - `le`, `ge`, `eq`: every value at `path` of every linked result compares with `value`;
      `is_null` and `exists` need no value.
    - `count_ge`: `path` selects at least `value` non-null values in every linked result.
    - `gt_path`: the value at `path` exceeds the value at `other`, in every linked result.
    - `sum_close`: the numbers at `path` sum to the value at `total`, within `tolerance`
      (relative to the total, with a floor of 1).
    - `same`: `path` holds the same value in every linked result; with `fields`, only
      those keys of the object at `path` are compared.
    - `distinct`: `path` holds a different value in each linked result.
    - `differ_only_in`: the objects at `path` are identical once the parts the `allowed`
      paths select are removed (`agents[kind=pov]` removes only the POV agents).
    - `disjoint`: no value at `path` of the `role` links is a value of the `other_role` links.
    """

    source: Source
    op: CheckOp
    path: str = Field(pattern=PATH, max_length=200)
    role: str | None = Field(None, pattern=SLUG, max_length=40)
    value: float | int | str | bool | None = None
    total: str | None = Field(None, pattern=PATH, max_length=200)
    other: str | None = Field(None, pattern=PATH, max_length=200)
    tolerance: float = Field(1e-9, ge=0, le=1)
    allowed: list[Annotated[str, Field(pattern=PATH, max_length=200)]] = Field(
        default_factory=list, max_length=12
    )
    other_role: str | None = Field(None, pattern=SLUG, max_length=40)
    fields: list[Annotated[str, Field(pattern=r"^[A-Za-z0-9_]+$", max_length=60)]] = Field(
        default_factory=list, max_length=12
    )
    min_links: int = Field(1, ge=1, le=20)

    @model_validator(mode="after")
    def complete(self):
        if self.op in ("le", "ge", "count_ge") and not isinstance(self.value, (int, float)):
            raise ValueError(f"A {self.op} check compares with a number.")
        if self.op == "gt_path" and not self.other:
            raise ValueError("A gt_path check names the other path.")
        if self.op == "eq" and self.value is None:
            raise ValueError("An eq check names its value (use is_null for null).")
        if self.op == "sum_close" and not self.total:
            raise ValueError("A sum_close check names its total.")
        if self.op in ("same", "distinct", "differ_only_in") and self.min_links < 2:
            raise ValueError(f"A {self.op} check compares at least two links.")
        if self.op == "differ_only_in" and not self.allowed:
            raise ValueError("A differ_only_in check names the keys allowed to differ.")
        if self.op == "disjoint" and not (self.role and self.other_role):
            raise ValueError("A disjoint check names both roles.")
        if self.fields and self.op != "same":
            raise ValueError("Only a same check compares named fields.")
        return self


class SubmissionSlot(_Strict):
    """A result a challenge asks the learner to link for grading: its source, the role
    the checks read it under, and how many are needed."""

    source: Source
    role: str | None = Field(None, pattern=SLUG, max_length=40)
    text: str = Text
    min: int = Field(1, ge=1, le=20)


class Criterion(_Strict):
    """An objective, checkable statement about the outputs. A challenge's criterion may
    carry a `check` that grades it against the learner's linked results; one without a
    check is assessed by the learner."""

    id: str = Field(pattern=SLUG, max_length=60)
    text: str = Text
    check: Check | None = None


class Exercise(_Strict):
    id: str = Field(pattern=SLUG, max_length=80)
    lab: Lab
    # The item's position in the lab's PRD list (§5.4, §6.4, §7.4, §8.4).
    prd_item: int = Field(ge=1, le=8)
    mode: Mode
    title: str = Field(min_length=3, max_length=160)
    estimated_minutes: int = Field(ge=10, le=600)
    learning_objectives: list[Line] = Field(min_length=1, max_length=8)
    prerequisites: list[LessonId] = Field(min_length=1, max_length=8)
    datasets: list[DatasetRequirement] = Field(min_length=1, max_length=4)
    steps: list[Step] = Field(min_length=2, max_length=16)
    expected_outputs: list[Line] = Field(min_length=1, max_length=10)
    evaluation_criteria: list[Criterion] = Field(min_length=1, max_length=10)
    failure_modes: list[Line] = Field(min_length=1, max_length=8)
    references: list[Reference] = Field(min_length=1, max_length=8)
    # Research mode: what the learner varies. Challenge mode: the constraints the
    # answer must meet. Each is required in its mode.
    variables: list[Line] = Field(default_factory=list, max_length=8)
    constraints: list[Line] = Field(default_factory=list, max_length=8)
    # The test that runs this exercise end to end, as `path::function`, when one does.
    verified_by: str | None = Field(None, pattern=TEST)
    # Challenge mode: the results to link for automatic grading (services/lab_grading.py).
    submission: list[SubmissionSlot] = Field(default_factory=list, max_length=6)

    @model_validator(mode="after")
    def complete(self):
        ids = [c.id for c in self.evaluation_criteria]
        if len(set(ids)) != len(ids):
            raise ValueError(f"{self.id}: evaluation criterion ids must be unique.")
        if not any(step.endpoint for step in self.steps):
            raise ValueError(f"{self.id}: at least one step calls an API endpoint.")
        if self.mode == "research" and not self.variables:
            raise ValueError(f"{self.id}: a research exercise names what to vary.")
        if self.mode == "challenge" and not self.constraints:
            raise ValueError(f"{self.id}: a challenge names its constraints.")
        checks = [c.check for c in self.evaluation_criteria if c.check]
        if self.mode != "challenge" and (checks or self.submission):
            raise ValueError(f"{self.id}: only a challenge's criteria are graded automatically.")
        slots = {(slot.source, slot.role) for slot in self.submission}
        for check in checks:
            roles = [r for r in (check.role, check.other_role) if r]
            needed = [(check.source, r) for r in roles]
            asked = (
                all(n in slots for n in needed)
                if needed
                else any(source == check.source for source, _ in slots)
            )
            if not asked:
                raise ValueError(
                    f"{self.id}: a check reads {check.source} results {roles or ''}, which "
                    "no submission slot asks for."
                )
        return self


class LabInfo(_Strict):
    id: Lab
    title: str = Text
    prd_section: str = Field(pattern=r"^§[0-9]+$")
    purpose: str = Text
    # Course ids of content/catalog/curriculum.json the lab's modules attach to (PRD §16).
    related_courses: list[str] = Field(min_length=1, max_length=8)


class Catalogue(_Strict):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, populate_by_name=True)
    # The file names its schema, for editors.
    schema_ref: str | None = Field(None, alias="$schema", max_length=200)
    version: int = Field(ge=1)
    note: str = Text
    modes: dict[Mode, str]
    labs: list[LabInfo] = Field(min_length=4, max_length=4)
    exercises: list[Exercise] = Field(min_length=1)

    @model_validator(mode="after")
    def coherent(self):
        if sorted(self.modes) != sorted(MODES):
            raise ValueError("Describe each mode: guided, research and challenge.")
        if sorted(lab.id for lab in self.labs) != sorted(LABS):
            raise ValueError("Describe each lab once.")
        ids = [e.id for e in self.exercises]
        if len(set(ids)) != len(ids):
            raise ValueError("Exercise ids must be unique.")
        for lab in LABS:
            mine = [e for e in self.exercises if e.lab == lab]
            missing = set(MODES) - {e.mode for e in mine}
            if missing:
                raise ValueError(f"{lab} has no {', '.join(sorted(missing))} exercise.")
            items = sorted(e.prd_item for e in mine)
            if items != list(range(1, len(items) + 1)):
                raise ValueError(f"{lab}: exercises number the PRD items 1, 2, … once each.")
        return self


@lru_cache(maxsize=1)
def load() -> Catalogue:
    """The validated catalogue; a broken file fails here, not in a response."""
    return Catalogue.model_validate(json.loads(EXERCISES_PATH.read_text(encoding="utf-8")))


def _summary(exercise: Exercise) -> dict:
    return {
        "id": exercise.id,
        "lab": exercise.lab,
        "prd_item": exercise.prd_item,
        "mode": exercise.mode,
        "title": exercise.title,
        "estimated_minutes": exercise.estimated_minutes,
        "prerequisites": exercise.prerequisites,
        "verified": exercise.verified_by is not None,
        # How many criteria the challenge grades automatically against linked results.
        "graded": sum(1 for c in exercise.evaluation_criteria if c.check),
    }


def listing(lab: str | None = None, mode: str | None = None, full: bool = False) -> dict:
    catalogue = load()
    chosen = [
        e
        for e in catalogue.exercises
        if (lab is None or e.lab == lab) and (mode is None or e.mode == mode)
    ]
    return {
        "version": catalogue.version,
        "note": catalogue.note,
        "synthetic": True,
        "modes": catalogue.modes,
        "labs": [info.model_dump() for info in catalogue.labs if lab is None or info.id == lab],
        "exercises": [e.model_dump() if full else _summary(e) for e in chosen],
    }


def get(exercise_id: str) -> dict:
    for exercise in load().exercises:
        if exercise.id == exercise_id:
            return exercise.model_dump() | {"synthetic": True}
    raise HTTPException(404, "Exercise not found.")


def schema() -> dict:
    return Catalogue.model_json_schema()


if __name__ == "__main__":  # regenerate content/labs/exercises.schema.json
    target = EXERCISES_PATH.with_name("exercises.schema.json")
    target.write_text(json.dumps(schema(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote {target}")
