# -*- coding: utf-8 -*-
"""岗位数据模型。"""
from __future__ import annotations

import hashlib
import re
from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class Job:
    title: str = ""
    company: str = ""
    city: str = ""
    salary: str = ""
    degree: str = ""
    job_type: str = ""            # 实习 / 校招 / 社招
    source: str = ""              # 来源渠道名
    url: str = ""                 # 可点击的岗位链接
    published: str = ""           # 发布时间/刷新时间
    tags: list[str] = field(default_factory=list)
    track: str = ""               # 命中志愿：AI产品 / AI应用 / Java / ""
    confidence: str = ""          # title=标题直接命中 / query=搜索意图推断
    query_track: str = ""         # 该岗位是从哪类关键词搜出来的（推断用）
    tier: str = ""                # 企业分层：央国企 / 大厂 / 中小厂
    score: int = 0
    score_detail: dict[str, int] = field(default_factory=dict)
    raw: dict[str, Any] | None = None   # 原始数据（排错用，报告里不展示）

    # ---------- 派生 ----------
    @property
    def uid(self) -> str:
        """去重键：来源+公司+岗位名+城市（不看 URL，避免同岗位不同入口重复）"""
        basis = f"{self.source}|{self.company}|{self.title}|{self.city}"
        basis = re.sub(r"\s+", "", basis).lower()
        return hashlib.md5(basis.encode("utf-8")).hexdigest()[:16]

    @property
    def link(self) -> str:
        return self.url or ""

    def to_dict(self) -> dict:
        d = asdict(self)
        d.pop("raw", None)
        d["uid"] = self.uid
        return d


def guess_job_type(*texts: str) -> str:
    """从标题/标签里判断岗位类型。"""
    blob = " ".join(t for t in texts if t)
    if any(k in blob for k in ("实习", "Intern", "intern", "见习")):
        return "实习"
    if any(k in blob for k in ("校招", "应届", "校园招聘", "管培", "Campus", "campus", "毕业生")):
        return "校招"
    if any(k in blob for k in ("社招", "经验", "资深", "高级", "专家")):
        return "社招"
    return ""
