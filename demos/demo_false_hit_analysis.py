from __future__ import annotations

import json
from pathlib import Path

from reliability_lab.cache import ResponseCache


def main() -> None:
    cache = ResponseCache(ttl_seconds=300, similarity_threshold=0.6)
    cache.set("Summarize refund policy for 2024 deadline", "Policy version 2024")
    cache.set("Explain refund policy exceptions for late submission", "Late submission exceptions")

    probe_queries = [
        "Summarize refund policy for 2024 deadline",
        "Summarize refund policy for 2026 deadline",
        "Explain refund policy exceptions for late submission",
        "Give me account balance for user 123",
    ]

    probe_results: list[dict[str, object]] = []
    for query in probe_queries:
        cached, score = cache.get(query)
        probe_results.append(
            {
                "query": query,
                "cache_returned": cached is not None,
                "score": round(score, 4),
                "response_preview": cached[:80] if cached else None,
            }
        )

    report = {
        "probe_results": probe_results,
        "cache_hit_log": cache.hit_log,
        "blocked_false_hits": cache.false_hit_log,
        "summary": {
            "total_hits": len(cache.hit_log),
            "blocked_false_hits": len(cache.false_hit_log),
        },
    }

    out = Path("reports/demo_false_hit_analysis.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2, ensure_ascii=False))
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
