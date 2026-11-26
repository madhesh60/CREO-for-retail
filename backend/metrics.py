"""
metrics.py - Lightweight in-process observability.

Thread-safe counters and timings for the generation pipeline, exposed by
`GET /metrics` as JSON (default) or Prometheus text format (`?format=prometheus`).
No external dependency: a single-process app does not need a metrics server,
and the Prometheus output lets a real scraper pick it up unchanged later.
"""

from __future__ import annotations

import threading
import time
from collections import Counter, deque

_lock = threading.Lock()
_started_at = time.time()

_counters: Counter = Counter()
_error_codes: Counter = Counter()
_latencies_ms: deque = deque(maxlen=500)
_formats_exported: Counter = Counter()


def record_generation(validation: dict, latency_ms: int | None = None) -> None:
    """Record one pipeline run (success or compliance failure)."""
    with _lock:
        _counters["generations_total"] += 1
        if validation.get("valid"):
            _counters["generations_compliant"] += 1
        else:
            _counters["generations_blocked"] += 1
        for fmt in validation.get("exported_formats", []) or []:
            _formats_exported[fmt] += 1
        for err in validation.get("errors", []) or []:
            if err.startswith("[") and "]" in err:
                _error_codes[err[1 : err.index("]")]] += 1
        for fmt_res in (validation.get("format_compliance") or {}).values():
            for err in fmt_res.get("errors", []):
                if err.startswith("[") and "]" in err:
                    _error_codes[err[1 : err.index("]")]] += 1
        ms = latency_ms if latency_ms is not None else validation.get("generation_ms")
        if ms is not None:
            _latencies_ms.append(int(ms))


def increment(name: str, value: int = 1) -> None:
    with _lock:
        _counters[name] += value


def snapshot() -> dict:
    with _lock:
        lat = sorted(_latencies_ms)
        total = _counters["generations_total"]
        compliant = _counters["generations_compliant"]

        def pct(p: float) -> int | None:
            if not lat:
                return None
            return lat[min(len(lat) - 1, int(len(lat) * p))]

        return {
            "uptime_seconds": int(time.time() - _started_at),
            "counters": dict(_counters),
            "compliance_pass_rate": round(compliant / total, 3) if total else None,
            "latency_ms": {
                "p50": pct(0.50),
                "p90": pct(0.90),
                "p99": pct(0.99),
                "samples": len(lat),
            },
            "formats_exported": dict(_formats_exported),
            "top_error_codes": _error_codes.most_common(10),
        }


def prometheus_text() -> str:
    snap = snapshot()
    lines = [
        "# HELP creo_uptime_seconds Process uptime.",
        "# TYPE creo_uptime_seconds gauge",
        f"creo_uptime_seconds {snap['uptime_seconds']}",
    ]
    for name, value in snap["counters"].items():
        lines += [f"# TYPE creo_{name} counter", f"creo_{name} {value}"]
    for fmt, value in snap["formats_exported"].items():
        lines.append(f'creo_formats_exported_total{{format="{fmt}"}} {value}')
    for code, value in snap["top_error_codes"]:
        lines.append(f'creo_compliance_errors_total{{code="{code}"}} {value}')
    for key in ("p50", "p90", "p99"):
        val = snap["latency_ms"][key]
        if val is not None:
            lines.append(f'creo_generation_latency_ms{{quantile="{key}"}} {val}')
    return "\n".join(lines) + "\n"
