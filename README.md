# EightfoldAI Engineering Intern Assignment

Multi-source candidate data transformer.

## What it does

This project ingests a structured source (`employees.csv`), a semi-structured source (`linkedin.json`), and an unstructured source (`resume.txt`), normalizes them into canonical candidate records, merges duplicates, scores confidence, validates the result, and projects the canonical output through a configurable schema.

## Run

```bash
python -m src.main
```

Optional custom projection config:

```bash
python -m src.main --config config/projection.json
```

The default run writes the projected JSON export to `output/profiles.json`.

## Test

```bash
python -m unittest discover tests
```

## Notes

- The pipeline is deterministic.
- Unknown or missing values are preserved as `null` or omitted according to the projection config.
- The canonical record keeps source provenance separate from the projection layer.
