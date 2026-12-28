-include .env

.PHONY: dev lab ingest test

dev:
	cd services/pipeline && uv run dg dev

lab:
	uv run --project services/pipeline jupyter lab notebooks

ingest:
	cd services/ingestion && cargo run -- $(ARGS)

test:
	uv run --project services/pipeline pytest && cargo test --manifest-path services/ingestion/Cargo.toml

