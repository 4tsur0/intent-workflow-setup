"""Typed candidate constraints for the synthetic CP execution boundary."""
from __future__ import annotations

from dataclasses import dataclass, replace
import re
from typing import Literal


class RunDenied(ValueError):
    """The operation does not match current CP policy or durable evidence."""


def require(condition: bool, reason: str) -> None:
    if not condition:
        raise RunDenied(reason)


def opaque(value: str) -> bool:
    return isinstance(value, str) and re.fullmatch(r"[a-zA-Z0-9_.:@-]{1,128}", value) is not None


def integer(value: int, minimum: int) -> bool:
    return type(value) is int and minimum <= value < 2**63 - 1


Route = Literal["native", "standalone", "alternate"]
_ROUTES = ("native", "standalone", "alternate")


@dataclass(frozen=True)
class Candidate:
    route: Route
    harness: str
    role: str
    model: str
    provider: str
    auxiliaries: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        require(self.route in _ROUTES, "INVALID_ROUTE")
        require(isinstance(self.auxiliaries, tuple) and all(opaque(ref) for ref in (
            self.harness, self.role, self.model, self.provider, *self.auxiliaries,
        )), "INVALID_CANDIDATE")


@dataclass(frozen=True)
class Limits:
    stages: int = 8
    parallel: int = 2
    seconds: int = 1800
    retries: int = 1

    def __post_init__(self) -> None:
        require(all(integer(value, minimum) for value, minimum in (
            (self.stages, 1), (self.parallel, 1), (self.seconds, 1), (self.retries, 0),
        )), "INVALID_LIMITS")

    def restrict(self, other: Limits) -> Limits:
        return Limits(min(self.stages, other.stages), min(self.parallel, other.parallel),
                      min(self.seconds, other.seconds), min(self.retries, other.retries))


@dataclass(frozen=True)
class ProjectPolicy:
    project: str
    generation: str
    candidates: tuple[Candidate, ...]
    scopes: tuple[str, ...]
    limits: Limits = Limits()

    def __post_init__(self) -> None:
        require(isinstance(self.candidates, tuple) and
                all(isinstance(c, Candidate) for c in self.candidates), "INVALID_CANDIDATES")
        require(isinstance(self.scopes, tuple) and
                all(opaque(ref) for ref in (self.project, self.generation, *self.scopes)),
                "INVALID_PROJECT")
        require(isinstance(self.limits, Limits), "INVALID_LIMITS")


@dataclass(frozen=True, order=True)
class Attempt:
    project: str
    job: str
    stage: str
    version: int
    number: int

    def __post_init__(self) -> None:
        require(all(opaque(ref) for ref in (self.project, self.job, self.stage)),
                "INVALID_ATTEMPT")
        require(integer(self.version, 1) and integer(self.number, 1), "INVALID_ATTEMPT")


@dataclass(frozen=True)
class RunSpec:
    attempt: Attempt
    generation: str
    # Opaque content/asset evidence and recipient references, never raw request text.
    asset_ref: str
    scope: str
    recipient: str
    candidate: Candidate
    parent: Attempt | None = None

    def __post_init__(self) -> None:
        require(isinstance(self.attempt, Attempt) and isinstance(self.candidate, Candidate),
                "INVALID_SPEC")
        require(self.parent is None or (
            isinstance(self.parent, Attempt)
            and (self.parent.project, self.parent.job) == (self.attempt.project, self.attempt.job)
            and self.parent.stage != self.attempt.stage
        ), "INVALID_PARENT")
        require(all(opaque(ref) for ref in (self.generation, self.scope, self.recipient)),
                "INVALID_SPEC")
        require(isinstance(self.asset_ref, str) and
                re.fullmatch(r"[0-9a-f]{64}", self.asset_ref) is not None,
                "INVALID_ASSET_CLOSURE_DIGEST")


@dataclass(frozen=True)
class Approval:
    approval_id: str
    spec: RunSpec
    expires_at: int
    limits: Limits

    def __post_init__(self) -> None:
        require(opaque(self.approval_id) and integer(self.expires_at, 1), "INVALID_APPROVAL")
        require(isinstance(self.spec, RunSpec) and isinstance(self.limits, Limits),
                "INVALID_APPROVAL")


def select_candidate(policy: ProjectPolicy, approved: tuple[Candidate, ...],
                     available: tuple[Candidate, ...], *, pin: Candidate | None = None,
                     ) -> Candidate:
    """Rank only exact, observed combinations; a pin never falls back."""
    eligible = [c for c in policy.candidates if c in approved and c in available]
    if pin is not None:
        require(pin in eligible, "PIN_UNAVAILABLE")
        return pin
    require(bool(eligible), "NO_ELIGIBLE_CANDIDATE")
    return eligible[0]


def default_order(policy: ProjectPolicy) -> ProjectPolicy:
    """Apply the default route order while preserving rank within each route."""
    return replace(policy, candidates=tuple(sorted(
        policy.candidates, key=lambda candidate: _ROUTES.index(candidate.route),
    )))
