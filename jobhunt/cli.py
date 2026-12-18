# -*- coding: utf-8 -*-
"""命令行入口：抓取 → 去重 → 打分 → 出报告。"""
from __future__ import annotations

import json
import os
import re
import sys
from datetime import datetime

from . import config
from .enrich import enrich
from .models import Job
from .report import build_html
from .score import classify, keep_default, rank, score_job
from .sources import fetch_all

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _norm(s: str) -> str:
    return re.sub(r"[\s\-_/（）()·,，.。]+", "", (s or "")).lower()


def dedupe(jobs: list[Job]) -> list[Job]:
    """跨源去重：同公司+同岗位名+同城市只留一条，优先官网、其次分数高的。"""
    best: dict[tuple[str, str, str], Job] = {}
    for j in jobs:
        key = (_norm(j.company), _norm(j.title), _norm(j.city))
        if not key[0] or not key[1]:
            key = (j.uid, "", "")
        cur = best.get(key)
        if cur is None:
            best[key] = j
            continue
        # 官网优先
        if j.source == "腾讯招聘官网" and cur.source != "腾讯招聘官网":
            best[key] = j
    return list(best.values())


def _cmd_web(argv: list[str]) -> int:
    from .web import serve
    host, port = "127.0.0.1", 8765
    try:
        port = int(argv[argv.index("--port") + 1])
    except (ValueError, IndexError):
        pass
    try:
        host = argv[argv.index("--host") + 1]
    except (ValueError, IndexError):
        pass
    serve(host, port)
    return 0


def _cmd_query(text: str) -> int:
    """用最新快照做一次需求筛选，导出 HTML（命令行版实时筛选）。"""
    from . import query, store
    from .report import build_filtered_html

    cond = query.parse_local(text)
    snap = store.load_snapshot()
    jobs = query.run_filter(snap.get("jobs", []), cond)

    report_dir = os.path.join(ROOT, "report")
    os.makedirs(report_dir, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    out = os.path.join(report_dir, f"筛选报告_{stamp}.html")
    meta = {"generated_at": snap.get("generated_at", "")}
    build_filtered_html(jobs, cond, meta, out)
    build_filtered_html(jobs, cond, meta, os.path.join(report_dir, "筛选报告_latest.html"))

    print(f"需求：{text}")
    print(f"解析：{query.describe(cond)}（本地规则）")
    print(f"命中：{len(jobs)} 条")
    for i, j in enumerate(jobs[:10], 1):
        print(f"  {i:2d}. [{j.get('score', 0):3d}] {j.get('company', '')[:14]:14s} "
              f"{j.get('title', '')[:28]:28s} {j.get('city', '')[:8]} {j.get('salary', '')}")
    print(f"\n打开报告：{out}")
    return 0


def _cmd_agent(text: str) -> int:
    from . import agent
    from .query import describe

    print(f"需求：{text}")
    res = agent.run(text, progress=lambda step, detail: print(f"  [{step}] {detail}"))
    if not res.get("ok"):
        print("失败：", res.get("error"))
        return 1
    print(f"\n采集计划：关键词={res['plan']['keywords']} 城市={res['plan']['cities']} "
          f"渠道={res['plan']['sources']}")
    print(f"条件：{describe(res['conditions'])}")
    print(f"命中 {res['count']} 条")
    print(f"打开报告：{os.path.join(ROOT, 'report', res['filename'])}")
    return 0


def main(argv: list[str] | None = None) -> int:
    argv = argv if argv is not None else sys.argv[1:]

    if "web" in argv:
        return _cmd_web(argv)

    if "--agent" in argv:
        try:
            text = argv[argv.index("--agent") + 1]
        except IndexError:
            print("用法：python run.py --agent \"一句话需求\"", file=sys.stderr)
            return 2
        return _cmd_agent(text)

    if "--query" in argv:
        try:
            text = argv[argv.index("--query") + 1]
        except IndexError:
            print("用法：python run.py --query \"一句话需求\"", file=sys.stderr)
            return 2
        return _cmd_query(text)

    started = datetime.now()
    print("=" * 66)
    print(f"求职岗位雷达 · 广东 · AI/Java")
    print(f"开始时间 {started:%Y-%m-%d %H:%M:%S}")
    print("=" * 66)

    print("\n[1/5] 抓取渠道")
    data_dir = os.path.join(ROOT, "data")
    os.makedirs(data_dir, exist_ok=True)
    _cache = os.path.join(data_dir, "_raw_cache.json")
    # 调试分类逻辑时不必每次重抓：JOBRADAR_CACHE=1 直接读上次的原始数据
    if os.environ.get("JOBRADAR_CACHE") == "1" and os.path.exists(_cache):
        print("  → 读缓存（跳过抓取）")
        with open(_cache, encoding="utf-8") as f:
            _raw = json.load(f)
        keys = set(Job.__dataclass_fields__)
        jobs = [Job(**{k: v for k, v in d.items() if k in keys}) for d in _raw]
        status = [{"source": "缓存", "note": "来自 _raw_cache.json", "ok": True, "count": len(jobs)}]
    else:
        jobs, status = fetch_all()
        with open(_cache, "w", encoding="utf-8") as f:
            json.dump([j.to_dict() for j in jobs], f, ensure_ascii=False, indent=1)
    print(f"  原始 {len(jobs)} 条")

    print("\n[2/5] 去重 + 粗分类")
    jobs = dedupe(jobs)
    for j in jobs:
        j.track, j.confidence = classify(j.title, j.query_track)
    print(f"  去重后 {len(jobs)} 条（推断类 {sum(1 for j in jobs if j.confidence == 'query')} 条待核实）")
    if os.environ.get("JOBRADAR_DEBUG"):
        from collections import Counter
        print(f"    [debug] 来源: {dict(Counter(j.source for j in jobs))}")
        print(f"    [debug] query_track: {dict(Counter(j.query_track for j in jobs))}")
        print(f"    [debug] 粗分类 track: {dict(Counter(j.track for j in jobs))}")
        lost = [j for j in jobs if j.query_track == "Java" and not j.track]
        print(f"    [debug] Java 查询里被丢的 {len(lost)} 条，前 20：")
        for j in lost[:20]:
            print(f"        - {j.title[:40]:40s} | {j.company[:12]}")

    print("\n[3/5] 回填详情页（修正被字体混淆的岗位名）")
    jobs = enrich(jobs)

    print("\n[4/5] 重新分类 + 打分（回填后按真实标题复核）")
    for j in jobs:
        score_job(j, strict=True)
    # 回填后原本不同的混淆标题可能撞成同一个，再合并一次
    jobs = dedupe(jobs)
    raw_n = len(jobs)
    # 默认过滤：AI/Java 方向只留命中 track 的；其他行业检索的直接保留
    jobs = [j for j in jobs if keep_default(j)]
    # 只留广东的（有些岗位标注"全国"或外地办公）
    jobs = [j for j in jobs if any(c in j.city for c in config.CITIES)]
    jobs = rank(jobs)
    print(f"  命中且在广东 {len(jobs)} 条（排除 {raw_n - len(jobs)} 条无关/外地岗）")
    if os.environ.get("JOBRADAR_DEBUG"):
        from collections import Counter
        print(f"    [debug] 最终 track: {dict(Counter(j.track for j in jobs))}")
        print(f"    [debug] 最终 tier: {dict(Counter(j.tier for j in jobs))}")

    # ---------- 落盘 ----------
    data_dir = os.path.join(ROOT, "data")
    os.makedirs(data_dir, exist_ok=True)
    stamp = started.strftime("%Y%m%d_%H%M")
    data_path = os.path.join(data_dir, f"jobs_{stamp}.json")
    with open(data_path, "w", encoding="utf-8") as f:
        json.dump({
            "generated_at": started.isoformat(timespec="seconds"),
            "profile": config.PROFILE,
            "sources": status,
            "jobs": [j.to_dict() for j in jobs],
        }, f, ensure_ascii=False, indent=1)
    with open(os.path.join(data_dir, "jobs_latest.json"), "w", encoding="utf-8") as f:
        json.dump({"generated_at": started.isoformat(timespec="seconds"),
                   "sources": status,
                   "jobs": [j.to_dict() for j in jobs]}, f, ensure_ascii=False, indent=1)

    print("\n[5/5] 生成 HTML 报告")
    report_dir = os.path.join(ROOT, "report")
    os.makedirs(report_dir, exist_ok=True)
    out = os.path.join(report_dir, f"岗位报告_{stamp}.html")
    build_html(jobs, status, out)
    latest = os.path.join(report_dir, "岗位报告_latest.html")
    build_html(jobs, status, latest)
    print(f"  {out}")

    # ---------- 控制台摘要 ----------
    print("\n结果摘要")
    n_ai = sum(1 for j in jobs if j.track.startswith("AI"))
    n_jv = sum(1 for j in jobs if j.track == "Java")
    n_intern = sum(1 for j in jobs if j.job_type == "实习")
    print(f"  总岗位 {len(jobs)} ｜ AI {n_ai} ｜ Java {n_jv} ｜ 实习 {n_intern}")
    print("\n  前 12 个优先投的：")
    for i, j in enumerate(jobs[:12], 1):
        print(f"    {i:2d}. [{j.score:3d}] {j.track or '其他':6s} {j.company[:14]:14s} "
              f"{j.title[:26]:26s} {j.city[:10]:10s} {j.source}")
    print(f"\n  打开报告：{out}")
    print(f"  数据存档：{data_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
