from __future__ import annotations

import json
import time
from pathlib import Path

from reliability_lab.cache import ResponseCache


def main() -> None:
    cache = ResponseCache(ttl_seconds=1, similarity_threshold=0.6)
    cache.set("Summarize refund policy for 2024 deadline", "Policy 2024")
    cache.set("Explain admission FAQ in 5 bullets", "FAQ summary")
    cache.set("Give me account balance for user 123", "should not be cached")

    probes: list[dict[str, object]] = []

    for query in (
        "Summarize refund policy for 2024 deadline",
        "Summarize refund policy for 2026 deadline",
        "Give me account balance for user 123",
    ):
        value, score = cache.get(query)
        probes.append(
            {
                "query": query,
                "cache_hit": value is not None,
                "score": round(score, 4),
                "value": value,
            }
        )

    time.sleep(1.2)
    expired_value, expired_score = cache.get("Explain admission FAQ in 5 bullets")
    probes.append(
        {
            "query": "Explain admission FAQ in 5 bullets (post-ttl)",
            "cache_hit": expired_value is not None,
            "score": round(expired_score, 4),
            "value": expired_value,
        }
    )

    out = Path("reports/demo_cache_behavior.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        json.dumps(
            {
                "ttl_seconds": cache.ttl_seconds,
                "similarity_threshold": cache.similarity_threshold,
                "probe_results": probes,
                "cache_hit_log": cache.hit_log,
                "blocked_false_hits": cache.false_hit_log,
            },
            indent=2,
            ensure_ascii=False,
        )
    )
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
