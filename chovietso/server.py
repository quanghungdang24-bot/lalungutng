import os, json, cgi
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
from agent import execute_pipeline, BASE_DIR, get_default_out_dir

WEB_DIR = os.path.join(BASE_DIR, "web")
RAW_DIR = os.path.join(BASE_DIR, "database", "raw")
OUT_DIR = get_default_out_dir()
ALLOWED_DOWNLOADS = {"clean.csv", "quarantine.csv", "duplicates.csv"}
MAX_UPLOAD_BYTES = 20 * 1024 * 1024

class SecureHandler(BaseHTTPRequestHandler):
    def _set_security_headers(self, content_type="text/html; charset=utf-8", status=200):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Content-Security-Policy", "default-src 'self' 'unsafe-inline'")
        self.end_headers()

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path

        if path in ("/", "/index.html"):
            self._serve_static("index.html", "text/html; charset=utf-8")
        elif path == "/style.css":
            self._serve_static("style.css", "text/css; charset=utf-8")
        elif path == "/app.js":
            self._serve_static("app.js", "application/javascript; charset=utf-8")
        elif path == "/api/download":
            qs = parse_qs(parsed.query)
            fname = os.path.basename(qs.get("file", [""])[0])
            if fname not in ALLOWED_DOWNLOADS:
                self._set_security_headers("application/json", 403)
                self.wfile.write(b'{"error":"Truy cap bi tu choi"}')
                return
            fpath = os.path.join(OUT_DIR, fname)
            if not os.path.exists(fpath):
                self._set_security_headers("application/json", 404)
                self.wfile.write(b'{"error":"Chua co du lieu xuat"}')
                return
            self.send_response(200)
            self.send_header("Content-Type", "text/csv; charset=utf-8")
            self.send_header("Content-Disposition", f'attachment; filename="{fname}"')
            self.end_headers()
            with open(fpath, "rb") as f:
                self.wfile.write(f.read())
        else:
            self._set_security_headers("text/plain", 404)
            self.wfile.write(b"Not Found")

    def do_POST(self):
        if self.path != "/api/run":
            self._set_security_headers("application/json", 404)
            self.wfile.write(b'{"error":"Endpoint khong ton tai"}')
            return

        content_length = int(self.headers.get("Content-Length", 0))
        if content_length > MAX_UPLOAD_BYTES:
            self._set_security_headers("application/json", 413)
            self.wfile.write(b'{"error":"Dung luong vuot qua gioi han an toan 20MB"}')
            return

        try:
            form = cgi.FieldStorage(
                fp=self.rfile, headers=self.headers,
                environ={"REQUEST_METHOD": "POST", "CONTENT_TYPE": self.headers["Content-Type"]}
            )
            mode = form.getvalue("mode", "default")
            if mode == "upload" and "files" in form:
                os.makedirs(RAW_DIR, exist_ok=True)
                items = form["files"]
                if not isinstance(items, list):
                    items = [items]
                for item in items:
                    if item.filename:
                        safe_name = os.path.basename(item.filename)
                        if safe_name.endswith(".csv"):
                            with open(os.path.join(RAW_DIR, safe_name), "wb") as f:
                                f.write(item.file.read())

            result = execute_pipeline(include_replay=(mode == "replay"))
            self._set_security_headers("application/json", 200)
            self.wfile.write(json.dumps(result, ensure_ascii=False).encode("utf-8"))
        except Exception as e:
            self._set_security_headers("application/json", 400)
            self.wfile.write(json.dumps({"error": str(e)}, ensure_ascii=False).encode("utf-8"))

    def _serve_static(self, filename, ctype):
        fpath = os.path.join(WEB_DIR, filename)
        self._set_security_headers(ctype, 200)
        with open(fpath, "rb") as f:
            self.wfile.write(f.read())

if __name__ == "__main__":
    server = HTTPServer(("127.0.0.1", 8000), SecureHandler)
    print("Dang chay Chovietso tai http://127.0.0.1:8000")
    server.serve_forever()
