import argparse
from pathlib import Path

from src.exporter import export_json
from src.matcher import find_matches
from src.merger import merge_profiles
from src.normalizer import normalize_source_record
from src.parsers.csv_parser import parse_csv
from src.parsers.json_parser import parse_json
from src.parsers.text_parser import parse_text
from src.projection import load_projection_spec, project_records
from src.validator import validate_canonical_records, validate_projected_records


def run(base_dir: Path, config_path: Path | None = None) -> tuple[list[dict], list[dict]]:
    spec = load_projection_spec(config_path or (base_dir / "config" / "projection.json"))

    records = [
        *parse_csv(base_dir / "input" / "employees.csv"),
        *parse_json(base_dir / "input" / "linkedin.json"),
        *parse_text(base_dir / "input" / "resume.txt"),
    ]
    normalized = [normalize_source_record(record) for record in records]
    matches = find_matches(normalized, threshold=float(spec.get("match_threshold", 0.72)))
    canonical_records = merge_profiles(normalized, matches)
    canonical_errors = validate_canonical_records(canonical_records)
    if canonical_errors:
        raise ValueError("Canonical validation failed:\n" + "\n".join(canonical_errors))

    projected_records = project_records(canonical_records, spec)
    projection_errors = validate_projected_records(projected_records, spec)
    if projection_errors:
        raise ValueError("Projection validation failed:\n" + "\n".join(projection_errors))

    output_dir = base_dir / "output"
    export_json(projected_records, output_dir / "profiles.json")
    return canonical_records, projected_records


def main() -> None:
    parser = argparse.ArgumentParser(description="Merge candidate profile sources into a canonical export.")
    parser.add_argument("--base-dir", default=Path(__file__).resolve().parents[1], type=Path)
    parser.add_argument("--config", default=None, type=Path, help="Optional projection config path.")
    args = parser.parse_args()
    canonical_records, projected_records = run(args.base_dir, args.config)
    print(f"Wrote {len(projected_records)} projected profiles to {args.base_dir / 'output'}")
    print(f"Canonical records retained in memory: {len(canonical_records)}")


if __name__ == "__main__":
    main()
