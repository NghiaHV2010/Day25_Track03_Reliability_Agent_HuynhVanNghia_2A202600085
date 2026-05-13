from __future__ import annotations

import copy
import json
from pathlib import Path

from reliability_lab.chaos import load_queries, run_scenario
from reliability_lab.config import ScenarioConfig, load_config


def main() -> None:
    config = load_config("configs/default.yaml")
    queries = load_queries()
    scenario = ScenarioConfig(
        name="concurrency_demo_healthy",
        description="Compare sequential and concurrent load under healthy providers",
        provider_overrides={"primary": 0.0, "backup": 0.0},
    )

    sequential = copy.deepcopy(config)
    sequential.load_test.requests = 120
    sequential.load_test.concurrency = 1
    sequential_result = run_scenario(sequential, queries, scenario).to_report_dict()

    concurrent = copy.deepcopy(config)
    concurrent.load_test.requests = 120
    concurrent.load_test.concurrency = 10
    concurrent_result = run_scenario(concurrent, queries, scenario).to_report_dict()

    report = {
        "scenario": scenario.name,
        "sequential": sequential_result,
        "concurrent": concurrent_result,
        "delta": {
            "availability": round(concurrent_result["availability"] - sequential_result["availability"], 4),
            "latency_p95_ms": round(concurrent_result["latency_p95_ms"] - sequential_result["latency_p95_ms"], 2),
            "cache_hit_rate": round(concurrent_result["cache_hit_rate"] - sequential_result["cache_hit_rate"], 4),
        },
    }

    out = Path("reports/demo_concurrency.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2, ensure_ascii=False))
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
