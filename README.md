# Campaign Portal

Campaign Portal là ứng dụng Flask nhỏ để theo dõi các chiến dịch, trạng thái và nội dung trao đổi liên quan.

## Chức năng

- Đăng nhập bằng tài khoản lưu trong SQLite.
- Hiển thị danh sách chiến dịch và trang chi tiết.
- Phân quyền giao diện theo vai trò người dùng.
- Đồng bộ bình luận GitHub cho chiến dịch được cấu hình.
- Lưu cache dữ liệu đã đồng bộ tại thư mục `data/`.

## Chạy local

```powershell
cd campaign_dashboard
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
python app.py
```

Mở `http://127.0.0.1:5000/login` trong trình duyệt.

## Chạy bằng Docker

Cài Docker Desktop, sau đó tạo file `.env` từ `.env.example` và điền hai giá trị cấu hình server. Không đưa file `.env` lên Git.

```powershell
cd campaign_dashboard
Copy-Item .env.example .env
docker compose up --build -d
```

Mở `http://127.0.0.1:5000`. Dừng container bằng `docker compose down`; theo dõi log bằng `docker compose logs -f`.

## Cấu trúc dữ liệu

- `data/challenge.db`: SQLite lưu tài khoản và thông tin chiến dịch.
- `data/github_comments.json`: cache bình luận GitHub.
- `data/campaign_content.enc.json`: nội dung chiến dịch được mã hoá, chỉ server giải mã theo cấu hình môi trường.

## Cấu hình môi trường

Không commit file `.env`. Khi triển khai, đặt các cấu hình nhạy cảm bằng biến môi trường hoặc công cụ quản lý secrets của server. `FLASK_SECRET_KEY` và `CTF_PAYLOAD_KEY` phải là giá trị riêng, không để trong image hoặc repository.

## Triển khai

SQLite phù hợp cho local/demo. Với hệ thống production nhiều người dùng hoặc nhiều máy chủ, nên dùng database server chuyên dụng, HTTPS và cơ chế quản lý secrets phù hợp.

# URL

aHR0cHM6Ly9zaWxlbnQtc2lnbmFsLm1lZGlhLWxpbmsub25saW5lLw==
