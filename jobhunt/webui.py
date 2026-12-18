# -*- coding: utf-8 -*-
"""控制台页面（单页，内联 CSS/JS，无外链）。"""

PAGE = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>求职岗位雷达 · 控制台</title>
<style>
:root{--bg:#f5f6fa;--card:#fff;--ink:#141a2b;--muted:#6b7385;--line:#e6e8f0;
--brand:#4f46e5;--brand2:#7c3aed;--ai:#2563eb;--jv:#ea580c;--ok:#059669;--warn:#d97706;
--shadow:0 1px 2px rgba(16,24,40,.04),0 8px 24px rgba(16,24,40,.06)}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font-size:14px;line-height:1.6;
font-family:-apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC","Microsoft YaHei",sans-serif}
a{color:inherit;text-decoration:none}
.wrap{max-width:1100px;margin:0 auto;padding:0 18px}
.hero{background:linear-gradient(120deg,#1e1b4b,#312e81 45%,#4f46e5);color:#fff;padding:26px 0}
.hero h1{margin:0 0 4px;font-size:23px;font-weight:700}
.hero .sub{color:#c7c9f2;font-size:12.5px}
.panel{background:var(--card);border:1px solid var(--line);border-radius:14px;
box-shadow:var(--shadow);padding:16px;margin:16px 0}
.row{display:flex;gap:10px;align-items:center;flex-wrap:wrap}
textarea{width:100%;min-height:74px;padding:11px 13px;border:1px solid var(--line);
border-radius:11px;font:inherit;font-size:14px;background:#fbfbfe;color:var(--ink);resize:vertical;outline:none}
textarea:focus{border-color:var(--brand);box-shadow:0 0 0 3px rgba(79,70,229,.12)}
button{cursor:pointer;border:none;border-radius:10px;padding:9px 15px;font:inherit;font-size:13px;
font-weight:600;background:var(--brand);color:#fff;transition:.15s}
button:hover{background:var(--brand2)}
button.ghost{background:#f4f4fe;color:var(--brand);border:1px solid #dcdcf8}
button.ghost:hover{background:var(--brand);color:#fff}
.mode{font-size:12px;color:var(--muted)}
.cond{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:10px 12px}
.cond label{display:block;font-size:11.5px;color:var(--muted);margin-bottom:3px}
.cond input,.cond select{width:100%;padding:7px 9px;border:1px solid var(--line);border-radius:8px;
background:#fbfbfe;font:inherit;font-size:12.5px;color:var(--ink);outline:none}
.cond input:focus,.cond select:focus{border-color:var(--brand)}
h2{font-size:15px;margin:0 0 4px}
.hint{font-size:12px;color:var(--muted);margin:0 0 12px}
.jobs{display:flex;flex-direction:column;gap:8px}
.job{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:13px 16px;
display:grid;grid-template-columns:32px 1fr auto;gap:12px;align-items:center;box-shadow:var(--shadow)}
.rk{font-size:12px;color:#b6bad0;font-weight:700;text-align:center}
.jt{font-size:14.5px;font-weight:650;margin-bottom:4px}
.meta{display:flex;flex-wrap:wrap;gap:6px;font-size:12px;color:var(--muted)}
.tag{background:#f1f2f9;border-radius:6px;padding:1px 7px;font-size:11px;color:#4b5169}
.tag.ai{background:#e8efff;color:#1d4ed8}.tag.jv{background:#fff0e6;color:#c2410c}
.tag.soe{background:#e0f2f7;color:#0e7490;font-weight:600}.tag.mid{background:#f3e8ff;color:#7c3aed}
.tag.it{background:#e7f7f0;color:#047857}.tag.cm{background:#fef3e2;color:#b45309}
.go{display:inline-block;background:#f4f4fe;color:var(--brand);border:1px solid #dcdcf8;
padding:6px 12px;border-radius:9px;font-size:12px;font-weight:600;white-space:nowrap}
.go:hover{background:var(--brand);color:#fff}
.empty{text-align:center;padding:44px 16px;color:var(--muted);background:var(--card);
border-radius:12px;border:1px dashed var(--line)}
.foot{font-size:11.5px;color:var(--muted);margin:26px 0 40px;line-height:1.9}
.foot code{background:#eef0f7;padding:1px 5px;border-radius:4px}
#exportmsg{font-size:12.5px;color:var(--ok)}
@media(max-width:720px){.job{grid-template-columns:1fr;gap:6px}.rk{display:none}}
</style>
</head>
<body>
<div class="hero"><div class="wrap">
  <h1>求职岗位雷达 · 控制台</h1>
  <div class="sub" id="state">加载中…</div>
</div></div>

<div class="wrap">
  <div class="panel">
    <h2>说一句需求</h2>
    <p class="hint">例如：深圳中小厂 AI 开发实习，本科可投，日薪 200 以上。本地规则解析，无需配置 key。</p>
    <textarea id="nlq" placeholder="用一句话说你要找什么岗位…"></textarea>
    <div class="row" style="margin-top:10px">
      <button id="parse">解析需求</button>
      <button id="agentrun">让 Agent 去采集并出报告</button>
      <button class="ghost" id="reset">清空条件</button>
      <span class="mode" id="mode"></span>
    </div>
  </div>

  <div class="panel">
    <h2>筛选条件</h2>
    <p class="hint">解析结果看这里，可以逐项改，改完即时重筛。</p>
    <div class="cond">
      <div><label>关键词</label><input id="c_keyword" placeholder="如 Agent、大模型"></div>
      <div><label>方向</label><select id="c_track"><option value="">全部</option><option value="AI应用">AI 开发</option><option value="Java">Java 开发</option></select></div>
      <div><label>城市</label><select id="c_city"><option value="">全部</option></select></div>
      <div><label>企业性质</label><select id="c_tier"><option value="">全部</option><option value="央国企">央国企</option><option value="中小厂">中小厂</option><option value="大厂">大厂</option></select></div>
      <div><label>类型</label><select id="c_job_type"><option value="">全部</option><option value="实习">实习</option><option value="校招">校招</option></select></div>
      <div><label>学历</label><select id="c_degree"><option value="">全部</option><option value="本科">本科可投</option></select></div>
      <div><label>日薪下限（元/天）</label><input id="c_salary_min" type="number" min="0" step="10" value="0"></div>
      <div><label>排除词（逗号分隔）</label><input id="c_exclude" placeholder="如 外包,驻场"></div>
    </div>
    <div class="row" style="margin-top:12px">
      <button id="export">导出 HTML</button>
      <span id="exportmsg"></span>
    </div>
  </div>

  <div class="panel">
    <h2>结果 <span class="mode" id="count"></span></h2>
    <div class="jobs" id="jobs"></div>
  </div>

  <div class="foot">
    <b>说明：</b>筛选基于最近一次采集的快照；想抓新数据，点上面的「让 Agent 去采集并出报告」，
    或在命令行运行 <code>python run.py</code>。导出的 HTML 是当前条件的静态结果，可直接双击打开或发给别人。
  </div>
</div>

<script>
let JOBS = [];
let CITIES = [];
const FIELDS = ["keyword","track","city","tier","job_type","degree","salary_min","exclude"];

function esc(s){return String(s==null?"":s).replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));}

function getCond(){
  const c = {};
  FIELDS.forEach(f=>{
    const el = document.getElementById("c_"+f);
    c[f] = el ? el.value : "";
  });
  c.salary_min = Number(c.salary_min||0)||0;
  c.exclude = (c.exclude||"").split(/[,，\s]+/).filter(Boolean);
  return c;
}

function setCond(c){
  FIELDS.forEach(f=>{
    const el = document.getElementById("c_"+f);
    if(!el) return;
    if(f==="exclude") el.value = (c[f]||[]).join(",");
    else el.value = c[f]??"";
  });
  localStorage.setItem("jobradar_cond", JSON.stringify(getCond()));
}

function match(j,c){
  if(c.track && j.track!==c.track) return false;
  if(c.city && (j.city||"").indexOf(c.city)<0) return false;
  if(c.tier && j.tier!==c.tier) return false;
  if(c.job_type && j.job_type!==c.job_type) return false;
  if(c.degree==="本科"){const d=j.degree||"";if(d.indexOf("硕士")>=0||d.indexOf("博士")>=0)return false;}
  if(c.salary_min>0){
    const s=j.salary||"";
    let m=s.match(/(\d+)\s*-\s*\d+\s*\/\s*天/), m2=s.match(/(\d+)\s*\/\s*天/);
    const floor = m?Number(m[1]):(m2?Number(m2[1]):null);
    if(floor===null||floor<c.salary_min) return false;
  }
  if(c.keyword){
    const blob=((j.title||"")+" "+(j.company||"")+" "+(j.tags||[]).join(" ")+" "+(j.city||"")).toLowerCase();
    if(blob.indexOf(c.keyword.toLowerCase())<0) return false;
  }
  if(c.exclude&&c.exclude.length){
    const blob=((j.title||"")+" "+(j.company||"")).toLowerCase();
    if(c.exclude.some(e=>blob.indexOf(e.toLowerCase())>=0)) return false;
  }
  return true;
}

function render(){
  const c = getCond();
  const list = JOBS.filter(j=>match(j,c));
  document.getElementById("count").textContent = "显示 "+list.length+" / "+JOBS.length+" 个岗位";
  const box = document.getElementById("jobs");
  if(!list.length){box.innerHTML='<div class="empty">没有符合条件的岗位，放宽一下条件试试。</div>';return;}
  box.innerHTML = list.map((j,i)=>{
    const tcls = j.track==="AI应用"?"ai":(j.track==="Java"?"jv":"");
    const tt = j.track==="AI应用"?"AI开发":(j.track==="Java"?"Java":j.track);
    const tiercls = j.tier==="央国企"?"soe":(j.tier==="中小厂"?"mid":"");
    const jtcls = j.job_type==="实习"?"it":(j.job_type==="校招"?"cm":"");
    const tags=(j.tags||[]).slice(0,3).map(t=>'<span class="tag">'+esc(t)+'</span>').join("");
    const sal=j.salary?'<span class="tag">'+esc(j.salary)+'</span>':"";
    const deg=j.degree?'<span class="tag">'+esc(j.degree)+'</span>':"";
    return '<div class="job"><div class="rk">'+(i+1)+'</div><div>'
      +'<div class="jt">'+esc(j.title)+'</div>'
      +'<div class="meta"><span><b>'+esc(j.company)+'</b></span><span>'+esc(j.city)+'</span>'
      +'<span class="tag '+tcls+'">'+esc(tt)+'</span>'
      +'<span class="tag '+tiercls+'">'+esc(j.tier)+'</span>'
      +'<span class="tag '+jtcls+'">'+esc(j.job_type)+'</span>'
      +sal+deg+tags+'</div></div>'
      +'<div><a class="go" href="'+esc(j.url)+'" target="_blank" rel="noopener">查看岗位 →</a></div></div>';
  }).join("");
  localStorage.setItem("jobradar_cond", JSON.stringify(c));
}

async function loadState(){
  const st = await fetch("/api/state").then(r=>r.json());
  document.getElementById("state").textContent =
    "数据 "+ (st.generated_at||"未知") + " ｜ 岗位 "+ st.total + " 条";
  document.getElementById("mode").textContent = "";
}

async function loadJobs(){
  const r = await fetch("/api/jobs").then(r=>r.json());
  JOBS = r.jobs || [];
  CITIES = r.cities || [];
  const sel = document.getElementById("c_city");
  sel.innerHTML = '<option value="">全部</option>' + CITIES.map(c=>'<option value="'+esc(c)+'">'+esc(c)+'</option>').join("");
  const saved = localStorage.getItem("jobradar_cond");
  if(saved){try{setCond(JSON.parse(saved));}catch(e){}}
  render();
}

async function interpret(){
  const text = document.getElementById("nlq").value.trim();
  if(!text){return;}
  document.getElementById("mode").textContent = "解析中…";
  try{
    const r = await fetch("/api/interpret",{method:"POST",headers:{"Content-Type":"application/json"},
      body:JSON.stringify({text:text, current:getCond()})});
    const j = await r.json();
    if(j.conditions){ setCond(j.conditions); render(); }
    document.getElementById("mode").textContent = "本地规则解析完成";
  }catch(e){
    document.getElementById("mode").textContent = "解析失败，请检查服务";
  }
}

async function exportHtml(){
  const c = getCond();
  const r = await fetch("/api/export",{method:"POST",headers:{"Content-Type":"application/json"},
    body:JSON.stringify({conditions:c})});
  const j = await r.json();
  if(j.ok){
    document.getElementById("exportmsg").innerHTML = '已导出：<a href="'+j.url+'" target="_blank">'+j.filename+'</a>';
  }else{
    document.getElementById("exportmsg").textContent = "导出失败："+(j.error||"");
  }
}

async function agentRun(){
  const text = document.getElementById("nlq").value.trim();
  if(!text){ document.getElementById("mode").textContent = "先在输入框里说一句需求"; return; }
  const btn = document.getElementById("agentrun");
  if(btn.disabled) return;
  btn.disabled = true;
  const old = btn.textContent;
  btn.textContent = "采集 + 分析中…";
  document.getElementById("mode").textContent = "Agent 正在抓取、去重、打分，约 1–3 分钟，请稍等…";
  try{
    const r = await fetch("/api/agent/run",{method:"POST",headers:{"Content-Type":"application/json"},
      body:JSON.stringify({text:text})});
    const j = await r.json();
    if(j.ok){
      if(j.conditions) setCond(j.conditions);
      render();
      document.getElementById("mode").innerHTML =
        "Agent 完成：命中 <b>"+j.count+"</b> 条 · <a href='"+j.url+"' target='_blank'>打开报告 →</a>";
    }else{
      document.getElementById("mode").textContent = "Agent 失败："+(j.error||"未知");
    }
  }catch(e){
    document.getElementById("mode").textContent = "执行失败，请检查服务";
  }finally{
    btn.disabled = false;
    btn.textContent = old;
  }
}

window.addEventListener("DOMContentLoaded", async ()=>{
  await loadState();
  await loadJobs();
  document.getElementById("parse").addEventListener("click", interpret);
  document.getElementById("agentrun").addEventListener("click", agentRun);
  document.getElementById("reset").addEventListener("click", ()=>{setCond({});render();});
  document.getElementById("export").addEventListener("click", exportHtml);
  FIELDS.forEach(f=>{
    const el = document.getElementById("c_"+f);
    if(el) el.addEventListener("input", render);
    if(el) el.addEventListener("change", render);
  });
  document.getElementById("nlq").addEventListener("keydown", e=>{
    if((e.ctrlKey||e.metaKey)&&e.key==="Enter") interpret();
  });
});
</script>
</body>
</html>"""
