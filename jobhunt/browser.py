# -*- coding: utf-8 -*-
"""用本机 Edge 无头模式渲染页面，拿 JS 渲染后的 HTML。

BOSS / 51job 这类站并发接口拿不到数据，得让浏览器跑一遍 JS。
实现走 CDP（DevTools 协议），调用 `cdp_dom.js`，零额外依赖（Node 自带 WebSocket）。
"""
from __future__ import annotations

import os
import random
import subprocess
import tempfile

_CDP_JS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "cdp_dom.js")

MOBILE_UA = ("Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
             "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 "
             "Mobile/15E148 Safari/604.1")


def render_page(url: str, wait_ms: int = 7000, ua: str = "", timeout: int = 90) -> str | None:
    """返回渲染后的 HTML；失败返回 None。"""
    fd, path = tempfile.mkstemp(prefix="jr_", suffix=".html")
    os.close(fd)
    port = random.randint(9400, 9800)
    try:
        cmd = ["node", _CDP_JS, url, path, str(wait_ms), str(port)]
        if ua:
            cmd.append(ua)
        p = subprocess.run(cmd, capture_output=True, text=True,
                           timeout=timeout, encoding="utf-8", errors="replace")
        if p.returncode == 0 and os.path.exists(path) and os.path.getsize(path) > 0:
            with open(path, encoding="utf-8", errors="replace") as f:
                return f.read()
        return None
    except Exception:  # noqa: BLE001
        return None
    finally:
        try:
            os.remove(path)
        except OSError:
            pass
