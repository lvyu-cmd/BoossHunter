# -*- coding: utf-8 -*-
"""小型求职 Agent：理解需求 → 规划采集 → 抓取 → 过滤 → 输出 HTML。

流程（用户视角）：
  1. 用户提要求（自然语言）
  2. Agent 解析成条件 + 采集计划（关键词/城市/渠道）
  3. 调 Python 采集器去网上抓
  4. 去重、分类、打分、按条件过滤
  5. 生成 HTML，用户拿去投递
"""
from __future__ import annotations

import json
import os
from datetime import datetime

from . import config, query, store
from .enrich import enrich
from .models import Job
from .report import build_filtered_html
from .score import classify, keep_default, rank, score_job


def _emit(progress, step: str, detail: str = "") -> None:
    if progress:
        try:
            progress(step, detail)
        except Exception:  # noqa: BLE001
            pass


def _dedupe(jobs: list[Job]) -> list[Job]:
    from .cli import dedupe  # 延迟导入，避免循环依赖
    return dedupe(jobs)


def build_plan(text: str) -> dict:
    """把一句话需求变成「条件 + 采集计划」（本地规则解析）。"""
    cond = query.parse_local(text)

    kws: list[str] = []
    kw0 = cond.get("keyword")
    if kw0 and kw0 not in query.SOFT_TAGS:
        kws.append(kw0)
    if cond.get("track") == "AI应用":
        kws += ["AI开发", "大模型", "Agent"]
    elif cond.get("track") == "Java":
        kws += ["Java开发", "后端开发"]
    if not kws:
        # 什么方向都没识别出来时，用默认技术词兜底
        kws += ["AI开发", "Java开发"]
    # 去重 + 限量
    kws = list(dict.fromkeys(k for k in kws if k))[:3]

    cities = [cond["city"]] if cond.get("city") else list(config.AGENT["default_cities"])

    return {
        "cond": cond,
        "keywords": kws,
        "cities": cities,
        "sources": list(config.AGENT["sources"]),
    }


def _collect(plan: dict, progress=None) -> tuple[list[Job], list[dict]]:
    """按计划调采集器。单个源失败不影响其他源。"""
    from .sources import job51, shixiseng, tencent

    srcs = plan["sources"]
    kws, cities = plan["keywords"], plan["cities"]
    jobs: list[Job] = []
    status: list[dict] = []

    def _run(name, fn):
        _emit(progress, f"collect:{name}", "")
        try:
            got = fn() or []
            jobs.extend(got)
            status.append({"source": name, "ok": True, "count": len(got)})
        except Exception as e:  # noqa: BLE001
            status.append({"source": name, "ok": False, "count": 0,
                           "error": f"{type(e).__name__}: {e}"})

    for name in srcs:
        if name == "实习僧":
            _run(name, lambda: shixiseng.fetch([(k, c) for k in kws for c in cities]))
        elif name == "腾讯招聘官网":
            _run(name, lambda: tencent.fetch(kws))
        elif name == "前程无忧":
            _run(name, lambda: job51.fetch([(k, c) for k in kws for c in cities]))
        else:
            status.append({"source": name, "ok": False, "count": 0, "error": "未知渠道"})
    return jobs, status


def run(text: str, progress=None, use_cache: bool = False) -> dict:
    """跑完整闭环，返回 {ok, count, url, filename, plan, status}。"""
    text = (text or "").strip()
    if not text:
        return {"ok": False, "error": "需求不能为空"}

    _emit(progress, "plan", "理解需求")
    plan = build_plan(text)
    cond = plan["cond"]

    jobs: list[Job] = []
    status: list[dict] = []
    if use_cache:
        _emit(progress, "collect:cache", "读取缓存")
        snap = store.load_snapshot()
        keys = set(Job.__dataclass_fields__)
        jobs = [Job(**{k: v for k, v in d.items() if k in keys})
                for d in snap.get("jobs", [])]
        status = [{"source": "缓存快照", "ok": True, "count": len(jobs)}]
    else:
        jobs, status = _collect(plan, progress)
        # 缓存原始抓取结果，方便之后复查
        try:
            store.save_raw_cache([j.to_dict() for j in jobs])
        except Exception:  # noqa: BLE001
            pass

    _emit(progress, "classify", "去重与分类")
    jobs = _dedupe(jobs)
    for j in jobs:
        j.track, j.confidence = classify(j.title, j.query_track)

    _emit(progress, "enrich", "回填详情页")
    jobs = enrich(jobs)

    _emit(progress, "score", "打分排序")
    for j in jobs:
        score_job(j, strict=True)
    jobs = _dedupe(jobs)
    # 不再强制要求 track：AI/Java 方向按 track 过滤噪声，其他行业直接保留
    jobs = [j for j in jobs if keep_default(j) and any(c in j.city for c in config.CITIES)]
    jobs = rank(jobs)

    _emit(progress, "filter", "按条件过滤")
    rows = query.run_filter([j.to_dict() for j in jobs], cond)
    rows.sort(key=lambda r: (0 if r.get("confidence") == "title" else 1,
                             -int(r.get("score") or 0)))

    # 更新快照：控制台后续筛选/导出能看到这次抓到的数据
    try:
        store.save_snapshot({
            "generated_at": datetime.now().isoformat(timespec="seconds"),
            "sources": status,
            "jobs": [j.to_dict() for j in jobs],
        })
    except Exception:  # noqa: BLE001
        pass

    _emit(progress, "report", "生成 HTML")
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"筛选报告_{stamp}.html"
    out = os.path.join(store.REPORT_DIR, filename)
    meta = {"generated_at": datetime.now().isoformat(timespec="seconds")}
    build_filtered_html(rows, cond, meta, out)
    build_filtered_html(rows, cond, meta,
                        os.path.join(store.REPORT_DIR, "筛选报告_latest.html"))

    return {
        "ok": True,
        "count": len(rows),
        "filename": filename,
        "url": "/report/" + filename,
        "plan": {k: plan[k] for k in ("keywords", "cities", "sources")},
        "conditions": cond,
        "status": status,
    }
