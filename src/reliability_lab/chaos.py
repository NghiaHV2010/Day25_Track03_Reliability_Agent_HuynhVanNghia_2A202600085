from __future__ import annotations

import copy
import json
import random
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from reliability_lab.cache import ResponseCache, SharedRedisCache
from reliability_lab.circuit_breaker import CircuitBreaker
from reliability_lab.config import LabConfig, ScenarioConfig
from reliability_lab.gateway import GatewayResponse, ReliabilityGateway
from reliability_lab.metrics import RunMetrics
from reliability_lab.providers import FakeLLMProvider


def load_queries(path: str | Path = "data/sample_queries.jsonl") -> list[str]:
    queries: list[str] = []
    for line in Path(path).read_text().splitlines():
        if not line.strip():
            continue
        queries.append(json.loads(line)["query"])
    return queries


def build_gateway(config: LabConfig, provider_overrides: dict[str, float] | None = None) -> ReliabilityGateway:
    providers = []
    for p in config.providers:
        fail_rate = provider_overrides.get(p.name, p.fail_rate) if provider_overrides else p.fail_rate
        providers.append(FakeLLMProvider(p.name, fail_rate, p.base_latency_ms, p.cost_per_1k_tokens))
    breakers = {
        p.name: CircuitBreaker(
            name=p.name,
            failure_threshold=config.circuit_breaker.failure_threshold,
            reset_timeout_seconds=config.circuit_breaker.reset_timeout_seconds,
            success_threshold=config.circuit_breaker.success_threshold,
        )
        for p in config.providers
    }
    cache: ResponseCache | SharedRedisCache | None = None
    if config.cache.enabled:
        if config.cache.backend == "redis":
            cache = SharedRedisCache(
                config.cache.redis_url,
                config.cache.ttl_seconds,
                config.cache.similarity_threshold,
            )
        else:
            cache = ResponseCache(config.cache.ttl_seconds, config.cache.similarity_threshold)
    return ReliabilityGateway(providers, breakers, cache)


def calculate_recovery_time_ms(gateway: ReliabilityGateway) -> float | None:
    """Derive recovery time from circuit breaker transition logs.

    Recovery time = time between circuit opening and next successful close.
    Returns the average recovery time across all breakers, or None if no recovery occurred.
    """
    recovery_times: list[float] = []
    for breaker in gateway.breakers.values():
        open_ts: float | None = None
        for entry in breaker.transition_log:
            if entry["to"] == "open" and open_ts is None:
                open_ts = float(entry["ts"])
            elif entry["to"] == "closed" and open_ts is not None:
                recovery_times.append((float(entry["ts"]) - open_ts) * 1000)
                open_ts = None
    if not recovery_times:
        return None
    return sum(recovery_times) / len(recovery_times)


def run_recovery_probe(gateway: ReliabilityGateway, config: LabConfig, scenario_name: str) -> None:
    """End an injected outage and allow an open circuit to close through a real probe."""
    opened = any(t["to"] == "open" for breaker in gateway.breakers.values() for t in breaker.transition_log)
    if not opened:
        return

    for provider in gateway.providers:
        provider.fail_rate = 0.0

    import time

    time.sleep(config.circuit_breaker.reset_timeout_seconds)
    gateway.complete(f"recovery probe after {scenario_name}")


def run_scenario(config: LabConfig, queries: list[str], scenario: ScenarioConfig) -> RunMetrics:
    """Run a single named chaos scenario."""
    gateway = build_gateway(config, scenario.provider_overrides or None)
    metrics = RunMetrics()
    request_count = config.load_test.requests
    request_prompts = [random.choice(queries) for _ in range(request_count)]

    def _complete(prompt: str) -> GatewayResponse:
        return gateway.complete(prompt)

    if config.load_test.concurrency > 1:
        with ThreadPoolExecutor(max_workers=config.load_test.concurrency) as executor:
            results = list(executor.map(_complete, request_prompts))
    else:
        results = [_complete(prompt) for prompt in request_prompts]

    for result in results:
        metrics.total_requests += 1
        metrics.estimated_cost += result.estimated_cost
        if result.cache_hit:
            metrics.cache_hits += 1
            metrics.estimated_cost_saved += 0.001
        
        if result.route.startswith("fallback"):
            metrics.fallback_successes += 1
            metrics.successful_requests += 1
        elif result.route.startswith("static_fallback"):
            metrics.static_fallbacks += 1
            metrics.failed_requests += 1
        else:
            metrics.successful_requests += 1
        if result.latency_ms:
            metrics.latencies_ms.append(result.latency_ms)

    if scenario.provider_overrides:
        run_recovery_probe(gateway, config, scenario.name)

    metrics.circuit_open_count = sum(
        1 for breaker in gateway.breakers.values() for t in breaker.transition_log if t["to"] == "open"
    )
    metrics.recovery_time_ms = calculate_recovery_time_ms(gateway)
    return metrics


def run_simulation(config: LabConfig, queries: list[str]) -> RunMetrics:
    """Run all named scenarios from config and a cache comparison."""
    scenarios = config.scenarios or [ScenarioConfig(name="default", description="baseline run")]
    
    combined = RunMetrics()
    
    # 1. Run defined scenarios
    for scenario in scenarios:
        result = run_scenario(config, queries, scenario)
        
        # Pass/fail criteria
        passed = False
        availability = result.successful_requests / result.total_requests
        if scenario.name == "primary_timeout_100":
            # Expect near 100% availability via fallback OR cache
            passed = availability > 0.95
        elif scenario.name == "primary_flaky_50":
            # Availability should still be very high despite primary flakiness
            passed = availability > 0.95
        elif scenario.name == "cache_stale_candidate":
            # Cache enabled, should see some hits
            passed = result.cache_hits > 0
        else:
            passed = availability > 0.95
            
        combined.scenarios[scenario.name] = "pass" if passed else "fail"
        
        # Merge metrics
        combined.total_requests += result.total_requests
        combined.successful_requests += result.successful_requests
        combined.failed_requests += result.failed_requests
        combined.fallback_successes += result.fallback_successes
        combined.static_fallbacks += result.static_fallbacks
        combined.cache_hits += result.cache_hits
        combined.circuit_open_count += result.circuit_open_count
        combined.estimated_cost += result.estimated_cost
        combined.estimated_cost_saved += result.estimated_cost_saved
        combined.latencies_ms.extend(result.latencies_ms)
        if result.recovery_time_ms is not None:
            if combined.recovery_time_ms is None:
                combined.recovery_time_ms = result.recovery_time_ms
            else:
                combined.recovery_time_ms = (combined.recovery_time_ms + result.recovery_time_ms) / 2

    # 2. Add cache vs no-cache comparison as a final "scenario"
    no_cache_config = copy.deepcopy(config)
    no_cache_config.cache.enabled = False
    run_scenario(no_cache_config, queries, ScenarioConfig(name="no_cache_baseline"))
    
    cache_config = copy.deepcopy(config)
    cache_config.cache.enabled = True
    # Ensure some repeat queries to force cache hits
    comparison_queries = queries * 2
    cache_result = run_scenario(cache_config, comparison_queries, ScenarioConfig(name="cache_enabled_comparison"))
    
    # We don't merge these into 'combined' to avoid double counting, 
    # but they can be reported in the final report.
    combined.scenarios["cache_efficiency_improvement"] = "pass" if cache_result.cache_hits > 0 else "fail"

    return combined
