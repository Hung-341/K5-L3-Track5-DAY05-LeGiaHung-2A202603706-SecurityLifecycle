# Phản tư kỹ thuật

| Nội dung | Ghi nhận |
|---|---|
| Một quyết định kỹ thuật đã đổi sau phép kiểm. Ghi tên phép kiểm và thay đổi. | `tests/stretch/test_s1_gx.py::test_checkpoint_parity` trượt ngay ở hàng hợp lệ: GX từ chối `customer_id` là `C-0042`. Lỗi nằm ở regex kiểm khoảng trắng, viết `r"\\S"` trong raw string nên nó đi tìm đúng ký tự `\` đứng trước chữ S. Sửa thành `r"\S"` thì cả ba khẳng định của phép kiểm đều đạt. Phần core không phải sửa gì sau `check CP1`–`CP5`. |
| Một giới hạn còn lại và tình huống ảnh hưởng đến kết quả. | S4 chưa chạy được trên máy này: Docker chưa bật nên `replay_lineage.py` chưa gửi thử vào Marquez. S3 đã chạy với OPA 1.23.0 bản Windows (`opa test policy/` đạt 6/6, parity 20/20), chưa thử trên bản Linux tĩnh mà STRETCH nêu. Detector PII là regex theo ba định dạng trong POLICY, precision và recall 1,0 mới đo trên 78 span công khai. Workflow `contracts.yml` mới qua test cấu trúc, chưa chạy trên pull request thật. |
| Mức dùng AI theo RULES, công cụ và phần đã dùng nếu có, cùng cách tự kiểm. | Có dùng AI (Claude Code) để sinh mã và hỗ trợ soạn văn bản. Tự kiểm bằng `python run.py test` (114 đạt khi có `LAB_OPA_BIN`), `python run.py all`, `python evaluate.py` (D 85/85), `python stretch/dcc_parity.py`, và đối chiếu từng số trong báo cáo với tệp trong `results/`. |
