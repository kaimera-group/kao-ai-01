import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from prepare_requests import prepare_requests
from score_kao_benchmark import grade


ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "fixtures.json"
CONTROLS = ROOT / "examples" / "responses.jsonl"


class BenchmarkTest(unittest.TestCase):
    def test_export_matches_development_manifest_without_answer_keys(self):
        requests = list(prepare_requests(FIXTURES))
        cases = json.loads(FIXTURES.read_text(encoding="utf-8"))["cases"]
        digest = hashlib.sha256(FIXTURES.read_bytes()).hexdigest()
        self.assertEqual(len(requests), 25)
        self.assertEqual(len({case["case_id"] for case in requests}), 25)
        for request, case in zip(requests, cases, strict=True):
            self.assertEqual(set(request), {"case_id", "split", "fixture_sha256", "messages"})
            self.assertEqual(request["case_id"], case["id"])
            self.assertEqual(request["split"], "development")
            self.assertEqual(request["fixture_sha256"], digest)
            self.assertEqual(request["messages"], [{"role": "user", "content": case["prompt"]}])

    def test_controls_use_full_denominator(self):
        report = grade(FIXTURES, CONTROLS, "development")
        self.assertEqual(report["expected_cases"], 25)
        self.assertEqual(report["received_cases"], 7)
        self.assertEqual(report["workloads"]["routing"]["case_accuracy"], 0.1)
        self.assertEqual(report["workloads"]["routing"]["schema_valid_rate"], 0.2)
        self.assertEqual(report["case_status"]["route-02"], "incorrect")
        self.assertEqual(report["case_status"]["route-03"], "invalid_schema")
        self.assertEqual(report["case_status"]["route-04"], "invalid_json")
        self.assertEqual(report["case_status"]["route-05"], "request_error")
        self.assertEqual(report["case_status"]["route-06"], "missing")
        self.assertEqual(report["case_status"]["document-01"], "pass")

    def test_rejects_response_from_different_fixture_version(self):
        item = json.loads(CONTROLS.read_text(encoding="utf-8").splitlines()[0])
        item["fixture_sha256"] = "0" * 64
        with tempfile.TemporaryDirectory() as directory:
            responses = Path(directory) / "mismatched.jsonl"
            responses.write_text(json.dumps(item) + "\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Fixture digest or split mismatch"):
                grade(FIXTURES, responses, "development")


if __name__ == "__main__":
    unittest.main()
