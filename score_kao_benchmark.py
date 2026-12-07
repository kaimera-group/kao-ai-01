"""Score saved KAO-AI-01 response records. Uses the Python standard library."""

import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def invalid_constant(value):
    raise ValueError(f"Invalid JSON constant: {value}")


def parse_json(value):
    return json.loads(value, object_pairs_hook=unique_object, parse_constant=invalid_constant)


def score_response(case, record):
    if record is None:
        return "missing", 0
    if record.get("error") is not None:
        return "request_error", 0
    output = record.get("output")
    if not isinstance(output, str) or not output.strip():
        return "invalid_output", 0
    if case["grader"] == "review_then_isolated_tests":
        return "manual_review_required", 0
    try:
        value = parse_json(output)
    except ValueError:
        return "invalid_json", 0
    expected = case["expected"]
    if not isinstance(value, dict) or value.keys() != expected.keys():
        return "invalid_schema", 0
    for key, answer in expected.items():
        # An expected null can still have a typed, incorrect answer.
        if answer is not None and type(value[key]) is not type(answer):
            return "invalid_schema", 0
        if answer is None and value[key] is not None:
            field_type = {"total": int, "accepted_devices": int, "due_date": str, "currency": str}[key]
            if type(value[key]) is not field_type:
                return "invalid_schema", 0
    correct = sum(value[k] == answer for k, answer in expected.items())
    return ("pass" if correct == len(expected) else "incorrect"), correct


def grade(fixtures_path, responses_path, split):
    fixture_bytes = fixtures_path.read_bytes()
    fixture_sha256 = hashlib.sha256(fixture_bytes).hexdigest()
    manifest = parse_json(fixture_bytes)
    if manifest.get("schema_version") != 1 or manifest.get("synthetic_only") is not True:
        raise ValueError("Expected the version 1 synthetic fixture manifest")
    cases = {}
    for case in manifest["cases"]:
        if case["id"] in cases:
            raise ValueError(f"Duplicate fixture case: {case['id']}")
        cases[case["id"]] = case
    selected = {key: case for key, case in cases.items() if case["split"] == split}
    observed = {}
    run_id = None
    config_digest = None
    for number, line in enumerate(responses_path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        record = parse_json(line)
        if not isinstance(record, dict):
            raise ValueError(f"Response line {number} must be a JSON object")
        case_id = record.get("case_id")
        if not isinstance(case_id, str) or case_id not in selected or case_id in observed:
            raise ValueError(f"Unknown, out-of-split, or duplicate case on line {number}: {case_id!r}")
        if record.get("fixture_sha256") != fixture_sha256 or record.get("split") != split:
            raise ValueError(f"Fixture digest or split mismatch on line {number}")
        identifiers = (record.get("run_id"), record.get("configuration_digest"))
        if not all(isinstance(value, str) and value.strip() for value in identifiers):
            raise ValueError(f"Missing run or configuration identity on line {number}")
        if run_id is None:
            run_id, config_digest = identifiers
        if identifiers != (run_id, config_digest):
            raise ValueError(f"Mixed run or configuration on line {number}")
        observed[case_id] = record

    counts = defaultdict(Counter)
    outcomes = {}
    for case_id, case in selected.items():
        status, correct = score_response(case, observed.get(case_id))
        outcomes[case_id] = status
        bucket = counts[case["workload"]]
        bucket["expected_cases"] += 1
        bucket[status] += 1
        if case["grader"] != "review_then_isolated_tests":
            bucket["expected_fields"] += len(case["expected"])
            bucket["correct_fields"] += correct

    summaries = {}
    for workload, count in counts.items():
        summary = dict(count)
        if workload != "code":
            total = count["expected_cases"]
            summary.update(
                case_accuracy=count["pass"] / total,
                field_accuracy=count["correct_fields"] / count["expected_fields"],
                schema_valid_rate=(count["pass"] + count["incorrect"]) / total,
            )
        summaries[workload] = summary
    return {
        "split": split,
        "fixture_sha256": fixture_sha256,
        "run_id": run_id,
        "configuration_digest": config_digest,
        "expected_cases": len(selected),
        "received_cases": len(observed),
        "workloads": summaries,
        "case_status": outcomes,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("responses", type=Path, help="JSON Lines made from the result template")
    parser.add_argument("--fixtures", type=Path, default=Path(__file__).with_name("fixtures.json"))
    parser.add_argument("--split", required=True, choices=("development", "held_out"))
    args = parser.parse_args()
    try:
        report = grade(args.fixtures, args.responses, args.split)
    except (OSError, ValueError, KeyError) as error:
        parser.exit(2, f"Invalid benchmark input: {error}\n")
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
