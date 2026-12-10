"""Search spaces: typed parameters, conditional parameters and parameter constraints.

A search space maps parameter names to definitions, in declaration order:

    {"lookback": {"type": "integer", "low": 5, "high": 120},
     "learning_rate": {"type": "float", "low": 0.00001, "high": 0.1, "log": true},
     "model": {"type": "categorical", "choices": ["xgboost", "lightgbm"]},
     "depth": {"type": "integer", "low": 2, "high": 8,
               "condition": {"parameter": "model", "equals": "xgboost"}}}

- `integer`: whole numbers in [low, high], with an optional `step`; `log` samples
  them on a log scale (low >= 1).
- `float`: real numbers in [low, high], with an optional `step`; `log` samples on a
  log scale (low > 0). A log-scale parameter has no step.
- `categorical`: one of `choices` (numbers or short strings).
- `condition`: the parameter is active, and so sampled and passed to the strategy,
  only when an earlier parameter `equals` a value or is `in` a list. An inactive
  parameter is absent from the configuration.

Constraints are comparisons over numeric parameters, such as `fast < slow` or
`slow - fast >= 20`. They are parsed into a small expression tree (names, numbers,
+ - * /, comparisons), never evaluated as Python. A constraint that names an inactive
parameter does not apply to that configuration.
"""

from __future__ import annotations

import ast
import math
import operator
import re
from typing import Annotated, Iterator, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StrictFloat,
    StrictInt,
    StringConstraints,
    model_validator,
)

from quanta.domain.research.provenance import digest

NAME = r"^[a-z][a-z0-9_]{0,23}$"
MAX_PARAMETERS = 8
MAX_CHOICES = 32
MAX_CONSTRAINTS = 8
MAX_CONSTRAINT_LENGTH = 200
# A parameter enumerated for grid search may have at most this many values.
MAX_GRID_VALUES = 1000
BOUND = 1e6
_NAME = re.compile(NAME)

Number = StrictInt | StrictFloat
Choice = StrictInt | StrictFloat | Annotated[str, StringConstraints(min_length=1, max_length=40)]


def _finite(value, what: str) -> None:
    if isinstance(value, (int, float)) and (not math.isfinite(value) or abs(value) > BOUND):
        raise ValueError(f"{what} must be finite numbers within ±1,000,000.")


class Condition(BaseModel):
    """Active only when `parameter` equals a value, or is one of `in`."""

    model_config = ConfigDict(extra="forbid", populate_by_name=True)
    parameter: str = Field(pattern=NAME)
    equals: Choice | None = None
    in_: list[Choice] | None = Field(None, alias="in", min_length=1, max_length=MAX_CHOICES)

    @model_validator(mode="after")
    def one_test(self):
        if (self.equals is None) == (self.in_ is None):
            raise ValueError("A condition gives exactly one of `equals` or `in`.")
        return self

    def values(self) -> list:
        return [self.equals] if self.in_ is None else list(self.in_)

    def normalized(self) -> dict:
        if self.in_ is None:
            return {"parameter": self.parameter, "equals": self.equals}
        return {"parameter": self.parameter, "in": list(self.in_)}


class Parameter(BaseModel):
    model_config = ConfigDict(extra="forbid")
    type: Literal["integer", "int", "float", "categorical"]
    low: Number | None = None
    high: Number | None = None
    step: Number | None = None
    log: bool = False
    choices: list[Choice] | None = Field(None, min_length=1, max_length=MAX_CHOICES)
    condition: Condition | None = None

    @model_validator(mode="after")
    def coherent(self):
        if self.type == "int":
            self.type = "integer"
        if self.type == "categorical":
            if self.choices is None:
                raise ValueError("A categorical parameter needs `choices`.")
            if self.low is not None or self.high is not None or self.step is not None or self.log:
                raise ValueError("A categorical parameter takes `choices`, not a range.")
            for choice in self.choices:
                _finite(choice, "Choices")
            if len(set(map(_key, self.choices))) != len(self.choices):
                raise ValueError("Choices must be distinct.")
            return self
        if self.choices is not None:
            raise ValueError(f"A {self.type} parameter takes `low` and `high`, not `choices`.")
        if self.low is None or self.high is None:
            raise ValueError(f"A {self.type} parameter needs `low` and `high`.")
        for value in (self.low, self.high, self.step):
            _finite(value, "Bounds and steps")
        if not self.low < self.high:
            raise ValueError("`low` must be below `high`.")
        if self.log and self.step is not None and not (self.type == "integer" and self.step == 1):
            raise ValueError("A log-scale parameter cannot have a `step`.")
        if self.step is not None and self.step <= 0:
            raise ValueError("`step` must be positive.")
        if self.type == "integer":
            if not all(float(v).is_integer() for v in (self.low, self.high)):
                raise ValueError("An integer parameter needs whole-number bounds.")
            if self.step is not None and not float(self.step).is_integer():
                raise ValueError("An integer parameter needs a whole-number `step`.")
            self.low, self.high = int(self.low), int(self.high)
            self.step = None if self.step in (None, 1) else int(self.step)
            if self.log and self.low < 1:
                raise ValueError("A log-scale integer parameter needs `low` of at least 1.")
        else:
            self.low, self.high = float(self.low), float(self.high)
            self.step = None if self.step is None else float(self.step)
            if self.log and self.low <= 0:
                raise ValueError("A log-scale float parameter needs `low` above 0.")
        return self

    @property
    def numeric(self) -> bool:
        return self.type != "categorical" or all(not isinstance(c, str) for c in self.choices)

    def normalized(self) -> dict:
        """The definition with defaults applied, as frozen into a study."""
        out: dict = {"type": self.type}
        if self.type == "categorical":
            out["choices"] = list(self.choices)
        else:
            out.update(low=self.low, high=self.high)
            if self.step is not None:
                out["step"] = self.step
            if self.log:
                out["log"] = True
        if self.condition is not None:
            out["condition"] = self.condition.normalized()
        return out

    def values(self) -> list | None:
        """Every value, for grid search; None for a continuous float."""
        if self.type == "categorical":
            return list(self.choices)
        if self.type == "integer":
            step = self.step or 1
            count = (self.high - self.low) // step + 1
            if count > MAX_GRID_VALUES:
                return None
            return [self.low + k * step for k in range(count)]
        if self.step is None:
            return None
        count = int(math.floor((self.high - self.low) / self.step + 1e-9)) + 1
        if count > MAX_GRID_VALUES:
            return None
        return [round(self.low + k * self.step, 12) for k in range(count)]


def _key(value):
    # 1 and 1.0 are the same choice; "1" is another.
    return ("s", value) if isinstance(value, str) else ("n", float(value))


Space = dict[str, Parameter]


def check(space: Space) -> Space:
    """Validate names, size and conditions. A condition names an earlier parameter that
    is categorical or integer, and only values that parameter can take."""
    if not space:
        raise ValueError("The search space needs at least one parameter.")
    if len(space) > MAX_PARAMETERS:
        raise ValueError(f"The search space has more than {MAX_PARAMETERS} parameters.")
    seen: list[str] = []
    for name, parameter in space.items():
        if not isinstance(name, str) or not _NAME.match(name):
            raise ValueError(
                f"Parameter name {name!r} must start with a lowercase letter and use only "
                "lowercase letters, digits and underscores (at most 24 characters)."
            )
        condition = parameter.condition
        if condition is not None:
            if condition.parameter == name:
                raise ValueError(f"{name} cannot depend on itself.")
            if condition.parameter not in seen:
                raise ValueError(
                    f"The condition of {name} names {condition.parameter}, which must be "
                    "declared before it."
                )
            parent = space[condition.parameter]
            if parent.type == "float":
                raise ValueError(
                    f"The condition of {name} depends on {condition.parameter}, a float; "
                    "use a categorical or integer parameter."
                )
            for value in condition.values():
                if not _can_take(parent, value):
                    raise ValueError(
                        f"The condition of {name} tests {condition.parameter} for {value!r}, "
                        "which it can never take."
                    )
        seen.append(name)
    return space


def _can_take(parameter: Parameter, value) -> bool:
    if parameter.type == "categorical":
        return _key(value) in set(map(_key, parameter.choices))
    if isinstance(value, str) or not float(value).is_integer():
        return False
    step = parameter.step or 1
    return parameter.low <= value <= parameter.high and (value - parameter.low) % step == 0


def normalized(space: Space) -> dict:
    return {name: parameter.normalized() for name, parameter in space.items()}


def from_grid(parameters) -> Space:
    """An experiment's grid (spec.strategy.parameters) as a categorical space, in order."""
    return {p.name: Parameter(type="categorical", choices=list(p.values)) for p in parameters}


def active(parameter: Parameter, params: dict) -> bool:
    condition = parameter.condition
    if condition is None:
        return True
    if condition.parameter not in params:
        return False
    return _key(params[condition.parameter]) in set(map(_key, condition.values()))


def sample(space: Space, rng) -> dict:
    """One configuration drawn uniformly (log-uniformly where `log`), parents first.

    `rng` is a numpy Generator; values are plain Python numbers, which the guided
    sandbox requires."""
    out: dict = {}
    for name, parameter in space.items():
        if active(parameter, out):
            out[name] = _draw(parameter, rng)
    return out


def _draw(parameter: Parameter, rng):
    if parameter.type == "categorical":
        return parameter.choices[int(rng.integers(len(parameter.choices)))]
    low, high = parameter.low, parameter.high
    if parameter.type == "integer":
        if parameter.log:
            value = round(math.exp(rng.uniform(math.log(low - 0.5), math.log(high + 0.5))))
            return int(min(high, max(low, value)))
        step = parameter.step or 1
        return int(low + step * int(rng.integers((high - low) // step + 1)))
    if parameter.log:
        return float(min(high, max(low, math.exp(rng.uniform(math.log(low), math.log(high))))))
    if parameter.step is not None:
        count = int(math.floor((high - low) / parameter.step + 1e-9)) + 1
        return float(round(low + parameter.step * int(rng.integers(count)), 12))
    return float(rng.uniform(low, high))


def grid(space: Space, constraints: list[Constraint], limit: int) -> tuple[list[dict], int]:
    """Every configuration in row-major order (the last parameter varies fastest), with
    inactive parameters left out and points that break a constraint skipped.

    Returns the points and how many were skipped. Raises ValueError when a parameter
    has no finite list of values, or when more than `limit` points remain."""
    for name, parameter in space.items():
        if parameter.values() is None:
            raise ValueError(
                f"Grid search needs a finite list of values: give {name} a `step`, or "
                f"at most {MAX_GRID_VALUES} values."
            )
    points, skipped = [], 0
    for point in _expand(space, list(space), 0, {}):
        if all(c.satisfied(point) for c in constraints):
            points.append(point)
            if len(points) > limit:
                raise ValueError(
                    f"The grid has more than {limit} points; grid search evaluates every "
                    "point, so raise max_trials or narrow the space."
                )
        else:
            skipped += 1
    return points, skipped


def _expand(space: Space, names: list[str], i: int, partial: dict) -> Iterator[dict]:
    if i == len(names):
        yield dict(partial)
        return
    parameter = space[names[i]]
    if not active(parameter, partial):
        yield from _expand(space, names, i + 1, partial)
        return
    for value in parameter.values():
        partial[names[i]] = value
        yield from _expand(space, names, i + 1, partial)
        del partial[names[i]]


def params_sha256(params: dict) -> str:
    return digest(params)


# ---------------------------------------------------------------- constraints

_BINARY = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
}
_COMPARE = {
    ast.Lt: operator.lt,
    ast.LtE: operator.le,
    ast.Gt: operator.gt,
    ast.GtE: operator.ge,
    ast.Eq: operator.eq,
    ast.NotEq: operator.ne,
}


class Constraint:
    """A parsed comparison such as `fast < slow`."""

    def __init__(self, text: str, space: Space):
        self.text = text
        problem = f"Constraint {text!r} must compare parameters and numbers, such as 'fast < slow'."
        if len(text) > MAX_CONSTRAINT_LENGTH:
            raise ValueError(f"A constraint has at most {MAX_CONSTRAINT_LENGTH} characters.")
        try:
            tree = ast.parse(text.strip(), mode="eval").body
        except SyntaxError:
            raise ValueError(problem) from None
        if not isinstance(tree, ast.Compare):
            raise ValueError(problem)
        self.names: set[str] = set()
        self._check(tree, space, problem)
        self.tree = tree

    def _check(self, node, space: Space, problem: str) -> None:
        if isinstance(node, ast.Compare):
            if not all(type(op) in _COMPARE for op in node.ops):
                raise ValueError(problem)
            for child in (node.left, *node.comparators):
                if isinstance(child, ast.Compare):
                    raise ValueError(problem)
                self._check(child, space, problem)
        elif isinstance(node, ast.BinOp) and type(node.op) in _BINARY:
            self._check(node.left, space, problem)
            self._check(node.right, space, problem)
        elif isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
            self._check(node.operand, space, problem)
        elif isinstance(node, ast.Name):
            if node.id not in space:
                raise ValueError(
                    f"Constraint {self.text!r} names {node.id}, which is not a parameter."
                )
            if not space[node.id].numeric:
                raise ValueError(
                    f"Constraint {self.text!r} names {node.id}, whose choices are not all numbers."
                )
            self.names.add(node.id)
        elif isinstance(node, ast.Constant) and type(node.value) in (int, float):
            _finite(node.value, "Constraint constants")
        else:
            raise ValueError(problem)

    def satisfied(self, params: dict) -> bool:
        if not self.names <= params.keys():
            return True  # it names an inactive parameter: it does not apply
        try:
            return bool(_evaluate(self.tree, params))
        except ZeroDivisionError:
            return False


def _evaluate(node, params: dict):
    if isinstance(node, ast.Compare):
        left = _evaluate(node.left, params)
        for op, comparator in zip(node.ops, node.comparators):
            right = _evaluate(comparator, params)
            if not _COMPARE[type(op)](left, right):
                return False
            left = right
        return True
    if isinstance(node, ast.BinOp):
        return _BINARY[type(node.op)](_evaluate(node.left, params), _evaluate(node.right, params))
    if isinstance(node, ast.UnaryOp):
        value = _evaluate(node.operand, params)
        return -value if isinstance(node.op, ast.USub) else value
    if isinstance(node, ast.Name):
        return params[node.id]
    return node.value


def constraints(texts: list[str], space: Space) -> list[Constraint]:
    if len(texts) > MAX_CONSTRAINTS:
        raise ValueError(f"A study has at most {MAX_CONSTRAINTS} constraints.")
    return [Constraint(text, space) for text in texts]
