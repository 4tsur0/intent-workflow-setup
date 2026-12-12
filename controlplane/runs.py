"""Durable CP ledger for synthetic runtime adapters, not a production launch endpoint.

Adapters and the owner verifier are trusted ports. Queue acceptance is not
observation. In particular, an adapter must not launch descendants on its own:
each independently launched operation needs its own CP attempt and reservation.
The synthetic launch step holds the same SQLite writer fence as CP stop,
policy replacement and revocation, through synchronous local process creation.
The test adapter must use the measured immutable snapshot, may not defer launch
or write to the ledger from the launch callback, and must honor the ticket.
This is not an OS/process-group sandbox or authority for external queue delivery.
"""
from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import asdict, astuple, dataclass
import hashlib
import json
from pathlib import Path
import sqlite3
from typing import Literal

from controlplane.run_policy import (
    Approval, Attempt, Limits, ProjectPolicy, RunSpec, integer, opaque, require,
)

Terminal = Literal["succeeded", "failed", "stopped", "not_started"]
_TERMINAL = ("succeeded", "failed", "stopped", "not_started")

_SCHEMA = """
CREATE TABLE IF NOT EXISTS project_policy (
    project TEXT PRIMARY KEY, generation TEXT NOT NULL, body TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS used_generation (
    project TEXT NOT NULL, generation TEXT NOT NULL, PRIMARY KEY(project, generation)
);
CREATE TABLE IF NOT EXISTS job_limits (
    project TEXT NOT NULL, job TEXT NOT NULL, body TEXT NOT NULL, PRIMARY KEY(project, job)
);
CREATE TABLE IF NOT EXISTS approval (
    id TEXT PRIMARY KEY, body TEXT NOT NULL,
    revoked INTEGER NOT NULL DEFAULT 0, consumed INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS attempt (
    id TEXT PRIMARY KEY, project TEXT NOT NULL, job TEXT NOT NULL, stage TEXT NOT NULL,
    version INTEGER NOT NULL, number INTEGER NOT NULL, spec TEXT NOT NULL,
    approval_id TEXT NOT NULL REFERENCES approval(id),
    parent_id TEXT REFERENCES attempt(id),
    started_at INTEGER NOT NULL, deadline INTEGER NOT NULL,
    updated_at INTEGER NOT NULL, run_id TEXT UNIQUE, stop_requested_at INTEGER,
    terminal TEXT, proof TEXT, cost_micros INTEGER, cost_ref TEXT,
    UNIQUE(project, job, stage, version, number)
);
CREATE INDEX IF NOT EXISTS attempt_job ON attempt (project, job, stage);
CREATE INDEX IF NOT EXISTS attempt_parent ON attempt (parent_id);
CREATE TABLE IF NOT EXISTS outbox (
    event_id TEXT PRIMARY KEY, attempt_id TEXT UNIQUE NOT NULL REFERENCES attempt(id),
    body TEXT NOT NULL, delivered INTEGER NOT NULL DEFAULT 0,
    offered INTEGER NOT NULL DEFAULT 0
);
"""


def _canonical(data: object) -> str:
    return json.dumps(data, sort_keys=True, separators=(",", ":"))


def _digest(*parts: object) -> str:
    return hashlib.sha256(_canonical(parts).encode()).hexdigest()


def _attempt_id(attempt: Attempt) -> str:
    return _digest(*astuple(attempt))


@dataclass(frozen=True)
class LaunchTicket:
    attempt: Attempt
    spec: RunSpec
    deadline: int


@dataclass(frozen=True)
class Observation:
    """Trusted adapter evidence tied to an exact attempt and known queue run.

    A terminal status without independently established child/absence proof is
    not a terminal observation. For non-start the verifier must establish that
    no launch occurred and no queued delivery can still launch. A cost is an
    integer in queue-defined micro-units; missing is distinct from measured zero.
    """
    attempt: Attempt
    run_id: str | None
    outcome: Terminal
    proof_ref: str
    descendants_exited: bool = False
    never_started: bool = False
    cost_micros: int | None = None
    cost_ref: str | None = None

    def __post_init__(self) -> None:
        require(self.outcome in _TERMINAL and opaque(self.proof_ref), "INVALID_OBSERVATION")
        require(self.run_id is None or opaque(self.run_id), "INVALID_RUN_ID")
        require(type(self.descendants_exited) is bool and type(self.never_started) is bool,
                "INVALID_OBSERVATION")
        require((self.cost_micros is None and self.cost_ref is None) or (
            integer(self.cost_micros, 0) and opaque(self.cost_ref) and self.run_id is not None
        ), "INVALID_COST_EVIDENCE")


class RunStore:
    """Trusted synthetic boundary; use a dedicated local DB, not the legacy gate DB."""

    def __init__(self, path: Path, clock: Callable[[], int], *,
                 verify_owner: Callable[[Approval, bytes], bool],
                 inspect_effective: Callable[[RunSpec], tuple[str, str] | None],
                 verify_observation: Callable[[Observation], bool]):
        self._path = path
        self._clock = clock
        self._verify_owner = verify_owner
        self._inspect_effective = inspect_effective
        self._verify_observation = verify_observation
        with self._db() as db:
            db.executescript(_SCHEMA)
        with self._db(write=True) as db:
            if not any(row["name"] == "offered" for row in db.execute("PRAGMA table_info(outbox)")):
                # Old rows could already be in a receiver's hands; freeze their payloads.
                db.execute("ALTER TABLE outbox ADD COLUMN offered INTEGER NOT NULL DEFAULT 1")

    def _now(self) -> int:
        now = self._clock()
        require(integer(now, 0), "INVALID_CLOCK")
        return now

    @contextmanager
    def _db(self, *, write: bool = False) -> Iterator[sqlite3.Connection]:
        db = sqlite3.connect(self._path, isolation_level=None)
        db.row_factory = sqlite3.Row
        try:
            db.execute("PRAGMA foreign_keys = ON")
            if write:
                db.execute("BEGIN IMMEDIATE")
            yield db
            if write:
                db.commit()
        except BaseException:
            if write:
                db.rollback()
            raise
        finally:
            db.close()

    def set_policy(self, policy: ProjectPolicy) -> None:
        """Trusted administration only; activation always needs a fresh generation."""
        body = _canonical(asdict(policy))
        with self._db(write=True) as db:
            old = db.execute("SELECT generation, body FROM project_policy WHERE project = ?",
                             (policy.project,)).fetchone()
            if old is not None and old["body"] == body:
                return
            used = db.execute("SELECT 1 FROM used_generation WHERE project = ? AND generation = ?",
                              (policy.project, policy.generation)).fetchone()
            require(used is None, "GENERATION_REUSED")
            db.execute("INSERT INTO used_generation VALUES (?, ?)",
                       (policy.project, policy.generation))
            db.execute("INSERT INTO project_policy VALUES (?, ?, ?) "
                       "ON CONFLICT(project) DO UPDATE SET generation=excluded.generation, "
                       "body=excluded.body", (policy.project, policy.generation, body))

    def register_approval(self, approval: Approval, attestation: bytes) -> None:
        """Only the injected owner verifier can authenticate the exact typed approval."""
        require(self._verify_owner(approval, attestation) is True, "OWNER_APPROVAL_UNVERIFIED")
        body = _canonical(asdict(approval))
        with self._db(write=True) as db:
            old = db.execute("SELECT body FROM approval WHERE id = ?",
                             (approval.approval_id,)).fetchone()
            require(old is None or old["body"] == body, "APPROVAL_ID_CONFLICT")
            if old is None:
                db.execute("INSERT INTO approval (id, body) VALUES (?, ?)",
                           (approval.approval_id, body))

    def revoke(self, approval_id: str) -> None:
        with self._db(write=True) as db:
            changed = db.execute("UPDATE approval SET revoked = 1 WHERE id = ?", (approval_id,))
            require(changed.rowcount == 1, "NO_APPROVAL")

    def start(self, spec: RunSpec, approval_id: str,
              dispatch: Callable[[LaunchTicket], str | None]) -> dict:
        """Reserve once, then reauthorize at the guarded synthetic launch step.

        A rejected or interrupted launch leaves its reservation unknown; only
        independent evidence can resolve it. Replays only read durable state.
        ``dispatch`` is a trusted synchronous local test adapter, not a queue API.
        """
        attempt = spec.attempt
        aid = _attempt_id(attempt)
        body = _canonical(asdict(spec))
        with self._db(write=True) as db:
            old = db.execute("SELECT * FROM attempt WHERE id = ?", (aid,)).fetchone()
            if old is not None:
                require(old["spec"] == body and old["approval_id"] == approval_id,
                        "ATTEMPT_CONFLICT")
                return self._status(old)
            expiry, limits = self._authorization(db, spec, approval_id, consumed=False)
            job_key = (attempt.project, attempt.job)
            previous_limits = db.execute(
                "SELECT body FROM job_limits WHERE project = ? AND job = ?", job_key,
            ).fetchone()
            if previous_limits is not None:
                limits = limits.restrict(Limits(**json.loads(previous_limits["body"])))
            parent = self._active_parent(db, spec)
            parent_id = None
            approval_expiry = expiry
            if parent is not None:
                expiry = min(expiry, parent["deadline"])
                parent_id = parent["id"]
            now = self._inspect_at_launch(spec)
            require(now < approval_expiry, "APPROVAL_EXPIRED")
            deadline = self._check_budget(db, attempt, now, limits, expiry)
            db.execute(
                "INSERT INTO job_limits VALUES (?, ?, ?) "
                "ON CONFLICT(project, job) DO UPDATE SET body=excluded.body",
                (*job_key, _canonical(asdict(limits))),
            )
            db.execute("UPDATE approval SET consumed = 1 WHERE id = ?", (approval_id,))
            db.execute(
                "INSERT INTO attempt (id, project, job, stage, version, number, spec, approval_id,"
                " parent_id, started_at, deadline, updated_at)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (aid, *astuple(attempt), body, approval_id, parent_id, now, deadline, now),
            )
        return self._dispatch_reserved(spec, approval_id, dispatch)

    @staticmethod
    def _authorization(db: sqlite3.Connection, spec: RunSpec,
                       approval_id: str, *, consumed: bool) -> tuple[int, Limits]:
        record = db.execute("SELECT * FROM approval WHERE id = ?", (approval_id,)).fetchone()
        require(record is not None and not record["revoked"] and
                bool(record["consumed"]) == consumed, "APPROVAL_UNAVAILABLE")
        approval = json.loads(record["body"])
        require(approval["spec"] == json.loads(_canonical(asdict(spec))), "APPROVAL_SCOPE_CHANGED")
        row = db.execute("SELECT * FROM project_policy WHERE project = ?",
                         (spec.attempt.project,)).fetchone()
        require(row is not None and row["generation"] == spec.generation, "GENERATION_CHANGED")
        policy = json.loads(row["body"])
        require(approval["spec"]["candidate"] in policy["candidates"] and
                spec.scope in policy["scopes"], "PROJECT_POLICY_DENIED")
        limits = Limits(**policy["limits"]).restrict(Limits(**approval["limits"]))
        return approval["expires_at"], limits

    def _active_parent(self, db: sqlite3.Connection, spec: RunSpec) -> sqlite3.Row | None:
        if spec.parent is None:
            return None
        parent = self._lookup(db, spec.parent)
        parent_spec = json.loads(parent["spec"])
        require((parent_spec["generation"], parent_spec["scope"], parent_spec["recipient"])
                == (spec.generation, spec.scope, spec.recipient), "PARENT_SCOPE_CHANGED")
        current = parent
        while True:
            require(current["terminal"] is None and current["run_id"] is not None and
                    current["stop_requested_at"] is None, "PARENT_INACTIVE")
            if current["parent_id"] is None:
                return parent
            current = db.execute("SELECT * FROM attempt WHERE id = ?",
                                 (current["parent_id"],)).fetchone()

    def _inspect_at_launch(self, spec: RunSpec) -> int:
        # The verifier must inspect the actual immutable snapshot the test launch uses.
        require(self._inspect_effective(spec) == (spec.generation, spec.asset_ref),
                "EFFECTIVE_ASSETS_CHANGED")
        return self._now()

    def _dispatch_reserved(self, spec: RunSpec, approval_id: str,
                           dispatch: Callable[[LaunchTicket], str | None]) -> dict:
        """Only the caller that just committed a new reservation reaches this step."""
        attempt = spec.attempt
        with self._db(write=True) as db:
            row = self._lookup(db, attempt)
            require(row["approval_id"] == approval_id and row["spec"] == _canonical(asdict(spec)),
                    "ATTEMPT_CONFLICT")
            require(row["stop_requested_at"] is None, "STOP_REQUESTED")
            require(row["run_id"] is None and row["terminal"] is None, "ATTEMPT_NOT_LAUNCHABLE")
            expiry, _ = self._authorization(db, spec, approval_id, consumed=True)
            parent = self._active_parent(db, spec)
            deadline = min(row["deadline"], expiry)
            if parent is not None:
                deadline = min(deadline, parent["deadline"])
            # Another reservation may have lowered the persisted job time budget.
            budget = db.execute("SELECT body FROM job_limits WHERE project=? AND job=?",
                                (attempt.project, attempt.job)).fetchone()
            first = db.execute("SELECT min(started_at) FROM attempt WHERE project=? AND job=?",
                               (attempt.project, attempt.job)).fetchone()[0]
            deadline = min(deadline, first + Limits(**json.loads(budget["body"])).seconds)
            now = self._inspect_at_launch(spec)
            require(now < expiry, "APPROVAL_EXPIRED")
            require(row["started_at"] <= now < deadline, "TIME_LIMIT")
            if deadline != row["deadline"]:
                db.execute("UPDATE attempt SET deadline=? WHERE id=?", (deadline, row["id"]))
            # Hold the writer fence throughout actual synchronous local spawn, not
            # just when returning a ticket. If this transaction fails after spawn,
            # the earlier reservation remains and replays still cannot start.
            run_id = dispatch(LaunchTicket(attempt, spec, deadline))
            if run_id is not None:
                self._bind_acceptance(db, row, run_id)
            return self._status(self._lookup(db, attempt))

    @staticmethod
    def _check_budget(db: sqlite3.Connection, attempt: Attempt, now: int,
                      limits: Limits, expiry: int) -> int:
        rows = db.execute("SELECT * FROM attempt WHERE project = ? AND job = ?",
                          (attempt.project, attempt.job)).fetchall()
        stages = {row["stage"] for row in rows}
        previous = [row for row in rows if row["stage"] == attempt.stage]
        require(len(stages | {attempt.stage}) <= limits.stages, "STAGE_LIMIT")
        require(sum(row["terminal"] is None for row in rows) < limits.parallel,
                "PARALLEL_LIMIT")
        require(all(row["terminal"] is not None for row in previous), "STAGE_ACTIVE")
        if previous:
            latest = max(previous, key=lambda row: (row["version"], row["number"]))
            require(attempt.version >= latest["version"], "STALE_STAGE_VERSION")
            expected = latest["number"] + 1 if attempt.version == latest["version"] else 1
            require(latest["terminal"] in ("failed", "not_started"), "STAGE_NOT_RETRYABLE")
        else:
            expected = 1
        require(attempt.number == expected and len(previous) <= limits.retries, "RETRY_LIMIT")
        first = min((row["started_at"] for row in rows), default=now)
        deadline = min(first + limits.seconds, expiry)
        require(first <= now < deadline < 2**63 - 1, "TIME_LIMIT")
        return deadline

    @staticmethod
    def _lookup(db: sqlite3.Connection, attempt: Attempt) -> sqlite3.Row:
        row = db.execute("SELECT * FROM attempt WHERE id = ?", (_attempt_id(attempt),)).fetchone()
        require(row is not None, "UNKNOWN_ATTEMPT")
        return row

    def record_acceptance(self, attempt: Attempt, run_id: str) -> None:
        """Bind an authenticated adapter's acceptance/correlation, never completion."""
        with self._db(write=True) as db:
            self._bind_acceptance(db, self._lookup(db, attempt), run_id)

    def _bind_acceptance(self, db: sqlite3.Connection, row: sqlite3.Row, run_id: str) -> None:
        require(opaque(run_id), "INVALID_RUN_ID")
        if row["run_id"] == run_id:
            return
        require(row["run_id"] is None and row["terminal"] is None, "RUN_ID_CONFLICT")
        reused = db.execute("SELECT 1 FROM attempt WHERE run_id = ?", (run_id,)).fetchone()
        require(reused is None, "RUN_ID_REUSED")
        db.execute("UPDATE attempt SET run_id = ?, updated_at = ? WHERE id = ?",
                   (run_id, self._now(), row["id"]))

    def request_stop(self, attempt: Attempt) -> dict:
        with self._db(write=True) as db:
            row = self._lookup(db, attempt)
            if row["terminal"] is None and row["stop_requested_at"] is None:
                now = self._now()
                db.execute("UPDATE attempt SET stop_requested_at = ?, updated_at = ? WHERE id = ?",
                           (now, now, row["id"]))
            return self._status(self._lookup(db, attempt))

    def status(self, attempt: Attempt) -> dict:
        with self._db() as db:
            return self._status(self._lookup(db, attempt))

    @staticmethod
    def _status(row: sqlite3.Row) -> dict:
        spec = json.loads(row["spec"])
        return {
            "schema_version": 1,
            "attempt_id": row["id"],
            "attempt": spec["attempt"],
            "parent": spec["parent"],
            "generation": spec["generation"],
            "approval_id": row["approval_id"],
            "state": row["terminal"] or "unknown",
            "run_id": row["run_id"],
            "reserved": row["terminal"] is None,
            "stop_requested_at": row["stop_requested_at"],
            "started_at": row["started_at"],
            "updated_at": row["updated_at"],
            "deadline": row["deadline"],
            "evidence_ref": row["proof"],
            "cost_micros": row["cost_micros"],
            "cost_ref": row["cost_ref"],
        }

    def reconcile(self, observation: Observation) -> dict:
        require(self._verify_observation(observation) is True, "OBSERVATION_UNVERIFIED")
        with self._db(write=True) as db:
            row = self._lookup(db, observation.attempt)
            require(row["run_id"] == observation.run_id, "RUN_ID_MISMATCH")
            child = db.execute("SELECT 1 FROM attempt WHERE parent_id = ? AND terminal IS NULL",
                               (row["id"],)).fetchone()
            require(child is None, "CHILD_RESERVATION_ACTIVE")
            if observation.outcome == "not_started":
                require(observation.never_started and not observation.descendants_exited
                        and observation.cost_micros is None, "NON_START_UNVERIFIED")
            else:
                require(row["run_id"] is not None and observation.descendants_exited and
                        not observation.never_started, "DESCENDANT_EXIT_UNVERIFIED")
            cost = observation.cost_micros
            if row["terminal"] is not None:
                require(row["terminal"] == observation.outcome, "TERMINAL_CONFLICT")
                if cost is not None and row["cost_micros"] is not None:
                    require((row["cost_micros"], row["cost_ref"]) ==
                            (cost, observation.cost_ref), "COST_CONFLICT")
                if cost is not None and row["cost_micros"] is None:
                    db.execute("UPDATE attempt SET cost_micros=?, cost_ref=?, updated_at=? WHERE id=?",
                               (cost, observation.cost_ref, self._now(), row["id"]))
                    status = self._status(self._lookup(db, observation.attempt))
                    # Before first offer, include the latest measured cost in the
                    # same event. After offer, only authoritative CP status changes.
                    event_id = _digest("cp-run-result", row["id"])
                    body = _canonical({**status, "event_id": event_id})
                    db.execute("UPDATE outbox SET body=? WHERE event_id=? AND offered=0",
                               (body, event_id))
                    return status
                return self._status(row)
            db.execute("UPDATE attempt SET terminal=?, proof=?, cost_micros=?, cost_ref=?,"
                       " updated_at=? WHERE id=?", (observation.outcome, observation.proof_ref,
                                                   cost, observation.cost_ref, self._now(), row["id"]))
            status = self._status(self._lookup(db, observation.attempt))
            event_id = _digest("cp-run-result", row["id"])
            event = {**status, "event_id": event_id}
            db.execute("INSERT INTO outbox (event_id, attempt_id, body, offered) VALUES (?, ?, ?, 0)",
                       (event_id, row["id"], _canonical(event)))
            return status

    def pending_results(self) -> list[dict]:
        """Freeze each pending payload durably before it can be delivered."""
        with self._db(write=True) as db:
            events = [json.loads(row[0]) for row in db.execute(
                "SELECT body FROM outbox WHERE delivered = 0 ORDER BY rowid"
            )]
            db.execute("UPDATE outbox SET offered=1 WHERE delivered=0 AND offered=0")
            return events

    def acknowledge_result(self, event_id: str) -> None:
        """Call only after the receiver durably commits the event."""
        with self._db(write=True) as db:
            changed = db.execute("UPDATE outbox SET delivered=1 WHERE event_id=? AND offered=1",
                                 (event_id,))
            require(changed.rowcount == 1, "EVENT_NOT_OFFERED")
