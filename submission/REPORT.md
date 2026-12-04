# Báo cáo công bố orders

Trả lời năm câu R7 bằng kết quả của chính lần chạy đã nộp. Mỗi câu 3–6 câu văn, toàn báo cáo tối đa 2 trang. Nêu số đo hoặc ID, đường dẫn và cơ chế tạo kết quả.

Giữ các tiêu đề và viết câu trả lời ngay dưới dòng nguồn số liệu.

## R1 · Chất lượng và đối soát

Trên dữ liệu tích hợp, từng chiều có bao nhiêu đơn vị lỗi và action nào được áp dụng? Rule nào dùng `WARN` thay cho `HOLD`, và điều gì xảy ra nếu đổi mức? Vì sao Gold so theo nhóm? Dẫn chênh lệch O-1042.

Nguồn số liệu: `results/quality.json` (khóa `integration`), `results/integration.json`, `results/gate.json` (`hold.order_diffs`).

Lô tích hợp lỗi ở năm trên sáu chiều (`results/integration.json`): Q01 32/4054 và Q02 8/2000 đều `HOLD`, Q03 9/4252 và Q04 27/4252 đều `QUARANTINE`, Q05 162/4090 `WARN`. Q06 có 60/4252 lần nhận trễ, tức 98,59 % đúng hạn, nên vẫn `PASS` ở ngưỡng 95, và lô lấy mức nặng nhất nên `intake_action` là `HOLD`. Q05 và Q06 chỉ `WARN` vì nhận lặp là chuyện thường của at-least-once và Silver đã khử 150 replay. Nâng Q05 lên `HOLD` thì gần như lô nào cũng bị giữ, còn hạ Q01 xuống `WARN` thì số tiền lệch ledger sẽ đi thẳng vào Gold. Gold so theo nhóm vì sai lệch ở hai nhóm có thể bù nhau trong tổng lô: ở ca hold của `results/gate.json`, nhóm NORTH ngày 2026-12-03 có Silver 460.000 VND nhưng ứng viên 700.000 VND, `hold.order_diffs` chỉ đúng O-1042 (240.000 so với 480.000 VND do seq 42 được nhận hai lần), và con trỏ ở lại `gold-prev`.

## R2 · Nguồn đối chứng

Chỉ ra một đơn cụ thể bị Q01 bắt nhưng qua Q04. Vì sao validity chưa đủ để bảo đảm accuracy và hệ thật cần nguồn đối chứng gì?

Nguồn số liệu: `results/quarantine.jsonl` (dòng `rule_id` = `Q01`), `data/integration/order_events.jsonl` (đọc dòng theo `raw_ref`), `data/integration/payments_ledger.csv`.

Dòng `Q01` đầu tiên trong `results/quarantine.jsonl` là `orders:0:816`, trỏ tới `order_events.jsonl#L817`: đơn O-00141, `source_seq` 2, trạng thái `paid`, `amount_vnd` 261500. Số này nguyên, không âm, trạng thái hợp lệ nên Q04 cho qua. `data/integration/payments_ledger.csv` lại ghi `O-00141,2,261000`, lệch 500 VND, và Q01 bắt với mã `ACCURACY_MISMATCH`. Validity chỉ nhìn chính bản ghi đó nên không thể biết giá trị đúng là bao nhiêu. Muốn có accuracy phải có một nguồn độc lập với luồng CDC và ghép theo `(order_id, source_seq)`, như sổ của cổng thanh toán hoặc sổ kế toán. Đơn không tìm thấy dòng đối chứng cũng tính là lỗi, vì chưa đối chứng được thì chưa có căn cứ để công bố.

## R3 · Hợp đồng và RACI

Giải thích ba kết quả bằng reason trong JUnit. Đề xuất version, thời gian giữ song song hai cột và người duyệt khi đổi `status` sang `order_status`. Ghi một dòng RACI từ ownership, có đúng một A. Nếu làm S2, đối chiếu với datacontract-cli.

Nguồn số liệu: `results/ci/results.xml`, `results/ci/summary.json`, `contracts/ownership.yaml`.

`results/ci/results.xml` có ba testcase, hai failure. `minor_rename` bị `BREAKING_REQUIRES_MAJOR` vì đổi tên cột là mất `status` và thêm một cột bắt buộc, trong khi version chỉ lên 1.5.0. `major_unapproved` bị `MISSING_CONSUMER_APPROVAL` do registry phê duyệt ở base rỗng. `major_approved` đạt `MIGRATION_VERIFIED` vì ba consumer đã duyệt đúng version 2.0.0 và đúng SHA-256 của tệp candidate, migration khớp alias, fixture qua schema mới. Tôi đề xuất phát hành 1.5.0 thêm `order_status` dạng optional, giữ song song với `status` 30 ngày, rồi mới ra 2.0.0 bỏ `status`; người duyệt là `revenue_dashboard`, `cancel_training_set` và `orders_agent`. RACI theo `contracts/ownership.yaml`: A là `orders_owner`, R là `orders_steward` và `platform_custodian`, C là `privacy_officer` cùng ba consumer. Với S2 (`results/stretch/dcc_parity.json`), datacontract-cli cho `breaking` trả 1 và `ci` trả 0 ở cả ba ca: nó thấy thay đổi cấu trúc và thấy dữ liệu khớp schema mới, nhưng không biết version đã tăng đủ chưa và ai đã duyệt, nên không thay được cổng core.

## R4 · Lineage và độ phủ

Nêu run ID thật của `normalize_orders` và đường tới `serving.orders_agent/order_status`. Coverage 2/3 cho phép kết luận gì về view và cần sự kiện nào để xác nhận?

Nguồn số liệu: `results/lineage/deck/events.jsonl`, `results/lineage/deck/impact.json`, `results/lineage/full/impact.json`.

Trong `results/lineage/deck/events.jsonl`, run của `normalize_orders` là `7924f02e-8cad-5692-bb04-7b3993fccb16`, trùng với `_ol_run_id` trên các hàng Silver ở `results/gate.json`. Đường tới view là `source.orders/status → bronze.order_events/after.status → silver.orders/status → serving.orders_agent/order_status`. Ca deck có 6 event và coverage 2/3: hai cạnh từ Bronze trở xuống được quan sát, còn cạnh `source → bronze` chỉ nằm trong danh sách kỳ vọng. Vì vậy tác động lên view là `CONFIRMED_IMPACT` nếu truy từ Bronze, và chỉ là `POSSIBLE_IMPACT` nếu truy từ nguồn. Muốn xác nhận thì cần cặp START, COMPLETE của job `ingest_orders` kèm column lineage; ca full có đủ 8 event, coverage 3/3, và `results/lineage/full/impact.json` ghi `CONFIRMED_IMPACT`. Ở ca hold, `publish_gold` phát `FAIL` không có output nên không thêm cạnh nào.

## R5 · Quyền đọc và lưu giữ

Đối chiếu một allow và một deny theo request ID. Nêu một ca detector báo nhầm hoặc bỏ sót, hoặc ghi rõ kết quả quan sát nếu không có lỗi. Nhãn hợp đồng bảo vệ gì khi detector bỏ sót? Dựa trên Luật 91/2025/QH15 và Nghị định 356/2025/NĐ-CP, trường nào cần bảo vệ, view đáp ứng đến đâu và đề xuất giữ quarantine bao lâu? Dẫn điều khoản theo [LEGAL_NOTES](../docs/LEGAL_NOTES.md).

Nguồn số liệu: `results/audit.jsonl`, `results/access.json`, `results/pii.json` (`errors`), `docs/LEGAL_NOTES.md`.

`req-01` là `agent_north` đọc `orders_agent` vùng NORTH: `ALLOW_REGION`, 1 truy vấn, trả 1 hàng O-1042 với `n***@orders.invalid` và ghi chú `Gọi [PHONE] trước khi giao.`. `req-03` cũng là `agent_north` nhưng khai vùng SOUTH nên `REGION_DENIED`, 0 truy vấn; `results/audit.jsonl` có đủ 8 dòng, 2 ALLOW và 6 DENY, dòng nào cũng có mã lý do. `results/pii.json` ghi tp 78, fp 0, fn 0 nên trên tập công khai tôi không thấy ca báo nhầm hay bỏ sót nào, dù detector chỉ biết ba định dạng trong POLICY và một số điện thoại viết bằng chữ sẽ lọt. Khi detector sót, nhãn hợp đồng vẫn chặn được: bốn cột `full_name`, `email`, `phone`, `national_id` là `restricted` và view chỉ chiếu sáu cột đã liệt kê. Họ tên, số điện thoại, số định danh là dữ liệu cá nhân cơ bản (Nghị định 356/2025/NĐ-CP Điều 3 khoản 1, 7, 11); view đáp ứng yêu cầu đúng mục đích, đúng phạm vi của Luật 91/2025/QH15 Điều 3 khoản 2–4, nhưng email đã che và mã đơn vẫn nối lại được nên chưa phải khử nhận dạng theo Điều 2 khoản 11. Tôi đề xuất giữ quarantine tối đa 30 ngày để đối soát và phát lại, xóa sớm hơn khi xong việc (Luật 91 Điều 14 khoản 1, 3; Nghị định 356 Điều 9 khoản 2 điểm b–c); cách đếm ngày và các ngoại lệ lưu giữ cần hỏi pháp chế.
