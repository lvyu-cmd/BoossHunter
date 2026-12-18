# -*- coding: utf-8 -*-
"""腾讯招聘（join.qq.com）校招/实习岗位。

公开接口，返回干净 JSON：
  POST https://join.qq.com/api/v1/position/searchPosition
  body {"keyword": "...", "pageIndex": 1, "pageSize": 100}
字段：positionTitle / workCities / projectName / recruitLabelName / postId
"""
from __future__ import annotations

from .. import config
from ..models import Job, guess_job_type
from ..net import build_session, post_json

API = "https://join.qq.com/api/v1/position/searchPosition"
DETAIL = "https://join.qq.com/post_detail.html?postId={pid}"

# 查询词 → 志愿类别（标题里没写 AI/Java 时用来推断）
QUERY_TRACK = {
    "AI": "AI应用", "大模型": "AI应用", "算法": "AI应用",
    "产品": "AI产品",
    "Java": "Java", "Java开发": "Java", "后台": "Java", "后端": "Java",
    "后端开发": "Java", "服务端": "Java", "软件开发": "Java", "中间件": "Java",
    "数据": "", "实习": "", "实习生": "",
}


def _links_for(title: str, target: str) -> bool:
    """岗位名里是否含目标关键词。"""
    t = title.lower()
    return any(k.lower() in t for k in target)


def fetch(keywords: list[str] | None = None) -> list[Job]:
    s = build_session("https://join.qq.com/")
    jobs: dict[str, Job] = {}
    kws = keywords or config.TENCENT_KEYWORDS

    for kw in kws:
        for page in range(1, config.FETCH["max_pages_per_query"] + 1):
            data = post_json(s, API, {"keyword": kw, "pageIndex": page, "pageSize": 100})
            if not data:
                break
            d = data.get("data") or {}
            plist = d.get("positionList") or []
            if not plist:
                break

            for it in plist:
                pid = str(it.get("postId") or "")
                if not pid or pid in jobs:
                    continue
                title = (it.get("positionTitle") or "").strip()
                cities = [c for c in (it.get("workCities") or "").replace("总部", "").split() if c]
                # 只保留广东城市；一个岗位可能多地办公
                gd = [c for c in cities if c in config.CITIES]
                if not gd:
                    continue
                label = it.get("recruitLabelName") or it.get("projectName") or ""
                jtype = guess_job_type(title, label) or "校招"
                jobs[pid] = Job(
                    title=title,
                    company="腾讯",
                    city="/".join(gd),
                    salary="",
                    degree="",
                    job_type=jtype,
                    source="腾讯招聘官网",
                    url=DETAIL.format(pid=pid),
                    published="",
                    tags=[x for x in [label, it.get("bgs", "").strip()] if x],
                    query_track=QUERY_TRACK.get(kw, ""),
                    raw={"postId": pid, "allCities": cities},
                )

            # 不足一页说明到底了
            if len(plist) < 100:
                break

    print(f"    腾讯招聘官网: {len(jobs)} 条（广东城市）")
    return list(jobs.values())
