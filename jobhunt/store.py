# -*- coding: utf-8 -*-
"""数据存取。快照只读，缓存原子写。"""
from __future__ import annotations

import json
import os
import tempfile
import threading

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(ROOT, "data")
REPORT_DIR = os.path.join(ROOT, "report")
SNAPSHOT = os.path.join(DATA_DIR, "jobs_latest.json")
RAW_CACHE = os.path.join(DATA_DIR, "_raw_cache.json")

_lock = threading.Lock()


def _atomic_write(path: str, text: str) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".tmp_", dir=os.path.dirname(path))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
        os.replace(tmp, path)
    finally:
        try:
            if os.path.exists(tmp):
                os.remove(tmp)
        except OSError:
            pass


def load_snapshot() -> dict:
    """返回 {generated_at, sources, jobs}。不存在时返回空结构。"""
    try:
        with open(SNAPSHOT, encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict):
            data.setdefault("jobs", [])
            data.setdefault("sources", [])
            return data
    except (OSError, ValueError):
        pass
    return {"generated_at": "", "sources": [], "jobs": []}


def save_snapshot(data: dict) -> None:
    """更新 jobs_latest.json（Agent 抓取后调用，让控制台能接着筛）。"""
    with _lock:
        _atomic_write(SNAPSHOT, json.dumps(data, ensure_ascii=False, indent=1))


def save_raw_cache(jobs: list[dict]) -> None:
    with _lock:
        _atomic_write(RAW_CACHE, json.dumps(jobs, ensure_ascii=False))


def load_raw_cache() -> list[dict]:
    try:
        with open(RAW_CACHE, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, list) else []
    except (OSError, ValueError):
        return []
