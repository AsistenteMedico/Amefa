"""Launch the Docker E2E stack, run live API checks, Locust and SLO validation."""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import httpx


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compose-file", default="docker-compose.e2e.yml")
    parser.add_argument("--backend-url", default="http://127.0.0.1:18000")
    parser.add_argument("--public-url", default="https://127.0.0.1:18443")
    parser.add_argument("--reports-dir", default="releases/validation/e2e")
    parser.add_argument("--duration", default="20s")
    parser.add_argument("--users", type=int, default=6)
    parser.add_argument("--spawn-rate", type=int, default=2)
    parser.add_argument("--load-subject", default="loadtest-admin")
    parser.add_argument("--skip-start", action="store_true")
    parser.add_argument("--skip-stop", action="store_true")
    parser.add_argument("--skip-load", action="store_true")
    parser.add_argument("--verify-ssl", action="store_true")
    return parser.parse_args()


def _run(command: list[str], *, env: dict[str, str] | None = None) -> None:
    print(f"[e2e] $ {' '.join(command)}")
    subprocess.run(command, cwd=PROJECT_ROOT, env=env, check=True)


def _compose_base(compose_file: Path) -> list[str]:
    return ["docker", "compose", "-f", str(compose_file)]


def _wait_for_health(url: str, *, verify_ssl: bool, label: str, timeout_seconds: float = 180.0) -> None:
    deadline = time.monotonic() + timeout_seconds
    last_error: str | None = None

    with httpx.Client(timeout=5.0, follow_redirects=True, verify=verify_ssl) as client:
        while time.monotonic() < deadline:
            try:
                response = client.get(f"{url.rstrip('/')}/health")
                if response.status_code == 200 and response.json().get("status") == "ok":
                    print(f"[e2e] {label} healthy: {url}/health")
                    return
                last_error = f"status={response.status_code} body={response.text[:160]}"
            except Exception as exc:  # pragma: no cover - depends on Docker runtime
                last_error = str(exc)
            time.sleep(2)

    raise RuntimeError(f"{label} never became healthy at {url}/health ({last_error or 'no response'})")


def _issue_token(base_url: str, subject: str, *, verify_ssl: bool) -> tuple[str, dict[str, object]]:
    with httpx.Client(base_url=base_url.rstrip("/"), timeout=10.0, follow_redirects=True, verify=verify_ssl) as client:
        response = client.post("/auth/token", json={"subject": subject})
        response.raise_for_status()
        body = response.json()
        return str(body["access_token"]), body


def main() -> int:
    args = _parse_args()
    compose_file = (PROJECT_ROOT / args.compose_file).resolve()
    reports_dir = (PROJECT_ROOT / args.reports_dir).resolve()
    reports_dir.mkdir(parents=True, exist_ok=True)

    if shutil.which("docker") is None:
        print("ERROR: docker no esta disponible en PATH", file=sys.stderr)
        return 2

    compose_cmd = _compose_base(compose_file)

    try:
        if not args.skip_start:
            _run(compose_cmd + ["up", "-d", "--build"])

        _wait_for_health(args.backend_url, verify_ssl=args.verify_ssl, label="backend interno")
        _wait_for_health(args.public_url, verify_ssl=args.verify_ssl, label="superficie publica")

        pytest_env = os.environ.copy()
        pytest_env.update(
            {
                "RUN_E2E_DOCKER": "true",
                "E2E_PUBLIC_URL": args.public_url,
                "E2E_BACKEND_URL": args.backend_url,
                "E2E_VERIFY_SSL": "true" if args.verify_ssl else "false",
            }
        )
        _run(
            [sys.executable, "-m", "pytest", "backend/tests/test_e2e_docker.py", "-q", "--tb=short"],
            env=pytest_env,
        )

        if not args.skip_load:
            token, body = _issue_token(args.backend_url, args.load_subject, verify_ssl=args.verify_ssl)
            if body.get("role") != "admin":
                raise RuntimeError(f"load subject must resolve to admin role, got {body.get('role')!r}")

            locust_env = os.environ.copy()
            locust_env.update(
                {
                    "LOAD_TEST_TOKEN": token,
                    "LOAD_TEST_INCLUDE_METRICS": "true",
                }
            )

            csv_prefix = reports_dir / "locust"
            _run(
                [
                    sys.executable,
                    "-m",
                    "locust",
                    "-f",
                    "scripts/load_test.py",
                    "--headless",
                    "-u",
                    str(args.users),
                    "-r",
                    str(args.spawn_rate),
                    "-t",
                    args.duration,
                    "--host",
                    args.backend_url,
                    "--exit-code-on-error",
                    "1",
                    "--csv",
                    str(csv_prefix),
                ],
                env=locust_env,
            )

            stats_path = csv_prefix.with_name(f"{csv_prefix.name}_stats.csv")
            _run([sys.executable, "scripts/assert_slos.py", str(stats_path), "docs/slo.yaml"])
    finally:
        if not args.skip_stop:
            try:
                _run(compose_cmd + ["down", "-v", "--remove-orphans"])
            except Exception as exc:  # pragma: no cover - cleanup best effort
                print(f"[e2e] cleanup warning: {exc}", file=sys.stderr)

    print(f"[e2e] Reports available in {reports_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())