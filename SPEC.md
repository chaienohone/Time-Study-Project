# Time Study Video Analyzer (Claude Code Skill) — SPEC (BẢN NHÁP v0)

> Trạng thái: **Bước 1 – Spec, đang phỏng vấn ngược.** Chưa viết code.
> Phân loại (Bước 0): **Vừa → Lớn** (một công cụ dùng lâu dài, một đầu ra Excel) → làm bước 1, 2 (mockup màn hình review), 3, 4, 5.

## Mục đích
- Vấn đề: bấm giờ (time study) thủ công từ video chuyền lắp ráp tốn nhiều giờ công.
- Giải pháp: một **Skill trong Claude Code** (không dùng API key riêng) nhận video thao tác → xuất bảng phân tích thao tác (element) có timestamp, phân loại VA/NNVA/NVA, Hand/Machine/Hand on Machine, Cyclic/Non-Cyclic + Frequency → file Excel.
- Đo thành công:
  - Sai lệch mốc thời gian mỗi element ≤ **±0.05 s** so với bấm giờ tay chuẩn (ground truth). *(cần xác nhận cách đo – xem Q-B1)*
  - Phân loại khớp ≥ __% so với kỹ sư IE. *(cần chốt)*
  - Token tiêu thụ / phút video ≤ __ (mục tiêu: rẻ nhất có thể).

## Người dùng
- Kỹ sư IE / Lean, chạy Claude Code trên máy tính (OS: __ – cần chốt).

## Luồng chính (đề xuất)
1. Người dùng chép video vào thư mục `input/` và gõ `/time-study <video>`.
2. **Tầng 0 – Không AI (miễn phí token):** script Python + ffmpeg/OpenCV đọc video ở fps gốc, tính chuyển động (frame-diff) trong vùng làm việc (ROI) → đề xuất mốc cắt element với độ phân giải 1 frame (30 fps = 0.033 s, đạt dung sai 0.05 s).
3. **Tầng 1 – Model rẻ (Haiku/Sonnet subagent):** xem ảnh ghép (contact sheet) thu nhỏ quanh các mốc → đặt tên element, gộp/tách mốc, nhận diện chu kỳ (cycle) lặp lại.
4. **Tầng 2 – Model mạnh (Opus), chỉ đọc TEXT (bảng element, không xem ảnh):** phân loại VA/NNVA/NVA, Hand/Machine/HoM, Cyclic/NC + frequency theo bộ quy tắc.
5. Script xuất Excel (+ trang review HTML để người dùng sửa nhanh mốc / nhãn nếu cần).

## Dữ liệu
- Vào: video (định dạng __), danh sách element chuẩn (nếu có), bộ quy tắc phân loại.
- Ra: Excel theo template __.
- Lưu: toàn bộ xử lý trên máy local; video không gửi đi đâu ngoài ảnh frame mà Claude Code đọc.

## Quy tắc tính toán / nghiệp vụ (nháp – chờ xác nhận)
- Thời gian element = t_end − t_start (làm tròn 0.01 s; mốc snap về frame gần nhất).
- Cycle time = tổng element cyclic của 1 chu kỳ. Quan sát nhiều chu kỳ → Avg / Min / Max / Mode.
- Non-Cyclic: thời gian phân bổ / chu kỳ = thời gian NC ÷ frequency (vd: thay khay 12 s, 1 lần/50 sp → 0.24 s/sp).
- Machine time chạy song song với hand time: chỉ phần operator **chờ** máy mới cộng vào cycle time *(cần xác nhận)*.
- VA / NNVA / NVA theo Lean: VA = biến đổi sản phẩm; NNVA = cần thiết nhưng không biến đổi (lấy linh kiện, cầm dụng cụ, kiểm tra?); NVA = lãng phí (chờ, đi lại thừa, tìm kiếm, làm lại).

## Trường hợp lỗi (nháp)
- Video fps < 20 → cảnh báo không đạt dung sai 0.05 s.
- Thao tác bị che khuất / ra khỏi khung → đánh dấu "cần review".
- Không nhận ra chu kỳ lặp → yêu cầu người dùng nhập element list.

## Ngoài phạm vi (nháp)
- Không làm realtime / camera trực tiếp.
- Không tính Line Balancing / Yamazumi (trừ khi yêu cầu).

## Quyết định đã chốt
| Ngày | Nội dung | Lý do |
|---|---|---|
| 2026-12-16 | Không dùng Anthropic API; chạy hoàn toàn trong Claude Code (skill + subagent) | Người dùng không có API key |
| 2026-12-16 | Mốc thời gian chính xác do thuật toán (không AI) đo theo frame; AI chỉ đặt tên & phân loại | Dung sai 0.05 s vượt khả năng ước lượng của AI từ ảnh thưa; tiết kiệm token |

## Câu hỏi mở
Xem tin nhắn phỏng vấn ngày 2026-12-16 (Q-A … Q-F). Sẽ cập nhật sau khi có trả lời.
