# Chạy lại V2 và hiểu luồng xử lý

## Những gì đã kiểm tra

- Log được gửi có 40 ID duy nhất, khớp đủ 40 câu `biz_101` trong train. Câu hỏi, ngày tham chiếu và reference khớp file train gốc.
- 26 dự đoán number khớp reference; 14 câu abstain. PA = (26 − 0) / 40 = 0,65.
- Dùng lại nguyên văn 29 đầu ra model có trong trace, bản code đã tách tái tạo cùng prediction ở cả 40 câu khi tính lại trên CSV thật bằng CPU. Các câu khác được nhánh kiểm tra phạm vi bỏ qua trước khi gọi model.
- Sáu kiểm tra hồi quy trên dữ liệu tự tạo đã qua: đếm mã đơn, doanh thu dòng/alias, offset tuần sai, mất sản phẩm, sai tháng và yêu cầu số kg ngoài phạm vi.
- Chưa chạy model một lần mới trong workspace này. Cần chạy notebook mới trên Kaggle; chưa có số đo chất lượng trên business khác hoặc Docker image.

## Chạy trên Kaggle

1. Giữ notebook và log V2 cũ. Tạo notebook mới rồi Import Notebook từ file `02_agent_v2_kaggle.ipynb`.
2. Gắn dataset `datamate-2026-train` Private như notebook cũ. Chọn GPU T4 x2, bật Internet để tải trọng số. Notebook import mới không tự mang theo dataset hay thiết lập GPU của notebook cũ.
3. Chạy từ trên xuống. Nếu không tìm thấy CSV, sửa duy nhất `TRAIN_DIR` cho đúng đường dẫn đang hiển thị trong Kaggle.
4. Các ô CPU in lại các ví dụ đã học. Sau đó mới cài bitsandbytes và nạp model lên GPU 0. Lần nạp model mới có thể cần tải lại trọng số nếu phiên mới không còn cache.
5. Chạy đánh giá. File mới là `/kaggle/working/train_biz101_eval_v2_clean.jsonl`; cấu hình của lượt chạy nằm ở file `train_biz101_v2_clean_manifest.json` cạnh nó.
6. So sánh với mốc 26/0/14 và PA 0,65. Nếu khác, giữ cả hai log để xem câu nào đổi; không mặc định mốc mới phải khớp chỉ vì prompt giống nhau.
7. Save Version để lưu notebook và output. GPU chỉ dùng cho chạy model; việc lưu code trên GitHub không cần GPU.

Notebook tạo từ mã nguồn đã bỏ output; lần bạn chạy trên Kaggle sẽ tạo output mới. Trước khi lưu notebook đã chạy vào GitHub, xóa output hoặc tạo lại notebook sạch từ code.

## Vai trò của từng phần

| File | Vai trò |
|---|---|
| `datamate_v2/tools.py` | Lọc dòng, đếm hóa đơn, cộng tiền. Không có model. |
| `datamate_v2/prompts.py` | Hai prompt đang hoạt động trong notebook đã gửi, giữ nguyên nội dung. |
| `datamate_v2/agent.py` | Chọn nhánh ngày/tháng, tạo ngữ cảnh, kiểm tra kế hoạch rồi gọi công cụ. |
| `datamate_v2/llm.py` | Nạp model và sinh văn bản JSON trên GPU. |
| `datamate_v2/evaluation.py` | Đọc reference để chấm; reference không được truyền cho agent. |
| `scripts/inspect_business.py` | Xem cấu trúc nguồn nhiều định dạng trước khi viết adapter. |

Ví dụ câu doanh thu tháng: Python nhận diện tháng/năm và tên sản phẩm từ dữ liệu. Model trả JSON gồm `operation`, `year`, `month`, `product`. Bộ kiểm tra đối chiếu các ràng buộc đó; công cụ Python mới cộng tiền. JSON đúng cú pháp vẫn có thể sai nếu làm mất bộ lọc sản phẩm.

`BUSINESS_ID` trong notebook chỉ chọn dữ liệu và câu train để đánh giá. Trong agent không có nhánh theo business ID, question ID hoặc đáp án. Các quy tắc schema vẫn được viết thủ công cho CSV này; chưa có adapter tự suy ra schema và rulebook mới.

## Giới hạn cần hiểu trước khi mở rộng

14 câu bỏ qua thuộc các nhóm: lượng kg sản phẩm/tháng (5), ngày doanh thu cao nhất (4), sản phẩm bán chạy nhất (2), giá theo ngày (2), đếm đơn theo quý (1). Đây là phân nhóm để định hướng; không nhét đáp án các câu này vào agent.

Các guard hiện còn hẹp: chúng chưa bảo đảm chặn mọi câu có so sánh, điều kiện phụ, sản phẩm không khớp tên hoặc khoảng thời gian ngoài phạm vi. Kết quả 0 câu sai trên business phát triển chưa chứng minh an toàn cho câu hỏi mới.

Bước tiếp theo ưu tiên adapter và đánh giá trên business train khác. Bộ inspector đã đọc được CSV/Excel/SQLite nhưng chưa ánh xạ cột, phục hồi dòng Excel, nối bảng hoặc áp dụng rulebook của một split bất kỳ. Inference/Docker sẽ cần bổ sung giao diện `/data` → `/result`, trọng số offline và log theo hướng dẫn BTC.

## Lưu code lên GitHub

Giữ repo Private. Chép các file code của gói vào bản repo bạn đang dùng; không chép thư mục `.git` của workspace này. Notebook V2 cũ có thể giữ riêng làm bản đối chiếu.

Trước khi tự commit/push, xem `git status` và `git diff`. Chỉ chọn code, notebook không có output và tài liệu kỹ thuật. Dataset, model weights, kết quả JSONL và sổ ghi chép cá nhân được lưu ngoài Git theo lựa chọn của bạn. Bộ gói không chứa các dữ liệu đó.

Nếu sửa module Python, tạo lại notebook bằng:

```bash
python scripts/build_v2_notebook.py
```

Lệnh này ghi lại notebook từ code nguồn, vì vậy thay đổi logic ở module trước để tránh hai bản notebook/code lệch nhau.
