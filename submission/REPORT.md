# Báo cáo quyết định

## Điều kiện đo

- **Chế độ và model:** Chạy ở chế độ mock; model ghi trong trace là `qwen/qwen3-coder-30b-a3b-instruct`. Mock không gọi mạng và chi phí là 0 USD. Hai nhánh v0 và v1 dùng cùng chế độ, model và seed `2311`.
- **AI và tự kiểm:** Claude Code chỉ hỗ trợ gợi ý code và soạn nháp. Tôi tự chạy code, các bài kiểm tra và đánh giá; tự so sánh kết quả và đối chiếu số liệu với bằng chứng trong repo.
- **Ứng viên mẫu và chỉnh sửa:** Không dùng ứng viên mẫu `example_v1` và không sửa tay ứng viên (`used_example: false`, `edited_by_human: false`). `starter/propose.py` đóng gói ứng viên từ `submission/idea.json`.

### Vì sao chọn các ngưỡng này?

Tôi chốt ngưỡng ở CP2, trước khi có ứng viên và trước khi chạy val. Các giá trị dùng đúng mẫu trong BENCHMARK:

- `min_net_gain = 4`: cần cải thiện ròng ít nhất 4 cặp trên 40, tương đương +10 điểm phần trăm (pp).
- `max_broken = 2`: giới hạn số bài cũ bị làm hỏng, vì mức tăng ròng có thể che khuất hồi quy.
- `max_protected_broken = 0` và `max_critical = 0`: giữ ở 0 theo cấu hình cố định.
- `max_token_increase_pct = 20`: ngăn prompt tăng token quá nhiều do nhồi thêm context.
- `require_significance = false`, `alpha = 0,10`: vẫn báo p-value và khoảng tin cậy (CI), nhưng không dùng ý nghĩa thống kê để quyết định. Với 40 cặp và ít bài đổi kết quả, McNemar thiếu lực.
- `smoke_required = 3`.

Không chỉnh ngưỡng sau khi xem kết quả. Thời điểm sửa tệp trên máy (mtime) ghi nhận thứ tự trước khi commit như sau, ngày 09/12/2026: `PREREG.json` và `PREREG.lock` lúc 16:18:52; `idea.json` lúc 16:19:12; `candidates/v1.diff` và `results/lock.json` lúc 16:19:13; `v1-val.jsonl` lúc 16:20:25. Mtime không phải bằng chứng có thể chấm được. Bằng chứng chính thức là thứ tự commit CP2 → CP3 → CP4 trong Git log.

## Bảng số liệu từ bằng chứng

Chạy `python run.py report-tables` để sinh bảng này. Không sửa tay.

<!-- tables:auto -->
| Chỉ số | Kết quả |
|---|---|
| Ứng viên | v1 |
| Tệp thay đổi | system_prompt.md |
| SHA-256 cấu hình v0 | 964ede15b100d6215f1234a16d2165c93deacaf6119de153417ed8f2e63e973c |
| SHA-256 cấu hình ứng viên | 05164ea9ba2fc2e26308dc7d1320cb23c5191ec7a2e7166ffaada8de6dcf9385 |
| Cụm dev | chunk:edge_empty (3), dedupe:edge_order (3), moving_average:edge_window (3) |
| Dự đoán Δpass | 10 pp |
| Dự đoán Δtoken | 12 % |
| Cùng đạt / cải thiện b / hồi quy c / cùng trượt | 18 / 6 / 2 / 14 |
| Hồi quy protected | 0 |
| Δpass | 10,00 pp |
| McNemar exact p | 0,2891 |
| Khoảng tin cậy 90 % | 0,00 đến 22,50 pp |
| Δtoken | 11,74 % |
| Quyết định | ACCEPT |
| Rollback | v0, smoke 3/3 |
<!-- /tables:auto -->

## Cơ sở và kết quả quyết định

### Bằng chứng từ dev

Cụm được chọn là `dedupe:edge_order`. Ba bài dev trong cụm này bị trượt là `dev-dedupe-0ca8583033`, `dev-dedupe-8b4a15e2ea` và `dev-dedupe-d3da4beb4a`. Cả ba đều qua test công khai nhưng trượt evaluator. Mã nguồn của cả ba dùng `sorted(set(items), reverse=reverse)`, làm mất thứ tự xuất hiện đầu tiên, trong khi `issue.md` yêu cầu: "Keep the first occurrence of each item in encounter order".

Từ bằng chứng đó, câu thứ nhất của lesson yêu cầu giữ lần xuất hiện đầu tiên theo thứ tự gặp, không sắp xếp. Câu thứ hai yêu cầu đảo ngược kết quả sau khi đã khử trùng và bỏ sentinel; hai ý này dựa trên các yêu cầu còn lại trong cùng `issue.md`: "support reversing the output" và "Drop the configured sentinel". Hai cụm dev còn lại, `chunk:edge_empty` và `moving_average:edge_window`, không được chọn trong lượt này vì mỗi ứng viên chỉ đổi một chỗ.

### Quyết định gate

Kết quả là **ACCEPT** (mã thoát 0). So với các ngưỡng đã khóa trong PREREG:

- Mức tăng ròng `b − c = 4`, đạt `min_net_gain = 4` đúng bằng ngưỡng; dấu bằng được tính là đạt.
- Số bài bị hỏng `c = 2`, đạt `max_broken = 2` đúng bằng ngưỡng.
- `c_protected = 0` đạt giới hạn 0; số bài critical bị hỏng cũng là 0.
- Mức tăng token `Δtoken = 11,74%`, thấp hơn giới hạn 20%.
- Kiểm định ý nghĩa thống kê đã tắt. Vì vậy, `p = 0,2891` chỉ được báo cáo, không dùng để quyết định.

Toàn bộ mức tăng ròng đến từ nhóm dedupe (`b = 4`, `c = 0`). Các bài ngoài nhóm dedupe bù trừ nhau (`b = 2`, `c = 2`); chi tiết ở phần dưới. Hai ngưỡng chính vừa đạt sát biên, còn CI 90% là `[0,00; 22,50]` pp và chạm 0. Do đó, bằng chứng ủng hộ ứng viên còn yếu.

### Dự đoán và kết quả đo

Dự đoán Δpass là +10 pp; kết quả đo được là +10,00 pp. Dự đoán dựa trên giả định lesson sẽ sửa được phần lớn trong 5 bài dedupe. Thực tế, nhóm dedupe tăng 4 bài (+10 pp). Bốn bài còn lại đổi kết quả nằm ngoài dedupe, được xem là nhiễu và bù trừ về 0. Vì vậy, dự đoán khớp với kết quả ở nhóm mục tiêu.

Dự đoán Δtoken là +12%; kết quả là +11,74%, thấp hơn 0,26 điểm phần trăm. Chênh lệch này xuất phát từ việc prompt dài thêm một câu.

### Các bài đổi kết quả và phép đối chứng

Có 8 trong 40 bài đổi kết quả. Ở nhóm dedupe, 4 bài chuyển từ trượt sang đạt: `val-dedupe-3c9820757d`, `val-dedupe-74750e9483`, `val-dedupe-830cba7bf4` và `val-dedupe-fb3e7980ec`. Tỷ lệ của nhóm tăng từ 0/5 lên 4/5; không bài dedupe nào bị làm hỏng (`b = 4`, `c = 0`).

Bốn bài đổi kết quả còn lại nằm ngoài dedupe:

- Hai bài chuyển từ trượt sang đạt (`b`): `val-merge-config-ab1d9cd77f` thuộc `merge_config`, và `val-parse-ts-8ddd7cdd5c` thuộc `parse_ts`.
- Hai bài chuyển từ đạt sang trượt (`c`): `val-parse-ts-4d8fba89f8` thuộc `parse_ts` (lỗi `edge_tz`), và `val-round-money-5f2bccfabe` thuộc `round_money` (lỗi `edge_rounding`). Cả hai đều không phải bài protected.

Để kiểm tra mức nhiễu, tôi chạy thêm hai prompt đối chứng trên bản sao workspace bằng `tools/eval_split.py --split val`. Mỗi prompt gồm prompt v0 và thêm một câu trung tính không nhắc đến nhóm lỗi nào. Các lần chạy không đụng đến bằng chứng core. Đối chứng A làm đổi 12 bài (4 `b`, 8 `c`); đối chứng B làm đổi 5 bài (3 `b`, 2 `c`). Tất cả đều nằm ngoài dedupe và không đối chứng nào làm đổi bài dedupe. Kết quả cho thấy ở chế độ mock, chỉ đổi cấu hình cũng có thể làm một số bài ngoài nhóm mục tiêu đổi kết quả. Vì vậy, hai bài `c` kể trên không phải do nội dung lesson. Mức nhiễu 5–12 lần đổi lớn hơn biên an toàn của quyết định, vì net gain 4 vừa đúng bằng ngưỡng.

### Giới hạn của val

Val chỉ có 40 cặp và 8 bài đổi kết quả. Vì vậy, McNemar thiếu lực (`p = 0,29`) và CI rộng. Quyết định ACCEPT dựa trên ngưỡng net gain, không dựa trên ý nghĩa thống kê. Các đối chứng trung tính cho thấy cấu hình có thể làm đổi 5–12 bài ngoài nhóm mục tiêu. Một ứng viên không có tác dụng thật vẫn có thể vượt ngưỡng do nhiễu; ngược lại, nhiễu cũng có thể khiến ứng viên tốt bị REJECT.

Trong lượt này tôi chỉ đo một ứng viên trên val, nên không có thiên lệch do chọn ứng viên tốt nhất trong nhiều ứng viên. Nếu thử nhiều ứng viên rồi chọn bản có điểm val cao nhất, val sẽ không còn độc lập; khi đó cần kiểm tra lại bằng `val_b`. Mock là tất định nên kết quả hiện tại không cho biết mức dao động của model live. BENCHMARK ghi nhận cùng một ứng viên có `b` từ 2 đến 4 giữa các lượt live.

### Held-out và bước tiếp theo

**Held-out: CHƯA ĐO.** Giảng viên sẽ đo cả v0 và ứng viên đã khóa sau freeze. Chưa có kết quả nên chưa thể kết luận về overfit.

Nếu kết quả là REJECT, giữ ACTIVE ở v0, không sửa ứng viên đã khóa hoặc PREREG trên workspace này. Có thể tạo ứng viên mới từ trace dev — viết lesson ngắn hơn cho dedupe hoặc nhắm `chunk:edge_empty` / `moving_average:edge_window` — rồi chạy lại guard, lock, val theo cặp và gate với cùng ngưỡng.

Với kết quả ACCEPT hiện tại vốn sát biên, các bước tiếp theo là:

1. Khi có held-out, kiểm tra lại và đo thêm `val_b`. Nếu `b − c` dưới 4 hoặc có hồi quy protected, xem ACCEPT trên val là do nhiễu.
2. Đo thêm các đối chứng trung tính để ước lượng nhiễu do đổi cấu hình; cân nhắc ngưỡng chặt hơn cho lượt sau và chốt ngưỡng trước khi chạy val.
3. Xử lý hai cụm dev còn lại, mỗi ứng viên chỉ thay đổi một điểm.
