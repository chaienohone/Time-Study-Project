---
name: time-study
description: Phân tích time study từ video thao tác trên chuyền lắp ráp. Nhận một thư mục video và xuất Excel gồm từng thao tác, mốc start/end, thời gian, VA/NNVA/NVA, Hand/Machine/HoM, Cyclic/NC. Dùng khi người dùng gõ /time-study <thư mục> hoặc nhờ bấm giờ/time study video.
argument-hint: <thư mục video hoặc file video> [--force]
---

# /time-study

Đầu vào: `$ARGUMENTS`, là đường dẫn thư mục video hoặc một file video. Có thể kèm `--force` để phân tích lại từ đầu.

Nguyên tắc tiết kiệm token, phải tuân thủ:
- **Phiên chính KHÔNG đọc ảnh và KHÔNG xem video.** Chỉ subagent mới đọc ảnh.
- Chỉ đọc output JSON ngắn của lệnh Python. Không đọc `track.npz`, không đọc ảnh, không mở file trong `results/` (trừ khi có lỗi).
- Video có `status: done` là đã có kết quả trong cache. **Không phân tích lại** (đảm bảo cùng video luôn cho cùng kết quả). Chỉ khi người dùng ghi rõ `--force` mới phân tích lại.

Mọi lệnh chạy từ thư mục gốc của project này bằng Python của môi trường ảo: `.venv\Scripts\python -m timestudy ...` trên Windows (`.venv/bin/python` trên macOS/Linux). Nếu chưa có `.venv`, bảo người dùng chạy `setup_windows.bat` trước. Bên dưới, `python` có nghĩa là Python đó.

## Bước 1: Chuẩn bị (Python, 0 token AI)
```
python -m timestudy prep "<đường dẫn>" [--force]
```
- Lệnh trả JSON `videos: [{name, id, status}]`. Mỗi video 1 phút mất khoảng 1–2 phút CPU.
- Video `status: error`: ghi lại tên và lỗi để báo cuối cùng, rồi bỏ qua video đó.

## Bước 2: Chia thao tác (subagent `ts-segmenter`, Opus, xem ảnh)
Với **mỗi** video `status: need_coarse`, gọi Agent `subagent_type: ts-segmenter` với prompt đúng 1 dòng:
```
overview.json: <thư mục project>/results/<id>/overview.json
```
- Chạy tuần tự, hoặc tối đa 2 video song song (gói Pro có giới hạn).
- **Dự phòng** khi Agent báo không có `ts-segmenter`: gọi Agent với `subagent_type: general-purpose` và **`model: opus`** (bắt buộc), với prompt:
  ```
  Đọc file <thư mục project>/.claude/agents/ts-segmenter.md (bỏ qua phần YAML đầu file) và làm đúng hướng dẫn trong đó. Chỉ dùng Read và Write.
  overview.json: <thư mục project>/results/<id>/overview.json
  ```
  Ghi vào báo cáo cuối: "đã dùng agent dự phòng". Agent dự phòng tốn token hơn khoảng 2 lần.
- Sau đó chạy `python -m timestudy fine <id>`:
  - Exit code 2 nghĩa là coarse.json sai schema. Gửi nguyên thông báo lỗi lại cho subagent đó (SendMessage) để nó sửa file. Tối đa 2 lần.

## Bước 3: Chọn frame chính xác (tùy chọn)
Xem output của lệnh `fine`:
- `status: need_finalize` (mặc định, `config/settings.json` có `refine: off`): bỏ qua bước này. Mốc lấy theo A1.
- `status: need_picks`: gọi Agent `subagent_type: ts-refiner`, đặt `model` = giá trị `refine_model` (`sonnet` hoặc `opus`). Nếu không có `ts-refiner` thì dùng dự phòng giống bước 2, với file `ts-refiner.md`. Prompt:
```
fine_index.json: <thư mục project>/results/<id>/fine_index.json
```

Sau đó chạy `python -m timestudy finalize <id>`. Lỗi schema thì xử lý như bước 2.

## Bước 4: Rà phân loại (phiên chính, chỉ đọc chữ)
```
python -m timestudy table <id>
```
Đọc bảng (vài dòng). Chỉ ghi `results/<id>/review.json` khi có một trong các trường hợp sau:
- Tên thao tác không phải tiếng Việt, hoặc không bắt đầu bằng động từ.
- `action_type` rõ ràng sai so với tên. Ví dụ: tên "Bắt vít" nhưng loại `get`. Phân loại theo Lean: VA là biến đổi sản phẩm, NNVA là cần thiết nhưng không biến đổi, NVA là lãng phí.
- Có dòng `AMBIGUOUS` (action_type `other`): phải chọn lại loại cụ thể.

Định dạng file (chỉ ghi các element cần sửa):
```json
{"elements": {"E3": {"action_type": "hold_position", "name": "Lật ống + lấy carton đầu 2"}}}
```
Rồi chạy lại `python -m timestudy finalize <id>`. Nếu không có gì cần sửa thì không ghi file.

## Bước 5: Xuất Excel
```
python -m timestudy export "<đường dẫn>"
```
Báo cho người dùng biết:
- Đường dẫn file Excel.
- Số video đã xong, video lỗi, video dùng lại cache.
- Các cảnh báo (fps thấp, không phát hiện người).

Nhắc người dùng nhập **NC Freq** vào các ô vàng (dòng có NC = Yes) ở sheet `TimeStudy`. Start/end chi tiết nằm ở sheet `Chi tiết (log)`.
