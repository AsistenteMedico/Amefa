#!/usr/bin/env python3
"""Observability health check for AMEFA stack.

Checks:
- Prometheus readiness and scrape target health for backend job.
- Prometheus rules presence for AMEFA alert rules.
- Alertmanager readiness.
- Grafana health and Prometheus datasource provisioning.
"""

from __future__ import annotations

import argparse
import base64
import json
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass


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


def _http_get(url: str, timeout: float, headers: dict[str, str] | None = None) -> tuple[int, bytes]:
    req = urllib.request.Request(url, method="GET")
    for k, v in (headers or {}).items():
        req.add_header(k, v)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.status, resp.read()


def _get_json(url: str, timeout: float, headers: dict[str, str] | None = None) -> dict:
    status, payload = _http_get(url, timeout=timeout, headers=headers)
    if status != 200:
        raise RuntimeError(f"status={status}")
    try:
        return json.loads(payload.decode("utf-8"))
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"invalid json: {exc}") from exc


def _safe_join(base: str, path: str) -> str:
    return urllib.parse.urljoin(base.rstrip("/") + "/", path.lstrip("/"))


def _basic_auth_header(username: str, password: str) -> str:
    token = base64.b64encode(f"{username}:{password}".encode("utf-8")).decode("ascii")
    return f"Basic {token}"


def check_prometheus(result: CheckResult, prometheus_url: str, timeout: float, expected_job: str) -> None:
    ready_url = _safe_join(prometheus_url, "/-/ready")
    try:
        status, _ = _http_get(ready_url, timeout=timeout)
        if status == 200:
            result.ok("Prometheus ready endpoint is healthy")
        else:
            result.fail(f"Prometheus ready endpoint returned status={status}")
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        result.fail(f"Prometheus not reachable: {exc}")
        return

    targets_url = _safe_join(prometheus_url, "/api/v1/targets")
    try:
        targets_doc = _get_json(targets_url, timeout=timeout)
        active_targets = targets_doc.get("data", {}).get("activeTargets", [])
        matching = [t for t in active_targets if t.get("labels", {}).get("job") == expected_job]
        if not matching:
            result.fail(f"Prometheus has no active targets for job='{expected_job}'")
        else:
            up = [t for t in matching if t.get("health") == "up"]
            if up:
                result.ok(f"Prometheus target job '{expected_job}' is up ({len(up)}/{len(matching)})")
            else:
                result.fail(f"Prometheus target job '{expected_job}' exists but none are up")
    except (RuntimeError, urllib.error.URLError, TimeoutError, OSError) as exc:
        result.fail(f"Prometheus targets API check failed: {exc}")

    rules_url = _safe_join(prometheus_url, "/api/v1/rules")
    try:
        rules_doc = _get_json(rules_url, timeout=timeout)
        groups = rules_doc.get("data", {}).get("groups", [])
        all_rules = []
        for group in groups:
            all_rules.extend(group.get("rules", []))
        amefa_rules = [r for r in all_rules if str(r.get("name", "")).startswith("Amefa")]
        if amefa_rules:
            result.ok(f"Prometheus loaded AMEFA rules ({len(amefa_rules)} found)")
        else:
            result.fail("Prometheus rules endpoint has no AMEFA rules loaded")
    except (RuntimeError, urllib.error.URLError, TimeoutError, OSError) as exc:
        result.fail(f"Prometheus rules API check failed: {exc}")


def check_alertmanager(result: CheckResult, alertmanager_url: str, timeout: float) -> None:
    ready_url = _safe_join(alertmanager_url, "/-/ready")
    try:
        status, _ = _http_get(ready_url, timeout=timeout)
        if status == 200:
            result.ok("Alertmanager ready endpoint is healthy")
        else:
            result.fail(f"Alertmanager ready endpoint returned status={status}")
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        result.fail(f"Alertmanager not reachable: {exc}")
        return

    status_url = _safe_join(alertmanager_url, "/api/v2/status")
    try:
        status_doc = _get_json(status_url, timeout=timeout)
        version = status_doc.get("versionInfo", {}).get("version", "unknown")
        result.ok(f"Alertmanager status API reachable (version={version})")

        original_config = str(status_doc.get("config", {}).get("original") or "")
        has_warning_receiver = re.search(r"-\s+name:\s+backend-warning\b", original_config) is not None
        has_critical_receiver = re.search(r"-\s+name:\s+backend-critical\b", original_config) is not None
        has_warning_route = re.search(r"severity\s*=\s*\"?warning\"?", original_config) is not None
        has_critical_route = re.search(r"severity\s*=\s*\"?critical\"?", original_config) is not None

        if has_warning_receiver and has_critical_receiver and has_warning_route and has_critical_route:
            result.ok("Alertmanager severity routing loaded (backend-warning/backend-critical)")
        else:
            result.fail("Alertmanager severity routing missing expected warning/critical receivers or routes")
    except (RuntimeError, urllib.error.URLError, TimeoutError, OSError) as exc:
        result.fail(f"Alertmanager status API check failed: {exc}")


def check_grafana(
    result: CheckResult,
    grafana_url: str,
    timeout: float,
    username: str,
    password: str,
    datasource_name: str,
) -> None:
    health_url = _safe_join(grafana_url, "/api/health")
    headers = {"Authorization": _basic_auth_header(username, password)}

    try:
        health_doc = _get_json(health_url, timeout=timeout, headers=headers)
        db_status = health_doc.get("database", "unknown")
        if str(db_status).lower() == "ok":
            result.ok("Grafana health API is healthy")
        else:
            result.fail(f"Grafana health API returned database={db_status}")
    except (RuntimeError, urllib.error.URLError, TimeoutError, OSError) as exc:
        result.fail(f"Grafana health API check failed: {exc}")
        return

    ds_url = _safe_join(grafana_url, f"/api/datasources/name/{urllib.parse.quote(datasource_name)}")
    try:
        ds_doc = _get_json(ds_url, timeout=timeout, headers=headers)
        ds_type = ds_doc.get("type", "unknown")
        ds_uid = ds_doc.get("uid", "unknown")
        if ds_type == "prometheus":
            result.ok(f"Grafana datasource '{datasource_name}' configured (uid={ds_uid})")
        else:
            result.fail(f"Grafana datasource '{datasource_name}' has unexpected type={ds_type}")
    except (RuntimeError, urllib.error.HTTPError, urllib.error.URLError, TimeoutError, OSError) as exc:
        result.fail(f"Grafana datasource check failed for '{datasource_name}': {exc}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Check AMEFA observability stack health")
    parser.add_argument("--prometheus-url", default="http://localhost:9090")
    parser.add_argument("--alertmanager-url", default="http://localhost:9093")
    parser.add_argument("--grafana-url", default="http://localhost:3000")
    parser.add_argument("--grafana-user", default="admin")
    parser.add_argument("--grafana-password", default="admin")
    parser.add_argument("--prometheus-job", default="amefa-backend")
    parser.add_argument("--grafana-datasource", default="Prometheus")
    parser.add_argument("--timeout-seconds", type=float, default=5.0)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    result = CheckResult()

    print("[check_observability] Starting checks...")
    print(f"[check_observability] Prometheus: {args.prometheus_url}")
    print(f"[check_observability] Alertmanager: {args.alertmanager_url}")
    print(f"[check_observability] Grafana: {args.grafana_url}")

    check_prometheus(result, args.prometheus_url, args.timeout_seconds, args.prometheus_job)
    check_alertmanager(result, args.alertmanager_url, args.timeout_seconds)
    check_grafana(
        result,
        args.grafana_url,
        args.timeout_seconds,
        args.grafana_user,
        args.grafana_password,
        args.grafana_datasource,
    )

    print("")
    print(f"[check_observability] PASS={result.passed} FAIL={result.failed}")
    return 0 if result.failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
