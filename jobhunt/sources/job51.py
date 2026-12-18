# -*- coding: utf-8 -*-
"""前程无忧（51job）岗位采集。

需要 JS 渲染（纯接口有阿里云 WAF），用无头 Edge 打开搜索页拿 DOM，
再解析每个岗位卡片里的 sensorsdata JSON（字段很全：标题/薪资/地区/学历/时间）。
"""
from __future__ import annotations

import html as html_lib
import json
import urllib.parse

from lxml import html as LH

from .. import config
from ..browser import render_page
from ..models import Job, guess_job_type

SEARCH = "https://we.51job.com/pc/search?keyword={kw}&jobArea={code}"
DETAIL = "https://jobs.51job.com/all/{jid}.html"

# 查询词 → 志愿类别（供分类器兜底）
QUERY_TRACK = {
    "AI开发": "AI应用", "大模型": "AI应用", "Agent": "AI应用",
    "算法": "AI应用", "AI应用": "AI应用",
    "Java": "Java", "Java开发": "Java", "后端": "Java",
    "后端开发": "Java", "软件开发": "Java", "服务端": "Java",
}


def _job_type(title: str, year: str) -> str:
    t = f"{title} {year}"
    if "实习" in t or "在校" in t or "应届" in t:
        return guess_job_type(t) or "实习"
    if any(k in year for k in ("1年", "2年", "3年", "4年", "5年", "经验")):
        return "社招"
    return guess_job_type(t)


def parse(html: str, kw: str, city: str) -> list[Job]:
    out: list[Job] = []
    try:
        doc = LH.fromstring(html)
    except Exception:  # noqa: BLE001
        return out
    for el in doc.xpath('//*[@sensorsname="JobShortExposure"]'):
        raw_sd = el.get("sensorsdata")
        if not raw_sd:
            continue
        try:
            d = json.loads(html_lib.unescape(raw_sd))
        except Exception:  # noqa: BLE001
            continue
        title = str(d.get("jobTitle") or "").strip()
        if not title:
            continue
        jid = str(d.get("jobId") or "")
        area = str(d.get("jobArea") or "").strip()
        area_city = area.split("·")[0] if area else city
        company = ""
        anc = el.xpath('ancestor::div[contains(@class,"joblist-item")][1]')
        if anc:
            names = anc[0].xpath('.//span[contains(@class,"cname")]/text()')
            company = " ".join(n.strip() for n in names if n.strip())
        jt = _job_type(title, str(d.get("jobYear") or ""))
        out.append(Job(
            title=title,
            company=company or "(公司未标注)",
            city=area_city,
            salary=str(d.get("jobSalary") or ""),
            degree=str(d.get("jobDegree") or ""),
            job_type=jt,
            source="前程无忧",
            url=DETAIL.format(jid=jid) if jid else "",
            published=str(d.get("jobTime") or ""),
            tags=[x for x in [str(d.get("jobYear") or ""), str(d.get("jobSource") or "")] if x],
            query_track=QUERY_TRACK.get(kw, ""),
            raw={"jobId": jid, "jobArea": area},
        ))
    return out


def fetch(queries: list[tuple[str, str]] | None = None) -> list[Job]:
    queries = queries or config.JOB51_QUERIES
    seen: dict[str, Job] = {}
    for kw, city in queries:
        code = config.JOB51_CITY.get(city, "")
        url = SEARCH.format(kw=urllib.parse.quote(kw), code=code)
        page = render_page(url, wait_ms=8000)
        if not page:
            print(f"    [warn] 前程无忧渲染失败：{kw} {city}")
            continue
        got = parse(page, kw, city)
        for j in got:
            j.city = j.city or city
            seen[j.uid] = j
    print(f"    前程无忧: {len(seen)} 条")
    return list(seen.values())
