"""Package a TRAIN example for the teaching notebook; not competition inference.

The data is provided by the user at runtime and is never downloaded or committed.
"""
import argparse
import hashlib
import json
import shutil
import zipfile
from pathlib import Path


def read_jsonl(path):
    with path.open(encoding="utf-8-sig") as stream:
        for number, line in enumerate(stream, start=1):
            if not line.strip():
                continue
            try:
                yield json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"JSON không hợp lệ ở {path.name}, dòng {number}") from exc


def prepare(train_dir, output_dir, business, question_text):
    train_dir = train_dir.resolve()
    output_dir = output_dir.resolve()
    if not train_dir.is_dir():
        raise ValueError(f"Không tìm thấy thư mục train: {train_dir}")
    if Path(business).name != business or business in {".", ".."}:
        raise ValueError("Business phải là một tên thư mục, không phải đường dẫn.")

    # Do not guess that a public/private split is training data when answers are absent.
    for name in ["questions.jsonl", "answers.jsonl", "rulebook.md"]:
        if not (train_dir / name).is_file():
            raise ValueError(f"Thiếu {name} trong train-dir. Hãy dùng bộ TRAIN có đáp án.")

    candidates = [train_dir / "data" / business, train_dir / business]
    business_dirs = [path for path in candidates if (path / "ban_hang.csv").is_file()]
    if len(business_dirs) != 1:
        raise ValueError(f"Cần đúng một thư mục chứa {business}/ban_hang.csv dưới train hoặc train/data.")
    business_dir = business_dirs[0]
    sources = {
        "ban_hang.csv": business_dir / "ban_hang.csv",
        "README_business.md": business_dir / "README.md",
        "rulebook_train.md": train_dir / "rulebook.md",
    }
    for name, source in sources.items():
        if not source.is_file():
            raise ValueError(f"Không tìm thấy nguồn cho {name}: {source}")
        if source.resolve() == (output_dir / name).resolve():
            raise ValueError("Thư mục output phải khác nguồn dữ liệu.")

    questions = [q for q in read_jsonl(train_dir / "questions.jsonl")
                 if q.get("business_id") == business and q.get("question") == question_text]
    if len(questions) != 1:
        raise ValueError("Cần đúng một câu hỏi train khớp business và question-text.")
    question = questions[0]
    references = [a for a in read_jsonl(train_dir / "answers.jsonl")
                  if a.get("id") == question["id"]]
    if len(references) != 1:
        raise ValueError("Câu hỏi phải có đúng một đáp án train cùng id.")

    # The output directory is dedicated to this lesson. Refuse unrelated files.
    expected_names = set(sources) | {"example_question.json", "reference_train.json", "manifest.json"}
    if output_dir.exists():
        unexpected = {p.name for p in output_dir.iterdir()} - expected_names
        if unexpected:
            raise ValueError("Output có file khác; hãy chọn thư mục trống dành riêng cho bài học.")
    output_dir.mkdir(parents=True, exist_ok=True)
    for name, source in sources.items():
        shutil.copyfile(source, output_dir / name)
    for name, record in [("example_question.json", question), ("reference_train.json", references[0])]:
        (output_dir / name).write_text(
            json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    manifest = {
        "purpose": "Bài thực hành 01 từ train; không phải agent tổng quát.",
        "split": "train",
        "files": {name: hashlib.sha256((output_dir / name).read_bytes()).hexdigest()
                  for name in sorted(expected_names - {"manifest.json"})},
    }
    (output_dir / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    archive_path = output_dir.parent / "du_lieu_bai_01.zip"
    with zipfile.ZipFile(archive_path, "w", zipfile.ZIP_DEFLATED) as archive:
        for name in sorted(expected_names):
            archive.write(output_dir / name, "data/" + name)
    return archive_path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--train-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, default=Path("data"))
    parser.add_argument("--business", default="biz_101")
    parser.add_argument("--question-text", default="Cho tôi biết số đơn hôm qua.")
    args = parser.parse_args()
    try:
        archive = prepare(args.train_dir, args.output_dir, args.business, args.question_text)
    except (ValueError, OSError, KeyError) as exc:
        parser.error(str(exc))
    print(f"Đã tạo {archive}. Chỉ dùng cho học tập; giữ ngoài GitHub.")


if __name__ == "__main__":
    main()
