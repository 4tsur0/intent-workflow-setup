import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

KIT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("launcher", KIT / "runtime/launch.py")
launch = importlib.util.module_from_spec(spec)
spec.loader.exec_module(launch)


class RuntimeTest(unittest.TestCase):
    def test_review_tiers_have_exact_roles_and_models(self):
        policy = json.loads((KIT / "config/review-policy.json").read_text())
        self.assertEqual(set(policy["roles"]), launch.REVIEWS)
        for role, r in policy["roles"].items():
            actual = launch.POLICY[role]
            self.assertEqual([actual["model"], actual["effort"], actual["access"], actual["skills"]],
                             [r["model"], r["effort"], "read-only", []])

    def test_review_cannot_load_user_config_and_disables_delegation(self):
        cmd = launch.build_command("spec", "/empty", "inspect")
        for token in ("--ignore-user-config", "--ephemeral", "read-only", "multi_agent_v2",
                      'web_search="disabled"', "never"):
            self.assertIn(token, cmd)

    def test_planner_lock_and_empty_mcp(self):
        cmd = launch.build_command("plan", "/empty", "inspect")
        self.assertIn("Read,Glob,Grep", cmd)
        self.assertIn("--strict-mcp-config", cmd)
        self.assertIn("claude-opus-5-5", cmd)
        path = Path(cmd[cmd.index("--mcp-config") + 1])
        self.assertEqual(json.loads(path.read_text()), {"mcpServers": {}})

    def test_scope_applies_migration_only_when_selected(self):
        self.assertNotIn("Kit skill dev-migration", launch.skill_text("implement", "stack"))
        self.assertIn("Kit skill dev-migration", launch.skill_text("implement", "migration"))
        self.assertEqual(launch.skill_text("cold", "migration"), "")

    def test_fail_closed_on_proxy_or_wrong_lane(self):
        with mock.patch.dict(os.environ, {"IW_MODE":"container", "IW_LANE":"review",
                                         "HTTPS_PROXY":"https://example.test"}, clear=True):
            with self.assertRaisesRegex(ValueError, "Custom/proxied"):
                launch.main(["login", "spec"])
            with self.assertRaisesRegex(ValueError, "Use the build service"):
                launch.main(["login", "implement"])

    def test_missing_or_changed_digest_stops_even_if_old_signature_valid(self):
        with tempfile.TemporaryDirectory() as temp, mock.patch.object(launch, "check"):
            with mock.patch.object(launch, "settings", return_value={}):
                with self.assertRaisesRegex(ValueError, "runtime_policy_sha256"):
                    launch.verify(Path(temp), Path(temp) / "approval.pub")

    def test_cold_rejects_other_evidence_without_calling_ai(self):
        with tempfile.TemporaryDirectory() as temp, \
             mock.patch.dict(os.environ, {"IW_MODE":"container", "IW_LANE":"cold"}, clear=True), \
             mock.patch.object(launch.subprocess, "call") as spawned:
            for name in ("spec.md", "original-request.md", "previous-review.md"):
                (Path(temp)/name).write_text("test")
            with self.assertRaisesRegex(ValueError, "Cold lane input"):
                launch.main(["run","cold","--project",temp])
            spawned.assert_not_called()

    def test_catalog_plan_apply_drift_and_no_overwrite(self):
        cmd = [sys.executable, str(KIT / "scripts/tool_catalog.py")]
        with tempfile.TemporaryDirectory() as temp:
            def run(*args):
                return subprocess.run(cmd + list(args) + ["--project", temp], capture_output=True, text=True)
            out = run("plan", "--profile", "migration")
            self.assertEqual(len(json.loads(out.stdout)), 4)
            self.assertEqual(list(Path(temp).iterdir()), [])
            self.assertEqual(run("sync", "--apply", "--profile", "migration").returncode, 0)
            self.assertEqual(run("status", "--profile", "migration").returncode, 0)
            p = Path(temp) / ".agents/skills/dev-stack/SKILL.md"
            p.write_text("local customization")
            self.assertEqual(run("sync", "--apply").returncode, 2)
            self.assertEqual(p.read_text(), "local customization")

    def test_mcp_is_allowlisted_and_drift_detected(self):
        with tempfile.TemporaryDirectory() as temp:
            cmd = [sys.executable, str(KIT / "scripts/tool_catalog.py")]
            flags = ["--project", temp, "--enable", "openai-docs"]
            subprocess.run(cmd + ["mcp", "--apply"] + flags, check=True, capture_output=True)
            subprocess.run(cmd + ["mcp-status"] + flags, check=True, capture_output=True)
            (Path(temp) / "mcp.codex.toml").write_text("# user owned")
            self.assertEqual(subprocess.run(cmd + ["mcp", "--apply"] + flags, capture_output=True).returncode, 2)
            self.assertEqual((Path(temp) / "mcp.codex.toml").read_text(), "# user owned")

    def test_formal_verdict_requires_exact_set_and_evidence(self):
        good = {"criteria":[{"id":"abc","status":"PASS","evidence":"raw logs"}], "blocking_findings":[]}
        self.assertTrue(launch.assess(good, {"abc":"must pass"}))
        self.assertFalse(launch.assess(good, {"different":"must pass"}))
        good["criteria"][0]["status"] = "UNVERIFIED"
        self.assertFalse(launch.assess(good, {"abc":"must pass"}))

    def test_catalog_rejects_symlinked_destination(self):
        with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b:
            (Path(a) / ".agents").symlink_to(b, target_is_directory=True)
            result = subprocess.run([sys.executable, str(KIT / "scripts/tool_catalog.py"), "sync",
                                     "--apply", "--project", a], capture_output=True)
            self.assertEqual(result.returncode, 1)
            self.assertEqual(list(Path(b).iterdir()), [])


if __name__ == "__main__":
    unittest.main()
