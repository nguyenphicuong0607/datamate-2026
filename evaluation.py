"""Development scorer for this prototype's number / abstain outputs only."""

from collections import Counter
from contextlib import redirect_stdout
from io import StringIO
import json
import math
from pathlib import Path
from time import perf_counter


def read_jsonl(path):
    with Path(path).open(encoding="utf-8-sig") as stream:
        return [json.loads(line) for line in stream if line.strip()]


def evaluate(answer_question, questions, references, output_path):
    """References are used here, never passed into answer_question.

    Write and flush each result so completed records survive an interruption.
    Errors other than ValueError remain visible; do not hide GPU failures.
    """
    if not questions:
        raise ValueError("Không có câu hỏi để đánh giá.")
    ids = [question["id"] for question in questions]
    if len(set(ids)) != len(ids):
        raise ValueError("ID câu hỏi bị trùng.")
    if any(question_id not in references for question_id in ids):
        raise ValueError("Thiếu đáp án train.")
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    records = []
    with path.open("w", encoding="utf-8") as stream:
        for index, question in enumerate(questions, start=1):
            trace = StringIO()
            started = perf_counter()
            try:
                with redirect_stdout(trace):
                    prediction = answer_question(
                        question["question"], question["as_of_date"],
                    )
            except ValueError as exc:
                prediction = {"type": "abstain", "reason": str(exc)}
            elapsed_ms = max(0, round((perf_counter() - started) * 1000))
            reference = references[question["id"]]
            if prediction["type"] == "abstain":
                status = "abstain"
            elif (
                prediction["type"] == reference["type"] == "number"
                and type(prediction.get("answer")) in (int, float)
                and math.isfinite(prediction["answer"])
                and prediction["answer"] == reference["answer"]
            ):
                status = "correct"
            else:
                status = "wrong"
            record = {
                "id": question["id"], "question": question["question"],
                "as_of_date": question["as_of_date"],
                "prediction": prediction, "reference": reference,
                "status": status, "elapsed_ms": elapsed_ms,
                "trace": trace.getvalue(),
            }
            stream.write(json.dumps(record, ensure_ascii=False, allow_nan=False) + "\n")
            stream.flush()
            records.append(record)
            print(f"{index}/{len(questions)}: {status}")
    counts = Counter(record["status"] for record in records)
    summary = {key: counts[key] for key in ("correct", "wrong", "abstain")}
    summary["total"] = len(records)
    summary["PA"] = (counts["correct"] - counts["wrong"]) / len(records)
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    print("Đã lưu chi tiết:", path)
    return records, summary
