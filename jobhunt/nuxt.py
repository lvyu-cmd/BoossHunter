# -*- coding: utf-8 -*-
"""还原页面里的 window.__NUXT__（Nuxt SSR 状态），用于拿结构化岗位数据。

实习僧这类站把数据压成函数式表达式（变量都是短名），必须真执行一遍才能还原。
执行器复用系统自带的 node，避免引入额外依赖。
"""
from __future__ import annotations

import html as html_lib
import json
import os
import subprocess
import tempfile
from typing import Any

_NODE_JS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "nuxt_eval.js")

# 私有使用区（PUA）字符：这些站用自定义字体做字体混淆，源码里是 PUA 码位，
# 浏览器靠字体渲染成正常字。剥掉它们后剩下的字通常仍可读（如 "产品实习"）。
_PUA = range(0xE000, 0xF900)


def strip_pua(text: str) -> str:
    if not isinstance(text, str):
        return ""
    text = html_lib.unescape(text)
    return "".join(ch for ch in text if ord(ch) not in _PUA).strip()


def node_available() -> bool:
    try:
        subprocess.run(["node", "--version"], capture_output=True, timeout=8)
        return True
    except Exception:  # noqa: BLE001
        return False


def extract_nuxt(page_html: str) -> Any | None:
    """把页面 HTML 交给 node 执行 __NUXT__，返回还原后的 Python 对象。"""
    if "window.__NUXT__" not in page_html:
        return None
    tmpdir = tempfile.mkdtemp(prefix="nuxt_")
    src = os.path.join(tmpdir, "in.html")
    dst = os.path.join(tmpdir, "out.json")
    try:
        with open(src, "w", encoding="utf-8") as f:
            f.write(page_html)
        p = subprocess.run(
            ["node", _NODE_JS, src, dst],
            capture_output=True, text=True, timeout=40,
        )
        if p.returncode != 0 or not os.path.exists(dst):
            return None
        with open(dst, encoding="utf-8") as f:
            return json.load(f)
    except Exception:  # noqa: BLE001
        return None
    finally:
        for p in (src, dst):
            try:
                os.remove(p)
            except OSError:
                pass
        try:
            os.rmdir(tmpdir)
        except OSError:
            pass
