import os
import shutil
import stat
import subprocess
from pathlib import Path

import pytest


def _write_executable(path: Path, content: str) -> None:
    with path.open("w", encoding="utf-8", newline="\n") as f:
        f.write(content)
    path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


def _bash_executable() -> str:
    candidates = [
        Path(r"C:\Program Files\Git\bin\bash.exe"),
        Path(r"C:\Program Files (x86)\Git\bin\bash.exe"),
    ]
    for candidate in candidates:
        if candidate.exists():
            return str(candidate)
    discovered = shutil.which("bash")
    if discovered:
        return discovered
    raise RuntimeError("bash no disponible")


def _prepare_fake_project(tmp_path: Path) -> tuple[Path, dict[str, str], Path]:
    project_root = tmp_path / "project"
    scripts_dir = project_root / "scripts"
    scripts_dir.mkdir(parents=True)

    source_script = Path(__file__).resolve().parents[2] / "scripts" / "startup_check.sh"
    target_script = scripts_dir / "startup_check.sh"
    script_text = source_script.read_text(encoding="utf-8").replace("\r\n", "\n").replace("\r", "")
    with target_script.open("w", encoding="utf-8", newline="\n") as f:
        f.write(script_text)
    target_script.chmod(target_script.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)

    fake_bin = tmp_path / "bin"
    fake_bin.mkdir(parents=True)

    _write_executable(
        fake_bin / "git",
        "#!/usr/bin/env bash\n"
        "echo 'git version 2.0.0'\n"
        "exit 0\n",
    )

    _write_executable(
        fake_bin / "docker",
        "#!/usr/bin/env bash\n"
        "if [[ \"${1:-}\" == \"--version\" ]]; then\n"
        "  echo 'Docker version 28.0.0'\n"
        "  exit 0\n"
        "fi\n"
        "if [[ \"${1:-}\" == \"compose\" && \"${2:-}\" == \"version\" ]]; then\n"
        "  echo 'Docker Compose version v2'\n"
        "  exit 0\n"
        "fi\n"
        "exit 0\n",
    )

    _write_executable(
        fake_bin / "df",
        "#!/usr/bin/env bash\n"
        "echo 'Filesystem 1024-blocks Used Available Capacity Mounted on'\n"
        "echo '/dev/fake 20971520 1 20971519 1% /'\n"
        "exit 0\n",
    )

    curl_path = fake_bin / "curl"
    _write_executable(
        curl_path,
        "#!/usr/bin/env bash\n"
        "args=\"$*\"\n"
        "if [[ \"$args\" == *'github.com'* ]]; then\n"
        "  exit 0\n"
        "fi\n"
        "if [[ \"$args\" == *'/health'* ]]; then\n"
        "  printf '%s' \"${CURL_HEALTH_CODE:-200}\"\n"
        "  exit 0\n"
        "fi\n"
        "exit 0\n",
    )

    env = os.environ.copy()
    original_path = env.get("PATH", "")
    env["PATH"] = str(fake_bin) if not original_path else f"{fake_bin}{os.pathsep}{original_path}"
    return project_root, env, curl_path


def _run_startup_check(project_root: Path, env: dict[str, str], *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [_bash_executable(), "--noprofile", "--norc", "scripts/startup_check.sh", *args],
        cwd=project_root,
        env=env,
        capture_output=True,
        text=True,
    )


def _write_valid_env(project_root: Path) -> None:
    (project_root / ".env").write_text(
        "\n".join(
            [
                "APP_ENV=production",
                "JWT_SECRET=secret-real-123",
                "JWT_PREVIOUS_SECRET=secret-prev-123",
                "CORS_ALLOWED_ORIGINS=https://localhost",
                "OTEL_ENABLED=false",
                "AI_LLM_ENABLED=false",
                "AI_TTS_ENABLED=false",
                "AI_PRELOAD_MODELS=false",
            ]
        ),
        encoding="utf-8",
    )


@pytest.mark.skipif(shutil.which("bash") is None, reason="bash no disponible")
def test_startup_check_fails_when_env_missing(tmp_path: Path) -> None:
    project_root, env, _curl_path = _prepare_fake_project(tmp_path)
    env["STARTUP_CHECK_CURL_CMD"] = str(tmp_path / "missing-curl")

    result = _run_startup_check(project_root, env)

    assert result.returncode == 1
    assert ".env no existe" in result.stdout


@pytest.mark.skipif(shutil.which("bash") is None, reason="bash no disponible")
def test_startup_check_fails_with_default_secrets(tmp_path: Path) -> None:
    project_root, env, _curl_path = _prepare_fake_project(tmp_path)
    env["STARTUP_CHECK_CURL_CMD"] = str(_curl_path)
    (project_root / ".env").write_text(
        "\n".join(
            [
                "APP_ENV=production",
                "JWT_SECRET=CHANGE_ME_SECRET",
                "JWT_PREVIOUS_SECRET=CHANGE_ME_PREVIOUS_SECRET",
                "CORS_ALLOWED_ORIGINS=https://localhost",
                "OTEL_ENABLED=false",
                "AI_LLM_ENABLED=false",
                "AI_TTS_ENABLED=false",
                "AI_PRELOAD_MODELS=false",
            ]
        ),
        encoding="utf-8",
    )

    result = _run_startup_check(project_root, env)

    assert result.returncode == 1
    assert "JWT_SECRET vacio o en valor por defecto inseguro" in result.stdout


@pytest.mark.skipif(shutil.which("bash") is None, reason="bash no disponible")
def test_startup_check_health_timeout(tmp_path: Path) -> None:
    project_root, env, _curl_path = _prepare_fake_project(tmp_path)
    env["STARTUP_CHECK_CURL_CMD"] = str(_curl_path)
    _write_valid_env(project_root)
    env["CURL_HEALTH_CODE"] = "503"
    env["HEALTH_MAX_WAIT_SECONDS"] = "1"
    env["HEALTH_RETRY_SECONDS"] = "1"

    result = _run_startup_check(project_root, env, "--health-backend")

    assert result.returncode == 1
    assert "no quedo healthy" in result.stdout


@pytest.mark.skipif(shutil.which("bash") is None, reason="bash no disponible")
def test_startup_check_health_mode_without_curl_does_not_crash(tmp_path: Path) -> None:
    project_root, env, _curl_path = _prepare_fake_project(tmp_path)
    _write_valid_env(project_root)
    env["STARTUP_CHECK_CURL_CMD"] = str(tmp_path / "missing-curl")

    result = _run_startup_check(project_root, env, "--health-backend")

    assert result.returncode == 0
    assert "curl no disponible" in result.stdout


@pytest.mark.skipif(shutil.which("bash") is None, reason="bash no disponible")
def test_startup_check_uses_check_health_env_flag(tmp_path: Path) -> None:
    project_root, env, _curl_path = _prepare_fake_project(tmp_path)
    _write_valid_env(project_root)
    env["CHECK_HEALTH"] = "true"
    env["CURL_HEALTH_CODE"] = "200"
    env["STARTUP_CHECK_CURL_CMD"] = str(_curl_path)

    result = _run_startup_check(project_root, env)

    assert result.returncode == 0
    assert "Modo healthcheck: backend" in result.stdout