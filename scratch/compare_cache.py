import json
import copy
from reliability_lab.config import load_config, ScenarioConfig
from reliability_lab.chaos import run_scenario, load_queries

def compare_cache():
    config = load_config("configs/default.yaml")
    queries = load_queries()
    
    # No Cache
    no_cache_config = copy.deepcopy(config)
    no_cache_config.cache.enabled = False
    no_cache_result = run_scenario(no_cache_config, queries, ScenarioConfig(name="no_cache"))
    
    # With Cache
    cache_config = copy.deepcopy(config)
    cache_config.cache.enabled = True
    # Duplicate queries to ensure cache hits
    cache_result = run_scenario(cache_config, queries * 2, ScenarioConfig(name="with_cache"))
    
    print("| Metric | Without cache | With cache | Delta |")
    print("|---|---:|---:|---:|")
    
    m1 = no_cache_result
    m2 = cache_result
    
    def fmt_p(v): return f"{v:.2f}"
    def delta(v1, v2): 
        if v1 == 0: return "+inf" if v2 > 0 else "0%"
        d = (v2 - v1) / v1 * 100
        return f"{d:+.1f}%"

    print(f"| latency_p50_ms | {fmt_p(m1.percentile(50))} | {fmt_p(m2.percentile(50))} | {delta(m1.percentile(50), m2.percentile(50))} |")
    print(f"| latency_p95_ms | {fmt_p(m1.percentile(95))} | {fmt_p(m2.percentile(95))} | {delta(m1.percentile(95), m2.percentile(95))} |")
    print(f"| estimated_cost | {m1.estimated_cost:.4f} | {m2.estimated_cost:.4f} | {delta(m1.estimated_cost, m2.estimated_cost)} |")
    print(f"| cache_hit_rate | {m1.cache_hit_rate:.2f} | {m2.cache_hit_rate:.2f} | +{m2.cache_hit_rate - m1.cache_hit_rate:.2f} |")

if __name__ == "__main__":
    compare_cache()
