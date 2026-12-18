# -*- coding: utf-8 -*-
"""HTTP 基础设施：会话、重试、限速、UA。"""
from __future__ import annotations

import random
import time
from typing import Any

import requests

from . import config

UA_POOL = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:133.0) Gecko/20100101 Firefox/133.0",
]

_last = [0.0]


def build_session(referer: str | None = None) -> requests.Session:
    s = requests.Session()
    s.trust_env = config.FETCH["use_system_proxy"]
    h = {
        "User-Agent": random.choice(UA_POOL),
        "Accept": "application/json, text/plain, text/html, */*",
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
        "Connection": "keep-alive",
    }
    if referer:
        h["Referer"] = referer
    s.headers.update(h)
    return s


def _throttle() -> None:
    gap = config.FETCH["sleep"]
    delta = time.time() - _last[0]
    if delta < gap:
        time.sleep(gap - delta)
    _last[0] = time.time()


def request(session: requests.Session, method: str, url: str, **kw) -> requests.Response | None:
    """带重试和限速的请求。失败返回 None，不抛异常（单个源挂了不能拖垮整轮）。"""
    kw.setdefault("timeout", config.FETCH["timeout"])
    last_err: Exception | None = None
    for attempt in range(config.FETCH["retry"] + 1):
        try:
            _throttle()
            r = session.request(method, url, **kw)
            if r.status_code >= 500:
                raise requests.HTTPError(f"HTTP {r.status_code}")
            return r
        except Exception as e:  # noqa: BLE001
            last_err = e
            if attempt < config.FETCH["retry"]:
                time.sleep(1.2 * (attempt + 1))
    print(f"    [warn] {method} {url[:90]} 失败: {type(last_err).__name__}")
    return None


def get_json(session: requests.Session, url: str, **kw) -> Any | None:
    r = request(session, "GET", url, **kw)
    if r is None or r.status_code != 200:
        return None
    try:
        return r.json()
    except Exception:  # noqa: BLE001
        return None


def post_json(session: requests.Session, url: str, payload: dict, **kw) -> Any | None:
    r = request(session, "POST", url, json=payload, **kw)
    if r is None or r.status_code != 200:
        return None
    try:
        return r.json()
    except Exception:  # noqa: BLE001
        return None


def get_html(session: requests.Session, url: str, **kw) -> str | None:
    r = request(session, "GET", url, **kw)
    if r is None or r.status_code != 200:
        return None
    return r.text
