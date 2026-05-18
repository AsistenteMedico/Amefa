"""assert_slos.py — Verifica que los resultados de Locust cumplan los SLOs.

Uso:
    python scripts/assert_slos.py <locust_stats.csv> <slo_yaml>

Ejemplo:
    python scripts/assert_slos.py reports/locust_stats.csv docs/slo.yaml

Salida:
    Imprime un resumen de PASS/FAIL por endpoint.
    Retorna código de salida 1 si algún SLO se viola.
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path


def _load_yaml(path: Path) -> dict:
    try:
        import yaml  # type: ignore[import-untyped]
    except ImportError:
        print("ERROR: pyyaml no instalado. Ejecuta: pip install pyyaml")
        sys.exit(2)
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def _load_locust_stats(path: Path) -> dict[str, dict]:
    """Lee el CSV de estadísticas de Locust y devuelve dict keyed por Name."""
    rows: dict[str, dict] = {}
    with open(path, encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            name = row.get("Name", "").strip()
            if name and name != "Aggregated":
                rows[name] = row
    return rows


def _p99(row: dict) -> float:
    """Extrae el p99 en ms del row de Locust."""
    # Locust CSV usa "99%" como cabecera del percentil 99
    val = row.get("99%", row.get("99th Percentile", "0"))
    try:
        return float(val)
    except (ValueError, TypeError):
        return 0.0


def _error_rate(row: dict) -> float:
    total = int(row.get("Request Count", 0) or 0)
    failures = int(row.get("Failure Count", 0) or 0)
    if total == 0:
        return 0.0
    return failures / total


def main() -> int:
    if len(sys.argv) < 3:
        print(f"Uso: {sys.argv[0]} <locust_stats.csv> <slo.yaml>")
        return 2

    stats_path = Path(sys.argv[1])
    slo_path = Path(sys.argv[2])

    if not stats_path.exists():
        print(f"ERROR: archivo de estadísticas no encontrado: {stats_path}")
        return 2
    if not slo_path.exists():
        print(f"ERROR: archivo SLO no encontrado: {slo_path}")
        return 2

    slo = _load_yaml(slo_path)
    stats = _load_locust_stats(stats_path)

    endpoints = slo.get("services", {}).get("backend", {}).get("endpoints", [])
    violations: list[str] = []

    print(f"\n{'Endpoint':<35} {'p99 (ms)':>10}  {'p99 SLO':>10}  {'Error%':>8}  {'Err SLO':>8}  {'Status':>6}")
    print("-" * 85)

    for ep in endpoints:
        path = ep.get("path", "")
        slo_p99 = float(ep.get("p99_latency_ms", 9999999))
        slo_err = float(ep.get("error_rate_max", 1.0))

        # Locust muestra el path del método POST/GET como "POST /path" o "/path"
        row = stats.get(path) or stats.get(f"POST {path}") or stats.get(f"GET {path}")

        if row is None:
            print(f"  {path:<33} {'N/A':>10}  {slo_p99:>10.0f}  {'N/A':>8}  {slo_err*100:>7.2f}%  {'SKIP':>6}")
            continue

        actual_p99 = _p99(row)
        actual_err = _error_rate(row)
        p99_ok = actual_p99 <= slo_p99
        err_ok = actual_err <= slo_err
        status = "PASS" if (p99_ok and err_ok) else "FAIL"

        print(
            f"  {path:<33} {actual_p99:>10.0f}  {slo_p99:>10.0f}"
            f"  {actual_err*100:>7.2f}%  {slo_err*100:>7.2f}%  {status:>6}"
        )

        if not p99_ok:
            violations.append(f"{path}: p99={actual_p99:.0f}ms > SLO={slo_p99:.0f}ms")
        if not err_ok:
            violations.append(f"{path}: error_rate={actual_err*100:.2f}% > SLO={slo_err*100:.2f}%")

    print()
    if violations:
        print(f"VIOLACIONES SLO ({len(violations)}):")
        for v in violations:
            print(f"  ✗ {v}")
        return 1

    print("Todos los SLOs cumplidos.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
