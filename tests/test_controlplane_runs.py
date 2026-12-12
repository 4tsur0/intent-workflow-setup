"""C3/C4/P1b synthetic evidence for the CP ledger (no production adapters)."""
from contextlib import closing
from dataclasses import replace
import json
import multiprocessing
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from controlplane.run_policy import (
    Approval, Attempt, Candidate, Limits, ProjectPolicy, RunDenied, RunSpec,
    default_order, select_candidate,
)
from controlplane.runs import Observation, RunStore


NATIVE = Candidate("native", "codex", "implement", "model-a", "provider", ("review-model",))
STANDALONE = replace(NATIVE, route="standalone")
ALTERNATE = replace(NATIVE, route="alternate", harness="other")
DIGEST = "a" * 64
POLICY = ProjectPolicy("project", "generation-1", (NATIVE, STANDALONE, ALTERNATE), ("scope",))
SPEC = RunSpec(Attempt("project", "job", "stage", 1, 1), "generation-1", DIGEST, "scope",
               "recipient-ref", NATIVE)


def open_store(path, clock=None, observations=None, inspect_effective=None):
    # Fixtures are explicitly bound to exact typed records, not approval booleans.
    return RunStore(
        path, clock or (lambda: 100),
        verify_owner=lambda approval, proof: proof == repr(approval).encode(),
        inspect_effective=inspect_effective or (lambda spec: ("generation-1", DIGEST)),
        verify_observation=lambda observation: observation in observations
        if observations is not None else False,
    )


def launch_process_once(path, launches, ready):
    store = open_store(path)
    if not ready.wait(timeout=10):
        raise RuntimeError("start barrier timed out")

    def dispatch(ticket):
        # The record is appended by the actual process, not by the dispatch callback.
        subprocess.run([sys.executable, "-c",
                        "import sys; open(sys.argv[1], 'a').write('started\\n')", str(launches)],
                       check=True)
        return "queue-process"

    store.start(SPEC, "approval", dispatch)


class RunTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.path = self.root / "runs.sqlite"
        self.now = 100
        self.observations = set()
        self.effective = ("generation-1", DIGEST)
        self.store = self.reopen()
        self.store.set_policy(POLICY)
        self.dispatched = []

    def reopen(self):
        return open_store(self.path, lambda: self.now, self.observations,
                          lambda spec: self.effective)

    def approve(self, spec=SPEC, approval_id="approval", expiry=5000, limits=Limits()):
        approval = Approval(approval_id, spec, expiry, limits)
        self.store.register_approval(approval, repr(approval).encode())
        return approval

    def start(self, spec=SPEC, approval_id="approval", *, run_id="run-a"):
        def dispatch(ticket):
            self.dispatched.append(ticket)
            return run_id

        return self.store.start(spec, approval_id, dispatch)

    def observe(self, spec=SPEC, run_id="run-a", outcome="succeeded", **kwargs):
        obs = Observation(spec.attempt, run_id, outcome, "proof-1", **kwargs)
        self.observations.add(obs)
        return self.store.reconcile(obs)

    def test_c3_selection_exact_pin_and_project_order(self):
        all_candidates = (NATIVE, STANDALONE, ALTERNATE)
        manual = replace(POLICY, candidates=(ALTERNATE, STANDALONE, NATIVE))
        self.assertEqual(select_candidate(manual, all_candidates, all_candidates), ALTERNATE)
        self.assertEqual(select_candidate(default_order(manual), all_candidates, all_candidates),
                         NATIVE)
        self.assertEqual(select_candidate(POLICY, all_candidates, (ALTERNATE, STANDALONE)),
                         STANDALONE)
        self.assertEqual(select_candidate(POLICY, all_candidates, all_candidates, pin=ALTERNATE),
                         ALTERNATE)
        with self.assertRaisesRegex(RunDenied, "PIN_UNAVAILABLE"):
            select_candidate(POLICY, all_candidates, (ALTERNATE,), pin=NATIVE)
        with self.assertRaisesRegex(RunDenied, "NO_ELIGIBLE"):
            select_candidate(POLICY, all_candidates, (replace(NATIVE, auxiliaries=()),))
        new_role = replace(NATIVE, role="permanent-new-role")
        self.approve(replace(SPEC, candidate=new_role))
        with self.assertRaisesRegex(RunDenied, "PROJECT_POLICY_DENIED"):
            self.start(replace(SPEC, candidate=new_role))

    def test_c3_stage_limit_and_absolute_deadline_survive_restart(self):
        for index in range(8):
            spec = replace(SPEC, attempt=replace(SPEC.attempt, stage=f"stage-{index}"))
            self.approve(spec, f"approval-{index}")
            self.start(spec, f"approval-{index}", run_id=f"run-{index}")
            self.observe(spec, f"run-{index}", descendants_exited=True)
        self.store = self.reopen()
        extra = replace(SPEC, attempt=replace(SPEC.attempt, stage="ninth"))
        self.approve(extra, "ninth")
        with self.assertRaisesRegex(RunDenied, "STAGE_LIMIT"):
            self.start(extra, "ninth")
        time_job = replace(SPEC, attempt=replace(SPEC.attempt, job="time-job"))
        self.approve(time_job, "time-1")
        self.assertEqual(self.start(time_job, "time-1", run_id="time-run-1")["deadline"], 1900)
        self.now = 1899
        second = replace(time_job, attempt=replace(time_job.attempt, stage="second"))
        self.approve(second, "time-2")
        self.assertEqual(self.start(second, "time-2", run_id="time-run-2")["deadline"], 1900)
        self.observe(second, "time-run-2", descendants_exited=True)
        self.now = 1900
        third = replace(time_job, attempt=replace(time_job.attempt, stage="third"))
        self.approve(third, "time-3")
        with self.assertRaisesRegex(RunDenied, "TIME_LIMIT"):
            self.start(third, "time-3")

    def test_c3_parent_approval_and_parallel_limit(self):
        self.approve(expiry=150)
        self.start()
        child = replace(SPEC, attempt=replace(SPEC.attempt, stage="child"), parent=SPEC.attempt,
                        candidate=STANDALONE)
        mismatch = replace(child, recipient="another-recipient")
        self.approve(mismatch, "mismatch")
        with self.assertRaisesRegex(RunDenied, "PARENT_SCOPE_CHANGED"):
            self.start(mismatch, "mismatch")
        self.approve(child, "child")
        self.assertEqual(self.start(child, "child", run_id="child-run")["deadline"], 150)
        third = replace(SPEC, attempt=replace(SPEC.attempt, stage="third"))
        self.approve(third, "third")
        with self.assertRaisesRegex(RunDenied, "PARALLEL_LIMIT"):
            self.start(third, "third")
        with self.assertRaisesRegex(RunDenied, "CHILD_RESERVATION_ACTIVE"):
            self.observe(descendants_exited=True)
        self.observe(child, "child-run", descendants_exited=True)
        self.assertFalse(self.observe(descendants_exited=True)["reserved"])
        self.assertTrue(self.start(third, "third", run_id="third-run")["reserved"])

    def test_c3_retry_only_after_failure_with_non_expanding_limits(self):
        self.approve(limits=Limits(retries=1))
        self.start()
        retry = replace(SPEC, attempt=replace(SPEC.attempt, number=2))
        self.approve(retry, "retry", limits=Limits(retries=9))
        with self.assertRaisesRegex(RunDenied, "STAGE_ACTIVE"):
            self.start(retry, "retry", run_id="retry-run")
        self.observe(outcome="failed", descendants_exited=True)
        self.start(retry, "retry", run_id="retry-run")
        self.observe(retry, "retry-run", "failed", descendants_exited=True)
        over = replace(SPEC, attempt=replace(SPEC.attempt, version=2))
        self.approve(over, "over", limits=Limits(retries=9))
        with self.assertRaisesRegex(RunDenied, "RETRY_LIMIT"):
            self.start(over, "over")

    def test_c4_expiry_revocation_and_exact_approval_binding(self):
        approval = Approval("approval", SPEC, 101, Limits())
        with self.assertRaisesRegex(RunDenied, "OWNER_APPROVAL_UNVERIFIED"):
            self.store.register_approval(replace(approval, limits=Limits(seconds=60)),
                                         repr(approval).encode())
        self.approve(expiry=101)
        for amended in (replace(SPEC, asset_ref="b" * 64),
                        replace(SPEC, candidate=replace(NATIVE, auxiliaries=())),
                        replace(SPEC, recipient="different-recipient"),
                        replace(SPEC, attempt=replace(SPEC.attempt, version=2))):
            with self.assertRaisesRegex(RunDenied, "APPROVAL_SCOPE_CHANGED"):
                self.start(amended)
        self.now = 101
        with self.assertRaisesRegex(RunDenied, "APPROVAL_EXPIRED"):
            self.start()
        self.approve(approval_id="revoked")
        self.store.revoke("revoked")
        self.store = self.reopen()
        self.approve(approval_id="revoked")  # Re-registration must not clear revocation.
        with self.assertRaisesRegex(RunDenied, "APPROVAL_UNAVAILABLE"):
            self.start(approval_id="revoked")
        self.approve(approval_id="stale")
        self.store.set_policy(replace(POLICY, generation="generation-2"))
        with self.assertRaisesRegex(RunDenied, "GENERATION_CHANGED"):
            self.start(approval_id="stale")
        with self.assertRaisesRegex(RunDenied, "GENERATION_REUSED"):
            self.store.set_policy(POLICY)
        self.assertEqual(self.dispatched, [])

    def test_c4_effective_asset_drift_denies_stale_approval_without_consuming(self):
        self.approve()
        for effective in (("generation-1", "b" * 64), ("different-generation", DIGEST), None):
            self.effective = effective
            with self.assertRaisesRegex(RunDenied, "EFFECTIVE_ASSETS_CHANGED"):
                self.start()
            with self.assertRaisesRegex(RunDenied, "UNKNOWN_ATTEMPT"):
                self.store.status(SPEC.attempt)
        self.assertEqual(self.dispatched, [])
        self.effective = ("generation-1", DIGEST)
        self.start()
        self.assertEqual(len(self.dispatched), 1)

    def test_c4_final_guard_denies_state_changed_after_reservation(self):
        cases = (
            ("revoked", "APPROVAL_UNAVAILABLE"),
            ("generation", "GENERATION_CHANGED"),
            ("drift", "EFFECTIVE_ASSETS_CHANGED"),
            ("stop", "STOP_REQUESTED"),
            ("expiry", "APPROVAL_EXPIRED"),
            ("deadline", "TIME_LIMIT"),
        )
        launches = self.root / "launches"

        def launch(ticket):
            subprocess.run([sys.executable, "-c",
                            "from pathlib import Path; import sys; Path(sys.argv[1]).touch()",
                            str(launches)], check=True)
            return "should-not-start"

        for mutation, expected in cases:
            with self.subTest(mutation=mutation):
                self.path = self.root / f"{mutation}.sqlite"
                self.now = 100
                self.effective = ("generation-1", DIGEST)
                self.store = self.reopen()
                self.store.set_policy(POLICY)
                self.approve(expiry=500, limits=Limits(seconds=60))
                dispatch_reserved = self.store._dispatch_reserved

                def change_then_guard(spec, approval_id, dispatch):
                    authority = self.reopen()
                    if mutation == "revoked":
                        authority.revoke(approval_id)
                    elif mutation == "generation":
                        authority.set_policy(replace(POLICY, generation="generation-2"))
                    elif mutation == "drift":
                        self.effective = ("generation-1", "b" * 64)
                    elif mutation == "stop":
                        authority.request_stop(spec.attempt)
                    elif mutation == "expiry":
                        self.now = 500
                    elif mutation == "deadline":
                        self.now = 160
                    return dispatch_reserved(spec, approval_id, dispatch)

                with patch.object(self.store, "_dispatch_reserved", side_effect=change_then_guard):
                    with self.assertRaisesRegex(RunDenied, expected):
                        self.store.start(SPEC, "approval", launch)
                self.assertTrue(self.store.start(SPEC, "approval", launch)["reserved"])
                self.assertFalse(launches.exists())

    def test_c4_guard_fences_writers_during_local_spawn(self):
        self.approve()
        launches = self.root / "launches"

        def launch(ticket):
            # A separate writer cannot commit a stop/revocation during local spawn.
            with closing(sqlite3.connect(self.path, timeout=0)) as db:
                with self.assertRaisesRegex(sqlite3.OperationalError, "locked"):
                    db.execute("BEGIN IMMEDIATE")
            with subprocess.Popen([sys.executable, "-c",
                                   "from pathlib import Path; import sys; Path(sys.argv[1]).touch()",
                                   str(launches)]) as child:
                self.assertEqual(child.wait(timeout=5), 0)
            return "real-probe"

        self.assertEqual(self.store.start(SPEC, "approval", launch)["run_id"], "real-probe")
        self.assertTrue(launches.exists())
        self.reopen().revoke("approval")
        self.assertTrue(self.reopen().request_stop(SPEC.attempt)["reserved"])

    def test_c4_final_guard_rechecks_parent_stop_and_tightened_time_budget(self):
        self.approve()
        self.start()
        child = replace(SPEC, attempt=replace(SPEC.attempt, stage="child"), parent=SPEC.attempt)
        self.approve(child, "child")
        dispatch_reserved = self.store._dispatch_reserved

        def stop_parent_then_guard(spec, approval_id, dispatch):
            self.reopen().request_stop(SPEC.attempt)
            return dispatch_reserved(spec, approval_id, dispatch)

        with patch.object(self.store, "_dispatch_reserved", side_effect=stop_parent_then_guard):
            with self.assertRaisesRegex(RunDenied, "PARENT_INACTIVE"):
                self.start(child, "child", run_id="child-run")
        self.assertEqual(len(self.dispatched), 1)

        self.path = self.root / "tightened.sqlite"
        self.store = self.reopen()
        self.store.set_policy(POLICY)
        self.approve()
        second = replace(SPEC, attempt=replace(SPEC.attempt, stage="second"))
        self.approve(second, "second", limits=Limits(seconds=20))
        dispatch_reserved = self.store._dispatch_reserved

        def tighten_then_guard(spec, approval_id, dispatch):
            self.reopen().start(second, "second", lambda ticket: "second-run")
            self.now = 120
            return dispatch_reserved(spec, approval_id, dispatch)

        with patch.object(self.store, "_dispatch_reserved", side_effect=tighten_then_guard):
            with self.assertRaisesRegex(RunDenied, "TIME_LIMIT"):
                self.start()
        self.assertEqual(len(self.dispatched), 1)

    def test_c4_multiple_processes_create_only_one_real_process(self):
        self.approve()
        context = multiprocessing.get_context("spawn")
        ready = context.Event()
        launches = self.root / "launches"
        workers = [context.Process(target=launch_process_once, args=(self.path, launches, ready))
                   for _ in range(4)]
        try:
            for worker in workers:
                worker.start()
            ready.set()
            for worker in workers:
                worker.join(timeout=15)
                self.assertEqual(worker.exitcode, 0)
        finally:
            for worker in workers:
                if worker.is_alive():
                    worker.kill()
                    worker.join()
        self.assertEqual(launches.read_text(), "started\n")
        self.assertEqual(self.store.status(SPEC.attempt)["run_id"], "queue-process")
        self.assertEqual(self.store.pending_results(), [])

    def test_c4_crash_windows_and_stop_distinct_from_exit(self):
        self.approve(limits=Limits(parallel=1))
        # Inject a transaction failure before reservation/approval consumption commits.
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("CREATE TRIGGER fail_start BEFORE INSERT ON attempt "
                       "BEGIN SELECT RAISE(ABORT, 'injected'); END")
        with self.assertRaises(sqlite3.IntegrityError):
            self.start()
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("DROP TRIGGER fail_start")
        self.store = self.reopen()

        # Simulate a launcher that exits after commit but before returning a queue ID.
        def lost_response(ticket):
            raise RuntimeError("response lost")

        with self.assertRaisesRegex(RuntimeError, "response lost"):
            self.store.start(SPEC, "approval", lost_response)
        self.store = self.reopen()
        self.assertTrue(self.store.request_stop(SPEC.attempt)["reserved"])
        replay = self.start()
        self.assertEqual((replay["state"], replay["stop_requested_at"]), ("unknown", 100))
        self.assertEqual(self.dispatched, [])
        other = replace(SPEC, attempt=replace(SPEC.attempt, stage="another"))
        self.approve(other, "other")
        self.now = 1899
        with self.assertRaisesRegex(RunDenied, "PARALLEL_LIMIT"):
            self.start(other, "other")
        with self.assertRaisesRegex(RunDenied, "NON_START_UNVERIFIED"):
            self.observe(run_id=None, outcome="not_started")
        self.assertFalse(self.observe(run_id=None, outcome="not_started",
                                      never_started=True)["reserved"])
        self.assertEqual(self.start(other, "other")["state"], "unknown")

    def test_p1b_acceptance_and_independent_correlated_exit(self):
        self.approve()
        self.assertEqual(self.start()["state"], "unknown")
        self.assertEqual(self.store.pending_results(), [])
        with self.assertRaisesRegex(RunDenied, "OBSERVATION_UNVERIFIED"):
            self.store.reconcile(Observation(SPEC.attempt, "run-a", "succeeded", "invented",
                                             descendants_exited=True))
        with self.assertRaisesRegex(RunDenied, "RUN_ID_MISMATCH"):
            self.observe(run_id="wrong", descendants_exited=True)
        with self.assertRaisesRegex(RunDenied, "DESCENDANT_EXIT_UNVERIFIED"):
            self.observe()
        self.assertTrue(self.store.status(SPEC.attempt)["reserved"])
        self.assertIsNone(self.observe(descendants_exited=True)["cost_micros"])
        event = self.store.pending_results()[0]
        self.assertIsNone(event["cost_micros"])
        self.store = self.reopen()
        self.assertEqual(self.observe(descendants_exited=True, cost_micros=0,
                                      cost_ref="meter-a")["cost_micros"], 0)
        self.assertEqual(self.store.pending_results(), [event])
        with self.assertRaisesRegex(RunDenied, "TERMINAL_CONFLICT"):
            self.observe(outcome="failed", descendants_exited=True)

    def test_p1b_late_cost_enriches_same_event_only_before_first_offer(self):
        self.approve()
        self.start()
        self.observe(descendants_exited=True)
        with closing(sqlite3.connect(self.path)) as db:
            event_id = db.execute("SELECT event_id FROM outbox").fetchone()[0]
        with self.assertRaisesRegex(RunDenied, "EVENT_NOT_OFFERED"):
            self.store.acknowledge_result(event_id)
        self.store = self.reopen()
        self.now = 101
        self.observe(descendants_exited=True, cost_micros=0, cost_ref="measured")
        [event] = self.store.pending_results()
        self.assertEqual((event["event_id"], event["cost_micros"], event["cost_ref"]),
                         (event_id, 0, "measured"))
        self.store = self.reopen()
        self.assertEqual(self.store.pending_results(), [event])
        with self.assertRaisesRegex(RunDenied, "COST_CONFLICT"):
            self.observe(descendants_exited=True, cost_micros=2, cost_ref="other-meter")
        self.store.acknowledge_result(event_id)
        self.assertEqual(self.reopen().pending_results(), [])
        self.assertEqual(self.reopen().status(SPEC.attempt)["cost_micros"], 0)

    def test_p1b_upgrade_freezes_predecessor_outbox_bodies(self):
        self.approve()
        self.start()
        self.observe(descendants_exited=True)
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("ALTER TABLE outbox DROP COLUMN offered")
            before = db.execute("SELECT body FROM outbox").fetchone()[0]
        self.store = self.reopen()
        self.observe(descendants_exited=True, cost_micros=40, cost_ref="measured")
        self.assertEqual(self.reopen().status(SPEC.attempt)["cost_micros"], 40)
        self.assertEqual(self.store.pending_results(), [json.loads(before)])

    def test_p1b_atomic_outbox_restart_replay_and_receiver_fixture(self):
        self.approve()
        self.start()
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("CREATE TRIGGER fail_outbox BEFORE INSERT ON outbox "
                       "BEGIN SELECT RAISE(ABORT, 'injected'); END")
        with self.assertRaises(sqlite3.IntegrityError):
            self.observe(outcome="failed", descendants_exited=True)
        self.store = self.reopen()
        self.assertEqual(self.store.pending_results(), [])
        self.assertTrue(self.store.status(SPEC.attempt)["reserved"])
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("DROP TRIGGER fail_outbox")
        self.observe(outcome="failed", descendants_exited=True)
        earlier = self.store.pending_results()[0]
        newer_spec = replace(SPEC, attempt=replace(SPEC.attempt, version=2))
        self.approve(newer_spec, "newer")
        with self.assertRaisesRegex(RunDenied, "RUN_ID_REUSED"):
            self.start(newer_spec, "newer")
        # Conflicting queue receipt after dispatch leaves a reservation for independent recovery.
        self.store.record_acceptance(newer_spec.attempt, "run-b")
        self.observe(newer_spec, "run-b", descendants_exited=True, cost_micros=25,
                     cost_ref="meter-b")
        self.store = self.reopen()
        self.assertEqual(len(self.store.pending_results()), 2)
        later = self.store.pending_results()[1]
        # A separate durable synthetic receiver exercises event-id replay and version ordering.
        receiver = self.root / "fixture.sqlite"
        with closing(sqlite3.connect(receiver)) as db, db:
            db.executescript("CREATE TABLE seen (id TEXT PRIMARY KEY);"
                             "CREATE TABLE current (version INTEGER, body TEXT);")

        def receive(event):
            with closing(sqlite3.connect(receiver)) as db, db:
                fresh = db.execute("INSERT OR IGNORE INTO seen VALUES (?)", (event["event_id"],))
                current = db.execute("SELECT version FROM current").fetchone()
                version = event["attempt"]["version"]
                if fresh.rowcount and (current is None or current[0] < version):
                    db.execute("DELETE FROM current")
                    db.execute("INSERT INTO current VALUES (?, ?)", (version, json.dumps(event)))

        receive(later)  # Response to CP is lost.
        self.store = self.reopen()
        self.assertEqual(self.store.pending_results(), [earlier, later])
        for event in (later, earlier):
            receive(event)
            self.store.acknowledge_result(event["event_id"])
        self.assertEqual(self.reopen().pending_results(), [])
        with closing(sqlite3.connect(receiver)) as db, db:
            self.assertEqual(db.execute("SELECT count(*) FROM seen").fetchone()[0], 2)
            self.assertEqual(json.loads(db.execute("SELECT body FROM current").fetchone()[0]), later)


if __name__ == "__main__":
    unittest.main()
