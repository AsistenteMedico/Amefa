import argparse
import concurrent.futures
import statistics
import time
import urllib.error
import urllib.request


def _request(url: str, timeout: float) -> tuple[float, int]:
    started = time.perf_counter()
    req = urllib.request.Request(url=url, method="GET")
    status = 0
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            status = int(getattr(resp, "status", 200))
            resp.read(64)
    except urllib.error.HTTPError as exc:
        status = int(exc.code)
    except Exception:
        status = 0
    return time.perf_counter() - started, status


def main() -> None:
    parser = argparse.ArgumentParser(description="Simple backend benchmark (GET endpoint).")
    parser.add_argument("--url", default="http://localhost:8000/health", help="Endpoint URL to benchmark")
    parser.add_argument("--requests", type=int, default=200, help="Total number of requests")
    parser.add_argument("--concurrency", type=int, default=20, help="Concurrent workers")
    parser.add_argument("--timeout", type=float, default=3.0, help="Per-request timeout in seconds")
    args = parser.parse_args()

    total_requests = max(1, args.requests)
    workers = max(1, args.concurrency)
    timeout = max(0.1, args.timeout)

    latencies: list[float] = []
    ok = 0
    errors = 0
    started = time.perf_counter()

    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as executor:
        futures = [executor.submit(_request, args.url, timeout) for _ in range(total_requests)]
        for future in concurrent.futures.as_completed(futures):
            latency, status = future.result()
            latencies.append(latency)
            if 200 <= status < 400:
                ok += 1
            else:
                errors += 1

    elapsed = max(1e-9, time.perf_counter() - started)
    latencies_sorted = sorted(latencies)

    def percentile(p: float) -> float:
        if not latencies_sorted:
            return 0.0
        idx = min(len(latencies_sorted) - 1, max(0, int(round((p / 100.0) * (len(latencies_sorted) - 1)))))
        return latencies_sorted[idx]

    print(f"url={args.url}")
    print(f"requests={total_requests} concurrency={workers} elapsed_s={elapsed:.3f}")
    print(f"ok={ok} errors={errors} success_rate={(ok / total_requests) * 100:.2f}%")
    print(f"throughput_rps={total_requests / elapsed:.2f}")
    print(f"latency_avg_ms={statistics.mean(latencies) * 1000:.2f}")
    print(f"latency_p50_ms={percentile(50) * 1000:.2f}")
    print(f"latency_p95_ms={percentile(95) * 1000:.2f}")
    print(f"latency_p99_ms={percentile(99) * 1000:.2f}")


if __name__ == "__main__":
    main()
