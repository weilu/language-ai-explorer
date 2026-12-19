.PHONY: test test-pipeline

test: test-pipeline

test-pipeline:
	cd pipeline && uv run pytest -q
