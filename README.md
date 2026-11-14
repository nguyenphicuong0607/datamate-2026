# DataMate 2026

Học và xây dựng agent trả lời câu hỏi tiếng Việt trên dữ liệu có cấu trúc cho Zalo AI Challenge 2026.

**Hiện tại:** bản V2 dùng Qwen2.5-Coder-7B-Instruct nén NF4 trên Kaggle, lập kế hoạch JSON để Python đếm đơn và tính doanh thu. Trên cùng 40 câu train `biz_101`: **26 đúng, 0 sai, 14 bỏ qua, PA 0,65**. Đây là tập dùng để phát triển, chưa phải đánh giá trên business độc lập.

Code đã tách khỏi notebook, qua CPU replay với đầu ra model đã lưu và tái tạo đúng 40/40 kết quả. Notebook mới cần được chạy lại trên GPU để kiểm tra từ đầu. **Chưa có agent tổng quát hoặc Docker nộp thi.**

## Cấu trúc

```text
notebooks/01_doc_du_lieu.ipynb  # Bài thực hành từng bước
notebooks/02_agent_v2_kaggle.ipynb # V2 tự chạy, đã bỏ output và định nghĩa cũ
datamate_v2/                   # Công cụ CSV, agent, gọi model, chấm train
model_manifest.json           # Model, revision, tham số, lượng tử hóa
requirements-gpu.txt          # Các phiên bản đã quan sát trên Kaggle
scripts/inspect_business.py   # Xem cấu trúc CSV/Excel/SQLite, chưa giải câu hỏi
scripts/replay_saved_eval.py  # Kiểm tra lại từ log có sẵn trên CPU
scripts/build_v2_notebook.py  # Tạo notebook từ cùng mã nguồn Python
scripts/prepare_lesson.py      # Chuẩn bị dữ liệu bài học từ train được cấp
requirements.txt              # Thư viện Python cần dùng
data/                         # Dữ liệu trên máy chạy, Git bỏ qua
outputs/                      # Kết quả trên máy chạy, Git bỏ qua
```

Repository chỉ lưu code và hướng dẫn kỹ thuật. Dataset, model weights, kết quả lớn và sổ ghi chú cá nhân được lưu riêng. Dữ liệu không tự đi theo notebook khi mở từ GitHub.

## Chạy bản V2 trên Kaggle

Xem [hướng dẫn V2](docs/HUONG_DAN_V2.md). Import `notebooks/02_agent_v2_kaggle.ipynb`, gắn lại dataset train Private, chọn GPU T4 x2 và bật Internet để tải model lần đầu. Notebook tự chứa code, không cần clone repo Private hoặc nhập token GitHub.

Notebook mới ghi `train_biz101_eval_v2_clean.jsonl` và manifest vào `/kaggle/working`, giữ nguyên log V2 cũ để đối chiếu. Phần agent chỉ xử lý schema CSV đã học; bộ xem cấu trúc nhiều định dạng chưa chuyển thành khả năng trả lời đa-schema. Bộ chấm hiện chỉ hỗ trợ đầu ra number/abstain của prototype.

## Mở trên Colab, không cần GPU

[Mở bài 01 trên Colab](https://colab.research.google.com/github/nguyenphicuong0607/datamate-2026/blob/main/notebooks/01_doc_du_lieu.ipynb)

Repo Private yêu cầu đăng nhập tài khoản GitHub có quyền truy cập khi Colab yêu cầu. Trong Colab, dùng runtime **CPU**, chạy từng ô bằng Shift+Enter. Khi được hỏi, tải lên ZIP dữ liệu bài 01 đã được chuẩn bị riêng. Không đưa ZIP đó vào GitHub.

Nếu chưa có ZIP, dùng script bên dưới trên môi trường có bộ train. Khi chưa thể tải file từ workspace, có thể dùng Python trên Colab để tạo gói từ bộ train của bạn; không cần chuyển repo sang Public.

## Chuẩn bị dữ liệu từ bộ train

Python >= 3.10. Các lệnh sau chạy tại thư mục gốc repository:

```bash
python -m pip install -r requirements.txt
python scripts/prepare_lesson.py --train-dir /duong/dan/toi/train
```

`--train-dir` là thư mục có `questions.jsonl`, `answers.jsonl`, `rulebook.md` và một trong hai cấu trúc:

```text
train/data/biz_101/ban_hang.csv
train/data/biz_101/README.md
```

hoặc `train/biz_101/...`. Script chọn một câu train về số đơn hôm qua để học, không chạy public test hay tự giải câu hỏi. Gói tạo ra gồm `data/` và `du_lieu_bai_01.zip`, đều bị `.gitignore` bỏ qua. Không dùng script này như code inference nộp thi.

Mở `notebooks/01_doc_du_lieu.ipynb` để chạy từng ô. Notebook tìm dữ liệu cạnh thư mục làm việc hoặc ở `../data`, phù hợp khi Jupyter mở trong thư mục `notebooks`.

## Cách lưu thay đổi bằng Git

- **Git** ghi lịch sử thay đổi trên máy làm việc; **GitHub** giữ bản ở xa.
- Xem thay đổi bằng `git status` và `git diff` trước khi thêm file.
- `git add` chọn nội dung cho lần lưu; `git commit` tạo một mốc lịch sử; `git push` gửi các mốc lên GitHub.
- `.gitignore` chỉ bỏ qua file chưa được theo dõi. Nó không xóa dữ liệu đã từng commit; luôn kiểm tra danh sách file trước lần push đầu tiên.

## Kiểm tra code trên CPU

Tại thư mục gốc repo:

```bash
python -m unittest discover -s tests -v
python -m scripts.replay_saved_eval --csv /duong/dan/ban_hang.csv --records /duong/dan/train_biz101_eval_v2.jsonl --report outputs/v2_replay.json
```

Replay dùng lại văn bản model đã sinh trong log, kiểm tra đầu vào model và tính lại trên CSV; không nạp model, không phải lượt suy luận GPU mới. Dữ liệu và log cần được cung cấp riêng.

## Hướng phát triển

1. Đọc và chuẩn hóa CSV/Excel/SQLite, giữ thông tin nguồn.
2. Áp dụng rulebook của đúng split, kiểm tra khóa nối và đơn vị.
3. Lập kế hoạch có kiểu dữ liệu rõ ràng, thực thi bằng code.
4. Kiểm tra model và cấu hình trên môi trường nộp thi, tổng tham số inference <= 15B.
5. Đánh giá trên các business train tách riêng, rồi đóng Docker offline.

Các bước này chưa được triển khai đầy đủ. Kết quả V2 là của prototype trên business phát triển, không đại diện điểm toàn cuộc thi.
