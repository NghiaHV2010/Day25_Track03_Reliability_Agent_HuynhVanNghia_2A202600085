.PHONY: test lint typecheck run-chaos report demo-bonus clean docker-up docker-down

PYTHON ?= .venv/bin/python
PYTEST ?= .venv/bin/pytest
RUFF ?= .venv/bin/ruff
MYPY ?= .venv/bin/mypy

test:
	$(PYTEST) -q

lint:
	$(RUFF) check src tests scripts

typecheck:
	$(MYPY) src

run-chaos:
	$(PYTHON) scripts/run_chaos.py --config configs/default.yaml --out reports/metrics.json

report:
	$(PYTHON) scripts/generate_report.py --metrics reports/metrics.json --out reports/final_report.md

demo-check:
	$(PYTHON) demos/demo_concurrency.py
	$(PYTHON) demos/demo_false_hit_analysis.py
	$(PYTHON) demos/demo_redis_graceful_degradation.py
	$(PYTHON) demos/demo_circuit_breaker.py
	$(PYTHON) demos/demo_cache_behavior.py

docker-up:
	docker compose up -d

docker-down:
	docker compose down

clean:
	rm -rf .pytest_cache .ruff_cache .mypy_cache reports/metrics.json reports/final_report.md
