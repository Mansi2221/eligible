# Contributing

## Getting Started

1. Fork the repository
2. Create a feature branch (`git checkout -b feat/your-feature`)
3. Set up: `pip install -e ".[dev]"`
4. Run tests: `pytest`
5. Open a Pull Request

## Project Structure

- `eligible/` — Core matching engine (agentic eligibility, PHI redaction)
- `api/` — FastAPI endpoints
- `dbt/` — OMOP-harmonized data transformations
- `ui-web/` — Next.js review interface

## Guidelines

- All patient data handling must go through PHI redaction
- Audit chain entries are append-only
- Add tests for any new matching logic
