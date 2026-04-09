.PHONY: install test lint format clean

install:
	pip install --upgrade pip
	pip install -r requirements.txt
	pip install -e .

test:
	pytest -q

lint:
	ruff check ros2_sbom/ tests/
	black --check ros2_sbom/ tests/

format:
	black ros2_sbom/ tests/
	ruff check --fix ros2_sbom/ tests/

clean:
	rm -rf output/*
	rm -rf .pytest_cache .ruff_cache
	find . -type d -name __pycache__ -exec rm -rf {} +
