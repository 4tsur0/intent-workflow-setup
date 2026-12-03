"""Opt-in, non-overwriting project skill installation; no remote packages."""
import argparse
import filecmp
import json
from pathlib import Path
import shutil
import sys

KIT = Path(__file__).resolve().parents[1]
CAT = json.loads((KIT / "config/tooling/catalog.json").read_text())
ROOTS = {"codex": ".agents", "claude": ".claude"}


def tree(root):
    if not root.is_dir() or not (root / "SKILL.md").is_file():
        raise ValueError(f"Invalid skill directory: {root}")
    files = {}
    for p in sorted(root.rglob("*")):
        if p.is_symlink() or not (p.is_file() or p.is_dir()):
            raise ValueError(f"Unexpected file type: {p}")
        if p.is_file():
            files[p.relative_to(root)] = p
    return files


def inspect(project, harness, name):
    source = KIT / "skills" / name
    if source.is_symlink():
        raise ValueError("Symlink in source")
    dest = project / ROOTS[harness] / "skills" / name
    for p in (dest, dest.parent, dest.parent.parent):
        if p.is_symlink():
            raise ValueError(f"Refusing a symlink: {p}")
    if not dest.exists():
        tree(source)
        return source, dest, "missing"
    try:
        a, b = tree(source), tree(dest)
        same = a.keys() == b.keys() and all(filecmp.cmp(a[k], b[k], shallow=False) for k in a)
    except ValueError:
        same = False
    return source, dest, "ok" if same else "drift"


def mcp_files(ids):
    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate MCP ID")
    servers = {name: CAT["mcp"]["optional"][name] for name in sorted(ids)}
    claude = {"mcpServers": {n: {"type":"http","url":r["url"]} for n, r in servers.items()}}
    codex = "".join(f"[mcp_servers.{n}]\nurl = {json.dumps(r['url'])}\n\n"
                    for n, r in servers.items())
    return {"mcp.claude.json": json.dumps(claude, indent=2) + "\n",
            "mcp.codex.toml": codex}


def mcp_catalog(a):
    files = mcp_files(a.enable)
    if not a.apply and a.operation == "mcp" and not a.project:
        print(json.dumps(CAT["mcp"] if not a.enable else files, indent=2))
        return 0
    if not a.project or not a.project.is_dir() or a.project.is_symlink():
        raise ValueError("--project must be a dedicated real configuration directory")
    rows = []
    for name, data in files.items():
        dest = a.project / name
        if dest.is_symlink():
            raise ValueError(f"Refusing symlink: {dest}")
        state = "missing" if not dest.exists() else (
                "ok" if dest.is_file() and dest.read_text() == data else "drift")
        rows.append((dest, data, state))
    blocked = any(state == "drift" for _, _, state in rows)
    if a.apply and not blocked:
        for dest, data, state in rows:
            if state == "missing":
                with dest.open("x", encoding="utf-8") as out:
                    out.write(data)
    print(json.dumps({p.name: "written" if a.apply and not blocked and s == "missing" else s
                      for p, _, s in rows}, indent=2))
    return 2 if blocked or a.operation == "mcp-status" and any(
        s == "missing" for _, _, s in rows
    ) else 0


def main():
    p = argparse.ArgumentParser()
    p.add_argument("operation", choices=("plan", "sync", "status", "mcp", "mcp-status"))
    p.add_argument("--project", type=Path)
    p.add_argument("--agent", choices=("codex", "claude", "both"), default="both")
    p.add_argument("--profile", choices=CAT["profiles"], default="stack")
    p.add_argument("--apply", action="store_true")
    p.add_argument("--enable", action="append", choices=CAT["mcp"]["optional"], default=[])
    a = p.parse_args()
    if a.operation.startswith("mcp"):
        if a.apply and a.operation != "mcp":
            p.error("--apply is only for mcp generation")
        return mcp_catalog(a)
    if a.enable:
        p.error("--enable is only for MCP")
    if not a.project or not a.project.is_dir():
        p.error("--project must be an existing directory")
    if a.apply and a.operation != "sync":
        p.error("--apply is only for sync")
    project = a.project.resolve()
    target = ROOTS if a.agent == "both" else [a.agent]
    rows = []
    for agent in target:
        for name in CAT["profiles"][a.profile]:
            if agent in CAT["skills"][name]:
                src, dst, state = inspect(project, agent, name)
                rows.append((agent, name, src, dst, state))
    drift = any(row[-1] == "drift" for row in rows)
    if a.apply and not drift:
        for _, _, src, dst, state in rows:
            if state == "missing":
                # copytree also refuses a target that appeared after the initial check.
                shutil.copytree(src, dst)
    print(json.dumps([{"agent": a1, "skill": n, "path": str(d),
                       "state": "installed" if a.apply and not drift and s == "missing" else s}
                      for a1, n, _, d, s in rows], indent=2))
    return 2 if drift or (a.operation == "status" and any(row[-1] == "missing" for row in rows)) else 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError) as exc:
        print(f"STOP: {exc}", file=sys.stderr)
        raise SystemExit(1)
