# Báo cáo công bố orders

## R1 · Chất lượng và đối soát

Nguồn số liệu: `results/quality.json` (`integration`), `results/integration.json`, `results/gate.json` (`hold.order_diffs`).

Tích hợp ghi nhận số đơn vị lỗi/mẫu số của Q01–Q06 lần lượt là 32/4.054, 8/2.000, 9/4.252, 27/4.252, 162/4.090 và 60/4.252; các rule dùng grain khác nhau nên không cộng các mẫu số với nhau. Q01 và Q02 yêu cầu HOLD, Q03 và Q04 yêu cầu QUARANTINE, Q05 cho WARN, còn Q06 vẫn PASS vì tỷ lệ đúng hạn 98,59% vượt ngưỡng 95%. Nếu đổi Q05 thành HOLD, replay dù xử lý được bằng dedup cũng chặn cả lô; thông báo sự kiện muộn vẫn là WARN riêng trong `late_receipt_notice`. Gold phải so số hàng và tổng VND theo từng nhóm cutoff/ngày/vùng/tiền tệ, vì hai sai lệch trái dấu có thể triệt tiêu ở tổng lô. Trong ca hold, O-1042 bị tính 480.000 thay vì 240.000 VND, ứng viên tổng 700.000 VND bị giữ và con trỏ vẫn là `gold-prev`. Sau cách ly và phục hồi, Silver còn 1.992 hàng, Gold công bố 1.630 đơn paid với 358.429.000 VND ở 42 nhóm, chỉ chuyển con trỏ một lần.

## R2 · Nguồn đối chứng

Nguồn số liệu: `results/quarantine.jsonl`, `data/integration/order_events.jsonl#L817`, `data/integration/payments_ledger.csv`.

Đơn O-00141, source_seq 2, lần nhận `orders:0:816` bị cách ly với Q01/`ACCURACY_MISMATCH`, run `ecdb7c50-584e-5ea2-90b8-f0f0f1323726`. Dòng nguồn L817 có amount 261.500 VND và status paid, trong khi ledger cùng khóa ghi 261.000 VND, lệch 500 VND. Số tiền nguồn là số nguyên không âm và trạng thái thuộc miền cho phép nên qua Q04, nhưng không khớp sự thật đối chứng nên trượt Q01. Hệ thật cần ledger thanh toán có thẩm quyền, khóa nguồn và thời điểm đối soát thống nhất; chỉ kiểm kiểu hoặc miền giá trị không xác nhận được accuracy.

## R3 · Hợp đồng và RACI

Nguồn số liệu: `results/ci/results.xml`, `results/ci/summary.json`, `contracts/ownership.yaml`, `results/stretch/dcc_parity.json`.

Ba ca lần lượt là BLOCK/`BREAKING_REQUIRES_MAJOR`, BLOCK/`MISSING_CONSUMER_APPROVAL`, PASS/`MIGRATION_VERIFIED`; hai failure trong JUnit là các ca chặn có chủ đích. Đổi status thành order_status làm mất cột cũ và thêm cột bắt buộc nên đề xuất version 2.0.0 thay cho minor 1.5.0. Đề xuất chuyển tiếp của bài là giữ hai cột đồng nhất trong 14 ngày, và chỉ bỏ cột cũ sau khi cả ba consumer xác nhận đã chuyển đổi; đây là thời gian đề xuất cần owner duyệt, chưa phải SLA đo được. Dòng RACI lấy nguyên từ ownership: `orders_owner=A; orders_steward=R; platform_custodian=R; privacy_officer=C`, với đúng một A. Trước công bố major cần phê duyệt của revenue_dashboard, cancel_training_set và orders_agent từ registry base, khớp to_version và SHA-256 candidate, đồng thời migration và fixture phải đạt. S2 ghi DCC breaking_exit=1 và ci_exit=0 ở cả ba ca: dữ liệu qua schema không thay thế được phê duyệt consumer, nên core vẫn chặn major chưa duyệt.

## R4 · Lineage và độ phủ

Nguồn số liệu: `results/lineage/deck/events.jsonl`, `results/lineage/deck/impact.json`, `results/lineage/full/impact.json`.

Run ID thực tế của normalize_orders trong deck là `7924f02e-8cad-5692-bb04-7b3993fccb16`, cũng được gắn vào `_ol_run_id` của Silver. Đường ảnh hưởng là `source.orders/status → bronze.order_events/after.status → silver.orders/status → serving.orders_agent/order_status`. Deck chỉ quan sát 2/3 cạnh nên tác động từ source tới view là POSSIBLE_IMPACT, trong khi từ Bronze tới view đã là CONFIRMED_IMPACT. Cần bổ sung cặp START/COMPLETE của ingest_orders và cạnh source→Bronze như ca full để đạt 3/3 và xác nhận toàn đường; run FAIL hoặc thiếu terminal thành công không được đóng góp cạnh.

## R5 · Quyền đọc và lưu giữ

Nguồn số liệu: `results/audit.jsonl`, `results/access.json`, `results/pii.json`, `docs/POLICY.md`, `docs/LEGAL_NOTES.md`.

`req-01` được ALLOW_REGION tại NORTH và trả một hàng, còn `req-03` yêu cầu SOUTH bị REGION_DENIED; tổng cộng có 2 allow, 6 deny, 8 audit và 0 lượt SQL khi deny. Corpus công khai ghi 78 TP, 0 FP, 0 FN, precision=recall=1 và errors rỗng; kết quả này chỉ áp dụng cho corpus, còn nhãn restricted và projection vẫn bảo vệ các cột định danh khi detector bỏ sót. Họ tên, điện thoại, số định danh và email/customer_id liên kết được với người cần bảo vệ theo Luật 91 Điều 2 khoản 1 và Nghị định 356 Điều 3 khoản 1, 7, 11. View giới hạn cột, lọc vùng từ principal và che ghi chú/email, nhưng email đã che hay mã liên kết chưa chứng minh khử nhận dạng theo Luật 91 Điều 2 khoản 11. Theo đề xuất vận hành trong LEGAL_NOTES, quarantine giữ tối đa 30 ngày để đối soát/phát lại và xóa sớm khi hết mục đích, phù hợp nguyên tắc mục đích/lưu giữ và xóa an toàn ở Luật 91 Điều 3 khoản 2–3, Điều 14 khoản 1, 3; 30 ngày là chính sách đề xuất, không phải hạn bắt buộc chung của luật. Legal hold cần lý do và người duyệt, hồ sơ sự cố vị trí/sinh trắc học thuộc Nghị định 356 Điều 29 khoản 1 điểm c có mốc tối thiểu 5 năm từ ngày khắc phục; ngoại lệ và cách đếm hạn ngoài mô hình S14 cần được pháp chế xác nhận.

Căn cứ đối chiếu: [Luật 91, bản Công báo](https://congbao.cdnchinhphu.vn/CongBaoCP/VanBan/2025/6/45578/57730-1-2025971-97291-2025-qh15.pdf), [Nghị định 356, Công báo số 18](https://congbaocdn.chinhphu.vn/180507251028987904/2026/1/17/cong-bao-so-18-ngay-18-01-46924signed-1768637757042330005940.pdf). Nội dung lưu giữ ở Điều 3 khoản 3 của bản Luật; phần frozen LEGAL_NOTES được giữ nguyên.
