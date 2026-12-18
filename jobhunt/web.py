# -*- coding: utf-8 -*-
"""本地控制台服务：实时筛选 + Agent 采集 + 导出 HTML。

只监听 127.0.0.1；所有 /api/* 的 POST 校验 Origin，防止别的网页偷偷调本地接口。
"""
from __future__ import annotations

import json
import os
import threading
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote, urlparse

from . import query, store
from .report import build_filtered_html
from .webui import PAGE
from . import config

MAX_BODY = 256 * 1024
_export_lock = threading.Lock()
KEEP_EXPORTS = 20


class Handler(BaseHTTPRequestHandler):
    server_version = "JobRadar/1.0"

    # ---------- 基础 ----------
    def log_message(self, fmt, *args):  # 安静点，别刷屏
        pass

    def _json(self, obj, code: int = 200) -> None:
        data = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def _html(self, text: str, code: int = 200) -> None:
        data = text.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def _origin_ok(self) -> bool:
        origin = self.headers.get("Origin") or self.headers.get("Referer") or ""
        if not origin:
            return True  # 命令行/curl 没 Origin，放行
        allowed = (f"http://127.0.0.1:{self.server.server_port}",
                   f"http://localhost:{self.server.server_port}")
        return origin.startswith(allowed)

    def _body(self) -> dict:
        n = int(self.headers.get("Content-Length") or 0)
        if n <= 0 or n > MAX_BODY:
            return {}
        raw = self.rfile.read(n)
        try:
            obj = json.loads(raw.decode("utf-8"))
            return obj if isinstance(obj, dict) else {}
        except (ValueError, UnicodeDecodeError):
            return {}

    # ---------- GET ----------
    def do_GET(self):
        path = urlparse(self.path).path
        if path in ("/", "/index.html"):
            return self._html(PAGE)

        if path == "/api/state":
            snap = store.load_snapshot()
            return self._json({
                "generated_at": snap.get("generated_at", ""),
                "total": len(snap.get("jobs", [])),
                "sources": [s.get("source") for s in snap.get("sources", [])],
            })

        if path == "/api/jobs":
            snap = store.load_snapshot()
            jobs = snap.get("jobs", [])
            cities = [c for c in config.CITIES
                      if any(c in (j.get("city") or "") for j in jobs)]
            return self._json({"jobs": jobs, "cities": cities,
                               "generated_at": snap.get("generated_at", "")})

        if path.startswith("/report/"):
            name = unquote(path[len("/report/"):])
            # 只允许 report 目录下的文件，禁止路径穿越
            if "/" in name or "\\" in name or ".." in name:
                return self._json({"ok": False, "error": "bad name"}, 400)
            full = os.path.join(store.REPORT_DIR, name)
            if not os.path.exists(full):
                return self._json({"ok": False, "error": "not found"}, 404)
            with open(full, "rb") as f:
                data = f.read()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return

        return self._json({"ok": False, "error": "not found"}, 404)

    # ---------- POST ----------
    def do_POST(self):
        if not self._origin_ok():
            return self._json({"ok": False, "error": "origin not allowed"}, 403)
        path = urlparse(self.path).path
        body = self._body()

        if path == "/api/interpret":
            text = str(body.get("text") or "").strip()[:500]
            cond = query.parse_local(text)
            return self._json({"conditions": cond, "how": "rule"})

        if path == "/api/agent/run":
            from . import agent
            text = str(body.get("text") or "").strip()[:500]
            if not text:
                return self._json({"ok": False, "error": "需求不能为空"}, 400)
            res = agent.run(text)
            return self._json(res)

        if path == "/api/export":
            cond = query.normalize(body.get("conditions"))
            snap = store.load_snapshot()
            jobs = query.run_filter(snap.get("jobs", []), cond)
            stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"筛选报告_{stamp}.html"
            out = os.path.join(store.REPORT_DIR, filename)
            meta = {"generated_at": snap.get("generated_at", "")}
            with _export_lock:
                build_filtered_html(jobs, cond, meta, out)
                build_filtered_html(jobs, cond, meta,
                                    os.path.join(store.REPORT_DIR, "筛选报告_latest.html"))
                _prune_exports()
            return self._json({"ok": True, "filename": filename, "count": len(jobs),
                               "url": "/report/" + filename})

        return self._json({"ok": False, "error": "not found"}, 404)


def _prune_exports() -> None:
    """只保留最近 KEEP_EXPORTS 份筛选报告。"""
    files = []
    try:
        for name in os.listdir(store.REPORT_DIR):
            if name.startswith("筛选报告_") and name.endswith(".html") and "latest" not in name:
                files.append(os.path.join(store.REPORT_DIR, name))
        files.sort(key=lambda p: os.path.getmtime(p), reverse=True)
        for old in files[KEEP_EXPORTS:]:
            os.remove(old)
    except OSError:
        pass


def serve(host: str = "127.0.0.1", port: int = 8765) -> None:
    """启动本地控制台。"""
    os.makedirs(store.DATA_DIR, exist_ok=True)
    os.makedirs(store.REPORT_DIR, exist_ok=True)
    server = ThreadingHTTPServer((host, port), Handler)
    print("=" * 60)
    print(f"求职岗位雷达 · 控制台")
    print(f"  打开浏览器访问： http://{host}:{port}")
    print(f"  数据快照：{store.SNAPSHOT}")
    print(f"  Ctrl+C 停止")
    print("=" * 60)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n已停止")
    finally:
        server.server_close()
