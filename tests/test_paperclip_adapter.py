import contextlib
import http.client
import io
import json
import os
import unittest
from unittest.mock import Mock, patch

from controlplane.paperclip import (
    Attempt, CallbackReceipt, CallbackRoute, Credential, PaperclipClient, PaperclipError, main, parse_callback,
)

COMPANY = "11111111-1111-4111-8111-111111111111"
AGENT = "22222222-2222-4222-8222-222222222222"
ISSUE = "33333333-3333-4333-8333-333333333333"
RUN = "44444444-4444-4444-8444-444444444444"
REQUEST = "55555555-5555-4555-8555-555555555555"
OTHER = "66666666-6666-4666-8666-666666666666"
SECRET = "synthetic-callback-secret"
ORIGIN = "http://127.0.0.1:3100"
ROUTE = CallbackRoute(AGENT, "http://127.0.0.1:3090/paperclip/dispatch", "a" * 64)


def response(data, status=200):
    return status, json.dumps(data).encode()


class PaperclipAdapterTest(unittest.TestCase):
    def setUp(self):
        self.attempt = Attempt(REQUEST, "inspect", 1, 1)
        self.credential = Credential.board_cookie("paperclip-fixture.session_token", "synthetic-board-session")
        self.transport = Mock()
        self.client = PaperclipClient(ORIGIN, COMPANY, self.credential, transport=self.transport)

    def issue(self, **values):
        return {"id": ISSUE, "companyId": COMPANY, "title": "CP " + self.attempt.correlation,
                "status": "todo", "visibility": "private", "description": "synthetic-raw-private",
                "assigneeAgentId": None, **values}

    def config(self, **values):
        return {"id": AGENT, "companyId": COMPANY, "adapterType": "http",
                "configurationRevision": ROUTE.configuration_revision,
                "adapterConfig": {"url": ROUTE.callback_url, "method": "POST"},
                **values}

    def run_data(self, **values):
        return {"id": RUN, "companyId": COMPANY, "agentId": AGENT, "status": "succeeded",
                "contextSnapshot": {"issueId": ISSUE, "wakeReason": self.attempt.correlation}, **values}

    def with_route(self, reserve):
        return PaperclipClient(ORIGIN, COMPANY, self.credential,
                               route=ROUTE, reserve=reserve, transport=self.transport)

    def test_issue_create_retries_same_opaque_private_body(self):
        self.transport.side_effect = [TimeoutError("synthetic transport failure"), response(self.issue(), 201)]
        result = self.client.create_issue(self.attempt)
        self.assertEqual(result, {"issue_id": ISSUE, "status": "todo", "assignee_agent_id": None})
        first, second = self.transport.call_args_list
        self.assertEqual(first, second)
        method, path, headers, body = first.args
        self.assertEqual((method, path), ("POST", f"/api/companies/{COMPANY}/issues"))
        self.assertEqual(headers["Cookie"], self.credential.value)
        payload = json.loads(body)
        self.assertEqual(payload["idempotencyKey"], self.attempt.correlation)
        self.assertEqual(payload["visibility"], "private")
        self.assertIsNone(payload["assigneeAgentId"])
        self.assertNotIn(REQUEST, body.decode())
        self.assertNotIn("inspect", body.decode())
        self.assertNotIn("synthetic-raw-private", str(result))

    def test_issue_replay_mismatch_and_conflict_are_rejected(self):
        self.transport.return_value = response(self.issue(title="not the stored attempt"))
        with self.assertRaisesRegex(PaperclipError, "issue_correlation_mismatch"):
            self.client.create_issue(self.attempt)
        self.transport.reset_mock()
        self.transport.return_value = response({"secret": self.credential.value}, 409)
        with self.assertRaisesRegex(PaperclipError, "^conflict"):
            self.client.create_issue(self.attempt)
        self.assertEqual(self.transport.call_count, 1)

    def test_wake_fails_closed_without_reservation_or_unchanged_http_route(self):
        with self.assertRaisesRegex(PaperclipError, "dispatch_not_configured"):
            self.client.wake(self.attempt, ISSUE)
        self.transport.assert_not_called()
        reserve = Mock(return_value=True)
        client = self.with_route(reserve)
        for changed in ({"adapterType": "claude_local"}, {"configurationRevision": "b" * 64},
                        {"adapterConfig": {"url": ROUTE.callback_url + "wrong"}}, {"companyId": OTHER}):
            with self.subTest(changed=changed):
                self.transport.reset_mock()
                self.transport.side_effect = [response(self.issue()), response(self.config(**changed))]
                with self.assertRaisesRegex(PaperclipError, "callback_configuration_changed"):
                    client.wake(self.attempt, ISSUE)
                self.assertEqual([call.args[0] for call in self.transport.call_args_list], ["GET", "GET"])
                reserve.assert_not_called()
        reserve.return_value = False
        self.transport.side_effect = [response(self.issue(assigneeAgentId=AGENT)), response(self.config())]
        with self.assertRaisesRegex(PaperclipError, "dispatch_not_authorized"):
            client.wake(self.attempt, ISSUE)
        self.assertEqual(reserve.call_args.args[0].action, "wake")

    def test_registration_and_assignment_are_separate_from_receipt(self):
        self.transport.side_effect = [response(self.issue()), response(self.config()),
                                      response(self.issue(assigneeAgentId=AGENT))]
        reserve = Mock(return_value=True)
        client = self.with_route(reserve)
        self.assertEqual(client.assign(self.attempt, ISSUE)["assignee_agent_id"], AGENT)
        self.assertEqual(reserve.call_args.args[0].action, "assign")
        method, path, _, raw = self.transport.call_args.args
        self.assertEqual((method, path), ("PATCH", "/api/issues/" + ISSUE))
        self.assertEqual(json.loads(raw), {"assigneeAgentId": AGENT})
        self.transport.side_effect = [response(self.issue(assigneeAgentId=AGENT)), response(self.config()),
                                      response(self.run_data(), 202)]
        result = client.wake(self.attempt, ISSUE)
        self.assertEqual(result["status"], "queue_acknowledged")
        self.assertEqual(result["run_id"], RUN)
        self.assertEqual(reserve.call_args.args[0].action, "wake")
        method, path, _, raw = self.transport.call_args.args
        self.assertEqual((method, path), ("POST", f"/api/agents/{AGENT}/wakeup"))
        body = json.loads(raw)
        self.assertEqual(body["reason"], body["idempotencyKey"])
        self.assertEqual(body["payload"], {"issueId": ISSUE})
        self.assertNotEqual(self.attempt.correlation, Attempt(REQUEST, "inspect", 1, 2).correlation)

    def test_wake_lost_response_is_not_retried(self):
        self.transport.side_effect = [response(self.issue(assigneeAgentId=AGENT)), response(self.config()), TimeoutError()]
        with self.assertRaises(PaperclipError) as ctx:
            self.with_route(Mock(return_value=True)).wake(self.attempt, ISSUE)
        self.assertEqual(ctx.exception.code, "transport_unavailable")
        self.assertTrue(ctx.exception.uncertain)
        self.assertEqual(len(self.transport.call_args_list), 3)

    def test_skipped_and_mismatched_run_are_not_completed(self):
        self.transport.side_effect = [response(self.issue(assigneeAgentId=AGENT)), response(self.config()),
                                      response({"status": "skipped"}, 202)]
        client = self.with_route(Mock(return_value=True))
        self.assertEqual(client.wake(self.attempt, ISSUE)["status"], "unconfirmed")
        self.transport.side_effect = [response(self.issue(assigneeAgentId=AGENT)), response(self.config()),
                                      response(self.run_data(agentId=OTHER), 202)]
        with self.assertRaises(PaperclipError) as ctx:
            client.wake(self.attempt, ISSUE)
        self.assertTrue(ctx.exception.uncertain)

    def test_callback_must_be_authenticated_and_from_explicit_attempt(self):
        body = {"agentId": AGENT, "runId": RUN, "context": self.run_data()["contextSnapshot"],
                "connectionInstructions": "should not enter receipt"}
        receipt = parse_callback("Bearer " + SECRET, body, secret=SECRET, route=ROUTE)
        self.assertEqual(receipt, CallbackReceipt(ISSUE, RUN, AGENT, self.attempt.correlation))
        with self.assertRaisesRegex(PaperclipError, "callback_unauthenticated"):
            parse_callback("Bearer wrong", body, secret=SECRET, route=ROUTE)
        for modified in ({"agentId": OTHER},
                         {"context": {"issueId": ISSUE, "wakeReason": "issue_assigned"}}):
            with self.subTest(modified=modified):
                with self.assertRaisesRegex(PaperclipError, "callback_not_correlated"):
                    parse_callback("Bearer " + SECRET, {**body, **modified}, secret=SECRET, route=ROUTE)

    def test_run_observation_projects_only_bound_status_and_accounted_cost(self):
        receipt = CallbackReceipt(ISSUE, RUN, AGENT, self.attempt.correlation)
        data = self.run_data(costAccountingPending=False, costAccountedAt="timestamp",
                             usageJson={"accountingReceiptReady": True, "costUsdExact": "0.0013",
                                        "costStatus": "estimated", "providerRequestId": "discard"},
                             resultJson={"contents": "discard"})
        self.transport.return_value = response(data)
        observed = self.client.observe_run(receipt)
        self.assertEqual(observed["cost"], {"status": "estimated", "usd": "0.0013"})
        self.assertEqual(observed["queue_status"], "succeeded")
        self.assertEqual(observed["execution_status"], "unverified")
        self.assertNotIn("discard", str(observed))
        self.transport.return_value = response({**data, "costAccountingPending": True})
        self.assertEqual(self.client.observe_run(receipt)["cost"], {"status": "unknown", "usd": None})
        self.transport.return_value = response({**data, "id": OTHER})
        with self.assertRaisesRegex(PaperclipError, "run_correlation_mismatch"):
            self.client.observe_run(receipt)

    def test_address_credentials_and_redirect_boundary(self):
        for origin in ("https://example.com", "http://192.168.1.2", "http://127.0.0.1@1.2.3.4",
                       "http://127.0.0.1/api", "http://127.0.0.1:0", "https://[::ffff:1.2.3.4]"):
            with self.subTest(origin=origin):
                with self.assertRaisesRegex(PaperclipError, "invalid_private_endpoint"):
                    PaperclipClient(origin, COMPANY, self.credential, transport=self.transport)
        with self.assertRaisesRegex(PaperclipError, "invalid_credential"):
            Credential("Host", "unexpected")
        with self.assertRaisesRegex(PaperclipError, "invalid_credential"):
            Credential.bearer("synthetic_credential\r\nHost: injected")
        self.assertNotIn("synthetic", repr(self.credential))
        conn = Mock(spec=http.client.HTTPConnection)
        conn.getresponse.return_value = Mock(status=307)
        with patch("controlplane.paperclip.http.client.HTTPConnection", return_value=conn) as connection:
            client = PaperclipClient(ORIGIN, COMPANY, self.credential)
            with self.assertRaisesRegex(PaperclipError, "redirect_refused"):
                client.issue_status(ISSUE)
        connection.assert_called_once()
        conn.request.assert_called_once()
        conn.getresponse.return_value.read.assert_not_called()
        conn.close.assert_called_once()

    def test_cli_only_collects_session_from_private_pipe(self):
        rd, wr = os.pipe()
        self.addCleanup(os.close, rd)
        with os.fdopen(wr, "wb") as stream:
            stream.write(json.dumps({"cookie_name": "paperclip-fixture.session_token",
                                     "cookie_value": "synthetic-board-session"}).encode())
        stdout = io.StringIO()
        with (patch("controlplane.paperclip.sys.argv", ["paperclip", "--origin", ORIGIN,
                                                       "--company", COMPANY, "--credential-fd", str(rd), ISSUE]),
              patch.object(PaperclipClient, "_send", return_value=response(self.issue())) as send,
              contextlib.redirect_stdout(stdout)):
            self.assertEqual(main(), 0)
        self.assertEqual(json.loads(stdout.getvalue())["issue_id"], ISSUE)
        self.assertNotIn("synthetic", stdout.getvalue())
        self.assertEqual(send.call_args.args[0], "GET")
