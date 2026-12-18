# -*- coding: utf-8 -*-
"""实习僧（shixiseng.com）实习岗位。

列表页是 Nuxt SSR，岗位数组压在内联的 window.__NUXT__ 里，
需要还原后才能读到 uuid / 公司 / 城市 / 岗位名。
岗位名和薪资被做了字体混淆（部分字变成私有区码位），
剥掉这些码位后名字通常仍可读，够做关键词判断；薪资以点进详情页为准。
"""
from __future__ import annotations

import re
import urllib.parse

from .. import config
from ..models import Job, guess_job_type
from ..net import build_session, get_html
from ..nuxt import extract_nuxt, strip_pua

LIST = "https://www.shixiseng.com/interns?keyword={kw}&city={city}&page={page}"
DETAIL = "https://www.shixiseng.com/intern/{uuid}"

# 查询词 → 志愿类别。实习僧把标题里的字做了字体混淆（Java 常常整个不见），
# 所以「从哪个词搜出来的」是很重要的推断依据。
QUERY_TRACK = {
    "AI": "AI应用", "大模型": "AI应用", "算法": "AI应用",
    "AI产品": "AI产品", "产品经理": "AI产品",
    "Java": "Java", "Java开发": "Java", "后端": "Java", "后端开发": "Java",
    "软件开发": "Java", "服务端": "Java", "后台开发": "Java", "微服务": "Java",
}


def _walk(obj):
    """在还原后的 NUXT 结构里找 interns.data 列表。"""
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k == "interns" and isinstance(v, dict):
                lst = v.get("data")
                if isinstance(lst, list) and lst:
                    return lst, v.get("total")
            found = _walk(v)
            if found:
                return found
    elif isinstance(obj, list):
        for it in obj:
            found = _walk(it)
            if found:
                return found
    return None


def fetch(queries: list[tuple[str, str]] | None = None) -> list[Job]:
    s = build_session("https://www.shixiseng.com/")
    jobs: dict[str, Job] = {}
    seen_uuid: set[str] = set()
    qs = queries or config.SHIXISENG_QUERIES

    for kw, city in qs:
        for page in range(1, config.FETCH["max_pages_per_query"] + 1):
            url = LIST.format(kw=urllib.parse.quote(kw), city=urllib.parse.quote(city), page=page)
            page_html = get_html(s, url)
            if not page_html:
                break
            nuxt = extract_nuxt(page_html)
            if not nuxt:
                print("    [warn] 实习僧 NUXT 还原失败，跳过该查询")
                break
            got = _walk(nuxt)
            if not got:
                break
            items, total = got
            if not items:
                break

            for it in items:
                uuid = str(it.get("uuid") or "")
                if not uuid or uuid in seen_uuid:
                    continue
                seen_uuid.add(uuid)
                title = strip_pua(it.get("name", ""))
                title = re.sub(r"\s{2,}", " ", title).strip()
                if not title:
                    continue
                cname = strip_pua(it.get("cname", ""))
                jcity = strip_pua(it.get("city", "")) or city
                degree = strip_pua(it.get("degree", ""))
                # 实习僧给的标签大多是"同事可爱/下午茶"这类福利宣传，对投递没帮助，
                # 只留可能影响决策的（转正、津贴、双休、接受大一大二等）
                KEEP = ("津贴", "转正", "留用", "双休", "餐", "房补", "远程", "不加班",
                        "大一大二", "寒假", "零基础", "接受", "急招", "长期")
                raw_tags = [strip_pua(x) for x in (it.get("i_tags") or [])]
                raw_tags += [strip_pua(x) for x in (it.get("c_tags") or [])]
                tags = [t for t in raw_tags if t and any(k in t for k in KEEP)]
                # 影响决策的标签排前面，福利宣传类的排后面（报告里只显示前 3 个）
                PRIORITY = ("转正", "留用", "大一大二", "零基础", "寒假", "津贴", "远程", "双休")
                tags.sort(key=lambda t: (0 if any(k in t for k in PRIORITY) else 1, len(t)))
                # 薪资字段也混淆了，拿不到就别硬编
                jobs[uuid] = Job(
                    title=title,
                    company=cname,
                    city=jcity,
                    salary="",
                    degree=degree,
                    job_type="实习",
                    source="实习僧",
                    url=DETAIL.format(uuid=uuid),
                    published=strip_pua(it.get("refresh", "")) or "",
                    tags=tags[:6],
                    query_track=QUERY_TRACK.get(kw, ""),
                    raw={"uuid": uuid, "c_uuid": it.get("c_uuid")},
                )

            # 翻页边界：total 已知就按 total 判断，否则 20 条满页继续
            if isinstance(total, int) and total > 0:
                if page * 20 >= total:
                    break
            elif len(items) < 20:
                break

    print(f"    实习僧: {len(jobs)} 条")
    return list(jobs.values())
