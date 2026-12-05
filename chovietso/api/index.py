import cgi
import json
import os
import shutil
from urllib.parse import parse_qs
from agent import execute_pipeline, BASE_DIR, get_default_out_dir

OUT_DIR = get_default_out_dir()
DEFAULT_RAW_DIR = os.path.join(BASE_DIR, "database", "raw")
ALLOWED_DOWNLOADS = {"clean.csv", "quarantine.csv", "duplicates.csv"}
MAX_UPLOAD_BYTES = 20 * 1024 * 1024

def _json_response(start_response, status_code, payload):
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    status_text = f"{status_code} {'OK' if status_code == 200 else 'Error'}"
    headers = [
        ("Content-Type", "application/json; charset=utf-8"),
        ("Content-Length", str(len(body))),
        ("X-Content-Type-Options", "nosniff"),
        ("X-Frame-Options", "DENY"),
        ("Content-Security-Policy", "default-src 'self' 'unsafe-inline'"),
    ]
    start_response(status_text, headers)
    return [body]

def app(environ, start_response):
    method = environ.get("REQUEST_METHOD", "GET").upper()
    path = environ.get("PATH_INFO", "")

    if method == "POST" and path.endswith("/api/run"):
        try:
            length = int(environ.get("CONTENT_LENGTH") or 0)
            if length > MAX_UPLOAD_BYTES:
                return _json_response(start_response, 413, {"error": "Dung lượng tệp vượt quá giới hạn an toàn 20MB"})

            form = cgi.FieldStorage(
                fp=environ["wsgi.input"],
                environ=environ,
                keep_blank_values=True
            )
            mode = form.getvalue("mode", "default")
            active_raw_dir = DEFAULT_RAW_DIR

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

            result = execute_pipeline(
                data_dir=active_raw_dir,
                out_dir=OUT_DIR,
                include_replay=(mode == "replay")
            )
            return _json_response(start_response, 200, result)
        except Exception as exc:
            return _json_response(start_response, 400, {"error": str(exc)})

    if method == "GET" and path.endswith("/api/download"):
        qs = parse_qs(environ.get("QUERY_STRING", ""))
        fname = os.path.basename(qs.get("file", [""])[0])
        if fname not in ALLOWED_DOWNLOADS:
            return _json_response(start_response, 403, {"error": "Truy cập bị từ chối"})
        fpath = os.path.join(OUT_DIR, fname)
        if not os.path.exists(fpath):
            return _json_response(start_response, 404, {"error": "Chưa có dữ liệu xuất. Vui lòng chạy phân tích trước."})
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

    return _json_response(start_response, 404, {"error": "Endpoint không tồn tại"})
