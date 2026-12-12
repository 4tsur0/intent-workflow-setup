"""Restricted Paperclip v2026.1202.0 queue client for the local CP service.

Queue acknowledgement and telemetry are evidence from Paperclip. The CP
execution service separately authorizes, launches and reconciles processes.
"""
from __future__ import annotations

import argparse
from collections.abc import Callable
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
import hashlib
import hmac
import http.client
import ipaddress
import json
import os
import re
import stat
import sys
from urllib.parse import urlsplit
from uuid import UUID


VERSION = "2026.1202.0"
_MAX_BODY = 2 * 1024 * 1024
_PRIVATE = tuple(map(ipaddress.ip_network, (
    "10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "100.64.0.0/10", "fc00::/7",
)))
_ISSUE_STATES = frozenset({"backlog", "todo", "in_progress", "in_review", "done", "blocked", "cancelled"})
_RUN_STATES = frozenset({"queued", "scheduled_retry", "running", "succeeded", "interrupted",
                         "failed", "cancelled", "timed_out"})
_RETRYABLE = frozenset({408, 429, 500, 502, 503, 504})
_HANDLE = re.compile(r"[a-zA-Z0-9_-]{1,128}\Z")
_CORRELATION = re.compile(r"butler-[0-9a-f]{64}\Z")
_SECRET = re.compile(r"[A-Za-z0-9._~!$&'()*+,=:@/?%-]{16,8192}\Z")
_COOKIE_NAME = re.compile(r"(?:__Secure-)?paperclip-[a-zA-Z0-9_-]+\.session_token\Z")


class PaperclipError(RuntimeError):
    """Public errors contain protocol information only."""

    def __init__(self, code: str, *, status: int | None = None, uncertain: bool = False):
        super().__init__(code if status is None else f"{code} ({status})")
        self.code, self.status, self.uncertain = code, status, uncertain


def _uuid(value: str) -> str:
    try:
        identifier = UUID(value)
    except (ValueError, TypeError, AttributeError):
        raise PaperclipError("invalid_identifier") from None
    return str(identifier)


def _mapping(value: object) -> dict:
    if not isinstance(value, dict):
        raise PaperclipError("invalid_response")
    return value


def _endpoint(url: str, *, callback: bool = False) -> tuple[str, str, int | None]:
    # Explicit numeric addresses avoid DNS changes and proxy environment settings.
    try:
        parts = urlsplit(url)
        address = ipaddress.ip_address(parts.hostname or "")
        port = parts.port
    except (ValueError, TypeError):
        raise PaperclipError("invalid_private_endpoint") from None
    path_ok = (bool(re.fullmatch(r"/[a-zA-Z0-9/_-]+", parts.path))
               if callback else parts.path in {"", "/"})
    if (not path_ok or parts.query or parts.fragment or parts.username is not None
            or parts.password is not None or "%" in parts.netloc or port == 0
            or parts.scheme not in {"http", "https"}
            or any(ch.isspace() or ord(ch) < 32 for ch in url)
            or not (address.is_loopback or any(address in network for network in _PRIVATE))
            or (parts.scheme == "http" and not address.is_loopback)):
        raise PaperclipError("invalid_private_endpoint")
    return parts.scheme, str(address), port


@dataclass(frozen=True)
class Credential:
    name: str
    value: str

    def __post_init__(self):
        if self.name == "Authorization" and isinstance(self.value, str) and self.value.startswith("Bearer "):
            if _SECRET.fullmatch(self.value[7:]):
                return
        if self.name == "Cookie" and isinstance(self.value, str):
            name, delimiter, value = self.value.partition("=")
            if delimiter and _COOKIE_NAME.fullmatch(name) and _SECRET.fullmatch(value):
                return
        raise PaperclipError("invalid_credential")

    def __repr__(self):
        return "Credential(<redacted>)"

    @classmethod
    def bearer(cls, token: str) -> Credential:
        if not isinstance(token, str):
            raise PaperclipError("invalid_credential")
        return cls("Authorization", f"Bearer {token}")

    @classmethod
    def board_cookie(cls, name: str, value: str) -> Credential:
        if not isinstance(name, str) or not isinstance(value, str) or not _COOKIE_NAME.fullmatch(name):
            raise PaperclipError("invalid_credential")
        return cls("Cookie", f"{name}={value}")

    @classmethod
    def from_fd(cls, fd: int) -> Credential:
        try:
            if fd < 3 or not stat.S_ISFIFO(os.fstat(fd).st_mode):
                raise ValueError
            with os.fdopen(os.dup(fd), "rb") as stream:
                data = stream.read(16385)
            if len(data) > 16384:
                raise ValueError
            obj = json.loads(data)
            if isinstance(obj, dict) and set(obj) == {"bearer"}:
                return cls.bearer(obj["bearer"])
            if isinstance(obj, dict) and set(obj) == {"cookie_name", "cookie_value"}:
                return cls.board_cookie(obj["cookie_name"], obj["cookie_value"])
        except (OSError, ValueError):
            pass
        raise PaperclipError("invalid_credential_pipe") from None


@dataclass(frozen=True)
class Attempt:
    request: str
    step: str
    revision: int
    attempt: int

    def __post_init__(self):
        _uuid(self.request)
        if (not isinstance(self.step, str) or not _HANDLE.fullmatch(self.step)
                or type(self.revision) is not int or not 1 <= self.revision < 2**63
                or type(self.attempt) is not int or not 1 <= self.attempt < 2**63):
            raise PaperclipError("invalid_attempt")

    @property
    def correlation(self) -> str:
        parts = [_uuid(self.request), self.step, self.revision, self.attempt]
        return "butler-" + hashlib.sha256(json.dumps(parts, separators=(",", ":")).encode()).hexdigest()


@dataclass(frozen=True)
class CallbackRoute:
    """The owner-provisioned callback for an individually qualified Paperclip agent."""

    agent_id: str
    callback_url: str
    configuration_revision: str

    def __post_init__(self):
        object.__setattr__(self, "agent_id", _uuid(self.agent_id))
        _endpoint(self.callback_url, callback=True)
        if (not isinstance(self.configuration_revision, str) or
                not re.fullmatch(r"[0-9a-f]{64}", self.configuration_revision)):
            raise PaperclipError("invalid_configuration_revision")


@dataclass(frozen=True)
class CallbackReceipt:
    issue_id: str
    run_id: str
    agent_id: str
    correlation: str


def parse_callback(authorization: str, body: object, *, secret: str, route: CallbackRoute) -> CallbackReceipt:
    """Validate the Paperclip HTTP adapter request before CP's atomic admission check."""
    expected = Credential.bearer(secret).value.encode("ascii")
    if (not isinstance(authorization, str) or len(authorization) != len(expected) or not authorization.isascii()
            or not hmac.compare_digest(authorization.encode("ascii"), expected)):
        raise PaperclipError("callback_unauthenticated")
    record = _mapping(body)
    context = _mapping(record.get("context"))
    attempt = context.get("wakeReason")
    agent = _uuid(record.get("agentId"))
    if agent != route.agent_id or not isinstance(attempt, str) or not _CORRELATION.fullmatch(attempt):
        raise PaperclipError("callback_not_correlated")
    return CallbackReceipt(_uuid(context.get("issueId")), _uuid(record.get("runId")), agent, attempt)


@dataclass(frozen=True)
class DispatchRequest:
    origin: str
    company_id: str
    issue_id: str
    attempt: Attempt
    route: CallbackRoute
    action: str


Transport = Callable[[str, str, dict[str, str], bytes | None], tuple[int, bytes]]
Reserve = Callable[[DispatchRequest], bool]


class PaperclipClient:
    def __init__(self, origin: str, company_id: str, credential: Credential,
                 *, route: CallbackRoute | None = None, reserve: Reserve | None = None,
                 timeout: float = 8, transport: Transport | None = None):
        self._scheme, self._host, self._port = _endpoint(origin)
        self._origin = origin.rstrip("/")
        self.company_id = _uuid(company_id)
        self._credential = credential
        self._timeout = timeout
        self._transport = transport or self._send
        self._route, self._reserve = route, reserve

    def _send(self, method: str, path: str, headers: dict, body: bytes | None) -> tuple[int, bytes]:
        conn = (http.client.HTTPSConnection if self._scheme == "https" else http.client.HTTPConnection)(
            self._host, self._port, timeout=self._timeout,
        )
        try:
            conn.request(method, path, body=body, headers=headers)
            response = conn.getresponse()
            if not 200 <= response.status < 300:
                return response.status, b""
            raw = response.read(_MAX_BODY + 1)
            if len(raw) > _MAX_BODY:
                raise PaperclipError("response_too_large", uncertain=method != "GET")
            return response.status, raw
        finally:
            conn.close()

    def _request(self, method: str, path: str, payload: dict | None = None,
                 *, idempotent: bool = False) -> object:
        headers = {"Accept": "application/json", "Cache-Control": "no-store",
                   self._credential.name: self._credential.value}
        body = None
        if payload is not None:
            headers["Content-Type"] = "application/json"
            body = json.dumps(payload, separators=(",", ":")).encode()
        retry = method == "GET" or idempotent
        for index in range(2 if retry else 1):
            try:
                status, raw = self._transport(method, "/api" + path, headers, body)
            except (OSError, http.client.HTTPException):
                if retry and index == 0:
                    continue
                raise PaperclipError("transport_unavailable", uncertain=method != "GET") from None
            if status in _RETRYABLE and retry and index == 0:
                continue
            if not 200 <= status < 300:
                code = "redirect_refused" if 300 <= status < 400 else (
                    "conflict" if status == 409 else "http_failure")
                uncertain = method != "GET" and (status in _RETRYABLE or status >= 500 or 300 <= status < 400)
                raise PaperclipError(code, status=status, uncertain=uncertain)
            try:
                return json.loads(raw)
            except (ValueError, UnicodeError, RecursionError):
                raise PaperclipError("invalid_response", uncertain=method != "GET") from None
        raise AssertionError("request must produce a result or raise")

    def _issue(self, data: object, *, issue_id: str | None = None,
               attempt: Attempt | None = None) -> dict:
        issue = _mapping(data)
        observed_id = _uuid(issue.get("id"))
        if (issue.get("companyId") != self.company_id or
                (issue_id is not None and issue_id != observed_id) or
                (attempt is not None and issue.get("title") != f"CP {attempt.correlation}") or
                issue.get("visibility") != "private"):
            raise PaperclipError("issue_correlation_mismatch")
        status = issue.get("status")
        assignee = issue.get("assigneeAgentId")
        return {"issue_id": observed_id, "status": status if isinstance(status, str) and status in _ISSUE_STATES else "unknown",
                "assignee_agent_id": _uuid(assignee) if assignee is not None else None}

    def create_issue(self, attempt: Attempt) -> dict:
        """Register a private ticket with the board's service session.

        Paperclip deduplicates immediate retries. A durable CP caller retains the
        returned issue reference because upstream's key retention is seven days.
        """
        if self._credential.name != "Cookie":
            raise PaperclipError("board_session_required")
        key = attempt.correlation
        body = {"title": f"CP {key}", "visibility": "private", "status": "todo",
                "assigneeAgentId": None, "assigneeUserId": None, "parentId": None,
                "idempotencyKey": key}
        data = self._request("POST", f"/companies/{self.company_id}/issues", body, idempotent=True)
        return self._issue(data, attempt=attempt)

    def issue_status(self, issue_id: str, *, attempt: Attempt | None = None) -> dict:
        issue_id = _uuid(issue_id)
        data = self._request("GET", f"/issues/{issue_id}?view=core")
        return self._issue(data, issue_id=issue_id, attempt=attempt)

    def _check_callback_route(self, route: CallbackRoute):
        configuration = _mapping(self._request("GET", f"/agents/{route.agent_id}/configuration"))
        config = _mapping(configuration.get("adapterConfig"))
        if (configuration.get("id") != route.agent_id or configuration.get("companyId") != self.company_id
                or configuration.get("configurationRevision") != route.configuration_revision
                or configuration.get("adapterType") != "http" or config.get("url") != route.callback_url
                or config.get("method", "POST") != "POST"):
            raise PaperclipError("callback_configuration_changed")

    def _reserve_queue_action(self, attempt: Attempt, issue_id: str, action: str) -> DispatchRequest:
        if self._route is None or self._reserve is None:
            raise PaperclipError("dispatch_not_configured")
        issue = self.issue_status(issue_id, attempt=attempt)
        self._check_callback_route(self._route)
        if issue["status"] not in {"todo", "in_progress"}:
            raise PaperclipError("issue_not_dispatchable")
        allowed_assignees = {self._route.agent_id} if action == "wake" else {None, self._route.agent_id}
        if issue["assignee_agent_id"] not in allowed_assignees:
            raise PaperclipError("issue_not_dispatchable")
        request = DispatchRequest(self._origin, self.company_id, issue["issue_id"], attempt, self._route, action)
        if self._reserve(request) is not True:
            raise PaperclipError("dispatch_not_authorized")
        return request

    def assign(self, attempt: Attempt, issue_id: str) -> dict:
        """Assign this ticket to the configured HTTP adapter.

        Paperclip may send an assignment wake immediately. The CP callback
        accepts only the explicit attempt marker used by wake().
        """
        request = self._reserve_queue_action(attempt, issue_id, "assign")
        data = self._request("PATCH", f"/issues/{request.issue_id}", {"assigneeAgentId": request.route.agent_id})
        result = self._issue(data, issue_id=request.issue_id, attempt=attempt)
        if result["assignee_agent_id"] != request.route.agent_id:
            raise PaperclipError("assignment_unconfirmed", uncertain=True)
        return result

    def wake(self, attempt: Attempt, issue_id: str) -> dict:
        """Request queue dispatch after the CP service durably reserves this exact action."""
        request = self._reserve_queue_action(attempt, issue_id, "wake")
        key = attempt.correlation
        body = {"source": "on_demand", "triggerDetail": "manual", "reason": key,
                "idempotencyKey": key, "payload": {"issueId": request.issue_id}}
        # A lost dispatch reply can still mean work was queued. Reconcile the durable
        # reservation via the authenticated callback and read routes before another ask.
        data = self._request("POST", f"/agents/{request.route.agent_id}/wakeup", body)
        try:
            data = _mapping(data)
            if data.get("id") is None:
                return {"status": "unconfirmed", "run_id": None, "correlation": key}
            run_id = _uuid(data["id"])
            self._verify_run(data, CallbackReceipt(request.issue_id, run_id, request.route.agent_id, key))
        except PaperclipError as exc:
            raise PaperclipError(exc.code, uncertain=True) from None
        return {"status": "queue_acknowledged", "run_id": run_id, "correlation": key}

    def _verify_run(self, data: dict, receipt: CallbackReceipt):
        context = _mapping(data.get("contextSnapshot"))
        if (data.get("id") != receipt.run_id or data.get("companyId") != self.company_id
                or data.get("agentId") != receipt.agent_id or context.get("issueId") != receipt.issue_id
                or context.get("wakeReason") != receipt.correlation):
            raise PaperclipError("run_correlation_mismatch")

    def observe_run(self, receipt: CallbackReceipt) -> dict:
        run_id = _uuid(receipt.run_id)
        data = _mapping(self._request("GET", f"/heartbeat-runs/{run_id}"))
        self._verify_run(data, receipt)
        status = data.get("status")
        return {"run_id": run_id, "issue_id": receipt.issue_id,
                "queue_status": status if isinstance(status, str) and status in _RUN_STATES else "unknown",
                "execution_status": "unverified", "cost": _cost(data),
                "evidence": f"paperclip:{VERSION}:heartbeat-run:{run_id}"}


def _cost(run: dict) -> dict:
    unknown = {"status": "unknown", "usd": None}
    usage = run.get("usageJson")
    if (run.get("costAccountingPending") is not False or not run.get("costAccountedAt")
            or not isinstance(usage, dict) or usage.get("accountingReceiptReady") is not True):
        return unknown
    status = usage.get("costStatus")
    value = usage.get("costUsdExact")
    if value is None:
        value = usage.get("costUsd")
    if (not isinstance(status, str) or status not in {"reported", "estimated"}
            or not isinstance(value, (int, float, str))
            or isinstance(value, bool) or len(str(value)) > 48):
        return unknown
    try:
        usd = Decimal(str(value))
    except InvalidOperation:
        return unknown
    if not usd.is_finite() or usd < 0 or abs(usd.adjusted()) > 18:
        return unknown
    return {"status": status, "usd": format(usd, "f")}


def main() -> int:
    parser = argparse.ArgumentParser(description="Read an existing private Paperclip queue issue.")
    parser.add_argument("--origin", required=True)
    parser.add_argument("--company", required=True)
    parser.add_argument("--credential-fd", type=int, required=True, help="anonymous credential pipe")
    parser.add_argument("issue")
    args = parser.parse_args()
    try:
        client = PaperclipClient(args.origin, args.company, Credential.from_fd(args.credential_fd))
        print(json.dumps(client.issue_status(args.issue), ensure_ascii=False))
    except PaperclipError as exc:
        print(json.dumps({"error": exc.code, "http_status": exc.status}), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
