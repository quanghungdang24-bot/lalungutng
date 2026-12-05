# Data Analytics Agent · Chợ Việt Số (có đăng nhập)

Trang web phân tích đơn hủy và hiệu quả bán hàng, so sánh quý III với quý IV. Phần phân tích chạy ngay trong trình duyệt. Máy chủ Node.js đi kèm lo phần đăng nhập và lưu các lần chạy.

## Cấu trúc

| Tệp | Vai trò |
|---|---|
| `index.html` | Giao diện (vàng chanh và trắng), có hộp đăng nhập |
| `server.js` | Máy chủ: đăng nhập, phiên, lưu lần chạy, phát trang web |
| `package.json` | Khai báo dự án, không cần cài thư viện nào |
| `data/` | Tự tạo khi chạy: `users.json` và thư mục `runs/` |

## Yêu cầu

Node.js phiên bản 18 trở lên. Không cần `npm install`.

## Chạy

```bash
node server.js
```

Mở http://127.0.0.1:3000 rồi đăng nhập.

Lần chạy đầu tiên, máy chủ tạo tài khoản `admin` với mật khẩu ngẫu nhiên và in ra màn hình **một lần duy nhất**. Hãy lưu lại, hoặc đặt mật khẩu mới ngay:

```bash
node server.js adduser admin admin
```

> Mở trực tiếp `index.html` bằng cách bấm đúp thì **không có đăng nhập** (thanh trên cùng báo "Chưa bật đăng nhập"). Phải mở qua máy chủ ở trên.

## Quản lý người dùng

```bash
node server.js adduser <tên> [admin|analyst]   # thêm mới hoặc đặt lại mật khẩu (sẽ hỏi mật khẩu, tối thiểu 8 ký tự)
node server.js deluser <tên>                   # xóa
node server.js users                           # liệt kê
```

Tên đăng nhập gồm 3 đến 40 ký tự: chữ, số, dấu `.` `_` `-`.

| Vai trò | Quyền |
|---|---|
| `admin` | Dùng mọi chức năng và xóa các lần chạy đã lưu |
| `analyst` | Chạy phân tích, lưu và xem các lần chạy |

## Cách đăng nhập hoạt động

- Mật khẩu được băm bằng scrypt kèm muối riêng, lưu trong `data/users.json` (chỉ chủ tệp đọc được). Không lưu mật khẩu gốc.
- Sau khi đăng nhập, trình duyệt nhận cookie phiên `HttpOnly`, `SameSite=Strict`. Phiên hết hạn sau 2 giờ hoặc khi bấm Đăng xuất.
- Sai mật khẩu 5 lần (cùng địa chỉ IP và tên) thì bị khóa 5 phút.
- Các yêu cầu ghi dữ liệu phải kèm tiêu đề `X-Requested-With: fetch` mà trang tự gửi, để chặn gọi chéo trang.
- Khi chưa đăng nhập, hộp đăng nhập phủ kín trang và phần nội dung phía sau bị khóa thao tác. Mọi API lưu và đọc lần chạy trả lỗi 401 nếu không có phiên hợp lệ.

## Lưu các lần chạy

Tab "Cơ sở dữ liệu" trong phần Kết quả có nút **Lưu lần chạy này**, danh sách các lần đã lưu và bảng đối soát số dòng, doanh thu giữa trình duyệt và máy chủ. Dữ liệu ghi vào `data/runs/` dạng tệp JSON, mỗi mã giao dịch chỉ được ghi một lần trong một lần chạy.

## Cấu hình (biến môi trường)

| Biến | Mặc định | Ý nghĩa |
|---|---|---|
| `PORT` | `3000` | Cổng |
| `HOST` | `127.0.0.1` | Chỉ nhận kết nối từ máy này. Đặt `0.0.0.0` để máy khác truy cập được |
| `COOKIE_SECURE` | tắt | Đặt `1` khi chạy sau HTTPS để cookie có cờ `Secure` |
| `TRUST_PROXY` | tắt | Đặt `1` khi đứng sau proxy (nginx, Caddy…) để lấy đúng IP và biết kết nối HTTPS |

Ví dụ: `HOST=0.0.0.0 PORT=8080 node server.js`

## Lưu ý khi đưa lên mạng

- Dùng HTTP thì mật khẩu đi qua mạng dưới dạng văn bản thường. Khi mở cho người khác truy cập, hãy đặt máy chủ sau proxy HTTPS rồi đặt `COOKIE_SECURE=1` và `TRUST_PROXY=1`.
- Phiên và bộ đếm khóa đăng nhập nằm trong bộ nhớ, nên khởi động lại máy chủ là mọi người phải đăng nhập lại.
- Phần phân tích chạy trong trình duyệt, nên trang `index.html` tự nó không chứa dữ liệu nhạy cảm. Việc bảo vệ nằm ở API lưu và đọc các lần chạy.
- Nên sao lưu thư mục `data/` định kỳ.
