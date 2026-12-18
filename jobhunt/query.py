# -*- coding: utf-8 -*-
"""筛选条件模型、规则解析、过滤。

前后端共用同一套条件字段（8 个），保证「页面看到的」和「导出的」语义一致。
"""
from __future__ import annotations

import re
import urllib.parse

from . import config

# BOSS 直聘城市代码
BOSS_CITY = {
    "深圳": "101280600", "广州": "101280100", "东莞": "101281600",
    "佛山": "101280800", "珠海": "101280700", "惠州": "101280300",
    "中山": "101281800", "江门": "101280900", "肇庆": "101281500",
    "汕头": "101280500",
}

FIELDS = ("keyword", "track", "city", "tier", "job_type", "degree", "salary_min", "exclude")

TRACKS = ("AI应用", "Java", "")
TIERS = ("央国企", "中小厂", "大厂", "")
JOB_TYPES = ("实习", "校招", "")
DEGREES = ("本科", "")

# 规则解析认识的技术词（识别不了就落到 keyword）
TECH_WORDS = [
    "Agent", "agent", "RAG", "大模型", "LLM", "多模态", "全栈", "后端", "前端",
    "微服务", "Spring", "数据开发", "测试开发", "客户端", "嵌入式",
]

# 软条件标签：岗位标签里常见，筛选时走 keyword 匹配（会一起搜 tags）
SOFT_TAGS = ["可转正", "转正", "不加班", "双休", "远程", "大一大二", "零基础", "包吃", "包住"]

# 行业 / 职能词：识别为关键词，让"会计""运营""护士"这类需求也能直接搜
INDUSTRY_WORDS = [
    # 财经 / 职能
    "会计", "财务", "审计", "税务", "出纳", "人力资源", "HR", "行政", "法务", "律师",
    "采购", "供应链", "物流", "仓储", "客服", "外贸", "跟单", "报关",
    # 市场 / 运营 / 内容
    "销售", "市场", "品牌", "公关", "运营", "新媒体运营", "新媒体", "电商", "直播",
    "产品经理", "产品运营", "产品",
    "编辑", "记者", "文案", "平面设计", "UI设计", "视觉设计", "视频剪辑", "摄影", "主播",
    # 教育 / 医疗 / 服务
    "教师", "老师", "教育", "培训", "讲师", "护士", "医护", "医生", "药剂", "药学", "医药",
    "酒店", "旅游", "餐饮", "零售", "快消", "房地产", "物业", "翻译",
    # 工科 / 制造
    "机械", "电气", "自动化", "土木", "建筑", "工程", "制造", "生产", "工艺",
    "质检", "质量", "设备", "维修", "化工", "材料", "生物", "食品", "新能源",
    "汽车", "能源", "环保", "电力", "通信",
    # 金融
    "金融", "银行", "证券", "保险", "投资", "风控",
]

# 识别行业词时按长度倒序，避免"新媒体"先于"新媒体运营"命中
_INDUSTRY_SORTED = sorted(INDUSTRY_WORDS, key=len, reverse=True)


def empty() -> dict:
    return {
        "keyword": "", "track": "", "city": "", "tier": "",
        "job_type": "", "degree": "", "salary_min": 0, "exclude": [],
    }


def normalize(cond: dict | None) -> dict:
    """白名单校验：非法值丢弃，保证条件结构永远合法。"""
    out = empty()
    if not isinstance(cond, dict):
        return out

    for k in ("keyword", "city"):
        v = cond.get(k)
        if isinstance(v, str):
            out[k] = v.strip()[:40]

    track = cond.get("track")
    out["track"] = track if track in TRACKS else ""
    tier = cond.get("tier")
    out["tier"] = tier if tier in TIERS else ""
    jt = cond.get("job_type")
    out["job_type"] = jt if jt in JOB_TYPES else ""
    deg = cond.get("degree")
    out["degree"] = deg if deg in DEGREES else ""

    sm = cond.get("salary_min")
    try:
        out["salary_min"] = max(0, int(sm or 0))
    except (TypeError, ValueError):
        out["salary_min"] = 0

    ex = cond.get("exclude")
    if isinstance(ex, str):
        ex = [x.strip() for x in re.split(r"[,，\s]+", ex) if x.strip()]
    if isinstance(ex, list):
        out["exclude"] = [str(x).strip()[:20] for x in ex if str(x).strip()][:10]
    return out


def _parse_exclude(t: str) -> list[str]:
    """从 '不要外包 / 排除驻场 / 不接受996' 里抠排除词。"""
    out: list[str] = []
    for m in re.finditer(r"(?:不要|排除|不接受|不想要|别要)([\u4e00-\u9fa5A-Za-z]{2,8})", t):
        w = m.group(1).strip()
        if w and w not in out:
            out.append(w)
    return out[:5]


def parse_local(text: str) -> dict:
    """纯规则解析：把一句话拆成条件。"""
    t = (text or "").strip()
    c = empty()
    if not t:
        return c

    # 城市
    for city in config.CITIES:
        if city in t:
            c["city"] = city
            break

    # 方向
    if re.search(r"(AI|人工智能|大模型|LLM|Agent|智能体|RAG)", t, re.I):
        c["track"] = "AI应用"
    elif re.search(r"(Java|后端|服务端|后台)", t, re.I):
        c["track"] = "Java"

    # 企业性质
    if re.search(r"(央国企|央企|国企|国有)", t):
        c["tier"] = "央国企"
    elif "中小厂" in t or "中小企业" in t:
        c["tier"] = "中小厂"
    elif "大厂" in t:
        c["tier"] = "大厂"

    # 类型
    if "实习" in t:
        c["job_type"] = "实习"
    elif re.search(r"(校招|秋招|春招|应届)", t):
        c["job_type"] = "校招"

    # 学历
    if "本科" in t:
        c["degree"] = "本科"

    # 日薪
    m = re.search(r"(\d{2,4})\s*(?:元)?\s*[/每]\s*天", t)
    if not m:
        m = re.search(r"(\d{2,4})\s*(?:元|块)?\s*以上", t)
    if m:
        c["salary_min"] = int(m.group(1))

    # 排除词
    c["exclude"] = _parse_exclude(t)

    # 关键词：技术词 / 行业词 / 软条件 / 剩余文字兜底
    c["keyword"] = _extract_keyword(t, c)

    return normalize(c)


def _extract_keyword(t: str, c: dict) -> str:
    """从需求里提取岗位方向关键词。

    顺序：技术词 → 行业/职能词（最长优先）→ 软条件 → 剩余文字兜底。
    剩余文字兜底只在没识别出方向时用（如"兽医""花艺师"这种词表没收的行业）。
    """
    # 1) 技术词
    for w in sorted(TECH_WORDS, key=len, reverse=True):
        if w.lower() in t.lower():
            return w

    # 2) 行业 / 职能词
    for w in _INDUSTRY_SORTED:
        if w in t:
            return w

    # 3) 软条件
    for w in SOFT_TAGS:
        if w in t:
            return w

    # 4) 已识别出 AI/Java 方向时不再兜底，避免把"AI""开发"当关键词误过滤
    if c.get("track"):
        return ""

    # 5) 剩余文字兜底：删掉已知条件词，取第一个像样的片段
    known = (
        list(config.CITIES) + INDUSTRY_WORDS + TECH_WORDS + SOFT_TAGS
        + ["人工智能", "AI", "实习", "校招", "秋招", "春招", "应届", "央国企", "央企",
           "国企", "国有", "中小厂", "中小企业", "大厂", "本科", "大专", "硕士", "博士",
           "不要", "排除", "不接受", "不想要", "别要", "求职", "招聘", "岗位", "工作",
           "职位", "行业", "方向", "方面", "公司", "企业", "我想找", "我想", "找一份",
           "有没有", "推荐", "请帮我", "帮我", "我要", "我", "想", "找", "的", "一份",
           "个", "请", "帮", "要", "应聘", "求职"]
    )
    s = t
    for w in sorted(set(w for w in known if w), key=len, reverse=True):
        s = s.replace(w, " ")
    s = re.sub(r"\d+\s*(?:元|块|k|K)?\s*(?:[/每]\s*[天月])?", " ", s)
    s = re.sub(r"[，。,.!！?？、；;：:/\s（）()【】\[\]|]+", " ", s)
    for p in s.split():
        if 2 <= len(p) <= 8:
            return p
    return ""


def salary_floor(salary: str) -> int | None:
    """'180-250/天' -> 180；'350/天' -> 350；'面议' -> None。"""
    s = salary or ""
    m = re.search(r"(\d+)\s*-\s*\d+\s*/\s*天", s)
    if m:
        return int(m.group(1))
    m = re.search(r"(\d+)\s*/\s*天", s)
    if m:
        return int(m.group(1))
    # 月薪折算（按 22 天）——只作下限粗判
    m = re.search(r"(\d+)\s*-\s*\d+\s*/\s*月", s)
    if m:
        return int(m.group(1)) // 22
    m = re.search(r"(\d+)\s*/\s*月", s)
    if m:
        return int(m.group(1)) // 22
    return None


def _text(j: dict) -> str:
    return " ".join([
        j.get("title") or "", j.get("company") or "",
        " ".join(j.get("tags") or []), j.get("city") or "",
    ]).lower()


def run_filter(jobs: list[dict], cond: dict) -> list[dict]:
    """按条件过滤。纯函数，对 JSON 列表操作。"""
    c = normalize(cond)
    out = []
    for j in jobs:
        if c["track"] and j.get("track") != c["track"]:
            continue
        if c["city"] and c["city"] not in (j.get("city") or ""):
            continue
        if c["tier"] and j.get("tier") != c["tier"]:
            continue
        if c["job_type"] and j.get("job_type") != c["job_type"]:
            continue
        if c["degree"] == "本科":
            deg = j.get("degree") or ""
            if "硕士" in deg or "博士" in deg:
                continue
        if c["salary_min"]:
            floor = salary_floor(j.get("salary") or "")
            if floor is None or floor < c["salary_min"]:
                continue
        if c["keyword"] and c["keyword"].lower() not in _text(j):
            continue
        if c["exclude"]:
            blob = _text(j)
            # 单字母排除词（如 "a"）会误伤所有含该字母的岗位，至少 2 个字符才生效
            words = [e for e in c["exclude"] if len(e) >= 2]
            if any(e.lower() in blob for e in words):
                continue
        out.append(j)
    return out


def describe(cond: dict) -> str:
    c = normalize(cond)
    bits = []
    if c["city"]:
        bits.append(c["city"])
    if c["tier"]:
        bits.append(c["tier"])
    if c["job_type"]:
        bits.append(c["job_type"])
    if c["track"]:
        bits.append("AI 开发" if c["track"] == "AI应用" else "Java 开发")
    if c["keyword"]:
        bits.append(f"关键词「{c['keyword']}」")
    if c["degree"] == "本科":
        bits.append("本科可投")
    if c["salary_min"]:
        bits.append(f"日薪 ≥{c['salary_min']}")
    if c["exclude"]:
        bits.append("排除：" + "、".join(c["exclude"]))
    return "；".join(bits) if bits else "不限条件"


def external_links(cond: dict) -> list[dict]:
    """生成 BOSS / 前程无忧 的搜索直达链接（按当前条件）。"""
    c = normalize(cond)
    kw = c["keyword"]
    if not kw:
        if c["track"] == "AI应用":
            kw = "AI开发"
        elif c["track"] == "Java":
            kw = "Java开发"
        else:
            kw = "AI开发"
    city = c["city"] or "深圳"
    q = urllib.parse.quote(kw)
    boss_city = BOSS_CITY.get(city, "101280600")
    code = config.JOB51_CITY.get(city, "")
    return [
        {"name": "BOSS直聘",
         "url": f"https://www.zhipin.com/web/geek/job?query={q}&city={boss_city}"},
        {"name": "前程无忧",
         "url": f"https://we.51job.com/pc/search?keyword={q}&jobArea={code}"},
    ]
