# Data Analytics Agent · Chợ Việt Số (DA301 - Đề 04)

## Tài khoản đăng nhập mẫu
- **Tài khoản Admin:**
  - Tên đăng nhập: `admin`
  - Mật khẩu: `Admin@2026`
  - Quyền: Quản trị viên (`admin`)
- **Tài khoản Người dùng Demo:**
  - Tên đăng nhập: `demo`
  - Mật khẩu: `Demo@2026`
  - Quyền: Người dùng (`user`)

Bạn cũng có thể bấm **Đăng nhập / Đăng ký** ngay trên giao diện web để tạo tài khoản mới. Khi chạy trên Vercel Serverless, hệ thống tự động lưu tài khoản mới vào `/tmp/chovietso_config/users.json` để tránh lỗi read-only trên `/var/task`.

## Các bước giao diện trên Web
1. **Nạp dữ liệu:** Kéo thả hoặc chọn tệp CSV / dùng dữ liệu mẫu giả lập.
2. **Ánh xạ cột và quy ước:** Cấu hình giá trị hoàn tất, hủy, kiểu giá vốn và năm so sánh.
3. **Chạy Agent:** Kích hoạt luồng 4 Skills (`Skill 1` -> `Skill 4`) kèm các chốt kiểm tra (`CP1` -> `CP4`).
4. **Kết quả:** Xem đối soát dòng, KPI, bảng chẩn đoán Quý III vs Quý IV và tải `clean.csv`, `quarantine.csv`, `duplicates.csv`.
5. **Phân tích theo bộ dữ liệu chuẩn Chợ Việt Số:** Nạp bộ CSV chuẩn để kiểm tra và phân tích độc lập.

## Chạy cục bộ (macOS / Linux)
```bash
bash start_localhost.sh
```
Truy cập: `http://127.0.0.1:8000`
