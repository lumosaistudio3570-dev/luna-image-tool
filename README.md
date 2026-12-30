# LUNA Image Tool

Nén hàng loạt ảnh về đúng số KB bạn cần, đổi tên theo thứ tự. Ảnh không rời khỏi máy.

**Dùng ngay, không cần cài:** https://lumosaistudio3570-dev.github.io/luna-image-tool/

![Giao diện sau khi nén 5 ảnh](anh-man-hinh.jpg)

## Làm được gì

- Nhập 100 KB, mỗi ảnh ra nhẹ hơn hoặc bằng 100 KB. Ảnh vốn đã nhẹ thì giữ nguyên.
- Kéo thả ảnh hoặc cả thư mục, hoặc dán bằng Ctrl+V.
- Xuất JPG hoặc WebP (WebP giữ được nền trong suốt).
- Giới hạn cạnh dài, giữ tên cũ hoặc đánh số lại.
- Chế độ "đúng chính xác số KB" cho những nơi bắt buộc.

## Hai cách dùng

**Trình duyệt:** mở đường dẫn ở trên, dùng được cả trên điện thoại. Kiểu ảnh đọc được tuỳ trình duyệt (TIFF thường không được).

**Windows:** [tải tệp ZIP ở trang LUNA](https://luna-ai-market.luna-ai-market.workers.dev/product/luna-image-tool), giải nén rồi mở `LUNA_Image_Tool.exe`. Không cần cài đặt, Python hay Internet. Bản này đọc được nhiều kiểu ảnh hơn, lưu thẳng vào thư mục và kèm báo cáo CSV. Tệp chưa có chữ ký số nên Windows có thể cảnh báo.

**Chạy từ mã nguồn:** mở `MO_LUNA.bat` (lần đầu cần Internet để tải Flask và Pillow), hoặc:

```bash
pip install -r requirements.txt
python app.py
```

## Bản 4.0 sửa gì so với 3.0.7

| Trước | Nay |
|---|---|
| Khung ghi "Kéo thả ảnh vào đây", thả vào thì báo hãy dùng nút | Kéo thả chạy thật |
| Ảnh 24.598 byte "nén" thành 204.800 byte, trong đó 168.766 byte rỗng | Ảnh đã nhẹ thì giữ nguyên |
| PNG xám 16 bit ra gần như trắng xoá (99,6% điểm ảnh) | Ra đúng sắc độ |
| Đang mở báo cáo trong Excel thì phần mềm kẹt, không bấm chạy lại được | Ghi báo cáo sang tên khác |
| Thư mục lưu sai hoặc bỏ trống ô số: bấm chạy không thấy gì | Nói rõ sai ở đâu |
| Bấm đúp nút chạy thành hai lượt cùng lúc | Chỉ chạy một lượt |
| Bỏ mất hồ sơ màu của ảnh (Display P3, Adobe RGB) nên màu có thể lệch | Đổi về sRGB trước khi nén |
| Trang web lạ có thể gửi lệnh tới phần mềm đang chạy | Chỉ nhận lệnh từ chính nó |

Khi phải nén rất mạnh, bản mới thu nhỏ ảnh thay vì ép chất lượng xuống đáy. Đo bằng SSIM trên một ảnh chụp 2880×1800 nén còn 30 KB: 0,890 lên 0,953. Với hình vẽ nét, kết quả gần như ngang bản cũ.

## Chưa làm được

- Ảnh động chỉ lấy khung đầu tiên.
- Chưa đọc HEIC của iPhone trên Windows.

## Đóng gói tệp .exe

```bash
pip install -r requirements.txt pyinstaller
python dong_goi.py
```

## Kiểm thử

```bash
python -m unittest discover -s tests
node --test tests/*.mjs
```

## English

Batch-compress images to a size limit in KB, right in your browser or as a small local Windows app. Nothing is uploaded. Interface in Vietnamese. `nen.py` (Pillow) and `web/nen.js` (Canvas) hold the engine and can be used on their own.

## Giấy phép

MIT. Tác giả gốc: NQP. Bản 4.0 được sửa cùng Claude trong phim hoạt hình [LUNA Genesis](https://luna-ai-market.luna-ai-market.workers.dev/).
