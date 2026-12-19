"""Loopback preview for the default customer page directory."""
import http.client
import re
import subprocess
import sys
import tempfile
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HOST = "127.0.0.1"
PORT = 48763
ROOT = Path(tempfile.gettempdir()).resolve() / "timus-pages"
VERSION = b"kary-customer-v1"


class Preview(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        if self.headers.get("Host") != "%s:%d" % self.server.server_address:
            return self.send_error(403)
        if self.path == "/health":
            content, mime = VERSION, "text/plain"
        elif re.fullmatch(r"/(customer-[0-9a-f]{8}\.html|timus-cred\.js)", self.path):
            path = ROOT / self.path[1:]
            if path.is_symlink():
                return self.send_error(404)
            try:
                content = path.read_bytes()
            except OSError:
                return self.send_error(404)
            mime = "text/html" if path.suffix == ".html" else "application/javascript"
        else:
            return self.send_error(404)
        self.send_response(200)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header("X-Frame-Options", "DENY")
        self.end_headers()
        self.wfile.write(content)


def ready():
    conn = http.client.HTTPConnection(HOST, PORT, timeout=0.2)
    try:
        conn.request("GET", "/health")
        response = conn.getresponse()
        if response.status != 200 or response.read(64) != VERSION:
            raise ValueError("预览端口 48763 已被其他服务占用")
        return True
    except ConnectionRefusedError:
        return False
    except http.client.HTTPException as exc:
        raise ValueError("预览服务响应异常") from exc
    finally:
        conn.close()


def launch(page):
    if not ready():
        proc = subprocess.Popen([sys.executable, str(Path(__file__).resolve())],
                                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL, start_new_session=True)
        deadline = time.monotonic() + 2
        while not ready():
            if proc.poll() is not None or time.monotonic() >= deadline:
                if ready():
                    break
                raise ValueError("预览服务启动失败，请检查端口 48763")
            time.sleep(0.02)
    return "http://%s:%d/%s" % (HOST, PORT, Path(page).name)


if __name__ == "__main__":
    ThreadingHTTPServer((HOST, PORT), Preview).serve_forever()
