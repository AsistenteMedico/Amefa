#!/usr/bin/env python3
"""Reusable smoke test for a live AMEFA backend deployment."""

from __future__ import annotations

import argparse
import base64
import json
import ssl
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from uuid import uuid4


@dataclass
class SmokeResult:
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


def _ssl_context(verify_ssl: bool) -> ssl.SSLContext | None:
    if verify_ssl:
        return None
    return ssl._create_unverified_context()


def _request(
    base_url: str,
    path: str,
    *,
    method: str = "GET",
    json_body: dict[str, object] | None = None,
    headers: dict[str, str] | None = None,
    timeout: float,
    verify_ssl: bool,
) -> tuple[int, bytes]:
    request = urllib.request.Request(_safe_join(base_url, path), method=method)
    for key, value in (headers or {}).items():
        request.add_header(key, value)

    data = None
    if json_body is not None:
        data = json.dumps(json_body).encode("utf-8")
        request.add_header("Content-Type", "application/json")

    try:
        with urllib.request.urlopen(
            request,
            data=data,
            timeout=timeout,
            context=_ssl_context(verify_ssl),
        ) as response:
            return response.status, response.read()
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read()


def _expect_json_response(status: int, payload: bytes, expected_status: int) -> dict[str, object]:
    if status != expected_status:
        raise RuntimeError(f"status={status} body={payload.decode('utf-8', errors='replace')}")
    try:
        return json.loads(payload.decode("utf-8"))
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"invalid json: {exc}") from exc


def _issue_token(base_url: str, subject: str, timeout: float, verify_ssl: bool) -> dict[str, object]:
    status, payload = _request(
        base_url,
        "/auth/token",
        method="POST",
        json_body={"subject": subject},
        timeout=timeout,
        verify_ssl=verify_ssl,
    )
    return _expect_json_response(status, payload, 200)


def _bearer_headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _audio_payload(device_id: str) -> dict[str, object]:
    return {
        "device_id": device_id,
        "timestamp": int(time.time()),
        "language": "es",
        "query_type": "symptoms",
        "audio_base64": base64.b64encode(b"\x00\x01" * 12000).decode("ascii"),
        "transcript_hint": "tengo fiebre alta y tos seca",
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run a live AMEFA backend smoke test")
    parser.add_argument("--base-url", default="https://localhost")
    parser.add_argument("--timeout-seconds", type=float, default=20.0)
    parser.add_argument("--verify-ssl", action="store_true")
    parser.add_argument("--device-id", default="")
    parser.add_argument("--output-json", action="store_true")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    result = SmokeResult()
    device_id = args.device_id.strip() or f"smoke-{uuid4().hex[:12]}"
    summary: dict[str, object] = {
        "base_url": args.base_url.rstrip("/"),
        "device_id": device_id,
    }

    print(f"[smoke_test] Base URL: {summary['base_url']}")
    print(f"[smoke_test] Device ID: {device_id}")

    try:
        health_status, health_payload = _request(
            summary["base_url"],
            "/health",
            timeout=args.timeout_seconds,
            verify_ssl=args.verify_ssl,
        )
        health_doc = _expect_json_response(health_status, health_payload, 200)
        if health_doc.get("status") == "ok":
            result.ok("/health responds with status=ok")
            summary["health_status"] = health_doc.get("status")
        else:
            result.fail(f"/health returned unexpected body: {health_doc}")
    except (RuntimeError, urllib.error.URLError, TimeoutError, OSError) as exc:
        result.fail(f"/health check failed: {exc}")
        return _finish(result, summary, args.output_json)

    try:
        token_doc = _issue_token(summary["base_url"], device_id, args.timeout_seconds, args.verify_ssl)
        access_token = str(token_doc["access_token"])
        if token_doc.get("role") == "user" and token_doc.get("token_type") == "bearer":
            result.ok("/auth/token issued a user bearer token")
            summary["token_role"] = token_doc.get("role")
            summary["token_type"] = token_doc.get("token_type")
        else:
            result.fail(f"/auth/token returned unexpected token metadata: {token_doc}")
            return _finish(result, summary, args.output_json)
    except (KeyError, RuntimeError, urllib.error.URLError, TimeoutError, OSError) as exc:
        result.fail(f"/auth/token failed: {exc}")
        return _finish(result, summary, args.output_json)

    try:
        consult_status, consult_payload = _request(
            summary["base_url"],
            "/consult/audio",
            method="POST",
            json_body=_audio_payload(device_id),
            headers=_bearer_headers(access_token),
            timeout=args.timeout_seconds,
            verify_ssl=args.verify_ssl,
        )
        consult_doc = _expect_json_response(consult_status, consult_payload, 200)
        consult_id = str(consult_doc["consult_id"])
        if consult_doc.get("status") == "completed" and consult_doc.get("modality") == "audio":
            result.ok("/consult/audio completed an authenticated audio consult")
            summary["consult_id"] = consult_id
            summary["consult_status"] = consult_doc.get("status")
            summary["consult_urgency"] = consult_doc.get("urgency_level")
        else:
            result.fail(f"/consult/audio returned unexpected payload: {consult_doc}")
            return _finish(result, summary, args.output_json)
    except (KeyError, RuntimeError, urllib.error.URLError, TimeoutError, OSError) as exc:
        result.fail(f"/consult/audio failed: {exc}")
        return _finish(result, summary, args.output_json)

    try:
        fetch_status, fetch_payload = _request(
            summary["base_url"],
            f"/consult/{consult_id}",
            headers=_bearer_headers(access_token),
            timeout=args.timeout_seconds,
            verify_ssl=args.verify_ssl,
        )
        fetch_doc = _expect_json_response(fetch_status, fetch_payload, 200)
        if fetch_doc.get("consult_id") == consult_id and fetch_doc.get("device_id") == device_id:
            result.ok("/consult/{id} returned the same consult for the same device")
            summary["fetched_same_consult"] = True
        else:
            result.fail(f"/consult/{{id}} returned unexpected payload: {fetch_doc}")
            return _finish(result, summary, args.output_json)
    except (RuntimeError, urllib.error.URLError, TimeoutError, OSError) as exc:
        result.fail(f"/consult/{{id}} failed: {exc}")
        return _finish(result, summary, args.output_json)

    try:
        denied_status, denied_payload = _request(
            summary["base_url"],
            "/audio",
            method="POST",
            json_body={
                "device_id": "wrong-device-smoke",
                "timestamp": int(time.time()),
                "sample_rate": 16000,
                "channels": 1,
                "audio_base64": "QUJDREVGR0hJSg==",
            },
            headers=_bearer_headers(access_token),
            timeout=args.timeout_seconds,
            verify_ssl=args.verify_ssl,
        )
        denied_doc = _expect_json_response(denied_status, denied_payload, 403)
        if denied_doc.get("detail") == "Device access forbidden":
            result.ok("RBAC blocks cross-device access with 403")
            summary["rbac_status"] = denied_status
        else:
            result.fail(f"RBAC returned unexpected error payload: {denied_doc}")
    except (RuntimeError, urllib.error.URLError, TimeoutError, OSError) as exc:
        result.fail(f"RBAC verification failed: {exc}")

    return _finish(result, summary, args.output_json)


def _finish(result: SmokeResult, summary: dict[str, object], output_json: bool) -> int:
    summary["passed"] = result.passed
    summary["failed"] = result.failed

    print("")
    print(f"[smoke_test] PASS={result.passed} FAIL={result.failed}")
    if output_json:
        print(json.dumps(summary, ensure_ascii=True, separators=(",", ":")))
    return 0 if result.failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())