# PLAN: Time Study Video Analyzer

Thứ tự theo rủi ro (miếng rủi ro nhất làm trước). Mỗi miếng ghi 3 mục: làm gì, kiểm tra thế nào, kết quả mong đợi.
Dữ liệu thật: `S4-1. Open the Box and Prepare Material.MOV` (24.7 s, cầm tay, quay nghiêng) và `S6-1. Cover 2 Tube Heads with Carton Sheets.MOV` (54.9 s).

## A. Plan viết code

| # | Miếng | Làm gì | Kiểm tra | Kết quả mong đợi | Trạng thái |
|---|---|---|---|---|---|
| 1 | Đọc video + xoay + tín hiệu tay | `video.py` (đọc frame + PTS, tự xoay), `track.py` (MediaPipe Pose → tốc độ cổ tay/khuỷu so với vai) | `tests/test_video.py` trên 2 video | PTS tăng đều, S4 tự xoay đúng (người đứng thẳng), pose phát hiện ≥ 80% frame | ☑ |
| 2 | Ground truth + ứng viên mốc | Tự dựng GT bằng soi từng frame. `candidates.py` sinh ứng viên (cực tiểu tốc độ, đổi hướng) | Recall: với mỗi mốc GT, có ứng viên trong ±0.05 s không | Recall ≥ 90% | ☒ đổi hướng |
| 3 | Ảnh ghép tổng quan + subagent A1 | `sheets.py`, agent `ts-segmenter` (Sonnet), `schema.py` validator | Chạy subagent trên 2 video. JSON hợp lệ, phủ hết video | Có chu kỳ và thao tác hợp lý (so với tôi tự xem) | ☑ (A1=Opus) |
| 4 | Ảnh ghép tinh + subagent A2 + snap | `refine.py`, agent `ts-refiner` (Sonnet) | So mốc cuối với GT | ~~≥ 90% mốc lệch ≤ 0.05 s~~ → ≤ 0.3 s (phương án a) | ☑ đóng theo phương án a, A2 tùy chọn |
| 5 | Phân loại + NC | `classify.py`, `config/rules.yaml` | `tests/test_classify.py` (ví dụ số cụ thể) | Bảng ánh xạ tất định, NC < 50% chu kỳ | ☑ |
| 6 | Excel | `excel.py` (khung theo video, cách 1 dòng, công thức phân bổ) + `mockup/mockup.xlsx` | `tests/test_excel.py` đọc lại bằng openpyxl | Đúng cột, công thức `=Duration/N` | ☑ |
| 7 | Cache + batch + skill | `cli.py` (prep / refine / finalize / export / status), `.claude/skills/time-study/SKILL.md` | Chạy 2 lần trên cùng video | Excel giống hệt (diff ô = 0) | ☑ |
| 8 | Cài đặt Windows + hướng dẫn | `setup_windows.bat`, `README.md` | Đọc lại từng bước, chạy `cli.py doctor` | Có hướng dẫn ngắn | ☑ |

## B. Plan test

| Mã | Mục SPEC | Test | Cách chạy | Ngưỡng đạt |
|---|---|---|---|---|
| T1 | §3 đọc video | PTS đơn điệu tăng, số frame khớp ffprobe | `pytest tests/test_video.py` | 100% |
| T2 | §6 xoay | S4 → góc xoay được chọn cho pose visibility cao nhất | `pytest tests/test_video.py` | S4 ≠ 0°, S6 = 0° |
| T3 | §1.2 chính xác | Recall ứng viên so với GT | `python tests/eval_accuracy.py --candidates` | ≥ 90% trong ±0.05 s |
| T4 | §1.2 chính xác | Mốc cuối so với GT | `python tests/eval_accuracy.py --tol 0.3` | mục tiêu ≤ 0.3 s (phương án a) |
| T5 | §5.1 | Duration = End − Start, làm tròn 2 số | `pytest tests/test_classify.py` | Ví dụ 10.400 → 13.367 = 2.97 |
| T6 | §5.2–5.4 | Ánh xạ VA/NNVA/NVA, HMH, NC (< 50%) | `pytest tests/test_classify.py` | Đúng mọi case |
| T7 | §8 Excel | Khung cách 1 dòng, công thức phân bổ | `pytest tests/test_excel.py` | Đúng |
| T8 | §1.1 consistency | Chạy lại cùng video → final.json và giá trị Excel giống hệt | `pytest tests/test_consistency.py` | 0 khác biệt |
| T9 | §6 lỗi | File hỏng, fps thấp, JSON sai schema | `pytest tests/test_errors.py` | Báo lỗi rõ, không crash cả batch |

## C. Nhật ký thực hiện (2026-12-16)
1. **Miếng 1 (đạt):** S4 tự xoay 270°, S6 giữ 0° (chấm điểm theo hướng vai→mũi). Pose phát hiện 84% và 99.7% frame. PTS tăng đều. CPU khoảng 0.7× thời lượng video.
2. **Miếng 2 (đổi hướng):** cực tiểu tốc độ tay cho 1 ứng viên mỗi 0.12 s (nhiễu pose), nên "recall" vô nghĩa. Crop quanh tay hỏng vì cổ tay ước lượng sai ở góc quay từ sau lưng. Bỏ ứng viên, dùng cửa sổ 15 fps để AI chọn.
3. **Miếng 3:** Sonnet ×2 cho chu kỳ sai. Thêm biểu đồ chuyển động thì Sonnet lại bịa mẫu đều. Opus cho 5 chu kỳ hợp lý, nên A1 = Opus.
4. **Miếng 4 (chưa đạt):** T4 0/3 ≤ 0.05 s (lệch 0.13–0.33 s). Xem SPEC §10.
5. **Miếng 5–7:** `pytest -q tests` 19/19 đạt (T1, T2, T5–T9). Consistency đạt.
6. **Token thực đo (subagent, gồm ngữ cảnh hệ thống và cache):** khoảng 80k cho A1 và khoảng 70–95k cho A2 mỗi video. Phần ảnh khoảng 6–12k. Phần lớn là ngữ cảnh hệ thống của subagent, được cache nên tốn ít quota hơn token mới.

### 2026-12-17: Template + 2 video mới (9, 10)
7. Đã nhận template → `template_excel.py` (sheet TimeStudy theo template, sheet "Chi tiết (log)" có start/end). Test 22 → 23 đạt.
8. Video 10 bị xoay nhầm 270° (điểm 0.383 so với 0.393). Thêm ngưỡng: chỉ xoay khi tốt hơn rõ rệt (≥ 0.1). S4 vẫn xoay đúng.
9. Rà phân loại (A3): Opus xếp "dựng/gấp thùng carton" là cut_form (VA). Sửa thành material_prep (NNVA), đồng thời sửa prompt và rules.
10. **Token thực đo với agent chuyên dụng (`ts-segmenter`/`ts-refiner`), video 1m47–2m:**

| Bước | Video 9 (106 s) | Video 10 (120 s) |
|---|---|---|
| A1 Opus (9–10 ảnh ghép + biểu đồ) | 34.5k | 33.6k |
| A2 Sonnet | 50.8k (chọn được 18/34 mốc) | 35.9k (0/21 mốc, toàn "?") |

→ A2 Sonnet tốn 50–60% tổng token mà không chứng minh được giá trị. Mặc định `config/settings.json` để `refine: off`.

### Checklist hoàn thành (theo framework), ngày 2026-12-17
- ☑ Luồng chính chạy trọn vẹn với dữ liệu thật (4 video: S4-1, S6-1, 9, 10)
- ☑ Đã thử các trường hợp lỗi trong spec (file hỏng, JSON sai schema, video xoay, chạy lại dùng cache)
- ☐ Kết quả tính toán khớp với bảng tính tay: chưa có bảng bấm giờ tay để so
- ☐ Người dùng thật dùng được mà không cần chỉ dẫn: chờ người dùng chạy trên Windows
- ☑ SPEC.md khớp với bản cuối cùng (v1.2, phương án a)
- ☑ Có hướng dẫn cài đặt và sử dụng ngắn (README.md, setup_windows.bat)

### 2026-12-17: chạy thật trên Windows (video 8, QC Inspection and Stick Label, 135.6 s)
- Chạy trọn luồng trên máy người dùng: 6 chu kỳ, 7 thao tác. Phiên chính Sonnet; `ts-segmenter` không được nạp nên dùng agent dự phòng general-purpose (Opus).
- Usage: khoảng 4% hạn mức phiên 5 giờ cho 1 video (gói Pro, agent dự phòng). Tức khoảng 25 video mỗi phiên 5 giờ; % tuần chưa đo.
- Nhận xét: mốc lượng tử hóa khoảng 0.5 s (A1 ước lượng trên ảnh 2 fps, refine off), đúng như phương án a. Pose chỉ bắt được 42% frame ở góc quay này.
- Sửa: thao tác `wait` khi người đứng chờ máy/thiết bị test chạy được xếp Machine (trước đó ra Hand). Quy tắc `hmh.wait_on_machine` trong rules.json, cập nhật prompt ts-segmenter, thêm test.

### 2026-12-17: chạy thử lại video 9 với --force (agent ts-segmenter thật)
- ts-segmenter (Opus) nạp được ở phiên cloud: 31.3k token, 46 s. Prep 1 phút 37 giây CPU.
- So với lần chạy trước của cùng video: số chu kỳ (5) và số thao tác (7) giống; tên thao tác khác chữ; thời gian lệch phần lớn ≤ 0.5 s, có ô lệch tới 1.9 s (E1 chu kỳ 5). E5 lần trước là "Dán băng keo đóng hộp", lần này là "Lấy phụ kiện bỏ vào hộp".
- Kết luận: AI chạy lại KHÔNG cho kết quả giống hệt. Tính nhất quán chỉ được bảo đảm nhờ cache theo SHA-256 (results/<id>/). Mất thư mục results/ hoặc dùng --force là ra kết quả khác. Ghi vào SPEC như một giới hạn.
