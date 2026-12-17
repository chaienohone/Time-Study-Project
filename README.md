# Time Study Video Analyzer: skill `/time-study` cho Claude Code

Phân tích time study từ video thao tác trên chuyền và xuất Excel. Không cần API key: AI chạy bằng chính gói Claude (Pro) trong Claude Code.

- **Sheet `TimeStudy`** theo đúng `config/TimeStudy_Template.xlsx`:
  - Mỗi video là một khung, các khung cách nhau 1 dòng.
  - Mỗi dòng là một thao tác, gồm: Seq, Description (tiếng Việt), Type, Category, OT chu kỳ 1–10, NC (Yes/No), NC Freq (bạn nhập ở ô vàng).
- **Sheet `Chi tiết (log)`**: từng lần thao tác với start/end (giây) để truy vết.
- Muốn đổi template thì thay file `config/TimeStudy_Template.xlsx`, giữ nguyên bố cục dòng 2–7.
- **Consistency:** cùng một video luôn cho cùng kết quả. Kết quả được lưu theo mã SHA-256 của file video trong `results\`. Muốn phân tích lại thì thêm `--force`.

## Cài đặt (1 lần, Windows)
1. Cài **Python 3.10–3.13** từ python.org (tick "Add python.exe to PATH").
2. Tải project này về (Code → Download ZIP), rồi giải nén, ví dụ vào `D:\TimeStudy`.
3. Nhấp đúp `setup_windows.bat`. Script tạo `.venv`, cài thư viện, rồi chạy kiểm tra `doctor`.
4. Mở **Claude Code Desktop**, chọn thư mục `D:\TimeStudy`.
   - Claude Code cần chạy được lệnh `python` của `.venv`. Nếu skill báo thiếu thư viện, hãy bảo Claude: "dùng `.venv\Scripts\python`".

## Sử dụng
```
/time-study D:\Videos\Tuan50
```
Claude tự chạy hết các bước. File kết quả nằm ở `output\TimeStudy_YYYYMMDD_HHMM.xlsx`. Sau đó nhập **NC Freq** vào các ô vàng của dòng NC = Yes.

## Cách hoạt động (ít token)
| Bước | Ai làm | Token |
|---|---|---|
| Đọc video, tự xoay, theo dõi tay (MediaPipe), tạo ảnh ghép + biểu đồ chuyển động | Python trên máy | 0 |
| Chia chu kỳ / thao tác, đặt tên tiếng Việt, chọn loại động tác | Subagent **Opus** (`ts-segmenter`), xem 4–6 ảnh/phút video | ~ 6–9k token ảnh |
| Chọn frame chuyển chính xác | Subagent **Sonnet** (`ts-refiner`), xem ảnh ghép tinh 15 fps | ~ 2k token/4 mốc |
| VA/NNVA/NVA, Hand/Machine/HoM, NC | Bảng quy tắc cố định `config/rules.json` (tất định) | 0 |
| Rà tên/phân loại | Phiên chính, chỉ đọc bảng chữ | < 1k |

## Độ chính xác: đọc trước khi dùng
- Mốc được đo theo **frame thật** của video, độ phân giải 0.033 s.
- Tuy vậy, kiểm thử trên video mẫu S6 cho thấy mốc chuyển thao tác lệch **0.13–0.33 s** so với mốc tôi tự soi từng frame. Mục tiêu ±0.05 s **chưa đạt**. Chi tiết ở `SPEC.md` §10 và `PLAN.md`.
- Phân chia chu kỳ/thao tác do AI đánh giá. Nên xem nhanh kết quả trước khi dùng cho quyết định quan trọng.

## Lệnh thủ công (khi cần)
```
python -m timestudy status <thư mục>      # xem video nào xong / đang chờ bước nào
python -m timestudy export <thư mục>      # xuất lại Excel từ cache (không tốn token)
python -m timestudy doctor                # kiểm tra cài đặt
python -m pytest -q tests                 # chạy test
python tests\eval_accuracy.py             # đo độ lệch mốc so với ground truth
```

## Cấu trúc
```
.claude/skills/time-study/SKILL.md   quy trình skill
.claude/agents/ts-segmenter.md       subagent chia thao tác (Opus)
.claude/agents/ts-refiner.md         subagent chọn frame (Sonnet)
timestudy/                           code Python (video, track, signals, sheets, pipeline, classify, excel, cli)
config/rules.json                    bảng quy tắc VA/NNVA/NVA, Hand/Machine/HoM, ngưỡng NC
models/                              mô hình MediaPipe Pose (Apache-2.0)
results/, output/, input/            cache, kết quả, video (không đưa lên git; video iPhone có GPS)
```
