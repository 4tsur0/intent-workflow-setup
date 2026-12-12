"""The local harness inventory trusts filesystem observations only."""
from contextlib import chdir
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from controlplane.harnesses import inventory


class HarnessInventoryTest(unittest.TestCase):
    def setUp(self):
        tmp = self.enterContext(TemporaryDirectory())
        self.root = Path(tmp).resolve()
        self.bin = self.root / "bin"
        self.bin.mkdir()
        self.marker = self.root / "unexpected-launch"

    def launcher(self, path):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f"#!/bin/sh\ntouch '{self.marker}'\n")
        path.chmod(0o755)
        return path

    def npm(self, name, command, version, *, entry=None):
        package = self.root / "node_modules" / name
        program = self.launcher(package / f"bin/{command}")
        (package / "package.json").write_text(json.dumps({
            "name": name, "version": version, "bin": {command: entry or f"./bin/{command}"},
        }))
        (self.bin / command).symlink_to(program)
        return package

    def snapshot(self, *, path=None, now=23):
        return inventory(path=path if path is not None else str(self.bin), clock=lambda: now)

    def test_versions_from_bounded_metadata_layouts(self):
        self.npm("@openai/codex", "codex", "0.174.0")
        brew = self.launcher(self.root / "Cellar/opencode/2.3.0/bin/opencode")
        (self.bin / "opencode").symlink_to(brew)
        claude = self.launcher(self.root / "mise/installs/claude/2.1.337/claude")
        (self.bin / "claude").symlink_to(claude)
        agy = self.launcher(self.root / "mise/installs/agy/1.2.3/bin/agy")
        (self.bin / "agy").symlink_to(agy)
        hermes = self.launcher(self.root / "venv/bin/hermes")
        (self.bin / "hermes").symlink_to(hermes)
        meta = self.root / "venv/lib/python3.14/site-packages/hermes_agent-2026.12.4.dist-info"
        meta.mkdir(parents=True)
        (meta / "METADATA").write_bytes(b"Name: hermes-agent\nVersion: 2026.12.4\n")
        (meta / "entry_points.txt").write_text("[console_scripts]\nhermes = hermes_cli.main:main\n")
        snapshot = self.snapshot()
        self.assertEqual((snapshot["origin"], snapshot["observed_at"]), ("local-path-metadata", 23))
        self.assertEqual([(entry["id"], entry["version"], entry["version_source"]) for entry in snapshot["harnesses"]],
                         [("claude-code", "2.1.337", "mise-install-layout"),
                          ("opencode", "2.3.0", "homebrew-layout"), ("codex", "0.174.0", "npm-manifest"),
                          ("hermes", "2026.12.4", "python-distribution"),
                          ("antigravity", "1.2.3", "mise-install-layout")])
        self.assertTrue(all(entry["availability"] == "found" and
                            set(entry["verification"].values()) == {"unverified"}
                            for entry in snapshot["harnesses"]))
        self.assertNotIn(str(self.root), json.dumps(snapshot))
        self.assertFalse(self.marker.exists())

    def test_unknown_version_precedence_non_executable_and_broken_link(self):
        earlier = self.root / "earlier"
        self.launcher(earlier / "codex")
        self.npm("@openai/codex", "codex", "0.174.0")
        (self.bin / "claude").symlink_to(self.root / "missing")
        self.launcher(self.bin / "opencode").chmod(0o644)
        (self.bin / "hermes").mkdir()
        rows = {entry["id"]: entry for entry in self.snapshot(
            path=os.pathsep.join((str(earlier), str(self.bin))))["harnesses"]}
        self.assertEqual(rows["codex"]["availability"], "found")
        self.assertIsNone(rows["codex"]["version"])
        self.assertEqual({rows[name]["availability"] for name in ("claude-code", "opencode", "hermes")}, {"not_found"})
        self.assertFalse(self.marker.exists())

    def test_unsafe_or_unrelated_metadata_never_report_version(self):
        bad = self.npm("@opencode/cli", "opencode", "2.0.1", entry="../other/bin/opencode")
        path = bad / "package.json"
        self.assertIsNone(self.snapshot()["harnesses"][1]["version"])
        for payload in (b'not JSON', b"x" * (128 * 1024 + 1),
                        b'{"name":"@opencode/cli","bin":"bin/opencode","version":"token\\n1.0"}'):
            with self.subTest(size=len(payload)):
                path.write_bytes(payload)
                self.assertIsNone(self.snapshot()["harnesses"][1]["version"])
        path.unlink()
        fake = self.root / "other.json"
        fake.write_text('{"name":"@opencode/cli","bin":"bin/opencode","version":"2.0.1"}')
        path.symlink_to(fake)
        self.assertIsNone(self.snapshot()["harnesses"][1]["version"])
        self.assertFalse(self.marker.exists())

    def test_ignores_current_directory_and_caps_path_entries(self):
        self.launcher(self.root / "claude")
        self.launcher(self.bin / "codex")
        with chdir(self.root):
            paths = ["", ".", "bin", *[str(self.root / f"missing-{i}") for i in range(128)], str(self.bin)]
            result = self.snapshot(path=os.pathsep.join(paths))
        self.assertEqual({row["availability"] for row in result["harnesses"]}, {"not_found"})
        self.assertFalse(self.marker.exists())

    def test_generation_changes_on_visible_metadata_change_and_cli_is_json(self):
        package = self.npm("@openai/codex", "codex", "0.174.0")
        first = self.snapshot()
        self.assertEqual(self.snapshot(now=99)["generation"], first["generation"])
        manifest = package / "package.json"
        manifest.write_text(manifest.read_text().replace("0.174.0", "0.175.0"))
        self.assertNotEqual(self.snapshot()["generation"], first["generation"])
        process = subprocess.run([sys.executable, "-m", "controlplane.harnesses"],
                                 env={"PATH": str(self.bin)}, check=True, capture_output=True)
        output = json.loads(process.stdout)
        self.assertEqual(output["harnesses"][2]["version"], "0.175.0")
        self.assertFalse(self.marker.exists())
