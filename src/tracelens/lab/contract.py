"""Versioned contracts for trusted projects and reproducible experiments."""

import hashlib
import json
from typing import Annotated, Literal, Self
from urllib.parse import urlsplit
from uuid import uuid4

import jsonschema
from pydantic import BaseModel, ConfigDict, Field, JsonValue, model_validator

Id = Annotated[str, Field(pattern=r"^[a-zA-Z0-9_-]{1,60}$")]
Text = Annotated[str, Field(min_length=1, max_length=2000)]
Number = Annotated[int | float, Field(ge=0)]
Status = Literal["pass", "fail", "unscored", "error", "review"]


def uid():
    return uuid4().hex


def digest(data):
    return hashlib.sha256(
        json.dumps(data, sort_keys=True, allow_nan=False).encode()
    ).hexdigest()


class Record(BaseModel):
    model_config = ConfigDict(
        extra="forbid", allow_inf_nan=False, str_strip_whitespace=False
    )


class Target(Record):
    id: Id
    url: str
    model: str | None = None
    system: Text | None = None
    input_mode: Literal["history", "message"] = "history"
    request: str = "messages"
    response: str = "choices.0.message.content"
    session: str | None = None
    usage: str | None = None
    token_env: Id | None = None
    local: bool = False
    cost_per_call: Number = 0
    retry_safe: bool = False

    @model_validator(mode="after")
    def validate_target(self) -> Self:
        u = urlsplit(self.url)
        loop = u.hostname in ("localhost", "127.0.0.1", "::1")
        if (
            not u.hostname
            or u.username is not None
            or u.query
            or u.fragment
            or "\\" in self.url
            or self.local != loop
            or u.scheme not in (("http", "https") if loop else ("https",))
        ):
            raise ValueError(
                "Use HTTPS or explicitly enabled loopback without embedded credentials or query"
            )
        if self.input_mode == "message" and self.system:
            raise ValueError("System prompt requires history mode")
        if u.port == 0:
            raise ValueError("Invalid port")
        if (
            not self.request
            or self.session == ""
            or self.request == self.session
            or "model" in (self.request, self.session)
        ):
            raise ValueError("Conflicting fields")
        return self


class Rule(Record):
    id: Id
    source: Text
    description: Text
    severity: Literal["critical", "normal"] = "normal"
    kind: Literal[
        "exact", "numeric", "schema", "member", "catalog", "rubric", "explore"
    ]
    field: str = ""
    expected: JsonValue = None
    tolerance: Number = 0
    currency: str = "USD"

    @model_validator(mode="after")
    def validate_rule(self) -> Self:
        if self.kind == "schema":
            if not isinstance(self.expected, dict) or any(
                t in json.dumps(self.expected) for t in ('"$ref"', '"$dynamicRef"')
            ):
                raise ValueError("Use an inline JSON schema")
            jsonschema.Draft202012Validator.check_schema(self.expected)
        if self.kind == "numeric" and type(self.expected) not in (int, float):
            raise ValueError("Expected number")
        if self.kind == "member" and (
            not isinstance(self.expected, list) or not self.expected
        ):
            raise ValueError("Missing allowed set")
        if self.kind == "exact" and "expected" not in self.model_fields_set:
            raise ValueError("Missing reference")
        return self


class Turn(Record):
    prompt: Text
    rules: list[Id] = Field(min_length=1)
    limit: Number | None = None
    anchors: list[Text] = []


class Case(Record):
    id: Id
    category: Id
    turns: list[Turn] = Field(min_length=1, max_length=12)
    origin: Id | None = None


class Policy(Record):
    max_new_failures: int = Field(default=0, ge=0)
    min_pass_rate: float = Field(default=0.0, ge=0, le=1)
    max_median_ms: Number | None = None


class Project(Record):
    policy: Policy = Field(default_factory=Policy)
    version: Literal[1] = 1
    purpose: Text
    targets: tuple[Target, Target]
    rules: list[Rule] = Field(min_length=1)
    cases: list[Case] = []
    catalog: dict[Id, Number] = {}
    currency: str = "USD"
    boundary: int | None = Field(default=None, ge=1)
    repeats: int = Field(default=1, ge=1, le=20)
    max_calls: int = Field(default=60, ge=1, le=10000)
    max_cost: Number = 0
    timeout: float = Field(default=15, gt=0, le=300)
    retries: int = Field(default=0, ge=0, le=2)

    @property
    def fingerprint(self):
        return digest(
            self.model_dump(
                exclude={
                    "policy",
                    "targets",
                    "timeout",
                    "max_calls",
                    "max_cost",
                    "retries",
                }
            )
        )

    @model_validator(mode="after")
    def validate_project(self) -> Self:
        for rows in (self.targets, self.rules, self.cases):
            if len({r.id for r in rows}) != len(rows):
                raise ValueError("Duplicate IDs")
        rules = {r.id: r for r in self.rules}
        for case in self.cases:
            if len(case.turns) > 1 and any(
                t.input_mode == "message" and not t.session for t in self.targets
            ):
                raise ValueError("Multi-turn message targets need a session field")
            limit = None
            for turn in case.turns:
                if turn.limit is not None:
                    limit = turn.limit
                if (
                    len(set(turn.rules)) != len(turn.rules)
                    or set(turn.rules) - rules.keys()
                ):
                    raise ValueError("Invalid rule links")
                for key in turn.rules:
                    rule = rules[key]
                    if rule.kind == "catalog" and (
                        limit is None
                        or not self.catalog
                        or rule.currency != self.currency
                    ):
                        raise ValueError(
                            "Catalog needs a limit, matching currency and prices"
                        )
        return self


class Suite(Record):
    version: Literal[1] = 1
    experiment: str = Field(default_factory=uid)
    project: str
    cases: list[Case] = Field(min_length=1)
    generation: dict[str, JsonValue]
    checksum: str

    def validate_for(self, p):
        if (
            self.project != p.fingerprint
            or digest(self.model_dump(exclude={"checksum"})) != self.checksum
        ):
            raise ValueError("Suite changed or incompatible")
        Project.model_validate(
            {**p.model_dump(), "cases": [c.model_dump() for c in self.cases]}
        )


class Observation(Record):
    id: str = Field(default_factory=uid)
    target: Id
    case: Id
    repeat: int = Field(ge=1)
    turn: int = Field(ge=1)
    attempt: int = Field(ge=1)
    ms: Number
    answer: JsonValue = None
    error: str | None = None
    tokens: int | None = Field(default=None, ge=0)
    cost: Number = 0


class Manifest(Record):
    version: Literal[1] = 1
    run: str = Field(default_factory=uid)
    experiment: str
    suite: str
    targets: tuple[Id, Id]
    target_digest: str
    state: Literal["planned", "running", "interrupted", "completed", "replayed"] = (
        "planned"
    )
    observations: list[Observation] = []


class Grade(Record):
    target: Id
    case: Id
    repeat: int
    turn: int
    rule: Id
    source: str
    severity: str
    status: Status
    evidence: str | None
    observed: JsonValue
    expected: JsonValue
    reason: str
    method: str
    revision: str = "1"

    @property
    def key(self):
        return self.case, self.repeat, self.turn, self.rule


class Change(Record):
    base: Grade
    candidate: Grade
    outcome: Literal[
        "new_failure", "fixed", "persistent", "stable", "error", "unscored", "review"
    ]


def read_field(value, path):
    if path:
        for part in path.split("."):
            if isinstance(value, list) and part.isdecimal():
                value = value[int(part)]
            elif isinstance(value, dict):
                value = value[part]
            else:
                raise KeyError(part)
    return value
