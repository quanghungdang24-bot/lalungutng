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
from urllib.parse import parse_qs

def _wsgi_json(start_response, status_code, payload):
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    reason = {200: "OK", 400: "Bad Request", 401: "Unauthorized", 403: "Forbidden", 404: "Not Found", 413: "Payload Too Large"}.get(status_code, "Error")
    headers = [
        ("Content-Type", "application/json; charset=utf-8"),
        ("Content-Length", str(len(body))),
        ("X-Content-Type-Options", "nosniff"),
        ("X-Frame-Options", "DENY"),
        ("Content-Security-Policy", "default-src 'self' 'unsafe-inline'"),
    ]
    start_response(f"{status_code} {reason}", headers)
    return [body]

def app(environ, start_response):
    method = environ.get("REQUEST_METHOD", "GET").upper()
    path = environ.get("PATH_INFO", "")
    headers_dict = {
        "Authorization": environ.get("HTTP_AUTHORIZATION", ""),
    }

    if method == "GET" and path.endswith("/api/me"):
        user = verify_token(_extract_bearer(headers_dict))
        if not user:
            return _wsgi_json(start_response, 401, {"authenticated": False})
        return _wsgi_json(start_response, 200, {"authenticated": True, "user": user})

    if method == "GET" and path.endswith("/api/download"):
        try:
            _require_auth(headers_dict)
        except PermissionError as exc:
            return _wsgi_json(start_response, 401, {"error": str(exc)})
        qs = parse_qs(environ.get("QUERY_STRING", ""))
        fname = os.path.basename(qs.get("file", [""])[0])
        if fname not in ALLOWED_DOWNLOADS:
            return _wsgi_json(start_response, 403, {"error": "Truy cập bị từ chối"})
        fpath = os.path.join(OUT_DIR, fname)
        if not os.path.exists(fpath):
            return _wsgi_json(start_response, 404, {"error": "Chưa có dữ liệu xuất"})
        with open(fpath, "rb") as f:
            data = f.read()
        headers = [
            ("Content-Type", "text/csv; charset=utf-8"),
            ("Content-Disposition", f'attachment; filename="{fname}"'),
            ("Content-Length", str(len(data))),
            ("X-Content-Type-Options", "nosniff"),
        ]
        start_response("200 OK", headers)
        return [data]

    if method == "POST" and (path.endswith("/api/login") or path.endswith("/api/register")):
        try:
            length = int(environ.get("CONTENT_LENGTH") or 0)
            if length > MAX_UPLOAD_BYTES:
                return _wsgi_json(start_response, 413, {"error": "Dung lượng vượt quá giới hạn an toàn"})
            raw = environ["wsgi.input"].read(length).decode("utf-8", errors="ignore")
            data = json.loads(raw) if raw else {}
            action = "login" if path.endswith("/api/login") else "register"
            res = handle_auth_action(action, data)
            return _wsgi_json(start_response, 200, res)
        except Exception as exc:
            return _wsgi_json(start_response, 400, {"error": str(exc)})

    if method == "POST" and path.endswith("/api/run"):
        try:
            length = int(environ.get("CONTENT_LENGTH") or 0)
            if length > MAX_UPLOAD_BYTES:
                return _wsgi_json(start_response, 413, {"error": "Dung lượng vượt quá giới hạn an toàn 20MB"})
            _require_auth(headers_dict)

            ctype = environ.get("CONTENT_TYPE", "")
            mode = "default"
            completed_label = "COMPLETED"
            cancelled_label = "CANCELLED"
            compare_year = "2025"
            active_raw_dir = DEFAULT_RAW_DIR

            if "multipart/form-data" in ctype:
                form = cgi.FieldStorage(fp=environ["wsgi.input"], environ=environ, keep_blank_values=True)
                mode = form.getvalue("mode", "default")
                completed_label = form.getvalue("completed_label", "COMPLETED")
                cancelled_label = form.getvalue("cancelled_label", "CANCELLED")
                compare_year = form.getvalue("compare_year", "2025")

                if mode == "upload" and "files" in form:
                    tmp_raw = "/tmp/chovietso_raw"
                    os.makedirs(tmp_raw, exist_ok=True)
                    if os.path.exists(DEFAULT_RAW_DIR):
                        for fn in os.listdir(DEFAULT_RAW_DIR):
                            src_f = os.path.join(DEFAULT_RAW_DIR, fn)
                            if os.path.isfile(src_f):
                                shutil.copy2(src_f, os.path.join(tmp_raw, fn))
                    items = form["files"]
                    if not isinstance(items, list):
                        items = [items]
                    for item in items:
                        if getattr(item, "filename", None):
                            safe_name = os.path.basename(item.filename)
                            if safe_name.endswith(".csv"):
                                with open(os.path.join(tmp_raw, safe_name), "wb") as f:
                                    f.write(item.file.read())
                    active_raw_dir = tmp_raw
            else:
                raw = environ["wsgi.input"].read(length).decode("utf-8", errors="ignore")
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
            return _wsgi_json(start_response, 200, result)
        except PermissionError as exc:
            return _wsgi_json(start_response, 401, {"error": str(exc)})
        except Exception as exc:
            return _wsgi_json(start_response, 400, {"error": str(exc)})

    return _wsgi_json(start_response, 404, {"error": "Endpoint không tồn tại"})
