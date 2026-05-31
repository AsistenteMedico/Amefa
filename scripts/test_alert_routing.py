#!/usr/bin/env python3
"""Send synthetic warning/critical alerts to Alertmanager and verify routing signals.

This script performs a controlled routing validation:
1) Reads Alertmanager status/config and checks expected severity routes exist.
2) Sends two short-lived synthetic alerts (warning + critical).
3) Polls alert groups to confirm both alerts are active.
4) When available, verifies receivers backend-warning/backend-critical in groups.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone


@dataclass
class CheckResult:
    passed: int = 0
    failed: int = 0

    def ok(self, message: str) -> None:
        print(f"[PASS] {message}")
        self.passed += 1

    def fail(self, message: str) -> None:
        print(f"[FAIL] {message}")
        self.failed += 1


def _safe_join(base: str, path: str) -> str:
    return urllib.parse.urljoin(base.rstrip("/") + "/", path.lstrip("/"))


def _http_json_request(url: str, method: str, payload: object | None, timeout: float) -> tuple[int, dict | list | None]:
    data: bytes | None = None
    headers = {"Content-Type": "application/json"}
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, method=method, data=data, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        status = int(resp.status)
        raw = resp.read()
        if not raw:
            return status, None
        try:
            return status, json.loads(raw.decode("utf-8"))
        except json.JSONDecodeError:
            return status, None


def _iso_utc(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def _build_synthetic_alerts(test_id: str, ttl_seconds: int) -> list[dict[str, object]]:
    now = datetime.now(timezone.utc)
    starts_at = _iso_utc(now)
    ends_at = _iso_utc(now + timedelta(seconds=max(60, ttl_seconds)))

    common_labels = {
        "team": "backend",
        "service": "synthetic-alert-routing",
        "test_id": test_id,
    }

    return [
        {
            "labels": {
                **common_labels,
                "alertname": "AmefaSyntheticWarning",
                "severity": "warning",
            },
            "annotations": {
                "summary": "Synthetic warning routing test",
                "description": "Synthetic warning alert for route validation",
            },
            "startsAt": starts_at,
            "endsAt": ends_at,
        },
        {
            "labels": {
                **common_labels,
                "alertname": "AmefaSyntheticCritical",
                "severity": "critical",
            },
            "annotations": {
                "summary": "Synthetic critical routing test",
                "description": "Synthetic critical alert for route validation",
            },
            "startsAt": starts_at,
            "endsAt": ends_at,
        },
    ]


def _status_config_checks(result: CheckResult, alertmanager_url: str, timeout: float) -> None:
    status_url = _safe_join(alertmanager_url, "/api/v2/status")
    try:
        status, doc = _http_json_request(status_url, "GET", None, timeout)
        if status != 200 or not isinstance(doc, dict):
            result.fail(f"Alertmanager status endpoint unexpected response status={status}")
            return
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        result.fail(f"Alertmanager status endpoint not reachable: {exc}")
        return

    original = str(doc.get("config", {}).get("original") or "")
    checks: list[tuple[str, str, bool]] = [
        (r"severity\s*=\s*\"?warning\"?", "severity warning route matcher", True),
        (r"severity\s*=\s*\"?critical\"?", "severity critical route matcher", True),
        (r"name:\s*backend-warning\b", "backend-warning receiver", True),
        (r"name:\s*backend-critical\b", "backend-critical receiver", True),
    ]
    for token, label, is_regex in checks:
        matched = re.search(token, original) is not None if is_regex else token in original
        if matched:
            result.ok(f"Alertmanager config contains {label}")
        else:
            result.fail(f"Alertmanager config missing {label}")


def _post_synthetic_alerts(result: CheckResult, alertmanager_url: str, timeout: float, alerts: list[dict[str, object]]) -> bool:
    post_url = _safe_join(alertmanager_url, "/api/v2/alerts")
    try:
        status, _ = _http_json_request(post_url, "POST", alerts, timeout)
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        result.fail(f"Failed to send synthetic alerts: {exc}")
        return False

    if 200 <= status < 300:
        result.ok("Synthetic alerts sent to Alertmanager")
        return True

    result.fail(f"Alertmanager rejected synthetic alerts (status={status})")
    return False


def _extract_groups(doc: object) -> list[dict[str, object]]:
    if not isinstance(doc, list):
        return []
    return [item for item in doc if isinstance(item, dict)]


def _find_group_receivers(groups: list[dict[str, object]], test_id: str) -> set[str]:
    receivers: set[str] = set()
    for group in groups:
        alerts = group.get("alerts", [])
        if not isinstance(alerts, list):
            continue
        belongs_to_test = False
        for alert in alerts:
            if not isinstance(alert, dict):
                continue
            labels = alert.get("labels", {})
            if not isinstance(labels, dict):
                continue
            if str(labels.get("test_id") or "") == test_id:
                belongs_to_test = True
                break
        if not belongs_to_test:
            continue
        receiver = group.get("receiver")
        if isinstance(receiver, dict):
            name = str(receiver.get("name") or "").strip()
            if name:
                receivers.add(name)
        elif isinstance(receiver, str):
            receiver_name = receiver.strip()
            if receiver_name:
                receivers.add(receiver_name)
    return receivers


def _extract_alerts(doc: object) -> list[dict[str, object]]:
    if not isinstance(doc, list):
        return []
    return [item for item in doc if isinstance(item, dict)]


def _find_seen_severities(alerts: list[dict[str, object]], test_id: str) -> set[str]:
    severities: set[str] = set()
    for alert in alerts:
        labels = alert.get("labels", {})
        if not isinstance(labels, dict):
            continue
        if str(labels.get("test_id") or "") != test_id:
            continue
        sev = str(labels.get("severity") or "").strip().lower()
        if sev:
            severities.add(sev)
    return severities


def _poll_alert_groups(
    result: CheckResult,
    alertmanager_url: str,
    timeout: float,
    test_id: str,
    wait_seconds: int,
    poll_seconds: int,
) -> None:
    alerts_url = _safe_join(alertmanager_url, "/api/v2/alerts")
    groups_url = _safe_join(alertmanager_url, "/api/v2/alerts/groups")
    deadline = time.monotonic() + max(5, wait_seconds)
    seen_severities: set[str] = set()
    seen_receivers: set[str] = set()

    while time.monotonic() < deadline:
        try:
            status, doc = _http_json_request(alerts_url, "GET", None, timeout)
        except (urllib.error.URLError, TimeoutError, OSError):
            time.sleep(max(1, poll_seconds))
            continue

        if status != 200:
            time.sleep(max(1, poll_seconds))
            continue

        alerts = _extract_alerts(doc)
        seen_severities.update(_find_seen_severities(alerts, test_id))

        try:
            group_status, group_doc = _http_json_request(groups_url, "GET", None, timeout)
            if group_status == 200:
                groups = _extract_groups(group_doc)
                seen_receivers.update(_find_group_receivers(groups, test_id))
        except (urllib.error.URLError, TimeoutError, OSError):
            pass

        if {"warning", "critical"}.issubset(seen_severities):
            break

        time.sleep(max(1, poll_seconds))

    if {"warning", "critical"}.issubset(seen_severities):
        result.ok("Synthetic warning/critical alerts are visible in Alertmanager groups")
    else:
        result.fail(f"Synthetic alerts not fully visible in groups. seen_severities={sorted(seen_severities)}")

    if seen_receivers:
        if "backend-warning" in seen_receivers and "backend-critical" in seen_receivers:
            result.ok("Alertmanager groups show backend-warning/backend-critical receivers")
        else:
            result.fail(f"Alertmanager groups receivers incomplete: {sorted(seen_receivers)}")
    else:
        print("[WARN] Alertmanager groups response does not expose receiver names; route-match verified from config.")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Send synthetic alerts and validate Alertmanager severity routing")
    parser.add_argument("--alertmanager-url", default="http://localhost:9093")
    parser.add_argument("--timeout-seconds", type=float, default=5.0)
    parser.add_argument("--wait-seconds", type=int, default=20)
    parser.add_argument("--poll-seconds", type=int, default=2)
    parser.add_argument("--ttl-seconds", type=int, default=120)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    result = CheckResult()
    test_id = f"route-{int(time.time())}"

    print("[test_alert_routing] starting synthetic routing check")
    print(f"[test_alert_routing] alertmanager={args.alertmanager_url} test_id={test_id}")

    _status_config_checks(result, args.alertmanager_url, args.timeout_seconds)
    alerts = _build_synthetic_alerts(test_id, args.ttl_seconds)
    posted = _post_synthetic_alerts(result, args.alertmanager_url, args.timeout_seconds, alerts)
    if posted:
        _poll_alert_groups(
            result,
            args.alertmanager_url,
            args.timeout_seconds,
            test_id,
            args.wait_seconds,
            args.poll_seconds,
        )

    print(f"[test_alert_routing] PASS={result.passed} FAIL={result.failed}")
    return 0 if result.failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
