"""Build the standalone teaching notebook from the same Python source files.

This keeps the downloadable notebook and importable package in sync. No data,
weights, evaluation answers or notebook execution outputs are embedded.
"""

import ast
import json
from pathlib import Path


def standalone_source(path, names=None):
    source = path.read_text(encoding="utf-8")
    nodes = []
    for node in ast.parse(source).body:
        if isinstance(node, ast.ImportFrom) and node.level:
            continue
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant):
            continue  # Module docstrings become notebook prose instead.
        if names is not None and isinstance(node, (ast.FunctionDef, ast.ClassDef)) and node.name not in names:
            continue
        nodes.append(ast.get_source_segment(source, node))
    return "\n\n".join(nodes) + "\n"


def build(root):
    cells = []

    def add(kind, source, stage="cpu"):
        cell = {
            "cell_type": kind, "metadata": {"tags": [stage]},
            "source": source.strip("\n").splitlines(keepends=True),
            "id": f"v2-{len(cells):02d}",
        }
        if kind == "code":
            cell.update(execution_count=None, outputs=[])
        cells.append(cell)

    def md(text):
        add("markdown", text)

    def code(text, stage="cpu"):
        add("code", text, stage)

    md("""# DataMate — bản V2 đã sắp xếp lại

Notebook này chạy độc lập, không cần clone repo hoặc nhập token GitHub.
Code được tạo từ cùng các file `datamate_v2/*.py` trong bộ dự án.

**Phạm vi:** schema CSV của bài `biz_101`; đếm đơn/doanh thu hôm nay, hôm qua;
doanh thu một tháng cụ thể, có thể lọc một sản phẩm.
Đây là bản học tập, chưa phải giải pháp tổng quát hoặc Docker nộp thi.

Kết quả cũ trên 40 câu train: **26 đúng, 0 sai, 14 bỏ qua, PA 0,65**.
Code đã qua CPU replay 40/40 từ đầu ra model đã lưu; cần chạy lại GPU để đo bản này.

Trong Kaggle: chọn **GPU T4 x2**, bật Internet để tải model lần đầu,
gắn dataset train Private như notebook cũ. Chạy các ô từ trên xuống.
Giữ nguyên notebook cũ làm bản đối chiếu; kết quả mới có tên file riêng.
""")
    md("""## 1. Chọn dữ liệu và nơi ghi kết quả

`/kaggle/input` chỉ đọc. Kết quả được ghi vào `/kaggle/working`.
`BUSINESS_ID` chỉ chọn tập train để học và chấm; agent không nhận mã này.
""")
    code('''from pathlib import Path
import json
import pandas as pd

TRAIN_DIR = Path("/kaggle/input/datasets/nguynphicng/datamate-2026-train/train")
BUSINESS_ID = "biz_101"
OUTPUT_DIR = Path("/kaggle/working")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
BIZ_DIR = TRAIN_DIR / "data" / BUSINESS_ID
CSV_PATH = BIZ_DIR / "ban_hang.csv"

if not CSV_PATH.is_file():
    raise FileNotFoundError(f"Chưa thấy {CSV_PATH}. Kiểm tra dataset và TRAIN_DIR.")
raw = pd.read_csv(CSV_PATH, dtype="string", encoding="utf-8-sig", keep_default_na=False)
print("Số dòng:", len(raw))
print("Số mã hóa đơn:", raw["Mã hóa đơn"].nunique())
print(raw["Kết quả"].value_counts())
''', "data")
    md("""## 2. Công cụ Python: lọc và tính, chưa gọi model

Một dòng hàng khác một hóa đơn: đếm đơn phải đếm mã phân biệt.
Trong schema này, trạng thái hợp lệ là `Xong`, `Đang giao`.
Doanh thu cộng `Thanh tien` đã có giảm giá dòng; dấu phẩy ở cột này phân cách hàng nghìn.
Đây là cách hiểu đã kiểm tra cho file này, chưa tự áp dụng cho Excel/SQLite hoặc rulebook khác.
""")
    module_path = root / "datamate_v2/tools.py"
    code(standalone_source(module_path, {"chuan_hoa_cau_hoi", "khoa_ten"}))
    code(standalone_source(module_path, {"loc_dong_hop_le", "dem_don_theo_ngay", "doanh_thu_theo_ngay"}))
    code(standalone_source(module_path, {"doanh_thu_theo_thang"}))
    code('''print("Số đơn 23/09/2025:", dem_don_theo_ngay(raw, "2025-09-23", ["Xong", "Đang giao"]))
print("Doanh thu 22/02/2026:", doanh_thu_theo_ngay(raw, "2026-02-22", ["Xong", "Đang giao"]))
print("Chinsu tháng 12/2025:", doanh_thu_theo_thang(
    raw, 2025, 12, ["Xong", "Đang giao"], "Tương ớt Chinsu 250g"
))
''', "cpu-demo")
    md("""## 3. Kế hoạch và bộ kiểm tra

Luồng xử lý: **câu hỏi → ngữ cảnh lấy từ dữ liệu → model sinh JSON → kiểm tra → Python tính**.
Model không nhận đáp án train và không tự đoán số tiền.

Kế hoạch ngày chỉ có `operation`, `day_offset` (-1 hoặc 0).
Kế hoạch tháng có `operation`, `year`, `month`, `product`.
Nếu model làm mất tháng/sản phẩm hoặc trả kế hoạch ngoài phạm vi, hệ thống bỏ qua.
Các bộ lọc hiện còn hẹp; đây chưa phải bộ kiểm tra ngữ nghĩa cho mọi câu hỏi tiếng Việt.
""")
    code(standalone_source(root / "datamate_v2/prompts.py"))
    code(standalone_source(root / "datamate_v2/agent.py"))
    md("""## 4. Nạp model trên GPU Kaggle

Các hàm ở trên dùng CPU; từ đây mới nạp trọng số lên GPU 0.
Giữ bản PyTorch CUDA do Kaggle cung cấp. Ô cài dưới đây giữ đúng lệnh đã chạy thành công.
Model được ghim revision để tránh tải một bản trọng số khác trong lần sau.
""")
    code('%pip install -q --no-deps "bitsandbytes==0.50.2"', "gpu-install")
    code(standalone_source(root / "datamate_v2/llm.py"))
    code('''import sys
import torch
from importlib.metadata import version

print("Python:", sys.version.split()[0])
for package in ("torch", "transformers", "accelerate", "bitsandbytes"):
    print(package + ":", version(package))
print("GPU:", torch.cuda.device_count())
planner = load_qwen_4bit()
agent = AgentV2(raw, planner)
print("Model:", MODEL_ID)
print("Revision:", REVISION)
print("Thiết bị:", planner.model.device)
print("VRAM PyTorch (GiB):", round(torch.cuda.memory_allocated(0) / 1024**3, 2))
''', "gpu-load")
    code('''ket_qua = agent.answer("hqua ban dc may don vay", "2025-09-24")
print(json.dumps(ket_qua, ensure_ascii=False, indent=2))
''', "gpu-demo")
    md("""## 5. Chấm cùng 40 câu train

Chỉ phần chấm bên dưới đọc `answers.jsonl`. Agent chỉ nhận câu hỏi và ngày tham chiếu.
Bộ chấm này dành cho đầu ra `number`/`abstain` đang hỗ trợ;
chưa phải bộ chấm đủ string, date, list, table của cuộc thi.
Mỗi câu được ghi và flush ngay để giữ các dòng đã chạy nếu phiên bị ngắt.
""")
    code(standalone_source(root / "datamate_v2/evaluation.py"))
    code('''questions = [q for q in read_jsonl(TRAIN_DIR / "questions.jsonl")
             if q["business_id"] == BUSINESS_ID]
references = {a["id"]: a for a in read_jsonl(TRAIN_DIR / "answers.jsonl")}
output_path = OUTPUT_DIR / f"train_{BUSINESS_ID}_eval_v2_clean.jsonl"
records, summary = evaluate(agent.answer, questions, references, output_path)
''', "gpu-eval")
    md("""## 6. Lưu cấu hình của lần chạy

Checksum giúp biết hai lần chạy có dùng cùng file không. Nó không chứng minh model đúng.
Kết quả GPU mới cần được đối chiếu với PA 0,65 trước khi thay bản cũ.
""")
    code('''import hashlib
from datetime import datetime, timezone

def file_sha256(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()

run_manifest = {
    "created_at_utc": datetime.now(timezone.utc).isoformat(),
    "scope": "development on biz_101, not held-out evaluation",
    "model_id": MODEL_ID, "revision": REVISION,
    "generation": {"do_sample": False, "max_new_tokens": 96},
    "quantization": "NF4 4-bit, double quant, float16 compute",
    "packages": {name: version(name) for name in
                 ("pandas", "torch", "transformers", "accelerate", "bitsandbytes")},
    "gpu": torch.cuda.get_device_name(0),
    "sha256": {name: file_sha256(path) for name, path in {
        "csv": CSV_PATH,
        "questions": TRAIN_DIR / "questions.jsonl",
        "answers": TRAIN_DIR / "answers.jsonl",
        "rulebook": TRAIN_DIR / "rulebook.md",
        "evaluation": output_path,
    }.items()},
    "summary": summary,
}
manifest_path = OUTPUT_DIR / f"train_{BUSINESS_ID}_v2_clean_manifest.json"
manifest_path.write_text(json.dumps(run_manifest, ensure_ascii=False, indent=2) + "\\n", encoding="utf-8")
print("Đã lưu cấu hình:", manifest_path)
''', "gpu-manifest")
    md("""## Sau khi chạy

Save Version để lưu notebook và output. Giữ file log V2 cũ để đối chiếu.
Không đưa dataset, model weights, JSONL có đáp án hoặc output notebook lên GitHub.
Trong repo, notebook này được lưu không có output; code nguồn nằm ở `datamate_v2/`.

Điều cần tự giải thích: vì sao model chỉ trả kế hoạch mà Python mới tính tiền?
Vì sao có JSON đúng cấu trúc vẫn chưa đủ để chấp nhận một câu trả lời?

Bước kế tiếp là chuẩn hóa schema của business train khác và đánh giá chuyển sang dữ liệu đó,
rồi hoàn thiện giao diện inference/Docker. Notebook hiện chưa tạo submission nộp thi.
""")
    notebook = {
        "cells": cells,
        "metadata": {
            "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
            "language_info": {"name": "python"},
        },
        "nbformat": 4, "nbformat_minor": 5,
    }
    path = root / "notebooks/02_agent_v2_kaggle.ipynb"
    path.write_text(json.dumps(notebook, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"Built {path.name}: {len(cells)} cells; no execution outputs.")


if __name__ == "__main__":
    build(Path(__file__).resolve().parents[1])
