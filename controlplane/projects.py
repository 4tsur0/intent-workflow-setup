"""Approval-bound role and model policies for projects with a verified skill generation."""
from dataclasses import asdict
import json
import time

from .catalog import CatalogError, canonical, digest
from .run_policy import Candidate, Limits, ProjectPolicy, default_order, opaque, select_candidate


_HARNESS = {"claude-code", "codex", "opencode", "hermes"}
_SCHEMA = """
CREATE TABLE IF NOT EXISTS model_policy (
    project TEXT PRIMARY KEY, revision INTEGER NOT NULL, proposal TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS model_change (
    id TEXT PRIMARY KEY, material BLOB NOT NULL, applied INTEGER, evidence TEXT UNIQUE);
CREATE TABLE IF NOT EXISTS temporary_agent (
    project TEXT NOT NULL, job TEXT NOT NULL, step TEXT NOT NULL, material BLOB NOT NULL,
    expires INTEGER NOT NULL, PRIMARY KEY(project,job,step));
"""


def _candidate(role: str, row: dict) -> Candidate:
    if (not isinstance(row, dict) or row.keys() - {"route", "harness", "model", "provider", "auxiliaries"}
            or not {"route", "harness", "model", "provider"} <= row.keys()
            or not isinstance(row["harness"], str) or row["harness"] not in _HARNESS
            or not isinstance(row.get("auxiliaries", []), list)):
        raise CatalogError("invalid role candidate")
    return Candidate(row["route"], row["harness"], role, row["model"], row["provider"],
                     tuple(row.get("auxiliaries", [])))


def _policy(data: dict) -> dict:
    if not isinstance(data, dict) or set(data) - {"roles", "scopes", "limits", "order"}:
        raise CatalogError("expected roles, scopes and optional limits or order")
    roles = data.get("roles")
    scopes = data.get("scopes")
    if (not isinstance(roles, dict) or not 1 <= len(roles) <= 32 or not all(opaque(r) for r in roles)
            or not isinstance(scopes, list) or not 1 <= len(scopes) <= 32 or not all(opaque(s) for s in scopes)
            or data.get("order", "default") not in ("default", "listed")):
        raise CatalogError("invalid project roles, scopes or candidate order")
    limits = data.get("limits", {})
    if not isinstance(limits, dict) or limits.keys() - asdict(Limits()).keys():
        raise CatalogError("invalid project budget")
    budget = Limits(**limits)
    result = {}
    for role, rows in roles.items():
        if not isinstance(rows, list) or not 1 <= len(rows) <= 32:
            raise CatalogError("expected ranked role candidates")
        candidates = tuple(_candidate(role, row) for row in rows)
        if len(set(candidates)) != len(candidates):
            raise CatalogError("duplicate candidate")
        policy = ProjectPolicy("preview", "preview", candidates, tuple(scopes), budget)
        if data.get("order", "default") == "default":
            policy = default_order(policy)
        result[role] = [{k: v for k, v in asdict(c).items() if k != "role"} for c in policy.candidates]
    return json.loads(canonical({"roles": result, "scopes": sorted(set(scopes)), "limits": asdict(budget),
                                 "order": data.get("order", "default")}))


class ProjectModels:
    """The trusted catalog service is the single writer for a project and its policies."""

    def __init__(self, catalog):
        self.catalog = catalog
        self.db = catalog.db
        self.db.executescript(_SCHEMA)

    def change(self, key: str) -> dict:
        row = self.db.execute("SELECT material,applied FROM model_change WHERE id=?", (key,)).fetchone()
        if not row or digest(row[0]) != key:
            raise CatalogError("unknown model policy change")
        return {"change_id": key, **json.loads(row[0]), "applied_revision": row[1]}

    def show(self, project: str) -> dict:
        observed = self.catalog.observe(project)
        row = self.db.execute("SELECT revision,proposal FROM model_policy WHERE project=?", (project,)).fetchone()
        policy = self.change(row[1]) if row else None
        current = bool(policy and (observed["active"], observed["revision"], observed["status"])
                       == (policy["generation"], policy["catalog_revision"], "verified"))
        return {"schema_version": 1, "project": project, "revision": row[0] if row else 0,
                "generation": observed["active"], "catalog_revision": observed["revision"],
                "policy": policy["after"] if policy else None,
                "status": ("active" if current else "needs_review") if policy else "unconfigured",
                "runtime_observation": "unverified"}

    def plan(self, project: str, data: dict) -> dict:
        after = _policy(data)
        with self.catalog._write():
            pin = self.catalog.pin(project)
            before = self.show(project)
            material = {"project": project, "base_revision": before["revision"], "before": before["policy"],
                        "generation": pin["generation"], "catalog_revision": pin["revision"], "after": after}
            raw = canonical(material)
            key = digest(raw)
            self.db.execute("INSERT OR IGNORE INTO model_change(id,material) VALUES (?,?)", (key, raw))
            return self.change(key)

    def pending(self) -> list[dict]:
        rows = self.db.execute("SELECT id FROM model_change WHERE applied IS NULL ORDER BY rowid")
        items = []
        for row in rows:
            change = self.change(row[0])
            current = self.show(change["project"])
            if (current["revision"], current["catalog_revision"]) == (change["base_revision"], change["catalog_revision"]):
                items.append(change)
        return items

    def apply(self, key: str, authorize) -> dict:
        with self.catalog._write():
            change = self.change(key)
            if change["applied_revision"] is not None:
                return change
            current = self.show(change["project"])
            pin = self.catalog.pin(change["project"])
            if (current["revision"], pin["revision"], pin["generation"]) != (
                    change["base_revision"], change["catalog_revision"], change["generation"]):
                raise CatalogError("project or model policy changed")
            receipt, expires = authorize(change)
            if not receipt or expires <= time.time():
                raise CatalogError("current owner approval required")
            revision = current["revision"] + 1
            self.db.execute("UPDATE model_change SET evidence=?,applied=? WHERE id=?", (receipt, revision, key))
            self.db.execute("INSERT INTO model_policy VALUES (?,?,?) ON CONFLICT(project) DO UPDATE "
                            "SET revision=excluded.revision,proposal=excluded.proposal", (change["project"], revision, key))
            self.db.execute("DELETE FROM temporary_agent WHERE project=?", (change["project"],))
            return self.change(key)

    def assign(self, project, job, step, role, scope, *, observed_candidates, pin=None,
               parent_harness=None, now=None) -> dict:
        """Service hook. The qualified adapter supplies observed candidates, including auxiliary models."""
        if (not all(opaque(value) for value in (job, step, role, scope))
                or parent_harness is not None and parent_harness not in _HARNESS):
            raise CatalogError("invalid assignment")
        instant = int(time.time()) if now is None else now
        with self.catalog._write():
            view = self.show(project)
            if view["status"] != "active":
                raise CatalogError("current owner-approved model policy required")
            rule = view["policy"]
            if scope not in rule["scopes"] or role not in rule["roles"]:
                raise CatalogError("role or data scope is outside project policy")
            candidates = tuple(_candidate(role, row) for row in rule["roles"][role])
            policy = ProjectPolicy(project, view["generation"], candidates, tuple(rule["scopes"]), Limits(**rule["limits"]))
            available = tuple(candidate for candidate in observed_candidates(policy)
                              if isinstance(candidate, Candidate) and (parent_harness is None
                              or (candidate.route == "alternate") == (candidate.harness != parent_harness)))
            fixed = _candidate(role, pin) if pin is not None else None
            self.db.execute("DELETE FROM temporary_agent WHERE expires<=?", (instant,))
            row = self.db.execute("SELECT material,expires FROM temporary_agent WHERE project=? AND job=? AND step=?",
                                  (project, job, step)).fetchone()
            if row is not None:
                agent = json.loads(row[0])
                if ((agent["generation"], agent["catalog_revision"], agent["policy_revision"], agent["role"], agent["scope"], agent["pin"])
                        != (view["generation"], view["catalog_revision"], view["revision"], role, scope, pin)
                        or agent.get("parent_harness") != parent_harness or _candidate(role, agent["candidate"]) not in available):
                    raise CatalogError("active assignment changed or became unavailable")
                return {**agent, "expires_at": row[1]}
            winner = select_candidate(policy, candidates, available, pin=fixed)
            active = self.db.execute("SELECT COUNT(*) FROM temporary_agent WHERE project=? AND job=?", (project, job)).fetchone()[0]
            if active >= policy.limits.parallel:
                raise CatalogError("parallel agent limit reached")
            assigned = {"project": project, "job": job, "step": step, "role": role, "scope": scope, "pin": pin,
                        "parent_harness": parent_harness,
                        "generation": view["generation"], "catalog_revision": view["catalog_revision"],
                        "policy_revision": view["revision"],
                        "candidate": {k: v for k, v in asdict(winner).items() if k != "role"}}
            expires = instant + policy.limits.seconds
            raw = canonical(assigned)
            self.db.execute("INSERT INTO temporary_agent VALUES (?,?,?,?,?)", (project, job, step, raw, expires))
            return {**json.loads(raw), "expires_at": expires}

    def release(self, project: str, job: str, step: str):
        with self.catalog._write():
            self.db.execute("DELETE FROM temporary_agent WHERE project=? AND job=? AND step=?", (project, job, step))
