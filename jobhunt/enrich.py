# -*- coding: utf-8 -*-
"""回填岗位详情：把列表页里被字体混淆、缺字的岗位，换成详情页的真实信息。

实习僧列表页的岗位名被字体混淆过（"Java开发实习工程师" 可能只剩 "开发实习"），
靠它做分类会判错（前端开发被当成 Java 后端）。详情页是干净的 SSR，能拿到
真实岗位名 + 薪资 + 城市 + 学历，所以对"靠搜索意图推断"的那批岗位回填一次。
"""
from __future__ import annotations

import concurrent.futures as cf
import re
import sys
import threading

import requests
from lxml import html as LH

from . import config
from .models import Job

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")

_local = threading.local()
_print_lock = threading.Lock()


def _session() -> requests.Session:
    """每个线程一个会话。详情页必须直连——走系统代理会被服务端断连。"""
    s = getattr(_local, "s", None)
    if s is None:
        s = requests.Session()
        s.trust_env = False
        s.headers.update({
            "User-Agent": UA,
            "Accept-Language": "zh-CN,zh;q=0.9",
            "Referer": "https://www.shixiseng.com/",
        })
        _local.s = s
    return s


def _clean_title(raw: str) -> str:
    """从 <title> 里剥出岗位名：'XXX实习招聘-公司实习生招聘-实习僧'"""
    t = re.split(r"实习招聘-|校园招聘-|招聘-实习僧", raw)[0]
    return t.strip()


# job_msg 里不是城市名的词
_NOT_CITY = {
    "薪资面议", "面议", "实习", "应届", "在校", "长期", "短期", "日常", "急招",
    "可转正", "有转正", "线上", "远程", "不限", "学历", "实习期", "寒暑假",
}


def _parse_job_msg(msg: str) -> dict:
    """'150-250/天 广州 本科 3天／周 实习1个月' -> 各字段"""
    out: dict[str, str] = {}
    parts = [p for p in re.split(r"\s+", msg.strip()) if p]
    for p in parts:
        if re.search(r"\d+\s*-\s*\d+\s*/\s*天|\d+\s*/\s*天", p):
            out["salary"] = p
        elif "面议" in p:
            out["salary"] = "面议"
        elif re.search(r"硕士|本科|大专|博士|不限|学历", p):
            out["degree"] = p
        elif "／周" in p or "/周" in p:
            out["days"] = p
        elif "个月" in p:
            out["duration"] = p
        elif (re.fullmatch(r"[\u4e00-\u9fa5]{2,4}", p) and "city" not in out
              and p not in _NOT_CITY):
            out["city"] = p
    return out


def enrich_one(job: Job) -> Job:
    """抓一条岗位详情，回填真实标题/薪资/城市/学历。失败就原样返回。"""
    try:
        r = _session().get(job.url, timeout=config.FETCH["timeout"])
        if r.status_code != 200:
            job.tags = list(dict.fromkeys(job.tags + ["岗位可能已下架"]))
            return job
        doc = LH.fromstring(r.text)

        name_els = doc.xpath('//*[contains(@class,"job_name")]')
        real_title = ""
        if name_els:
            real_title = name_els[0].text_content().strip()
        if not real_title:
            m = re.search(r"<title>(.*?)</title>", r.text, re.S)
            if m:
                real_title = _clean_title(m.group(1))
        if real_title:
            job.title = re.sub(r"\s{2,}", " ", real_title).strip()

        msg_els = doc.xpath('//*[contains(@class,"job_msg")]')
        if msg_els:
            info = _parse_job_msg(msg_els[0].text_content())
            if info.get("salary"):
                job.salary = info["salary"]
            if info.get("degree") and job.degree in ("", "不限"):
                job.degree = info["degree"]
            if info.get("city") and info["city"] in config.CITIES:
                job.city = info["city"]
            extra = [v for k, v in info.items() if k in ("days", "duration") and v]
            if extra:
                job.tags = list(dict.fromkeys(job.tags + extra))

        addr = doc.xpath('//*[contains(@class,"job_position")]')
        if addr and not job.city:
            job.city = addr[0].text_content().strip()
        return job
    except Exception:  # noqa: BLE001
        return job


def enrich(jobs: list[Job]) -> list[Job]:
    """回填实习僧岗位的真实标题与薪资。

    两类需要回填：
      1) 技术类里靠搜索意图推断的岗位（标题被混淆）
      2) 其他行业（query_track 为空）的岗位——它们的标题同样被字体混淆
    """
    targets = [
        j for j in jobs
        if j.source == "实习僧" and (
            j.confidence == "query"
            or (not j.track and j.query_track not in ("AI应用", "Java"))
        )
    ]
    if not targets:
        return jobs
    print(f"  → 回填详情页 {len(targets)} 条（实习僧，修正被混淆的岗位名）...")
    done = 0
    with cf.ThreadPoolExecutor(max_workers=4) as ex:
        for _ in ex.map(enrich_one, targets):
            done += 1
            if done % 40 == 0:
                with _print_lock:
                    print(f"    {done}/{len(targets)}", flush=True)
    print(f"    回填完成 {done} 条")
    return jobs
