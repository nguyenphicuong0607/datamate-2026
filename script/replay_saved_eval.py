"""Replay saved model text through V2 validation and real CSV tools, on CPU.

This checks refactoring equivalence; it is not a new model inference run.
Run from the repository root with python -m scripts.replay_saved_eval.
"""

import argparse
import ast
from collections import Counter
from contextlib import redirect_stdout
import hashlib
from io import StringIO
import json
from pathlib import Path

import pandas as pd

from datamate_v2 import AgentV2
from datamate_v2.evaluation import read_jsonl


def sha256(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def saved_generation(trace):
    payload = None
    for line in trace.splitlines():
        for marker in ("NGỮ CẢNH: ", "CÂU GỬI MODEL: "):
            if line.startswith(marker):
                payload = ast.literal_eval(line[len(marker):])
    for marker in ("MODEL V2 TRẢ VỀ: ", "MODEL TRẢ VỀ: "):
        if marker in trace:
            text = trace.split(marker, 1)[1].split("\nKẾ HOẠCH", 1)[0].strip()
            if payload is None:
                raise ValueError("Saved model text has no input payload.")
            return payload, text
    return None, None


def replay(csv_path, records_path):
    frame = pd.read_csv(csv_path, dtype="string", encoding="utf-8-sig", keep_default_na=False)
    records = read_jsonl(records_path)
    if not records or len({record["id"] for record in records}) != len(records):
        raise ValueError("Expected non-empty records with unique IDs.")
    mismatches = []
    counts = Counter()
    model_texts_replayed = 0
    for record in records:
        expected_payload, text = saved_generation(record["trace"])
        calls = []

        def generate(prompt, payload):
            if text is None or payload != expected_payload or calls:
                raise AssertionError("Changed model input or unexpected extra model call.")
            calls.append(payload)
            return text

        agent = AgentV2(frame, generate)
        try:
            with redirect_stdout(StringIO()):
                prediction = agent.answer(record["question"], record["as_of_date"])
        except ValueError as exc:
            prediction = {"type": "abstain", "reason": str(exc)}
        if prediction != record["prediction"]:
            mismatches.append(record["id"])
        if bool(calls) != (text is not None):
            raise AssertionError("Changed model routing.")
        model_texts_replayed += len(calls)
        reference = record["reference"]
        if prediction["type"] == "abstain":
            status = "abstain"
        elif (prediction["type"] == reference["type"] == "number"
              and prediction["answer"] == reference["answer"]):
            status = "correct"
        else:
            status = "wrong"
        if status != record["status"]:
            raise AssertionError("Saved status does not match the replayed prediction.")
        counts[status] += 1
    report = {
        "verification": "CPU replay of saved model outputs, not fresh GPU generation",
        "records": len(records), "model_texts_replayed": model_texts_replayed,
        "predictions_equal": len(records) - len(mismatches),
        "mismatched_ids": mismatches,
        "correct": counts["correct"], "wrong": counts["wrong"],
        "abstain": counts["abstain"],
        "PA": (counts["correct"] - counts["wrong"]) / len(records),
        "csv_sha256": sha256(csv_path), "records_sha256": sha256(records_path),
    }
    if mismatches:
        raise AssertionError(json.dumps(report))
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", type=Path, required=True)
    parser.add_argument("--records", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    report = replay(args.csv, args.records)
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
