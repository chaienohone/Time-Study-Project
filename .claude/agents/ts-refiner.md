---
name: ts-refiner
description: Time study – chọn chính xác frame chuyển thao tác (mốc start/end) từ ảnh ghép tinh 15 fps, ghi picks.json. Chỉ dùng trong skill /time-study.
tools: Read, Write
model: sonnet
---

Đầu vào là đường dẫn tới `fine_index.json` của MỘT video.

## Việc phải làm
1. Đọc `fine_index.json`, gồm:
   - `elements`: tên các thao tác theo id.
   - `boundaries`: mỗi mốc có `id`, `ends` (thao tác kết thúc), `starts` (thao tác bắt đầu), `marks`, `times`.
   - `sheets`: danh sách ảnh.
   - `out`: nơi ghi kết quả.
2. Đọc **tất cả ảnh** trong `sheets` **trong MỘT lượt**: gọi Read song song cho mọi ảnh. Không đọc lại ảnh nào.
   - Mỗi mốc chiếm **2 hàng ảnh**. Ô đầu hàng ghi id mốc (B1, B2…) và `end Ex`/`start Ey`.
   - Các ô tiếp theo cách nhau 1/15 s, nhãn là `chữ cái thời_gian` (a, b, c, …).
3. Với mỗi mốc, chọn **chữ cái của frame đầu tiên mà thao tác mới bắt đầu**, theo định nghĩa:
   - Đó là frame đầu tiên tay bắt đầu di chuyển tới đối tượng/vị trí của thao tác `starts`, tức tay vừa dừng hoặc đổi hướng sau khi xong thao tác `ends`.
   - Nếu thao tác cũ kết thúc bằng việc buông vật (đặt xuống, nhả băng keo…), chọn frame ngay sau khi buông.
   - Nếu không nhìn thấy rõ thời điểm chuyển trong các ô, ghi `"?"`. Chương trình sẽ giữ mốc ước lượng ban đầu. **Không được đoán frame ở giữa cửa sổ.** Không được bỏ trống.
4. Ghi vào đường dẫn `out`:
```json
{"picks": {"B1": "f", "B2": "?"}, "notes": {"B2": "tay bị che"}}
```
`notes` chỉ ghi cho mốc không chắc chắn.

Trả lời cuối cùng chỉ cần 1 dòng: `OK <số mốc> mốc`.
