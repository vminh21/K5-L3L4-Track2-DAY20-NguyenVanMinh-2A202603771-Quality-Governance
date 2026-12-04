# Phản tư kỹ thuật

| Nội dung | Ghi nhận |
|---|---|
| Một quyết định kỹ thuật đã đổi sau phép kiểm. Ghi tên phép kiểm và thay đổi. | Sau lượt test ban đầu có `test_no_data_actions_by_severity` thất bại, triển khai tách nhánh mẫu số 0 thành NO_DATA với pass_rate=None và action theo severity; so ngưỡng bằng nhân chéo để giữ đúng biên 19/20 của `test_q06_rate_19_of_20_pass_18_of_20_warn`. Hai phép kiểm đã đạt trong lượt kiểm chứng core. |
| Một giới hạn còn lại và tình huống ảnh hưởng đến kết quả. | Detector regex chỉ nhận các mẫu đã mô tả, không xác nhận được danh tính hay nhận ra mọi PII theo ngữ nghĩa; tên người hoặc số viết bằng chữ trong ghi chú có thể bị bỏ sót dù corpus công khai đạt precision/recall=1. Cần thêm corpus độc lập và kiểm soát nhãn, projection, vùng; S14 dùng UTC, lịch nghỉ đầu vào và mô hình hạn đơn giản, không thay thế quyết định pháp chế. |
| Mức dùng AI theo RULES, công cụ và phần đã dùng nếu có, cùng cách tự kiểm. | Dùng OpenAI Codex để đọc tài liệu, trực tiếp triển khai core và S1–S14, soạn báo cáo/phản tư, chạy lệnh và phân tích lỗi; đây là mức sinh mã và văn bản, không chỉ tra cứu. Kiểm chứng bằng test công khai, công cụ thật của từng bonus khả dụng, `run.py all`, `evaluate.py`, `submit-check`, `labkit` và hash frozen; không dùng bài giải tham chiếu hay ca chấm ẩn. Người nộp cần đọc lại, hiểu và chịu trách nhiệm giải thích nội dung do AI hỗ trợ. |
