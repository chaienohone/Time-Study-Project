# Time Study Video Analyzer: Skill cho Claude Code (SPEC v1.2)

> Trạng thái: Bước 1 đã chốt (2026-12-16). Phân loại theo Bước 0: **Vừa đến Lớn** (dùng lâu dài, đầu ra là Excel, chạy tự động) → làm bước 1, 2, 3, 4, 5.
> "Mockup" ở đây là **file Excel mẫu** (`mockup/mockup.xlsx`) cùng luồng lệnh, vì yêu cầu là tự động 100%, không có màn hình review.

## 1. Mục đích
- **Vấn đề:** bấm giờ thao tác từ video chuyền lắp ráp bằng tay tốn nhiều công. Mỗi tuần có khoảng 20 video, mỗi video khoảng ≥ 1 phút.
- **Giải pháp:** skill `/time-study` chạy trong **Claude Code Desktop (Windows), gói Pro, không dùng API key**. Đầu vào là một thư mục video. Đầu ra là Excel gồm từng lần thao tác xuất hiện: start, end, thời gian, VA/NNVA/NVA, Hand/Machine/HoM, Cyclic/NC, và cột Frequency để người dùng tự nhập.
- **Đo thành công:**
  1. **Độ lặp lại (consistency):** cùng một video chạy lại thì ra kết quả giống hệt (sai khác 0.000 s, nhãn giống 100%).
  2. **Độ chính xác mốc (đổi ngày 2026-12-17, phương án a):** mốc ghi theo frame thật của video, và chạy lại cho cùng kết quả 0.000 s. Mục tiêu lệch so với mốc chuyên gia là **≤ 0.3 s**. ~~±0.05 s so với bấm tay~~ bị bỏ, xem §10.
  3. **Token:** mỗi video ≤ khoảng 25k token, phần lớn dùng model rẻ (Sonnet). Opus chỉ đọc chữ.

## 2. Người dùng và môi trường
- Kỹ sư IE, Windows, Claude Code Desktop, gói **Claude Pro**.
- Máy cần Python 3.10 trở lên (có tài liệu cài đặt). Mọi xử lý video chạy **trên máy local**. Video không gửi đi đâu. Claude chỉ đọc vài ảnh ghép thu nhỏ.

## 3. Luồng chính
```
Người dùng: mở thư mục project trong Claude Code → gõ:  /time-study D:\Videos\Week50
  │
  ├─ [Bước P – Python, 0 token] với mỗi video:
  │     • tính SHA-256 → nếu đã có kết quả trong cache → dùng lại (đảm bảo consistency)
  │     • đọc từng frame, lấy timestamp thật (PTS, video VFR iPhone)
  │     • tự phát hiện video quay ngang/dọc (xoay 0/90/180/270)
  │     • MediaPipe Pose: tọa độ cổ tay / khuỷu so với vai → tín hiệu tốc độ tay theo từng frame
  │     • tạo ảnh ghép tổng quan 2 fps (có số thứ tự frame và thời gian) + biểu đồ độ cao/vị trí tay theo giây
  ├─ [Bước A1 – Subagent **Opus**, xem ảnh ghép + biểu đồ chuyển động tay] chia video thành chu kỳ và thao tác (mức "lấy vít + bắt vít"),
  │     ghi mốc gần đúng (±0.5 s) và thuộc tính chuẩn hóa (loại động tác, có máy hay không) → elements_coarse.json
  ├─ [Bước P2 – Python] với mỗi mốc: lấy 19 frame (15 fps, ±0.6 s quanh mốc A1) → ảnh ghép tinh
  ├─ [Bước A2 – Subagent Sonnet] chọn frame (15 fps, cửa sổ ±0.6 s) cho từng mốc → picks.json; không chắc → "?" = giữ mốc A1
  ├─ [Bước P3 – Python] snap mốc về frame, tính thời gian, đánh dấu NC theo tần suất xuất hiện,
  │     ánh xạ loại động tác → VA/NNVA/NVA bằng bảng quy tắc cố định (deterministic)
  ├─ [Bước A3 – Opus (phiên chính), chỉ đọc chữ] rà bảng thao tác: tên tiếng Việt thống nhất,
  │     kiểm tra phân loại các dòng có cờ "mơ hồ" → classification_review.json
  └─ [Bước P4 – Python] ghi Excel: mỗi video một khung, các khung cách nhau 1 dòng → output\TimeStudy_<ngày>.xlsx
```

## 4. Dữ liệu
- **Vào:** thư mục video (.mov, .mp4, …; ≥ 30 fps). Thứ tự thao tác giữa các chu kỳ có thể khác nhau (A-B-C rồi A-C-B).
- **Cache:** `results\<sha256-16>\` chứa signals.npz, các ảnh ghép, các file JSON của từng bước và final.json. Có final.json thì không gọi AI nữa.
- **Ra:** `output\TimeStudy_YYYYMMDD_HHMM.xlsx`.
- **Bảo mật:** video iPhone chứa GPS. Không commit video và cache lên git (`.gitignore`).

## 5. Quy tắc nghiệp vụ
### 5.1 Thời gian
- Mốc = timestamp PTS của frame được chọn (độ phân giải 1 frame = 0.033 s ở 30 fps).
- **Định nghĩa mốc:** thao tác mới bắt đầu ở frame **tay bắt đầu di chuyển tới đối tượng/vị trí của thao tác mới**, tức điểm dừng hoặc đổi hướng của tay. End(n) = Start(n+1) trong cùng chuỗi liên tục.
- Duration = End − Start (giây, 2 chữ số thập phân).
- Chu kỳ (cycle) = một sản phẩm/một lần lặp. Thứ tự thao tác trong chu kỳ được giữ nguyên như quan sát.
- Ví dụ: frame 312 (10.400 s) đến frame 401 (13.367 s) → duration = **2.97 s**.

### 5.2 VA / NNVA / NVA (Lean, bảng cố định trong `config/rules.yaml`)
| Loại động tác (AI chọn) | Phân loại |
|---|---|
| assemble, fasten, join, cut, form, apply (dán, quấn, bọc, bôi), label, pack-into-final | **VA** |
| get/pick, place/position, hold, transport-within-station, inspect/check, open packaging, tool handling, adjust, machine load/unload | **NNVA** |
| wait/idle, walk (rời vị trí), search, rework/redo, unnecessary motion, fumble/drop | **NVA** |
- Một thao tác ghép (vd "lấy vít + bắt vít") được xếp theo **động tác chính** (bắt vít → VA). AI ghi `main_action`.

### 5.3 Hand / Machine / Hand on Machine
- **Hand:** chỉ thao tác tay hoặc dụng cụ cầm tay không động cơ.
- **Machine:** máy chạy tự động, người không chạm.
- **HoM:** người giữ hoặc điều khiển máy, dụng cụ điện (súng bắn vít, máy dán băng keo tự động, …) trong lúc máy chạy.
- Thời gian máy chạy song song với tay **vẫn được ghi** (dòng riêng, loại Machine).

### 5.4 Cyclic / Non-Cyclic
- Thao tác xuất hiện trong **< 50% số chu kỳ** (hoặc AI nhận diện rõ là thay khay, thay cuộn, đi lấy vật tư) → **NC**.
- Cột **Frequency (1/N sp)** do **người dùng nhập**. Excel có sẵn công thức `Phân bổ = Duration / N`, tự tính khi nhập N.

## 6. Trường hợp lỗi
| Tình huống | Xử lý |
|---|---|
| fps < 20 | Vẫn chạy, ghi cảnh báo "không đạt 0.05 s" vào khung |
| Không phát hiện được người (pose < 50% số frame) | Bỏ bước snap theo tay. Mốc lấy theo AI ở 4 fps và ghi chú "độ chính xác ±0.25 s" |
| Video quay nghiêng/ngang | Tự xoay theo độ tin cậy pose |
| Camera rung, cầm tay | Tín hiệu tay tính tương đối so với vai nên rung máy ít ảnh hưởng |
| File hỏng hoặc không đọc được | Bỏ qua, liệt kê trong báo cáo cuối |
| Subagent trả JSON sai schema | Validator báo lỗi, subagent làm lại (tối đa 2 lần) |
| Chạy lại cùng video | Trả kết quả cache (consistency 100%). Muốn phân tích lại thì dùng `--force` |

### T. Kiểm thử độ chính xác (do không có dữ liệu bấm tay)
- Tự dựng ground truth: chọn các mốc trong 2 video mẫu, soi **từng frame 30 fps** theo định nghĩa §5.1, ghi `tests/ground_truth/*.json`.
- So sánh mốc pipeline với ground truth. Đạt khi ≥ 90% mốc lệch ≤ 0.05 s.

## 7. Ngoài phạm vi
- Không review thủ công, không giao diện chỉnh sửa (theo yêu cầu tự động 100%).
- Không tính Avg/Std/Rating/Allowance/Standard Time/Takt/Yamazumi.
- Không phân tích mức Therblig/MOST.
- Không xử lý nhiều công nhân trong một video (chỉ người chính, gần camera nhất).

## 8. Quyết định đã chốt
| Ngày | Nội dung | Lý do |
|---|---|---|
| 2026-12-16 | Chạy trong Claude Code (skill + subagent), không dùng API | Không có API key, gói Pro |
| 2026-12-16 | **"AI chọn, máy đo":** AI quyết định *thao tác gì* và *mốc nào* (chọn trong ứng viên), còn thời gian chính xác do Python đo theo frame | AI nhìn ảnh thưa không đạt 0.05 s, và cách này tiết kiệm token |
| 2026-12-16 | Consistency bằng **cache theo SHA-256 của video** cùng phân loại bằng bảng quy tắc cố định | LLM không tất định. Cache đảm bảo cùng video cho cùng kết quả |
| 2026-12-16 | ~~Sonnet chia thao tác (A1)~~ → **Opus chia thao tác**. Sonnet chỉ chọn frame (A2) | Thử thật trên S6: Sonnet 2 lần ra 9 và 10 chu kỳ (lần 2 là mẫu đều 5.5 s, không bám video). Opus ra 5 chu kỳ 10–15 s, khớp biểu đồ tay |
| 2026-12-16 | Bỏ "ứng viên = điểm dừng tay" | Tín hiệu pose quá nhiễu: cứ khoảng 0.12 s có 1 ứng viên, và chọn theo tay dừng lệch 0.3–0.8 s |
| 2026-12-16 | A2 không chắc → giữ mốc A1 (tất định) | Mốc A1 (Opus) lệch 0.07–0.33 s, tốt hơn cách chọn theo tay dừng |
| 2026-12-16 | ~~Excel dạng log~~ | Tạm thời, khi chưa có template |
| 2026-12-17 | **Excel theo `config/TimeStudy_Template.xlsx`** (sheet 1): mỗi video một khung. B = Station (từ tên file: "9." → "Station 9", "S6-1" giữ nguyên), C = mô tả (phần còn lại của tên file). Mỗi dòng là 1 thao tác (thứ tự theo chu kỳ quan sát đầu tiên), D = Type (Hand / Machine / Hand on Machine), E = Category (VA/NNVA/NVA), F..O = OT của chu kỳ 1..10, P = NC Yes/No, Q = NC Freq (người dùng nhập, ô vàng). Dòng tiêu đề F..O = `SUM` mỗi chu kỳ (thay cho `#REF!` của template). Tối thiểu 12 dòng, nhiều hơn thì nới. **Các khung cách nhau đúng 1 dòng mảnh** | Người dùng gửi template 2026-12-17 |
| 2026-12-17 | **Người dùng chọn phương án a:** bỏ mục tiêu ±0.05 s, chấp nhận lệch ≤ 0.3 s so với chuyên gia. Bước A2 tắt mặc định (`config/settings.json` refine=off) | Ít token nhất (khoảng 35k token Opus cho mỗi video 2 phút). ±0.05 s không kiểm chứng được và A2 không chứng minh được giá trị |
| 2026-12-17 | Sheet 2 "Chi tiết (log)" giữ start/end từng lần thao tác | Để truy vết, template không có chỗ cho timestamp |
| 2026-12-17 | Lần thao tác bị cắt bởi đầu/cuối video: chỉ tạo cột chu kỳ khi chu kỳ đó có ít nhất 1 thao tác đầy đủ. Ô bị cắt ghi chữ xám nghiêng kèm comment | Không làm sai thời gian quan sát, nhưng không giấu dữ liệu |
| 2026-12-17 | Thao tác lặp 2 lần trong 1 chu kỳ → cộng dồn vào ô của chu kỳ đó | Template chỉ có 1 ô cho mỗi chu kỳ |
| 2026-12-17 | Hơn 10 chu kỳ: chỉ ghi 10 chu kỳ đầu, kèm ghi chú ở cột R. Đủ dữ liệu ở sheet 2 | Template có 10 cột |
| 2026-12-16 | Tên thao tác tiếng Việt, mức "lấy vít + bắt vít" | Người dùng chốt |
| 2026-12-16 | Frequency NC do người dùng nhập. Phân bổ = Duration ÷ N | Người dùng chốt |

## 9. Câu hỏi còn mở
- ~~Template Excel~~: đã nhận 2026-12-17.
- Type "IMT/EMT" (có trong validation dòng 13–17 của template) chưa dùng. Máy chạy song song đang ghi "Machine".
- ~~Mục tiêu ±0.05 s~~: đã chốt phương án a (2026-12-17).

## 10. Đối chiếu (Bước 4) và bài học (Bước 5), ngày 2026-12-16
| Ở đâu | Đang ra | Phải là | Kết luận |
|---|---|---|---|
| T4: mốc S6 so với GT (Opus tự soi frame) | 0/3 mốc ≤ 0.05 s; lệch +0.13, +0.27, +0.33 s; 3/3 ≤ 0.35 s | Tiêu chí cũ ≥ 90% ≤ 0.05 s; tiêu chí mới ≤ 0.3 s | Cũ: chưa đạt. Mới: 2/3 ≤ 0.3 s, mốc còn lại lệch 0.33 s (mẫu nhỏ) |
| A2 (Sonnet chọn frame) | Lần 1: 13/30 mốc chọn ô giữa. Lần 2: 16/17 mốc trả "?" vì ảnh nhỏ | Chọn được frame chuyển | Chưa đạt |
| A1 Sonnet | Chu kỳ bịa (mẫu đều đặn) | Bám video | Đã đổi sang Opus, đạt về cấu trúc |
| T8 consistency | Chạy lại ra giống hệt (final.json, Excel) | Giống hệt | **Đạt** |

**Nguyên nhân:**
1. Ranh giới giữa hai thao tác liền mạch (đang dán → lật ống) là một *khoảng chuyển tiếp* 0.2–0.5 s, không phải 1 frame. Hai lần soi của cùng một người (Opus) chỉ trùng nhau ở mốc rõ (lật ống).
2. Bấm giờ tay bằng đồng hồ có sai số phản xạ khoảng 0.1–0.3 s, nên "±0.05 s so với bấm tay" không kiểm chứng được nếu không có quy ước mốc.
3. Ảnh ghép đủ rẻ để đạt mục tiêu token thì quá nhỏ để AI thấy chuyển động 1 frame.

**Đề xuất làm lại → người dùng đã chọn (a) ngày 2026-12-17:**
- (a) Đổi tiêu chí thành: "mốc tất định theo frame, lặp lại 0.000 s; độ lệch so với chuyên gia ≤ 0.3 s". Bản hiện tại đáp ứng tiêu chí này.
- (b) Giữ ±0.05 s và tăng chi phí: A2 dùng Opus + ảnh lớn hơn (khoảng 3–4× token A2), kèm quy ước mốc là sự kiện vật lý rõ (chạm/nhả vật). Cần người dùng cung cấp 1 video có bấm giờ tay theo quy ước đó để kiểm chứng.


## 11. Giới hạn đã kiểm chứng (2026-12-17)
- Tính nhất quán dựa trên cache: cùng file video (cùng SHA-256) luôn trả lại đúng kết quả đã lưu trong `results/<id>/`. Bản thân AI chạy lại (`--force`, hoặc máy khác không có `results/`) cho tên thao tác và mốc khác: cùng số chu kỳ/thao tác, mốc lệch phần lớn ≤ 0.5 s, có ô tới khoảng 1.9 s. Vì vậy **không được xóa thư mục `results/`**, và muốn dùng trên máy khác thì chép cả thư mục này theo.
- **Quyết định 2026-12-17 (người dùng):** giữ cơ chế cache, không làm thêm cơ chế cố định kết quả.
