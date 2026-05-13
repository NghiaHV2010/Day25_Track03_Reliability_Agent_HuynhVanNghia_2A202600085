from __future__ import annotations

import json
import time
from pathlib import Path

from reliability_lab.circuit_breaker import CircuitBreaker, CircuitOpenError


def main() -> None:
    breaker = CircuitBreaker(
        name="demo_primary",
        failure_threshold=2,
        reset_timeout_seconds=0.3,
        success_threshold=1,
    )

    events: list[dict[str, object]] = []

    def fail_call() -> str:
        raise RuntimeError("simulated failure")

    def success_call() -> str:
        return "ok"

    for step in ("fail_1", "fail_2"):
        try:
            breaker.call(fail_call)
        except Exception as exc:
            events.append({"step": step, "state": breaker.state.value, "error": str(exc)})

    try:
        breaker.call(success_call)
    except CircuitOpenError as exc:
        events.append({"step": "open_fail_fast", "state": breaker.state.value, "error": str(exc)})

    time.sleep(0.35)
    probe_result = breaker.call(success_call)
    events.append({"step": "half_open_probe", "state": breaker.state.value, "result": probe_result})

    out = Path("reports/demo_circuit_breaker.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        json.dumps(
            {
                "final_state": breaker.state.value,
                "failure_count": breaker.failure_count,
                "success_count": breaker.success_count,
                "transition_log": breaker.transition_log,
                "events": events,
            },
            indent=2,
            ensure_ascii=False,
        )
    )
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
