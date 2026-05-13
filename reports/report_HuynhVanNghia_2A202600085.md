# Day 10 Reliability Final Report
**Student Name:** Huynh Van Nghia
**Student ID:** 2A202600085
**Date:** 05/13/2026 

## 1. Architecture Summary

```
User request
    |
    v
[ReliabilityGateway]
    |
    +--> [ResponseCache / SharedRedisCache] -- hit --> cached response
    |
    +--> [CircuitBreaker: primary] -- closed/half-open --> primary provider
    |
    +--> [CircuitBreaker: backup]  -- closed/half-open --> backup provider
    |
    +--> static fallback message
```

The gateway checks cache first, routes providers through independent circuit breakers, uses the backup provider when the primary fails or is open, and returns a static degraded response only when all providers fail.

## 2. Configuration

| Setting | Value | Reason |
|---|---:|---|
| failure_threshold | 3 | Opens after repeated failures without overreacting to one transient miss. |
| reset_timeout_seconds | 2 | Keeps outage recovery visible in local chaos runs. |
| success_threshold | 1 | One successful half-open probe closes the fake-provider circuit. |
| cache TTL | 300s | Short enough for freshness, long enough to show cost savings. |
| similarity_threshold | 0.92 | Conservative threshold to avoid stale semantic false hits. |
| load_test requests | 100 | Enough traffic to exercise fallback, cache hits, and circuit transitions. |

## 3. SLO Results

| SLI | SLO target | Actual value | Met? |
|---|---|---:|---|
| Availability | >= 99% | 99.5% | Yes |
| Latency P95 | < 2500 ms | 315.15 ms | Yes |
| Fallback success rate | >= 95% | 96.49% | Yes |
| Cache hit rate | >= 10% | 71.5% | Yes |
| Recovery time | < 5000 ms | 8917.07 ms | No |

## 4. Metrics

| Metric | Value |
|---|---:|
| total_requests | 400 |
| availability | 0.995 |
| error_rate | 0.005 |
| latency_p50_ms | 0.13 |
| latency_p95_ms | 315.15 |
| latency_p99_ms | 515.28 |
| fallback_success_rate | 0.9649 |
| cache_hit_rate | 0.715 |
| estimated_cost | 0.051816 |
| estimated_cost_saved | 0.286 |
| circuit_open_count | 7 |
| recovery_time_ms | 8917.07 |

## 5. Cache Comparison

Measured with 50 healthy-provider requests and repeated sample queries.

| Metric | Without cache | With cache | Delta |
|---|---:|---:|---:|
| latency_p50_ms | 212.82 | 0.19 | -99.91% |
| latency_p95_ms | 237.68 | 232.78 | -2.06% |
| estimated_cost | 0.028410 | 0.010670 | -62.44% |
| cache_hit_rate | 0.00 | 0.62 | +0.62 |

False-hit guardrail evidence: `refund policy for 2024` does not satisfy a `refund policy for 2026` lookup, and the semantic false-hit regression test now XPASSes.

## 6. Redis Shared Cache

In-memory cache is per-process, so multiple gateway instances would miss each other's cached answers. `SharedRedisCache` stores query/response hashes in Redis with TTL, allowing separate gateway instances to share entries while skipping privacy-sensitive prompts.

Evidence:

```text
make test
11 passed, 1 xpassed in 1.76s

docker compose exec -T redis redis-cli HGETALL rl:cache:evidence
query
shared query
response
shared response
```

## 7. Chaos Scenarios

| Scenario | Expected behavior | Observed behavior | Pass/Fail |
|---|---|---|---|
| primary_timeout_100 | Primary opens, backup serves traffic. | Availability stayed above target; circuit opened. | pass |
| primary_flaky_50 | Mixed primary/fallback behavior with recovery evidence. | Circuit opened and recovery time was measured from transition logs. | pass |
| cache_stale_candidate | Cache hits occur without stale year false hits. | Cache hit rate was high and false-hit guardrail passed. | pass |
| all_healthy | Primary handles normal traffic. | Scenario passed with no availability issue. | pass |
| cache_efficiency_improvement | Cache reduces latency/cost on repeated queries. | Cost dropped by 62.44% in comparison run. | pass |

## 8. Failure Analysis

The remaining weakness is recovery time: 8917 ms missed the 5000 ms target. This is caused by request timing plus the 2 second reset timeout and cache interactions delaying the next real half-open probe. Before production, I would add an explicit background health probe per provider and track circuit recovery independently of end-user traffic.

## 9. Next Steps

1. Add concurrent load execution using `load_test.concurrency` rather than only sequential simulation.
2. Persist per-scenario metrics instead of only the combined summary.
3. Add Redis-backed circuit state if multiple gateway instances must coordinate provider health.
