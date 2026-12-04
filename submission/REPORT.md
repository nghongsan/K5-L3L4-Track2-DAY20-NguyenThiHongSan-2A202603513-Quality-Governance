nguy# Báo cáo công bố orders

## R1 · Chất lượng và đối soát

Nguồn số liệu: `results/quality.json` (khóa `integration`), `results/integration.json`, `results/gate.json` (`hold.order_diffs`).

Trên dữ liệu tích hợp, số đơn vị lỗi trên mẫu số là: Q01 32/4054, Q02 8/2000, Q03 9/4252, Q04 27/4252, Q05 162/4090 và Q06 60/4252. Q01 và Q02 áp dụng `HOLD`, Q03 và Q04 `QUARANTINE`, Q05 `WARN`, còn Q06 đạt 98,6% (ngưỡng 95%) nên `PASS`; vì vậy `intake_action` của lô là `HOLD`. Q05 và Q06 dùng `WARN` vì trùng khóa là replay đã được `deduplicate` xử lý (150 replay) và trễ nhận không làm sai số tiền. Nếu nâng Q05 lên `HOLD`, 162 khóa replay sẽ chặn Gold dù Silver đã gộp đúng. Nếu hạ Q01 xuống `WARN`, số tiền lệch ledger sẽ lọt lên Gold. Gold phải so theo nhóm `(cutoff, ngày, region, currency)` vì sai lệch ở nhóm này có thể triệt tiêu sai lệch ở nhóm khác trong tổng lô. Ca hold cho thấy nhóm NORTH/VND có Silver 2 dòng, 460.000 VND nhưng ứng viên 3 dòng, 700.000 VND, do O-1042 bị cộng thành 480.000 thay vì 240.000 (`order_diffs`), nên `GROUP_MISMATCH` giữ `gold-prev`.

## R2 · Nguồn đối chứng

Nguồn số liệu: `results/quarantine.jsonl` (dòng `rule_id` = `Q01`), `data/integration/order_events.jsonl` (đọc dòng theo `raw_ref`), `data/integration/payments_ledger.csv`.

Lần nhận `orders:0:816` (`raw_ref` `order_events.jsonl#L817`, đơn O-00141, `source_seq` 2) có `amount_vnd` 261500, trong khi `payments_ledger.csv` ghi 261000 cho cùng khóa `(O-00141, 2)`; Q01 bắt đơn này (`ACCURACY_MISMATCH`) nhưng Q04 không bắt vì 261500 là số nguyên không âm và status hợp lệ. Validity chỉ kiểm hình thức của giá trị (kiểu, dấu, miền), nên một số tiền "hợp lệ" nhưng sai vẫn qua được; accuracy cần so với một nguồn độc lập. Ở hệ thật, nguồn đối chứng đó là sổ cái thanh toán hoặc đối soát với cổng thanh toán và ngân hàng, vì chính nó mới là bằng chứng tiền đã thu. Do đó Q01 coi thiếu bản ghi ledger cũng là vi phạm, không chỉ coi lệch số tiền.

## R3 · Hợp đồng và RACI

Nguồn số liệu: `results/ci/results.xml`, `results/ci/summary.json`, `contracts/ownership.yaml`.

JUnit có 3 testcase và 2 failure theo thiết kế: `minor_rename` bị `BREAKING_REQUIRES_MAJOR` (đổi tên `status` thành `order_status` là một REMOVE cộng một ADD, đều BREAKING, mà version chỉ tăng minor), `major_unapproved` bị `MISSING_CONSUMER_APPROVAL` (thiếu phê duyệt gắn đúng SHA-256 của candidate), và `major_approved` đạt `MIGRATION_VERIFIED` với fixture `PASS`. Hai ca bị chặn có `fixture_check` là `SKIPPED` vì cổng dừng trước bước fixture. Với đổi `status` sang `order_status`, đề xuất tăng lên 2.0.0, chạy song song cả hai cột khoảng 30 ngày (đề xuất của tôi, cần chốt với các consumer) để `revenue_dashboard`, `cancel_training_set` và `orders_agent` kịp chuyển, và cần cả ba consumer có `approval_required` duyệt. RACI trong `ownership.yaml` có đúng một A: `orders_owner: A`, còn `orders_steward` và `platform_custodian` là R, `privacy_officer` là C. Đối chiếu S2 (`results/stretch/dcc_parity.json`): datacontract-cli 1.2.12 cho `breaking` mã 1 ở cả ba ca và `ci` mã 0 ở cả ba ca, vì nó chỉ thấy cấu trúc đổi và dữ liệu khớp schema; nó không biết registry phê duyệt, SHA-256 candidate hay migration, nên không phân biệt được `major_unapproved` (core BLOCK) với `major_approved` (core PASS).

## R4 · Lineage và độ phủ

Nguồn số liệu: `results/lineage/deck/events.jsonl`, `results/lineage/deck/impact.json`, `results/lineage/full/impact.json`.

Ở ca deck, run `normalize_orders` có `runId` `7924f02e-8cad-5692-bb04-7b3993fccb16` (START rồi COMPLETE). Đường tới view là `source.orders/status`, `bronze.order_events/after.status`, `silver.orders/status`, rồi `serving.orders_agent/order_status`. Coverage 2/3 nghĩa là mới quan sát 2 trong 3 cạnh kỳ vọng, nên từ nguồn tới view chỉ kết luận được `POSSIBLE_IMPACT`; từ Bronze thì `CONFIRMED_IMPACT` vì hai cạnh sau đã có trong sự kiện. Cần thêm sự kiện ingest nối `source.orders/status` vào Bronze để xác nhận; khi đó ca full đạt 3/3 và từ nguồn là `CONFIRMED_IMPACT` (`results/lineage/full/impact.json`).

## R5 · Quyền đọc và lưu giữ

Nguồn số liệu: `results/audit.jsonl`, `results/access.json`, `results/pii.json` (`errors`), `docs/LEGAL_NOTES.md`.

`req-01` (agent_north đọc `orders_agent` vùng NORTH) được `ALLOW_REGION` với 1 hàng O-1042, email che thành `n***@orders.invalid` và ghi chú chỉ còn `[PHONE]`; `req-03` (agent_north xin vùng SOUTH) bị `REGION_DENIED`, `row_count` 0 và 0 lượt SQL, vì vùng lấy từ registry của principal chứ không từ request. Trên bộ công khai detector không có lỗi: `pii.json` ghi tp 78, fp 0, fn 0, `errors` rỗng, nhưng đó chỉ là fixture công khai, dữ liệu thật vẫn có thể có định dạng lạ bị bỏ sót. Khi detector bỏ sót, nhãn `restricted` trong `customers.odcs.yaml` và projection của view vẫn chặn `full_name`, `phone`, `national_id` khỏi agent, chỉ phần PII nằm trong ghi chú tự do là chỉ dựa vào detector. Theo Nghị định 356/2025/NĐ-CP Điều 3 khoản 1, 7, 11 thì họ tên, số điện thoại, số định danh (và `customer_id` vì nối được tới người) cần bảo vệ; Luật 91/2025/QH15 Điều 3 khoản 2–4 yêu cầu đúng mục đích và lưu thời gian phù hợp. View thu hẹp cột và vùng nhưng email che và `order_id` vẫn có thể liên kết với dữ liệu khác. Tôi đề xuất giữ quarantine 30 ngày để đối soát và phát lại rồi xóa, theo gợi ý trong LEGAL_NOTES; các ngoại lệ lưu giữ cần hỏi Legal quyết định.
