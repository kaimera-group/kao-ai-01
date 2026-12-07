# KAO-AI-01 Local Inference Benchmark

KAO-AI-01 exports repeatable synthetic prompts and scores saved model responses. It measures correctness and JSON conformance for three small workloads that matter when choosing a model to run locally: task routing, structured extraction, and grounded questions. Both commands run offline with the Python standard library.

## Quick start

Use Python 3.10 or later from the repository root.

```sh
python3 prepare_requests.py > /tmp/kao-requests.jsonl
python3 score_kao_benchmark.py examples/responses.jsonl --split development
python3 -m unittest discover -s tests -v
```

The exporter produces 25 JSON Lines records with the case ID, fixture digest, split, and prompt messages. The example scorer run uses seven hand-authored responses to exercise correct answers, incorrect answers, invalid output, request errors, and missing records. The report should show `expected_cases: 25` and `received_cases: 7`.

## Score your own saved responses

Export the request records and run them through a model client you control. Write one JSON object per response line with the following fields:

| Field | Value |
| --- | --- |
| `case_id`, `split`, `fixture_sha256` | Values copied from the exported request |
| `run_id` | One identifier shared by all responses in the run |
| `configuration_digest` | One identifier for the exact model, runtime and settings |
| `output` | Raw model response as a string, including its JSON text |
| `error` | `null` on success, or an error summary on failure |

The scorer rejects duplicate and out-of-split records, mixed run identities, and mismatched fixture digests. Correctness and schema-validity denominators include every case in the requested split. Keep errors and missing outputs in the results when comparing configurations.

## Evidence and study scope

The 25 included fixtures are development cases. Treat them as an integration check and publish comparisons on a fresh, separately frozen evaluation set. Record the exact model revision or alias, quantization when disclosed, runtime, context limit, sampling, repeat number, elapsed time, token counts, and errors. Score the same serialized prompts with the same grader. Compare distinct serving configurations as complete setups and identify any differences in model or sampling metadata.

A hosted reference can supply saved responses, token counts and latency observations. Wall electricity, memory residency and cold-start comparisons require direct measurements on a controlled host. The current example exercises scoring and request export. The hardware and energy study remains pending.
