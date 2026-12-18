# -*- coding: utf-8 -*-
"""生成单文件 HTML 报告：内联样式与脚本，双击即可打开，无需联网。"""
from __future__ import annotations

import html as _html
import json
import os
import urllib.parse
from datetime import datetime

from . import config
from .models import Job


def _j(obj) -> str:
    """安全嵌入 <script> 的 JSON。"""
    return json.dumps(obj, ensure_ascii=False).replace("</", "<\\/")


CSS = r"""
:root{
  --bg:#f5f6fa; --card:#ffffff; --ink:#141a2b; --muted:#6b7385; --line:#e6e8f0;
  --brand:#4f46e5; --brand2:#7c3aed; --ai:#2563eb; --java:#ea580c;
  --ok:#059669; --warn:#d97706; --shadow:0 1px 2px rgba(16,24,40,.04),0 8px 24px rgba(16,24,40,.06);
}
*{box-sizing:border-box}
body{
  margin:0;background:var(--bg);color:var(--ink);
  font-family:-apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC","Hiragino Sans GB","Microsoft YaHei",sans-serif;
  font-size:14px;line-height:1.6;-webkit-font-smoothing:antialiased;
}
a{color:inherit;text-decoration:none}
.wrap{max-width:1180px;margin:0 auto;padding:0 20px 80px}

/* ---------- header ---------- */
.hero{
  background:linear-gradient(120deg,#1e1b4b 0%,#312e81 45%,#4f46e5 100%);
  color:#fff;padding:38px 0 64px;position:relative;overflow:hidden;
}
.hero::after{
  content:"";position:absolute;right:-120px;top:-120px;width:420px;height:420px;
  background:radial-gradient(circle,rgba(124,58,237,.55),transparent 65%);border-radius:50%;
}
.hero .wrap{position:relative;padding-bottom:0}
.hero h1{margin:0 0 6px;font-size:27px;letter-spacing:.3px;font-weight:700}
.hero .sub{color:#c7c9f2;font-size:13.5px}
.hero .sub b{color:#fff;font-weight:600}
.pills{display:flex;flex-wrap:wrap;gap:8px;margin-top:18px}
.pill{
  background:rgba(255,255,255,.12);border:1px solid rgba(255,255,255,.18);
  padding:5px 12px;border-radius:999px;font-size:12.5px;color:#e9e9ff;
}
.pill strong{color:#fff}

/* ---------- stats ---------- */
.stats{display:grid;grid-template-columns:repeat(7,1fr);gap:12px;margin-top:-38px;position:relative;z-index:2}
.stat{background:var(--card);border-radius:14px;padding:16px 14px;box-shadow:var(--shadow);border:1px solid var(--line)}
.stat .n{font-size:25px;font-weight:750;letter-spacing:-.5px;line-height:1.15}
.stat .l{font-size:12px;color:var(--muted);margin-top:3px}
.stat.ai .n{color:var(--ai)} .stat.jv .n{color:var(--java)}
.stat.it .n{color:var(--ok)} .stat.cm .n{color:var(--warn)}
.stat.soe .n{color:#0e7490} .stat.mid .n{color:#7c3aed}

/* ---------- toolbar ---------- */
.toolbar{
  background:var(--card);border:1px solid var(--line);border-radius:14px;box-shadow:var(--shadow);
  padding:14px;margin:22px 0 16px;display:flex;flex-wrap:wrap;gap:10px;align-items:center;position:sticky;top:10px;z-index:20;
}
.toolbar input[type=search]{
  flex:1 1 240px;min-width:180px;padding:9px 13px;border:1px solid var(--line);border-radius:10px;
  font-size:13.5px;background:#fbfbfe;color:var(--ink);outline:none;
}
.toolbar input[type=search]:focus{border-color:var(--brand);box-shadow:0 0 0 3px rgba(79,70,229,.12)}
select{
  padding:9px 11px;border:1px solid var(--line);border-radius:10px;background:#fbfbfe;
  font-size:13px;color:var(--ink);outline:none;cursor:pointer;
}
.chips{display:flex;gap:6px;flex-wrap:wrap}
.chip{
  padding:7px 12px;border-radius:999px;border:1px solid var(--line);background:#fbfbfe;
  font-size:12.5px;cursor:pointer;user-select:none;transition:.15s;color:#3d4356;
}
.chip:hover{border-color:#c7c9e8}
.chip.on{background:var(--brand);border-color:var(--brand);color:#fff;font-weight:600}
.count{font-size:12.5px;color:var(--muted);margin-left:auto;white-space:nowrap}
.count b{color:var(--brand)}

/* ---------- job list ---------- */
.jobs{display:flex;flex-direction:column;gap:10px}
.job{
  background:var(--card);border:1px solid var(--line);border-radius:13px;padding:15px 18px;
  display:grid;grid-template-columns:38px 1fr auto;gap:14px;align-items:center;
  box-shadow:var(--shadow);transition:.16s;
}
.job:hover{border-color:#cfd2e8;transform:translateY(-1px)}
.rk{font-size:13px;font-weight:700;color:#b6bad0;text-align:center}
.job.top .rk{color:var(--brand)}
.jt{font-size:15.5px;font-weight:650;margin-bottom:5px;letter-spacing:.1px}
.jt .hkw{background:linear-gradient(transparent 62%, #ffe08a 62%);padding:0 1px}
.meta{display:flex;flex-wrap:wrap;gap:7px;align-items:center;font-size:12.5px;color:var(--muted)}
.tag{background:#f1f2f9;border-radius:6px;padding:2px 7px;font-size:11.5px;color:#4b5169}
.tag.ai{background:#e8efff;color:#1d4ed8}
.tag.ag{background:#eef0f7;color:#4b5169}
.tag.soe{background:#e0f2f7;color:#0e7490;font-weight:600}
.tag.mid{background:#f3e8ff;color:#7c3aed}
.tag.jv{background:#fff0e6;color:#c2410c}
.tag.it{background:#e7f7f0;color:#047857}
.tag.cm{background:#fef3e2;color:#b45309}
.src{font-size:11.5px;color:#9aa0b4;border-left:1px solid var(--line);padding-left:7px;margin-left:1px}
.act{display:flex;flex-direction:column;align-items:flex-end;gap:7px}
.score{
  font-size:12px;font-weight:700;color:#fff;background:linear-gradient(135deg,var(--brand),var(--brand2));
  padding:3px 9px;border-radius:999px;white-space:nowrap;
}
.score.na{background:#dfe2ee;color:#8a90a6}
.go{
  display:inline-block;background:#f4f4fe;color:var(--brand);border:1px solid #dcdcf8;
  padding:6px 13px;border-radius:9px;font-size:12.5px;font-weight:600;white-space:nowrap;
}
.go:hover{background:var(--brand);color:#fff;border-color:var(--brand)}
.empty{text-align:center;padding:60px 20px;color:var(--muted);background:var(--card);border-radius:14px;border:1px dashed var(--line)}

/* ---------- sections ---------- */
h2.sec{font-size:17px;margin:34px 0 4px;letter-spacing:.2px}
.sec-sub{font-size:12.5px;color:var(--muted);margin-bottom:14px}
.chan{display:grid;grid-template-columns:repeat(auto-fill,minmax(268px,1fr));gap:12px}
h3.grp{font-size:13.5px;font-weight:650;color:#4b5169;margin:18px 0 10px;padding-left:9px;border-left:3px solid var(--brand)}
.gnote{font-size:12.5px;color:#5b6178;background:#f7f8fd;border:1px solid var(--line);border-radius:10px;padding:10px 13px;margin-bottom:12px;line-height:1.75}
.gnote b{color:var(--ink)}
.cbox{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:14px 15px;box-shadow:var(--shadow)}
.cbox .cn{font-weight:650;font-size:14px;display:flex;align-items:center;gap:7px;margin-bottom:5px}
.dot{width:7px;height:7px;border-radius:50%;background:var(--ok);flex:0 0 auto}
.dot.w{background:var(--warn)}
.dot.g{background:#a5abc2}
.cbox .cd{font-size:12px;color:var(--muted);min-height:34px}
.cbox .cl{font-size:12px;color:var(--brand);font-weight:600}
.cbox .cl:hover{text-decoration:underline}
.clinks{display:flex;flex-wrap:wrap;gap:12px;margin-top:2px}

.foot{margin-top:40px;padding-top:18px;border-top:1px solid var(--line);font-size:12px;color:var(--muted);line-height:1.9}
.foot code{background:#eef0f7;padding:1px 6px;border-radius:5px;font-size:11.5px}
@media(max-width:900px){
  .stats{grid-template-columns:repeat(3,1fr)}
  .job{grid-template-columns:1fr;gap:8px}
  .rk{display:none}
  .act{flex-direction:row;justify-content:space-between;align-items:center}
}
@media(max-width:560px){.stats{grid-template-columns:repeat(2,1fr)}}
"""

JS = r"""
const DATA = window.__JOBS__ || [];
let state = {q:"", track:"", type:"", city:"", src:"", tier:"对口", sort:"score"};

function esc(s){return String(s==null?"":s).replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));}

function trackBadge(t){
  if(t==="AI应用") return '<span class="tag ai">AI开发</span>';
  if(t==="Java") return '<span class="tag jv">Java</span>';
  return '';
}
function typeBadge(t){
  if(t==="实习") return '<span class="tag it">实习</span>';
  if(t==="校招") return '<span class="tag cm">校招</span>';
  if(t==="社招") return '<span class="tag">社招</span>';
  return '';
}
function tierBadge(t){
  if(t==="央国企") return '<span class="tag soe">央国企</span>';
  if(t==="中小厂") return '<span class="tag mid">中小厂</span>';
  if(t==="大厂") return '<span class="tag">大厂</span>';
  return '';
}
function confBadge(j){
  if(j.confidence==="query") return '<span class="tag" title="标题里没写明确方向，是按搜索来源推断的">推断</span>';
  if(j.confidence==="weak") return '<span class="tag" title="标题只有泛技术词，Java 方向待确认，点进去看一眼">方向待确认</span>';
  return '';
}
function hl(title,q){
  if(!q) return esc(title);
  const i=title.toLowerCase().indexOf(q.toLowerCase());
  if(i<0) return esc(title);
  return esc(title.slice(0,i))+'<span class="hkw">'+esc(title.slice(i,i+q.length))+'</span>'+esc(title.slice(i+q.length));
}

function apply(){
  let list = DATA.slice();
  if(state.track) list = list.filter(j=> j.track===state.track || (state.track==="AI"&&j.track&&j.track.startsWith("AI")));
  if(state.type)  list = list.filter(j=> j.job_type===state.type);
  if(state.tier==="对口") list = list.filter(j=> j.tier==="央国企"||j.tier==="中小厂");
  else if(state.tier)  list = list.filter(j=> j.tier===state.tier);
  if(state.city)  list = list.filter(j=> j.city.indexOf(state.city)>=0);
  if(state.src)   list = list.filter(j=> j.source===state.src);
  if(state.q){
    const q = state.q.toLowerCase();
    list = list.filter(j=> (j.title+" "+j.company+" "+j.tags.join(" ")+" "+j.city).toLowerCase().indexOf(q)>=0);
  }
  if(state.sort==="score") list.sort((a,b)=> (b.track?1:0)-(a.track?1:0) || b.score-a.score);
  else if(state.sort==="tier") {
    const order = {"央国企":0, "中小厂":1, "大厂":2, "":3};
    list.sort((a,b)=> (order[a.tier]??3)-(order[b.tier]??3) || b.score-a.score);
  }
  else if(state.sort==="company") list.sort((a,b)=> a.company.localeCompare(b.company,"zh"));
  else if(state.sort==="type") list.sort((a,b)=> (a.job_type==="实习"?0:1)-(b.job_type==="实习"?0:1));
  render(list);
}

function render(list){
  document.getElementById("cnt").innerHTML = '显示 <b>'+list.length+'</b> / '+DATA.length+' 个岗位';
  const box = document.getElementById("jobs");
  if(!list.length){
    box.innerHTML = '<div class="empty">没有符合条件的岗位，放宽一下筛选试试。</div>';
    return;
  }
  box.innerHTML = list.map((j,i)=>{
    const why = Object.entries(j.score_detail||{}).map(([k,v])=>k+" +"+v).join(" ／ ");
    const sc = j.score>0 ? '<span class="score" title="'+esc(why)+'">'+j.score+' 分</span>' : '<span class="score na">—</span>';
    const sal = j.salary ? '<span class="tag">'+esc(j.salary)+'</span>' : '';
    const deg = j.degree && j.degree!=="不限" ? '<span class="tag">'+esc(j.degree)+'</span>' : '';
    const tags = j.tags.slice(0,3).map(t=>'<span class="tag">'+esc(t)+'</span>').join("");
    return '<div class="job'+(i<3?' top':'')+'">'
      + '<div class="rk">'+(i+1)+'</div>'
      + '<div><div class="jt">'+hl(j.title,state.q)+'</div>'
      +   '<div class="meta">'
      +     '<span><b>'+esc(j.company)+'</b></span>'
      +     '<span>'+esc(j.city)+'</span>'
      +     trackBadge(j.track) + tierBadge(j.tier) + typeBadge(j.job_type) + confBadge(j) + sal + deg + tags
      +     '<span class="src">'+esc(j.source)+'</span>'
      +   '</div></div>'
      + '<div class="act">'+sc
      +   (j.url ? '<a class="go" href="'+esc(j.url)+'" target="_blank" rel="noopener">查看岗位 →</a>' : '<span class="src">无直达链接</span>')
      + '</div></div>';
  }).join("");
}

function chip(el){
  const group = el.dataset.group, val = el.dataset.val;
  document.querySelectorAll('[data-group="'+group+'"]').forEach(x=>x.classList.remove("on"));
  el.classList.add("on");
  state[group] = (group==="q") ? val : val;
  apply();
}

window.addEventListener("DOMContentLoaded", ()=>{
  const q = document.getElementById("q");
  q.addEventListener("input", ()=>{ state.q=q.value.trim(); apply(); });
  document.getElementById("sort").addEventListener("change", e=>{ state.sort=e.target.value; apply(); });
  document.getElementById("city").addEventListener("change", e=>{
    state.city=e.target.value;
    document.querySelectorAll('[data-group="city"]').forEach(x=>x.classList.toggle("on", x.dataset.val===e.target.value));
    apply();
  });
  document.querySelectorAll('.chip').forEach(c=>c.addEventListener("click",()=>chip(c)));
  apply();
});
"""


def build_html(jobs: list[Job], source_status: list[dict], out_path: str) -> str:
    now = datetime.now()
    rows = [j.to_dict() for j in jobs]
    # 招聘站的标签里常带 &amp; 之类实体，有时还双重转义过，清一下免得页面显示怪字符
    for r in rows:
        r["tags"] = [_html.unescape(_html.unescape(t)) for t in r.get("tags", [])]

    # ---------- 概览 ----------
    n_total = len(rows)
    n_ai_a = sum(1 for r in rows if r["track"] == "AI应用")
    n_ai_p = sum(1 for r in rows if r["track"] == "AI产品")
    n_jv = sum(1 for r in rows if r["track"] == "Java")
    n_other = n_total - n_ai_a - n_jv
    n_intern = sum(1 for r in rows if r["job_type"] == "实习")
    n_soe = sum(1 for r in rows if r.get("tier") == "央国企")
    n_mid = sum(1 for r in rows if r.get("tier") == "中小厂")
    n_big = sum(1 for r in rows if r.get("tier") == "大厂")
    cities = sorted({c for r in rows for c in r["city"].split("/") if c})
    n_city = len([c for c in cities if c in config.CITIES]) or len(cities)

    # 城市下拉
    city_opts = "".join(
        f'<option value="{c}">{c}</option>' for c in config.CITIES if any(c in r["city"] for r in rows)
    )
    src_opts = "".join(
        f'<option value="{s}">{s}</option>' for s in dict.fromkeys(r["source"] for r in rows)
    )

    def chip_group(group: str, items: list[tuple[str, str]], default: str = "") -> str:
        out = []
        for val, label in items:
            on = " on" if val == default else ""
            out.append(f'<span class="chip{on}" data-group="{group}" data-val="{val}">{label}</span>')
        return "".join(out)

    chips_track = chip_group("track", [
        ("", "全部岗位"), ("AI应用", "AI 开发"), ("Java", "Java 开发"),
    ], default="")
    chips_type = chip_group("type", [
        ("", "全部类型"), ("实习", "实习"), ("校招", "校招"), ("社招", "社招"),
    ], default="")
    # 默认只看"对口"（央国企 + 中小厂）——对末流二本来说这才是主战场
    chips_tier = chip_group("tier", [
        ("对口", "对口（央国企+中小厂）"), ("央国企", "央国企"),
        ("中小厂", "中小厂"), ("大厂", "大厂"), ("", "全部企业"),
    ], default="对口")

    # ---------- 渠道 ----------
    src_cards = []
    for st in source_status:
        ok = st.get("ok")
        dot = "dot" if ok else "dot w"
        detail = st.get("note", "")
        if ok:
            detail = f'{detail} · 本次采到 <b>{st.get("count", 0)}</b> 条'
        else:
            detail = f'{detail} · 本次失败：{st.get("error", "未知原因")}'
        src_cards.append(
            f'<div class="cbox"><div class="cn"><span class="{dot}"></span>{st["source"]}'
            f'<span style="font-weight:400;font-size:11.5px;color:#8a90a6">直采</span></div>'
            f'<div class="cd">{detail}</div></div>'
        )

    def _portal_card(p: dict) -> str:
        links = []
        for kw in ("AI产品", "AI应用", "Java"):
            link = p["url"].replace("{kw}", urllib.parse.quote(kw)).replace("{city}", "深圳")
            links.append(f'<a class="cl" href="{link}" target="_blank" rel="noopener">{kw} →</a>')
        return (
            f'<div class="cbox"><div class="cn"><span class="dot g"></span>{p["name"]}'
            f'<span style="font-weight:400;font-size:11.5px;color:#8a90a6">入口</span></div>'
            f'<div class="cd">{p["note"]}</div>'
            f'<div class="clinks">{"".join(links)}</div></div>'
        )

    # 按「央国企 / 中小厂 / 综合平台」分组展示
    _groups: dict[str, list[dict]] = {}
    for p in config.PORTALS:
        _groups.setdefault(p.get("group", "综合平台"), []).append(p)
    portal_html = ""
    _GROUP_NOTE = {
        "央国企": "央国企的实习岗本来就少（它们主要招校招正式工），所以直采只捞到十几条。"
                 "真正的央国企盘子在下面这些地方——<b>国聘网是主入口</b>，省国资委和南方电网/中广核的官网次之，"
                 "秋招一般在 9–11 月、春招 3–4 月集中放岗。",
        "中小厂": "中小厂是实习的主战场，脚本已经从实习僧直采了 120+ 条。"
                 "下面这些本地平台能补一批实习僧覆盖不到的（东莞/佛山/中山的制造业数字化转型岗尤其多）。",
        "综合平台": "综合大站，岗位量大但需要自己筛。BOSS 和拉勾对脚本有风控，只给直达链接。",
    }
    for gname in ("央国企", "中小厂", "综合平台"):
        items = _groups.get(gname)
        if not items:
            continue
        note = _GROUP_NOTE.get(gname, "")
        portal_html += (f'<h3 class="grp">{gname}</h3>'
                        + (f'<div class="gnote">{note}</div>' if note else "")
                        + f'<div class="chan">{"".join(_portal_card(p) for p in items)}</div>')

    company_cards = []
    for name, url, note in config.COMPANY_SITES:
        company_cards.append(
            f'<div class="cbox"><div class="cn"><span class="dot g"></span>{name}</div>'
            f'<div class="cd">{note}</div>'
            f'<a class="cl" href="{url}" target="_blank" rel="noopener">进官网投递 →</a></div>'
        )

    html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>求职岗位报告 · {now:%Y-%m-%d} · AI/Java · 广东</title>
<style>{CSS}</style>
</head>
<body>
<div class="hero">
  <div class="wrap">
    <h1>求职岗位雷达 · 广东</h1>
    <div class="sub">生成于 <b>{now:%Y-%m-%d %H:%M}</b>　｜　主线：<b>先落地实习</b>，边实习边秋招/春招</div>
    <div class="pills">
      <span class="pill">第一志愿 <strong>AI 开发</strong></span>
      <span class="pill">第二志愿 <strong>Java 开发</strong></span>
      <span class="pill">主攻 <strong>央国企 · 中小厂</strong></span>
      <span class="pill">地域 <strong>广东省 · 覆盖 {n_city} 个城市</strong></span>
    </div>
  </div>
</div>

<div class="wrap">
  <div class="stats">
    <div class="stat"><div class="n">{n_soe + n_mid}</div><div class="l">对口岗位</div></div>
    <div class="stat soe"><div class="n">{n_soe}</div><div class="l">央国企</div></div>
    <div class="stat mid"><div class="n">{n_mid}</div><div class="l">中小厂</div></div>
    <div class="stat ai"><div class="n">{n_ai_a}</div><div class="l">AI 开发</div></div>
    <div class="stat jv"><div class="n">{n_jv}</div><div class="l">Java</div></div>
    <div class="stat"><div class="n">{n_other}</div><div class="l">其他行业</div></div>
    <div class="stat it"><div class="n">{n_intern}</div><div class="l">实习岗</div></div>
  </div>

  <div class="toolbar">
    <input id="q" type="search" placeholder="搜岗位 / 公司 / 标签，比如 大模型、产品经理、字节">
    <div class="chips">{chips_track}</div>
    <div class="chips">{chips_type}</div>
    <div class="chips">{chips_tier}</div>
    <select id="city">
      <option value="">全部城市</option>
      {city_opts}
    </select>
    <select id="sort">
      <option value="score">按匹配分排序</option>
      <option value="tier">央国企 / 中小厂优先</option>
      <option value="type">实习优先</option>
      <option value="company">按公司名</option>
    </select>
    <span class="count" id="cnt"></span>
  </div>

  <div class="jobs" id="jobs"></div>

  <h2 class="sec">渠道总览 · 直采</h2>
  <div class="sec-sub">这些渠道是脚本直接抓的真岗位，下面列表里的岗位来自这里。</div>
  <div class="chan">{"".join(src_cards)}</div>

  <h2 class="sec">渠道总览 · 平台入口</h2>
  <div class="sec-sub">这些站对脚本有风控（滑块/字体混淆/加密），不硬抓，给你带关键词的直达页，点开就能用。</div>
  {portal_html}

  <h2 class="sec">渠道总览 · 公司官网</h2>
  <div class="sec-sub">官网投递最稳、最不容易被中介截胡。广东本地企业按需点开。</div>
  <div class="chan">{"".join(company_cards)}</div>

  <div class="foot">
    <b>怎么用：</b>先按「匹配分」从上往下看；想按企业性质排就切「央国企 / 中小厂优先」。<br>
    <b>全行业：</b>不限于开发岗——会计、运营、设计、销售、医护等岗位都能通过需求关键词采集；
    <b>AI 开发</b> 和 <b>Java 开发</b> 只是默认技术方向，带方向标签的岗位会额外加分。<br>
    <b>分数怎么来的：</b>志愿命中（AI开发 96 / Java 55）+ 城市 + 实习/校招
    + <b>企业分层</b>（央国企 +30、中小厂 +20、大厂 +0）+ 学历门槛（要求硕博 −18、本科可投 +6）。<br>
    <b>为什么大厂不加分：</b>你是末流二本，大厂投了大概率石沉大海，把简历和精力留给央国企和中小厂更划算。大厂岗位仍然保留，想投可以筛「大厂」看。<br>
    <b>数据说明：</b>岗位为脚本实时抓取，抓取时间 {now:%Y-%m-%d %H:%M}；实习僧岗位名做了字体混淆，已回填详情页修正，个别字仍可能缺失。<br>
    <b>怎么刷新：</b>在项目目录执行 <code>python run.py</code>，会重新抓一遍并覆盖 <code>report/</code> 下的报告。<br>
    <b>提醒：</b>岗位随时会招满，看到合适的当天就投；投中小厂前先用「看准网」查一下公司和面试评价。
  </div>
</div>

<script>window.__JOBS__ = {_j(rows)};</script>
<script>{JS}</script>
</body>
</html>"""

    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(html)
    return out_path


# ============================================================
# 筛选结果报告（平台模式导出用，服务端静态渲染）
# ============================================================
def _esc(s) -> str:
    return _html.escape(str(s if s is not None else ""), quote=True)


def build_filtered_html(jobs: list[dict], conditions: dict, meta: dict, out_path: str) -> str:
    """按筛选条件生成的静态 HTML：不依赖 JS，双击可看，可分享。"""
    from .query import describe

    desc = describe(conditions)
    from .query import external_links
    ext_links = external_links(conditions)
    ext_html = " ｜ ".join(
        f'<a href="{_esc(l["url"])}" target="_blank" rel="noopener" style="color:var(--brand)">{_esc(l["name"])} 搜同条件 →</a>'
        for l in ext_links
    )
    now = datetime.now()
    gen = meta.get("generated_at") or ""
    meta_bits = []
    if gen:
        meta_bits.append(f"数据采集于 {_esc(gen)}")
    meta_bits.append(f"命中 <b>{len(jobs)}</b> 条")
    meta_bits.append(f"筛选于 {now:%Y-%m-%d %H:%M}")

    cards = []
    for i, j in enumerate(jobs, 1):
        track = j.get("track") or ""
        tier = j.get("tier") or ""
        jt = j.get("job_type") or ""
        track_cls = {"AI应用": "ai", "Java": "jv"}.get(track, "ag")
        track_txt = {"AI应用": "AI开发", "Java": "Java"}.get(track, track)
        track_tag = f'<span class="tag {track_cls}">{_esc(track_txt)}</span>' if track else ""
        tier_cls = {"央国企": "soe", "中小厂": "mid"}.get(tier, "ag")
        jt_cls = {"实习": "it", "校招": "cm"}.get(jt, "ag")
        tags = "".join(
            f'<span class="tag">{_esc(t)}</span>' for t in (j.get("tags") or [])[:3]
        )
        sal = f'<span class="tag">{_esc(j["salary"])}</span>' if j.get("salary") else ""
        deg = f'<span class="tag">{_esc(j["degree"])}</span>' if j.get("degree") else ""
        url = j.get("url") or ""
        go = (f'<a class="go" href="{_esc(url)}" target="_blank" rel="noopener">查看岗位 →</a>'
              if url else '<span class="src">无直达链接</span>')
        cards.append(
            f'<div class="job">'
            f'<div class="rk">{i}</div>'
            f'<div><div class="jt">{_esc(j.get("title"))}</div>'
            f'<div class="meta">'
            f'<span><b>{_esc(j.get("company"))}</b></span>'
            f'<span>{_esc(j.get("city"))}</span>'
            f'<span class="tag {tier_cls}">{_esc(tier)}</span>'
            f'{track_tag}'
            f'<span class="tag {jt_cls}">{_esc(jt)}</span>'
            f'{sal}{deg}{tags}'
            f'</div></div>'
            f'<div class="act">{go}</div>'
            f'</div>'
        )

    if not cards:
        cards.append('<div class="empty">没有符合条件的岗位，放宽一下条件试试。</div>')

    html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>筛选结果 · {_esc(desc)[:40]} · {now:%Y-%m-%d}</title>
<style>{CSS}</style>
</head>
<body>
<div class="hero">
  <div class="wrap">
    <h1>筛选结果</h1>
    <div class="sub">条件：<b>{_esc(desc)}</b></div>
    <div class="sub" style="margin-top:6px">{" ｜ ".join(meta_bits)}</div>
  </div>
</div>
<div class="wrap">
  <div class="jobs" style="margin-top:22px">{"".join(cards)}</div>
  <div class="foot">
    <b>说明：</b>本页是按筛选条件生成的静态结果，数据来自最近的采集快照。<br>
    <b>还会漏？</b>去这两个大站搜同样条件：{ext_html}<br>
    <b>岗位时会招满</b>，看到合适的当天就投；投前可先用「看准网」查一下公司。
  </div>
</div>
</body>
</html>"""

    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(html)
    return out_path
