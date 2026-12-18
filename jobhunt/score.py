# -*- coding: utf-8 -*-
"""打分与打标签。

分类分两步，因为招聘站常把标题里的关键词吃掉：
  1) 标题里有明确信号（AI/大模型/算法/Java…）→ 直接归类，置信度 title
  2) 标题只有弱信号（产品经理/开发…）→ 看它是从哪类关键词搜出来的，
     置信度 query（分数打折，报告里会标出来）
两类都不沾的（硬件、前端、运营等）不归类，报告里过滤掉。
"""
from __future__ import annotations

import re

from . import config
from .models import Job


def _hit(title: str, keywords: list[str]) -> str | None:
    """返回命中的第一个关键词。英文关键词要求独立出现，避免 Air/Chair 误伤。"""
    low = title.lower()
    for kw in sorted(keywords, key=len, reverse=True):
        k = kw.lower()
        if not k:
            continue
        if re.fullmatch(r"[a-z0-9+#.]+", k):
            if re.search(rf"(?<![a-z0-9]){re.escape(k)}(?![a-z0-9])", low):
                return kw
        else:
            if k in low:
                return kw
    return None


def classify(title: str, query_track: str = "", strict: bool = False) -> tuple[str, str]:
    """返回 (track, confidence)。track = AI应用 / Java / ""。

    track 只用来给 AI/Java 技术岗加标签和加分；空 track 表示"其他行业岗位"，
    不再被丢弃（项目支持任意行业，由用户需求的关键词决定采什么）。
    """

    ai_hit = _hit(title, config.AI_STRONG)
    java_hit = _hit(title, config.TRACKS["Java"]["keywords"])
    has_java_word = bool(_hit(title, ["Java", "java", "JAVA"]))
    is_dev = _hit(title, config.ENG_WEAK)

    # 1) AI 开发：AI 信号 + 开发信号，缺一不可
    if ai_hit and is_dev:
        return "AI应用", "title"

    # 2) Java / 后端开发
    if java_hit:
        # 标题写了别的语言、又没提 Java 的，不是 Java 岗（如"PHP后端开发"）
        if _hit(title, config.OTHER_LANG) and not has_java_word:
            return "", ""
        return "Java", "title"

    # 3) 弱信号 + 搜索意图（实习僧标题会被混淆，靠搜索来源推断）
    if query_track:
        if query_track == "AI应用":
            # 回填后标题已是真名，还没有 AI 信号就不是 AI 开发岗
            # （否则"测试开发""前端开发"这类会被当成 AI 岗位）
            if strict:
                return "", ""
            if is_dev:
                return "AI应用", "query"
        elif query_track == "Java":
            if _hit(title, config.JAVA_EXCLUDE):
                return "", ""
            if _hit(title, config.OTHER_LANG) and not has_java_word:
                return "", ""
            # 粗分类阶段：标题可能只剩"实习"残片，先留下等回填；
            # 回填阶段（strict）：按真实标题复核。
            if strict:
                if _hit(title, ["Java", "java", "JAVA", "后端", "服务端",
                                "后台开发", "后台工程师", "全栈"]):
                    return "Java", "query"
                if is_dev:
                    return "Java", "weak"
                return "", ""
            return "Java", "query"

    return "", ""


def _city_points(city: str) -> tuple[int, str]:
    if any(c in city for c in config.CITY_CORE):
        return config.WEIGHTS["city_core"], "深广"
    if any(c in city for c in config.CITY_STRONG):
        return config.WEIGHTS["city_strong"], "湾区强市"
    if any(c in city for c in config.CITIES):
        return config.WEIGHTS["city_other"], "广东"
    return 0, ""


def _big_name(company: str) -> str:
    for n in config.BIG_NAMES:
        if n.lower() in company.lower():
            return n
    return ""


def company_tier(company: str) -> str:
    """企业分层：央国企 / 大厂 / 中小厂。

    对末流二本来说这三类的现实可达性完全不同，所以单独分层：
    央国企最稳（相对不那么卡学校）、中小厂是主战场、大厂可以投但别当主力。
    """
    name = (company or "").strip()
    if not name:
        return ""
    # 先判央国企（"格力集团"是国企，"格力"是大厂，长词优先）
    for n in sorted(config.SOE_NAMES, key=len, reverse=True):
        if n in name:
            return "央国企"
    if _big_name(name):
        return "大厂"
    return "中小厂"


TRACK_WEIGHT_KEY = {
    "AI产品": "track_ai_product",
    "AI应用": "track_ai_app",
    "AI算法": "track_ai_algo",
    "Java": "track_java",
}


def score_job(job: Job, strict: bool = False) -> Job:
    detail: dict[str, int] = {}
    track, conf = classify(job.title, job.query_track, strict=strict)
    job.track, job.confidence = track, conf

    if track:
        base = config.WEIGHTS[TRACK_WEIGHT_KEY[track]]
        # 置信度打折：标题明说 > 检索推断 > 只有泛技术词（可能）
        ratio = {"title": 1.0, "query": 0.6, "weak": 0.35}.get(conf, 0.5)
        pts = int(base * ratio)
        suffix = {"query": "(推断)", "weak": "(可能)"}.get(conf, "")
        detail[f"志愿:{track}{suffix}"] = pts

    if job.job_type == "实习":
        detail["实习"] = config.WEIGHTS["intern"]
    elif job.job_type == "校招":
        detail["校招"] = config.WEIGHTS["campus"]

    cp, city_tag = _city_points(job.city)
    if cp:
        detail[f"地域:{city_tag}"] = cp

    bn = _big_name(job.company)
    job.tier = company_tier(job.company)
    if job.tier == "央国企":
        detail["央国企"] = config.WEIGHTS["tier_soe"]
    elif job.tier == "中小厂":
        detail["中小厂"] = config.WEIGHTS["tier_mid"]
    elif job.tier == "大厂":
        detail["大厂"] = config.WEIGHTS["tier_big"]

    # 学历门槛：二本本科，明确要硕士的岗基本没戏，降权提示
    if job.degree:
        if "硕士" in job.degree or "博士" in job.degree:
            detail["要求硕博"] = config.WEIGHTS["degree_ms"]
        elif any(k in job.degree for k in ("本科", "不限", "大专")):
            detail["本科可投"] = config.WEIGHTS["degree_ok"]

    if job.salary:
        detail["有薪资"] = config.WEIGHTS["salary_known"]

    # 标签：只留对投递决策有用的，福利宣传类不展示（在采集层已过滤过一轮）
    hit_bits = []
    if conf == "query":
        hit_bits.append(f"来自「{job.query_track}」检索")
    elif conf == "weak":
        hit_bits.append("方向待确认")
    job.tags = list(dict.fromkeys([t for t in job.tags if t] + hit_bits))

    job.score_detail = detail
    job.score = sum(detail.values())
    return job


def keep_default(job: Job) -> bool:
    """默认过滤规则：AI/Java 方向的检索结果要有 track；其他行业检索的直接保留。

    这样既保持技术方向的噪声过滤，又能让"会计""护士"这类任意关键词的岗位进来。
    """
    return bool(job.track) or (job.query_track not in ("AI应用", "Java"))


def rank(jobs: list[Job]) -> list[Job]:
    """排序：标题直接命中的在前 → 推断的其次 → 可能的最后 → 分数高 → 实习优先。"""
    conf_order = {"title": 0, "query": 1, "weak": 2}

    def key(j: Job):
        return (
            0 if j.track else 1,
            conf_order.get(j.confidence, 1),
            -j.score,
            0 if j.job_type == "实习" else 1,
            j.company,
        )
    return sorted(jobs, key=key)
