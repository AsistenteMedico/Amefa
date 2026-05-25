#!/usr/bin/env python3
"""Manage a local ngrok tunnel and sync STAGING_PUBLIC_URL to GitHub Actions."""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any


DEFAULT_STATE_FILE = Path(tempfile.gettempdir()) / "ameba_staging_tunnel_state.json"
DEFAULT_LOG_FILE = Path(tempfile.gettempdir()) / "ameba_staging_tunnel.log"
DEFAULT_API_PORT = 4040
GITHUB_API = "https://api.github.com"
GITHUB_API_VERSION = "2022-11-28"


@dataclass
class TunnelState:
    pid: int
    public_url: str
    api_url: str
    upstream_url: str
    repo: str
    scope: str
    environment_name: str
    variable_name: str
    log_file: str
    started_at: int


class ToolError(RuntimeError):
    pass


def _emit(summary: dict[str, Any], *, output_json: bool) -> None:
    if output_json:
        print(json.dumps(summary, ensure_ascii=True, separators=(",", ":")))
        return

    for key, value in summary.items():
        print(f"[staging_tunnel] {key}: {value}")


def _http_request(
    url: str,
    *,
    method: str = "GET",
    payload: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
    timeout: float = 10.0,
) -> tuple[int, bytes]:
    request = urllib.request.Request(url, method=method)
    for key, value in (headers or {}).items():
        request.add_header(key, value)

    data = None
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        request.add_header("Content-Type", "application/json")

    try:
        with urllib.request.urlopen(request, data=data, timeout=timeout) as response:
            return response.status, response.read()
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read()


def _load_json(payload: bytes) -> dict[str, Any]:
    try:
        return json.loads(payload.decode("utf-8"))
    except json.JSONDecodeError as exc:
        raise ToolError(f"Invalid JSON response: {exc}") from exc


def _state_path(raw: str) -> Path:
    path = Path(raw).expanduser()
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def _load_state(path: Path) -> TunnelState | None:
    if not path.exists():
        return None
    return TunnelState(**json.loads(path.read_text(encoding="utf-8")))


def _save_state(path: Path, state: TunnelState) -> None:
    path.write_text(json.dumps(asdict(state), ensure_ascii=True, indent=2), encoding="utf-8")


def _delete_state(path: Path) -> None:
    if path.exists():
        path.unlink()


def _tail_text(path: Path, max_chars: int = 4000) -> str:
    if not path.exists():
        return ""
    text = path.read_text(encoding="utf-8", errors="replace")
    if len(text) <= max_chars:
        return text
    return text[-max_chars:]


def _is_process_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    if os.name == "nt":
        result = subprocess.run(
            ["tasklist", "/FI", f"PID eq {pid}"],
            capture_output=True,
            text=True,
            check=False,
        )
        return str(pid) in result.stdout

    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def _terminate_process(pid: int) -> None:
    if not _is_process_alive(pid):
        return
    if os.name == "nt":
        subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], check=False, capture_output=True)
        return
    os.kill(pid, signal.SIGTERM)


def _find_ngrok(path_hint: str) -> str:
    if path_hint:
        expanded = str(Path(path_hint).expanduser())
        if Path(expanded).exists():
            return expanded
    detected = shutil.which("ngrok")
    if detected:
        return detected
    raise ToolError(
        "ngrok no esta instalado o no esta en PATH. Instala ngrok y vuelve a intentarlo. "
        "Tambien puedes indicar la ruta con --ngrok-path."
    )


def _configure_ngrok_auth(ngrok_path: str, authtoken: str) -> None:
    if not authtoken:
        return
    result = subprocess.run(
        [ngrok_path, "config", "add-authtoken", authtoken],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        raise ToolError(f"No se pudo configurar NGROK_AUTHTOKEN: {result.stderr.strip() or result.stdout.strip()}")


def _get_github_token(explicit_token: str) -> str:
    if explicit_token:
        return explicit_token.strip()

    for name in ("GITHUB_TOKEN", "GH_TOKEN"):
        value = os.getenv(name, "").strip()
        if value:
            return value

    gh_path = shutil.which("gh")
    if not gh_path:
        return ""

    result = subprocess.run([gh_path, "auth", "token"], capture_output=True, text=True, check=False)
    if result.returncode == 0 and result.stdout.strip():
        return result.stdout.strip()
    return ""


def _get_origin_repo(explicit_repo: str) -> str:
    if explicit_repo:
        return _normalize_repo(explicit_repo)

    result = subprocess.run(
        ["git", "config", "--get", "remote.origin.url"],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0 or not result.stdout.strip():
        raise ToolError("No se pudo inferir owner/repo desde git. Usa --repo OWNER/REPO.")

    return _normalize_repo(result.stdout.strip())


def _normalize_repo(value: str) -> str:
    raw = value.strip()
    patterns = [
        r"^https://github\.com/(?P<owner>[^/]+)/(?P<repo>[^/]+?)(?:\.git)?$",
        r"^git@github\.com:(?P<owner>[^/]+)/(?P<repo>[^/]+?)(?:\.git)?$",
        r"^ssh://git@github\.com/(?P<owner>[^/]+)/(?P<repo>[^/]+?)(?:\.git)?$",
        r"^(?P<owner>[^/]+)/(?P<repo>[^/]+)$",
    ]
    for pattern in patterns:
        match = re.match(pattern, raw)
        if match:
            return f"{match.group('owner')}/{match.group('repo')}"
    raise ToolError(f"Formato de repo no soportado: {value}")


def _github_headers(token: str) -> dict[str, str]:
    return {
        "Accept": "application/vnd.github+json",
        "Authorization": f"Bearer {token}",
        "X-GitHub-Api-Version": GITHUB_API_VERSION,
    }


def _github_variable_urls(repo: str, scope: str, environment_name: str, variable_name: str) -> tuple[str, str]:
    owner, repo_name = repo.split("/", maxsplit=1)
    if scope == "repository":
        base = f"{GITHUB_API}/repos/{owner}/{repo_name}/actions/variables"
        return base, f"{base}/{variable_name}"

    encoded_env = urllib.parse.quote(environment_name, safe="")
    base = f"{GITHUB_API}/repos/{owner}/{repo_name}/environments/{encoded_env}/variables"
    return base, f"{base}/{variable_name}"


def _github_environment_url(repo: str, environment_name: str) -> str:
    owner, repo_name = repo.split("/", maxsplit=1)
    encoded_env = urllib.parse.quote(environment_name, safe="")
    return f"{GITHUB_API}/repos/{owner}/{repo_name}/environments/{encoded_env}"


def _ensure_github_environment(repo: str, environment_name: str, token: str) -> str:
    url = _github_environment_url(repo, environment_name)
    headers = _github_headers(token)
    status, payload = _http_request(url, headers=headers)
    if status == 200:
        return "exists"
    if status != 404:
        raise ToolError(
            f"No se pudo consultar el environment {environment_name} en GitHub: "
            f"status={status} body={payload.decode('utf-8', errors='replace')}"
        )

    create_status, create_payload = _http_request(url, method="PUT", payload={}, headers=headers)
    if create_status not in (200, 201):
        raise ToolError(
            f"No se pudo crear el environment {environment_name} en GitHub: "
            f"status={create_status} body={create_payload.decode('utf-8', errors='replace')}"
        )
    return "created"


def _sync_github_variable(
    repo: str,
    scope: str,
    environment_name: str,
    variable_name: str,
    value: str,
    token: str,
) -> str:
    base_url, item_url = _github_variable_urls(repo, scope, environment_name, variable_name)
    headers = _github_headers(token)
    status, payload = _http_request(item_url, headers=headers)

    if status == 200:
        update_status, update_payload = _http_request(
            item_url,
            method="PATCH",
            payload={"name": variable_name, "value": value},
            headers=headers,
        )
        if update_status != 204:
            raise ToolError(
                f"No se pudo actualizar {variable_name} en GitHub: "
                f"status={update_status} body={update_payload.decode('utf-8', errors='replace')}"
            )
        return "updated"

    if status == 404:
        create_status, create_payload = _http_request(
            base_url,
            method="POST",
            payload={"name": variable_name, "value": value},
            headers=headers,
        )
        if create_status == 404 and scope == "environment":
            _ensure_github_environment(repo, environment_name, token)
            create_status, create_payload = _http_request(
                base_url,
                method="POST",
                payload={"name": variable_name, "value": value},
                headers=headers,
            )
        if create_status != 201:
            raise ToolError(
                f"No se pudo crear {variable_name} en GitHub: "
                f"status={create_status} body={create_payload.decode('utf-8', errors='replace')}"
            )
        return "created"

    raise ToolError(
        f"No se pudo consultar {variable_name} en GitHub: "
        f"status={status} body={payload.decode('utf-8', errors='replace')}"
    )


def _delete_github_variable(repo: str, scope: str, environment_name: str, variable_name: str, token: str) -> str:
    _, item_url = _github_variable_urls(repo, scope, environment_name, variable_name)
    headers = _github_headers(token)
    status, payload = _http_request(item_url, method="DELETE", headers=headers)
    if status == 204:
        return "deleted"
    if status == 404:
        return "not_found"
    raise ToolError(
        f"No se pudo eliminar {variable_name} en GitHub: "
        f"status={status} body={payload.decode('utf-8', errors='replace')}"
    )


def _tunnel_api_url(api_port: int) -> str:
    return f"http://127.0.0.1:{api_port}/api/tunnels"


def _get_public_url(api_url: str) -> str:
    status, payload = _http_request(api_url, timeout=3.0)
    if status != 200:
        raise ToolError(f"ngrok API local devolvio status={status}")
    body = _load_json(payload)
    tunnels = body.get("tunnels", [])
    if not tunnels:
        raise ToolError("ngrok todavia no expone ningun tunnel")

    https_tunnels = [item.get("public_url", "") for item in tunnels if str(item.get("public_url", "")).startswith("https://")]
    if https_tunnels:
        return https_tunnels[0]

    public_url = str(tunnels[0].get("public_url", "")).strip()
    if public_url:
        return public_url
    raise ToolError("ngrok no devolvio public_url util")


def _wait_for_public_url(api_url: str, timeout_seconds: float) -> str:
    deadline = time.time() + timeout_seconds
    last_error = ""
    while time.time() < deadline:
        try:
            return _get_public_url(api_url)
        except (ToolError, urllib.error.URLError) as exc:
            last_error = str(exc)
            time.sleep(1)
    raise ToolError(f"No se pudo obtener la URL publica de ngrok: {last_error or 'timeout'}")


def _start_ngrok(
    ngrok_path: str,
    upstream_url: str,
    api_port: int,
    host_header: str,
    log_file: Path,
) -> int:
    if api_port != DEFAULT_API_PORT:
        raise ToolError(
            f"La version instalada de ngrok no permite configurar --api-port={api_port} desde CLI. "
            f"Usa el puerto por defecto {DEFAULT_API_PORT}."
        )

    command = [
        ngrok_path,
        "http",
        upstream_url,
        "--log",
        "stdout",
        "--log-format",
        "json",
    ]
    if host_header:
        command.extend(["--host-header", host_header])

    creationflags = 0
    kwargs: dict[str, Any] = {
        "stdin": subprocess.DEVNULL,
        "stderr": subprocess.STDOUT,
        "close_fds": True,
    }
    if os.name == "nt":
        creationflags = getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
        kwargs["creationflags"] = creationflags
    else:
        kwargs["start_new_session"] = True

    with log_file.open("ab") as log_stream:
        process = subprocess.Popen(command, stdout=log_stream, **kwargs)
    return int(process.pid)


def _status_summary(state: TunnelState | None) -> dict[str, Any]:
    if state is None:
        return {"running": False, "message": "No hay tunnel gestionado por la herramienta."}

    alive = _is_process_alive(state.pid)
    public_url = state.public_url
    if alive:
        try:
            public_url = _get_public_url(state.api_url)
        except ToolError:
            pass

    return {
        "running": alive,
        "pid": state.pid,
        "public_url": public_url,
        "upstream_url": state.upstream_url,
        "repo": state.repo,
        "scope": state.scope,
        "environment_name": state.environment_name,
        "variable_name": state.variable_name,
        "log_file": state.log_file,
    }


def _command_start(args: argparse.Namespace) -> int:
    state_path = _state_path(args.state_file)
    current_state = _load_state(state_path)

    if current_state and _is_process_alive(current_state.pid) and not args.restart:
        summary = _status_summary(current_state)
        summary["message"] = "Reutilizando tunnel existente"
        if not args.no_update_github:
            token = _get_github_token(args.github_token)
            if not token:
                raise ToolError(
                    "No se encontro GITHUB_TOKEN/GH_TOKEN ni autenticacion de gh. "
                    "Usa --no-update-github si solo quieres imprimir la URL."
                )
            sync_result = _sync_github_variable(
                current_state.repo,
                current_state.scope,
                current_state.environment_name,
                current_state.variable_name,
                str(summary["public_url"]),
                token,
            )
            summary["github_variable"] = sync_result
        _emit(summary, output_json=args.output_json)
        return 0

    if current_state and _is_process_alive(current_state.pid) and args.restart:
        _terminate_process(current_state.pid)
        time.sleep(1)

    ngrok_path = _find_ngrok(args.ngrok_path)
    authtoken = args.ngrok_authtoken or os.getenv("NGROK_AUTHTOKEN", "").strip()
    _configure_ngrok_auth(ngrok_path, authtoken)

    log_file = Path(args.log_file).expanduser()
    log_file.parent.mkdir(parents=True, exist_ok=True)
    pid = _start_ngrok(ngrok_path, args.upstream_url, args.api_port, args.host_header, log_file)
    api_url = _tunnel_api_url(args.api_port)

    try:
        public_url = _wait_for_public_url(api_url, args.wait_seconds)
    except ToolError as exc:
        _terminate_process(pid)
        log_tail = _tail_text(log_file)
        if "ERR_NGROK_4018" in log_tail or "authtoken" in log_tail.lower():
            raise ToolError(
                "ngrok requiere una cuenta verificada y NGROK_AUTHTOKEN. "
                "Configuralo en el terminal actual y vuelve a ejecutar start."
            ) from exc
        raise

    repo = _get_origin_repo(args.repo)
    state = TunnelState(
        pid=pid,
        public_url=public_url,
        api_url=api_url,
        upstream_url=args.upstream_url,
        repo=repo,
        scope=args.scope,
        environment_name=args.environment_name,
        variable_name=args.variable_name,
        log_file=str(log_file),
        started_at=int(time.time()),
    )
    _save_state(state_path, state)

    summary = _status_summary(state)
    summary["message"] = "Tunnel listo"

    if not args.no_update_github:
        token = _get_github_token(args.github_token)
        if not token:
            raise ToolError(
                "No se encontro GITHUB_TOKEN/GH_TOKEN ni autenticacion de gh. "
                "Usa --no-update-github si solo quieres imprimir la URL."
            )
        summary["github_variable"] = _sync_github_variable(
            repo,
            args.scope,
            args.environment_name,
            args.variable_name,
            public_url,
            token,
        )

    _emit(summary, output_json=args.output_json)
    return 0


def _command_status(args: argparse.Namespace) -> int:
    state = _load_state(_state_path(args.state_file))
    summary = _status_summary(state)
    _emit(summary, output_json=args.output_json)
    return 0 if summary.get("running") else 1


def _command_stop(args: argparse.Namespace) -> int:
    state_path = _state_path(args.state_file)
    state = _load_state(state_path)
    if state is None:
        _emit({"running": False, "message": "No habia tunnel para detener."}, output_json=args.output_json)
        return 0

    if _is_process_alive(state.pid):
        _terminate_process(state.pid)
        time.sleep(1)

    summary = {
        "running": False,
        "pid": state.pid,
        "public_url": state.public_url,
        "message": "Tunnel detenido",
    }

    if not args.keep_github_variable:
        token = _get_github_token(args.github_token)
        if token:
            summary["github_variable"] = _delete_github_variable(
                state.repo,
                state.scope,
                state.environment_name,
                state.variable_name,
                token,
            )
        else:
            summary["github_variable"] = "skipped_no_token"

    _delete_state(state_path)
    _emit(summary, output_json=args.output_json)
    return 0


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Create/manage a local ngrok tunnel for staging smoke tests")
    subparsers = parser.add_subparsers(dest="command")

    start_parser = subparsers.add_parser("start", help="Start a local ngrok tunnel and sync STAGING_PUBLIC_URL")
    start_parser.add_argument("--repo", default="", help="GitHub repo in OWNER/REPO format. Defaults to origin remote.")
    start_parser.add_argument("--scope", choices=("environment", "repository"), default="environment")
    start_parser.add_argument("--environment-name", default="staging")
    start_parser.add_argument("--variable-name", default="STAGING_PUBLIC_URL")
    start_parser.add_argument("--github-token", default="")
    start_parser.add_argument("--no-update-github", action="store_true")
    start_parser.add_argument("--upstream-url", default="https://127.0.0.1:443")
    start_parser.add_argument("--ngrok-path", default="")
    start_parser.add_argument("--ngrok-authtoken", default="")
    start_parser.add_argument("--api-port", type=int, default=DEFAULT_API_PORT)
    start_parser.add_argument("--host-header", default="rewrite")
    start_parser.add_argument("--wait-seconds", type=float, default=20.0)
    start_parser.add_argument("--state-file", default=str(DEFAULT_STATE_FILE))
    start_parser.add_argument("--log-file", default=str(DEFAULT_LOG_FILE))
    start_parser.add_argument("--restart", action="store_true")
    start_parser.add_argument("--output-json", action="store_true")

    status_parser = subparsers.add_parser("status", help="Show current tunnel status")
    status_parser.add_argument("--state-file", default=str(DEFAULT_STATE_FILE))
    status_parser.add_argument("--output-json", action="store_true")

    stop_parser = subparsers.add_parser("stop", help="Stop the tunnel and optionally clear the GitHub variable")
    stop_parser.add_argument("--state-file", default=str(DEFAULT_STATE_FILE))
    stop_parser.add_argument("--github-token", default="")
    stop_parser.add_argument("--keep-github-variable", action="store_true")
    stop_parser.add_argument("--output-json", action="store_true")

    return parser


def _parse_args(argv: list[str]) -> argparse.Namespace:
    normalized = list(argv)
    if not normalized or normalized[0].startswith("-"):
        normalized = ["start", *normalized]
    parser = _build_parser()
    return parser.parse_args(normalized)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(list(argv or sys.argv[1:]))
    try:
        if args.command == "start":
            return _command_start(args)
        if args.command == "status":
            return _command_status(args)
        if args.command == "stop":
            return _command_stop(args)
        raise ToolError(f"Unsupported command: {args.command}")
    except ToolError as exc:
        print(f"[staging_tunnel] ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())