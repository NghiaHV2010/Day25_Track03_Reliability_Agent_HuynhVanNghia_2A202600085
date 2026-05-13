from __future__ import annotations

import json
from pathlib import Path

from reliability_lab.cache import SharedRedisCache
from reliability_lab.circuit_breaker import CircuitBreaker
from reliability_lab.gateway import ReliabilityGateway
from reliability_lab.providers import FakeLLMProvider


def main() -> None:
    # Intentionally invalid Redis endpoint to demonstrate graceful behavior.
    cache = SharedRedisCache(
        redis_url="redis://localhost:6399/0",
        ttl_seconds=60,
        similarity_threshold=0.8,
        prefix="rl:demo:down:",
    )
    provider = FakeLLMProvider("primary", fail_rate=0.0, base_latency_ms=20, cost_per_1k_tokens=0.01)
    breaker = CircuitBreaker("primary", failure_threshold=3, reset_timeout_seconds=1)
    gateway = ReliabilityGateway([provider], {"primary": breaker}, cache)

    set_error: str | None = None
    get_error: str | None = None
    try:
        cache.set("hello", "world")
    except Exception as exc:  # pragma: no cover - demo safety
        set_error = str(exc)

    try:
        cached, score = cache.get("hello")
    except Exception as exc:  # pragma: no cover - demo safety
        cached, score = None, 0.0
        get_error = str(exc)

    response = gateway.complete("Explain why graceful degradation matters.")
    cache.close()

    report = {
        "redis_reachable": cache.ping(),
        "cache_set_raised": set_error is not None,
        "cache_get_raised": get_error is not None,
        "cache_get_result": {"value": cached, "score": round(score, 4)},
        "gateway_result": {
            "route": response.route,
            "provider": response.provider,
            "cache_hit": response.cache_hit,
            "error": response.error,
        },
        "expectation": "No crash even when Redis is unreachable; gateway still returns provider response.",
    }

    out = Path("reports/demo_redis_graceful_degradation.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2, ensure_ascii=False))
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
