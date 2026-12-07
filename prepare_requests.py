"""Export synthetic development prompts as JSON Lines for a separate runner."""

import argparse
import hashlib
import json
from pathlib import Path

from score_kao_benchmark import parse_json


def prepare_requests(fixtures_path):
    data = fixtures_path.read_bytes()
    manifest = parse_json(data)
    if manifest.get("schema_version") != 1 or manifest.get("synthetic_only") is not True:
        raise ValueError("Expected the version 1 synthetic fixture manifest")
    digest = hashlib.sha256(data).hexdigest()
    seen = set()
    for case in manifest["cases"]:
        if case["split"] != "development" or case["grader"] not in {
            "exact_json", "exact_json_with_source"
        }:
            continue
        case_id = case["id"]
        if case_id in seen:
            raise ValueError(f"Duplicate fixture case: {case_id}")
        seen.add(case_id)
        yield {
            "case_id": case_id,
            "split": "development",
            "fixture_sha256": digest,
            "messages": [{"role": "user", "content": case["prompt"]}],
        }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixtures", type=Path, default=Path(__file__).with_name("fixtures.json"))
    args = parser.parse_args()
    try:
        requests = list(prepare_requests(args.fixtures))
    except (OSError, ValueError, KeyError) as error:
        parser.exit(2, f"Invalid fixture input: {error}\n")
    for request in requests:
        print(json.dumps(request))


if __name__ == "__main__":
    main()
