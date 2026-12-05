import json
import os
import shutil
from modules.auth_manager import login_user, register_user, verify_token
from agent import execute_pipeline, BASE_DIR, get_default_out_dir

USERS_PATH = os.path.join(BASE_DIR, "config", "users.json")
DEFAULT_RAW_DIR = os.path.join(BASE_DIR, "database", "raw")
OUT_DIR = get_default_out_dir()
ALLOWED_DOWNLOADS = {"clean.csv", "quarantine.csv", "duplicates.csv"}
MAX_UPLOAD_BYTES = 20 * 1024 * 1024

def _extract_bearer(headers_dict):
    auth = headers_dict.get("Authorization") or headers_dict.get("HTTP_AUTHORIZATION") or ""
    if auth.lower().startswith("bearer "):
        return auth[7:].strip()
    return ""

def _require_auth(headers_dict):
    token = _extract_bearer(headers_dict)
    user = verify_token(token)
    if not user:
        raise PermissionError("Vui lòng đăng nhập tài khoản (Admin hoặc Demo) trước khi kích hoạt Agent.")
    return user

def handle_auth_action(action: str, body_data: dict):
    if action == "login":
        return login_user(USERS_PATH, body_data.get("username", ""), body_data.get("password", ""))
    if action == "register":
        return register_user(
            USERS_PATH,
            body_data.get("username", ""),
            body_data.get("password", ""),
            body_data.get("full_name", "")
        )
    raise ValueError("Hành động xác thực không hợp lệ.")

import cgi
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs

WEB_DIR = os.path.join(BASE_DIR, "web")
RAW_DIR = DEFAULT_RAW_DIR

class SecureHandler(BaseHTTPRequestHandler):
    def _send_json(self, status_code, payload):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status_code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Content-Security-Policy", "default-src 'self' 'unsafe-inline'")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path

        if path in ("/", "/index.html"):
            self._serve_static("index.html", "text/html; charset=utf-8")
        elif path == "/style.css":
            self._serve_static("style.css", "text/css; charset=utf-8")
        elif path == "/app.js":
            self._serve_static("app.js", "application/javascript; charset=utf-8")
        elif path == "/api/me":
            token = _extract_bearer(dict(self.headers))
            user = verify_token(token)
            if not user:
                self._send_json(401, {"authenticated": False})
            else:
                self._send_json(200, {"authenticated": True, "user": user})
        elif path == "/api/download":
            try:
                _require_auth(dict(self.headers))
            except PermissionError as exc:
                self._send_json(401, {"error": str(exc)})
                return
            qs = parse_qs(parsed.query)
            fname = os.path.basename(qs.get("file", [""])[0])
            if fname not in ALLOWED_DOWNLOADS:
                self._send_json(403, {"error": "Truy cập bị từ chối"})
                return
            fpath = os.path.join(OUT_DIR, fname)
            if not os.path.exists(fpath):
                self._send_json(404, {"error": "Chưa có dữ liệu xuất"})
                return
            with open(fpath, "rb") as f:
                data = f.read()
            self.send_response(200)
            self.send_header("Content-Type", "text/csv; charset=utf-8")
            self.send_header("Content-Disposition", f'attachment; filename="{fname}"')
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
        else:
            self.send_response(404)
            self.end_headers()
            self.wfile.write(b"Not Found")

    def do_POST(self):
        content_length = int(self.headers.get("Content-Length", 0))
        if content_length > MAX_UPLOAD_BYTES:
            self._send_json(413, {"error": "Dung lượng vượt quá giới hạn an toàn 20MB"})
            return

        ctype = self.headers.get("Content-Type", "")
        if self.path in ("/api/login", "/api/register"):
            try:
                raw = self.rfile.read(content_length).decode("utf-8", errors="ignore")
                data = json.loads(raw) if raw else {}
                action = "login" if self.path == "/api/login" else "register"
                res = handle_auth_action(action, data)
                self._send_json(200, res)
            except Exception as exc:
                self._send_json(400, {"error": str(exc)})
            return

        if self.path == "/api/run":
            try:
                _require_auth(dict(self.headers))
                mode = "default"
                completed_label = "COMPLETED"
                cancelled_label = "CANCELLED"
                compare_year = "2025"
                active_raw_dir = RAW_DIR

                if "multipart/form-data" in ctype:
                    form = cgi.FieldStorage(
                        fp=self.rfile, headers=self.headers,
                        environ={"REQUEST_METHOD": "POST", "CONTENT_TYPE": ctype}
                    )
                    mode = form.getvalue("mode", "default")
                    completed_label = form.getvalue("completed_label", "COMPLETED")
                    cancelled_label = form.getvalue("cancelled_label", "CANCELLED")
                    compare_year = form.getvalue("compare_year", "2025")

                    if mode == "upload" and "files" in form:
                        os.makedirs(RAW_DIR, exist_ok=True)
                        items = form["files"]
                        if not isinstance(items, list):
                            items = [items]
                        for item in items:
                            if getattr(item, "filename", None):
                                safe_name = os.path.basename(item.filename)
                                if safe_name.endswith(".csv"):
                                    with open(os.path.join(RAW_DIR, safe_name), "wb") as f:
                                        f.write(item.file.read())
                else:
                    raw = self.rfile.read(content_length).decode("utf-8", errors="ignore")
                    payload = json.loads(raw) if raw else {}
                    mode = payload.get("mode", "default")
                    completed_label = payload.get("completed_label", "COMPLETED")
                    cancelled_label = payload.get("cancelled_label", "CANCELLED")
                    compare_year = payload.get("compare_year", "2025")

                result = execute_pipeline(
                    data_dir=active_raw_dir,
                    out_dir=OUT_DIR,
                    include_replay=(mode == "replay"),
                    completed_label=completed_label,
                    cancelled_label=cancelled_label,
                    compare_year=compare_year,
                )
                self._send_json(200, result)
            except PermissionError as exc:
                self._send_json(401, {"error": str(exc)})
            except Exception as exc:
                self._send_json(400, {"error": str(exc)})
            return

        self._send_json(404, {"error": "Endpoint không tồn tại"})

    def _serve_static(self, filename, ctype):
        fpath = os.path.join(WEB_DIR, filename)
        with open(fpath, "rb") as f:
            data = f.read()
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.end_headers()
        self.wfile.write(data)

if __name__ == "__main__":
    server = HTTPServer(("127.0.0.1", 8000), SecureHandler)
    print("Dang chay Chovietso tai http://127.0.0.1:8000")
    server.serve_forever()
