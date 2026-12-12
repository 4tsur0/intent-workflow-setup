"""Owned skill generations. SQLite publishes a verified generation in one transaction."""
from __future__ import annotations

from contextlib import contextmanager
import json
import os
from pathlib import Path
import re
import sqlite3
import stat
import time
from typing import Callable

from .catalog import LEGACY_BUNDLE_SHA256, CatalogError, canonical, digest


SCHEMA = """
CREATE TABLE IF NOT EXISTS bundles (digest TEXT PRIMARY KEY, archive BLOB NOT NULL);
CREATE TABLE IF NOT EXISTS generations (
    id TEXT PRIMARY KEY, bundle TEXT NOT NULL REFERENCES bundles, layout BLOB NOT NULL);
CREATE TABLE IF NOT EXISTS projects (
    project TEXT PRIMARY KEY, revision INTEGER NOT NULL, active TEXT NOT NULL REFERENCES generations);
CREATE TABLE IF NOT EXISTS changes (
    id TEXT PRIMARY KEY, binding BLOB NOT NULL, applied_revision INTEGER);
CREATE TABLE IF NOT EXISTS owner_evidence (
    evidence TEXT PRIMARY KEY, change_id TEXT NOT NULL REFERENCES changes, expires INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS history (
    project TEXT NOT NULL, revision INTEGER NOT NULL, generation TEXT NOT NULL REFERENCES generations,
    change_id TEXT NOT NULL REFERENCES changes, PRIMARY KEY(project, revision));
"""


def private_directory(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True, mode=0o700)
    info = path.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
        raise CatalogError("state directory must be owned by the service and mode 0700")
    return path.resolve()


def _project(key: str) -> str:
    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,63}", key):
        raise CatalogError("invalid project identifier")
    return key


def _verify_tree(root: Path, manifest: dict[str, str]) -> None:
    info = root.lstat()
    if not stat.S_ISDIR(info.st_mode):
        raise CatalogError("generation path has drifted")
    actual = set()
    directories = {p.as_posix() for name in manifest for p in Path(name).parents}
    def raise_error(error):
        raise error

    for here, dirs, files in os.walk(root, onerror=raise_error):
        for dirname in dirs:
            directory = Path(here) / dirname
            if directory.is_symlink() or directory.relative_to(root).as_posix() not in directories:
                raise CatalogError("unexpected generation directory")
        for filename in files:
            path = Path(here) / filename
            key = path.relative_to(root).as_posix()
            info = path.lstat()
            if (key not in manifest or not stat.S_ISREG(info.st_mode) or info.st_nlink != 1
                    or info.st_size > 16 * 1024 * 1024):
                raise CatalogError("unexpected generation asset")
            with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as stream:
                if digest(stream.read(16 * 1024 * 1024 + 1)) != manifest[key]:
                    raise CatalogError("generation asset has drifted")
            actual.add(key)
    if actual != manifest.keys():
        raise CatalogError("generation asset missing")


class Generations:
    def __init__(self, state: Path):
        self.root = private_directory(state)
        self.trees = private_directory(self.root / "generations")
        dbpath = self.root / "catalog.sqlite3"
        fd = os.open(dbpath, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
        try:
            info = os.fstat(fd)
            if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid()
                    or info.st_nlink != 1 or info.st_mode & 0o077):
                raise CatalogError("invalid catalog database permissions")
        finally:
            os.close(fd)
        self.db = sqlite3.connect(dbpath, timeout=10, isolation_level=None)
        self.db.execute("PRAGMA foreign_keys=ON")
        self.db.executescript(SCHEMA)

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.db.close()

    @contextmanager
    def _write(self):
        self.db.execute("BEGIN IMMEDIATE")
        try:
            yield
            self.db.commit()
        except BaseException:
            self.db.rollback()
            raise

    def _layout(self, generation) -> dict:
        row = self.db.execute("SELECT layout FROM generations WHERE id=?", (generation,)).fetchone()
        if not row or digest(row[0]) != generation:
            raise CatalogError("unknown or invalid generation")
        layout = json.loads(row[0])
        if layout["bundle"] != LEGACY_BUNDLE_SHA256:
            raise CatalogError("bundle is outside current policy")
        return layout

    def _current(self, project: str):
        row = self.db.execute("SELECT revision,active FROM projects WHERE project=?",
                              (_project(project),)).fetchone()
        return row if row else (0, None)

    def _effective_policy(self, layout: dict) -> str:
        # Provisioned by the owner service. A policy edit invalidates pending approvals.
        path = self.root / "policy.json"
        policy = {"revision": 1, "allowed_skills": ["dev-stack", "dev-migration", "unified-workflow"]}
        if os.path.lexists(path):
            with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as source:
                info = os.fstat(source.fileno())
                if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid()
                        or info.st_mode & 0o077 or info.st_size > 16384 or info.st_nlink != 1):
                    raise CatalogError("invalid owner policy file")
                policy = json.load(source)
        if (not isinstance(policy, dict) or set(policy) != {"revision", "allowed_skills"}
                or type(policy["revision"]) is not int or policy["revision"] < 1
                or not isinstance(policy["allowed_skills"], list)
                or not all(isinstance(item, str) for item in policy["allowed_skills"])):
            raise CatalogError("invalid owner policy")
        if not set(layout["skills"]) <= set(policy["allowed_skills"]):
            raise CatalogError("generation is outside current owner policy")
        return digest(canonical(policy))

    def observe(self, project: str) -> dict:
        rev, active = self._current(project)
        record = {"project": project, "revision": rev, "active": active, "harness_observation": "unverified"}
        if not active:
            return {**record, "status": "unconfigured"}
        layout = self._layout(active)
        try:
            _verify_tree(self.trees / active, layout["assets"])
        except (CatalogError, OSError):
            return {**record, "status": "drift"}
        try:
            self._effective_policy(layout)
        except (ValueError, OSError):
            return {**record, "status": "policy_blocked"}
        return {**record, "status": "verified", "skills": layout["skills"], "assets": layout["assets"]}

    def plan(self, project: str, generation: str, *, rollback: bool = False) -> dict:
        with self._write():
            rev, active = self._current(project)
            if rollback and not self.db.execute(
                "SELECT 1 FROM history WHERE project=? AND generation=? AND revision<?",
                (project, generation, rev),
            ).fetchone():
                raise CatalogError("rollback requires a previously active generation for this project")
            layout = self._layout(generation)
            before = self._layout(active)["assets"] if active else {}
            after = layout["assets"]
            if active:
                _verify_tree(self.trees / active, before)
            _verify_tree(self.trees / generation, after)
            changes = [{"path": p, "before": before.get(p), "after": after.get(p)}
                       for p in sorted(before.keys() | after.keys()) if before.get(p) != after.get(p)]
            contract = {"schema_version": 1, "operation": "rollback" if rollback else "activate",
                        "project": project, "base_revision": rev, "from_generation": active,
                        "generation": generation, "closure": layout, "changes": changes,
                        "effective_policy": self._effective_policy(layout)}
            key = digest(canonical(contract))
            self.db.execute("INSERT OR IGNORE INTO changes (id,binding) VALUES (?,?)",
                            (key, canonical(contract)))
        return {"change_id": key, **contract}

    def change(self, key: str) -> dict:
        row = self.db.execute("SELECT binding,applied_revision FROM changes WHERE id=?", (key,)).fetchone()
        if not row or digest(row[0]) != key:
            raise CatalogError("unknown or invalid change")
        return {"change_id": key, "applied_revision": row[1], **json.loads(row[0])}

    def projects(self) -> list[dict]:
        return [self.observe(row[0]) for row in self.db.execute("SELECT project FROM projects ORDER BY project")]

    def pending(self) -> list[dict]:
        changes = (self.change(row[0]) for row in self.db.execute(
            "SELECT id FROM changes WHERE applied_revision IS NULL ORDER BY rowid DESC"
        ))
        return [change for change in changes if self._current(change["project"]) ==
                (change["base_revision"], change["from_generation"])]

    def apply(self, key: str, *, authorize: Callable[[dict], tuple[str, int]] | None = None) -> dict:
        """Only the isolated owner service supplies the in-transaction receipt consumer."""
        with self._write():
            change = self.change(key)
            if change["applied_revision"] is not None:
                return {"change_id": key, "applied_revision": change["applied_revision"]}
            project, target = change["project"], change["generation"]
            rev, active = self._current(project)
            if (rev, active) != (change["base_revision"], change["from_generation"]):
                raise CatalogError("conflicting project revision")
            if authorize is None:
                raise CatalogError("current owner approval required")
            if active:
                _verify_tree(self.trees / active, self._layout(active)["assets"])
            layout = self._layout(target)
            if layout != change["closure"] or self._effective_policy(layout) != change["effective_policy"]:
                raise CatalogError("changed resource closure")
            _verify_tree(self.trees / target, layout["assets"])
            evidence, expires = authorize(change)
            if not isinstance(evidence, str) or not evidence or type(expires) is not int or expires <= time.time():
                raise CatalogError("missing or expired owner decision")
            self.db.execute("INSERT INTO owner_evidence VALUES (?,?,?)", (evidence, key, expires))
            self.db.execute("INSERT INTO projects VALUES (?,?,?) ON CONFLICT(project) DO UPDATE "
                            "SET revision=excluded.revision,active=excluded.active", (project, rev + 1, target))
            self.db.execute("INSERT INTO history VALUES (?,?,?,?)", (project, rev + 1, target, key))
            self.db.execute("UPDATE changes SET applied_revision=? WHERE id=?", (rev + 1, key))
        return {"change_id": key, "applied_revision": rev + 1}

    def pin(self, project: str) -> dict:
        observed = self.observe(project)
        if observed["status"] != "verified":
            raise CatalogError("project has no verified active generation")
        key = observed["active"]
        return {"generation": key, "directory": str(self.trees / key), "revision": observed["revision"]}
