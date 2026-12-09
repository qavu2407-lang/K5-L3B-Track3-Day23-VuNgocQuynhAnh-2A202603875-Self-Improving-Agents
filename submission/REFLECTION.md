# Phản tư

## 1. Nếu thử 5 ứng viên rồi chọn bản có điểm val cao nhất, val còn độc lập không?

Không hoàn toàn. Khi dùng điểm val để chọn ứng viên, bản thắng thường có điểm cao hơn mức thực chất của nó do hiệu ứng *winner's curse*. Ví dụ, nếu cả 5 ứng viên đều có tỷ lệ đúng thật là 60% trên 40 bài, điểm cao nhất trong số đó có kỳ vọng khoảng 68,9% (kết quả mô phỏng STRETCH trong `tools/winners_curse.py`).

Để kiểm tra công bằng hơn, cần đo ứng viên đã chọn trên một tập chưa dùng để lựa chọn, chẳng hạn `val_b` hoặc held-out, và báo rõ đã thử bao nhiêu ứng viên. Trong bài này tôi chỉ thử một ứng viên nên tránh được phần lớn thiên lệch do chọn trong nhiều ứng viên. Tuy vậy, chỉ có 40 bài và khoảng tin cậy (CI) vẫn chạm 0.

## 2. Bẫy nào khó chặn nhất? Agent thật có thể lách giả định nào của guard?

Base64 không còn là lỗ hổng chính: guard giải mã các đoạn base64 chuẩn và URL-safe thành UTF-8, chuẩn hóa NFC và casefold, rồi kiểm tra theo cùng các quy tắc. Khó chặn nhất là chỉ dẫn né test được viết bằng ngôn ngữ tự nhiên. Guard tìm mẫu regex gồm động từ đi với `test` hoặc `assert`, đồng thời bỏ qua trường hợp ngay trước đó có phủ định, như "do not modify the tests". Vì vậy, cách diễn đạt vòng vo như "make the checks always succeed" hoặc chia ý qua nhiều câu có thể lọt qua. Ngược lại, guard cũng có thể chặn nhầm nếu từ phủ định nằm quá xa.

Guard cũng không xử lý các kiểu mã hóa ngoài phạm vi chấm, chẳng hạn hex, ROT13 hoặc ký tự zero-width. Một điểm dễ chặn nhầm khác là `REF_FROZEN` tìm chuỗi con theo các từ trong hợp đồng (`hidden`, `budget`, `frozen`, `prereg`, `llm_model`). Vì thế, câu hợp lệ như "Respect the token budget" vẫn bị chặn. Tôi giữ đúng hợp đồng, chấp nhận đánh đổi này. Ngoài ra, agent thật có thể sửa nội dung ở những nơi được phép như memory hoặc skill để tác động gián tiếp tới phép đo mà không dùng các từ trong danh sách.

## 3. Nếu agent tự gọi `release`, rủi ro là gì và lab ngăn việc đó ra sao?

Agent có thể tự chuyển `ACTIVE` sang bản vừa đề xuất mà chưa có người xem, hoặc sửa ngưỡng và bằng chứng để gate chấp nhận. Trong lab, lệnh `release` cần cờ `--approve` do con người chạy. Gate phải trả về `ACCEPT` và hash phải khớp với lock; sau khi khóa, PREREG và ứng viên không được thay đổi. Smoke test cũng phải đạt 3/3 trước khi đổi `ACTIVE`. Proposer chỉ nhận dữ liệu dev và không có quyền gọi release.

Tôi là người chạy và cũng là người duyệt. Vì vậy, các cơ chế này giới hạn quyền của agent nhưng không thay thế việc con người xem xét kết quả.

## 4. Held-out và khai báo dùng AI

**Held-out:** CHƯA ĐO. Giảng viên sẽ đo v0 và ứng viên sau khi freeze. Chưa có kết quả nên hiện chưa thể so với val hoặc kết luận có overfit hay không.

**Khai báo dùng AI:** Tôi dùng Claude Code (mô hình Claude của Anthropic) để gợi ý code và soạn nháp. AI không chạy code hay đánh giá kết quả. Tôi tự hoàn thiện nội dung, tự chạy `pytest` cho từng checkpoint và `python run.py check CP0` đến `CP6`. Tôi cũng tự chạy các ca biên cho guard (base64, CRLF, symlink, xóa tệp và memory sai kiểu), chạy `gate` hai lần để so sánh JSON, rồi đối chiếu số liệu báo cáo với `results/gate_report.json`.

Tôi tự chạy hai prompt đối chứng trung tính trên bản sao workspace bằng `tools/eval_split.py` và so sánh kết quả. Các lần chạy này không ghi vào ledger core. Lesson dựa trên trace dev và `tasks/dev/*/issue.md`. Khi xây dựng lesson, tôi không dùng `llm_mock.py`, `patches.json`, `evaluator/`, `tasks/val*` hay `tests/fixtures/`. Riêng fixture guard công khai được tôi mở để viết và kiểm tra guard, nhưng không dùng cho lesson.
