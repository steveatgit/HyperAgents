"""Offline integration check; mock responses do not measure model quality.

Run from repository root: .venv/bin/python scripts/smoke_paper_review.py
"""
import json
import sys
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import pandas as pd
from domains.harness import harness
from domains.report import report


def mock_response(msg, model, msg_history=None):
    response = '<json>{"response": "accept"}</json>'
    return response, [
        *(msg_history or []),
        {"role": "user", "text": msg},
        {"role": "assistant", "text": response},
    ], {}


def main():
    if Path.cwd().resolve() != ROOT:
        raise SystemExit("Run this script from the repository root")
    splits = {
        name: pd.read_csv(ROOT / f"domains/paper_review/dataset_filtered_100_{name}.csv", dtype=str)
        for name in ("train", "val", "test")
    }
    for name, frame in splits.items():
        assert len(frame) == 100, name
        assert frame.question_id.is_unique, name
        assert frame.outcome.value_counts().to_dict() == {"accept": 50, "reject": 50}, name
    for left, right in (("train", "val"), ("train", "test"), ("val", "test")):
        assert not set(splits[left].question_id) & set(splits[right].question_id)

    # Exercise the original TaskAgent, JSON parser, harness and report;
    # replace only the remote model boundary with a deterministic response.
    with patch("agent.llm_withtools.get_response_from_llm", side_effect=mock_response):
        output = harness(
            domain="paper_review", subset="_filtered_100_train",
            output_dir="outputs/offline_smoke", num_samples=4, num_workers=1,
        )
    report(dname=output, domain="paper_review")
    predictions = pd.read_csv(Path(output) / "predictions.csv", dtype=str)
    assert len(predictions) == 4
    assert predictions.prediction.eq("accept").all()
    result = json.loads((Path(output) / "report.json").read_text())
    print("OFFLINE SMOKE PASSED (mock model; not an experimental result)")
    print(f"Output: {output}; report keys: {sorted(result)}")


if __name__ == "__main__":
    main()
