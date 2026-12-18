# -*- coding: utf-8 -*-
"""采集源注册表。新增渠道只要写一个 fetch() 返回 list[Job] 的模块，挂到这里。"""
from __future__ import annotations

from typing import Callable

from ..models import Job
from .shixiseng import fetch as fetch_shixiseng
from .tencent import fetch as fetch_tencent
from .job51 import fetch as fetch_job51

# (渠道名, 采集函数, 说明)
SOURCES: list[tuple[str, Callable[[], list[Job]], str]] = [
    ("腾讯招聘官网", fetch_tencent, "官方接口直采，校招/实习岗位，字段干净"),
    ("实习僧", fetch_shixiseng, "实习主战场，列表页 SSR 直采"),
    ("前程无忧", fetch_job51, "无头浏览器渲染搜索页，解析岗位卡片"),
]


def fetch_all() -> tuple[list[Job], list[dict]]:
    """跑所有源，返回 (岗位列表, 每个源的执行情况)。单源失败不影响其他源。"""
    all_jobs: list[Job] = []
    status: list[dict] = []
    for name, fn, note in SOURCES:
        print(f"  → {name} ...")
        try:
            jobs = fn() or []
            all_jobs.extend(jobs)
            status.append({"source": name, "note": note, "ok": True, "count": len(jobs)})
        except Exception as e:  # noqa: BLE001
            print(f"    [error] {name}: {type(e).__name__}: {e}")
            status.append({"source": name, "note": note, "ok": False,
                           "count": 0, "error": f"{type(e).__name__}: {e}"})
    return all_jobs, status
