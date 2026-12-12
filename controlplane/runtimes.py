"""Observe project-local mise requests without installing or launching a tool."""
import json
from pathlib import Path
import shutil
import subprocess
import time
import tomllib


def inventory(project: Path) -> dict:
    config = project / "mise.toml"
    requested = tomllib.loads(config.read_text(encoding="utf-8")).get("tools", {})
    executable = shutil.which("mise")
    tools = []
    for name, version in requested.items():
        entry = {"name": name, "requested": version, "resolved": [], "status": "unverified"}
        tools.append(entry)
        if not executable:
            continue
        # Read just selected project entries. Configuration may also contain tool aliases.
        try:
            proc = subprocess.run([executable, "ls", "--current", "--json", "--no-global", "--", name],
                                  cwd=project, capture_output=True, timeout=10, check=True)
            versions = json.loads(proc.stdout)
            if not isinstance(versions, list):
                continue
            for value in versions:
                if not isinstance(value, dict) or value.get("source", {}).get("path") != str(config):
                    continue
                entry["resolved"].append({k: value.get(k) for k in ("version", "installed", "active")})
            if entry["resolved"]:
                entry["status"] = "observed"
        except (OSError, ValueError, subprocess.SubprocessError):
            continue
    return {"schema_version": 1, "manager": "mise", "source": "project", "observed_at": int(time.time()),
            "tools": tools}
