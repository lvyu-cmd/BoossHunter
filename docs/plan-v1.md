# 求职岗位雷达 · 平台化方案 v1

> 角色：AI 全栈工程师视角 · 2026-12-15
> 输入：现有 `jobhunt` 采集/打分/报告脚本（已跑通，70 条纯开发岗）
> 目标：从「一次跑一条命令的脚本」升级成「可复用的平台」
>
> **归档说明（2026-12-18）**：本方案中的 API Key / DeepSeek 部分已移除，
> 需求解析改为纯本地规则。其余架构、接口、安全设计仍然有效。

---

## 1. 目标与边界

### 1.1 要做的（本期）

1. **实时筛选**：用户用自己的话提要求（如「深圳中小厂 AI 开发实习，本科可投，200/天以上」），
   系统即时解析成筛选条件并给出结果；支持在结果上继续用结构化条件微调。
2. **API Key 接入**：用户填入自己的 DeepSeek API key，用于「自然语言 → 筛选条件」和
   「岗位推荐理由」；没有 key 时自动退回本地规则解析，功能不瘫痪。
3. **HTML 输出**：筛选结果始终可导出为单文件 HTML（离线可开、可分享）。

### 1.2 不做的（本期）

- 不做公网部署、不做账号体系（本地工具，只监听 127.0.0.1）
- 不做多租户/多人协作
- 不接 DeepSeek 以外的模型（接口留出 provider 位，后续可扩）
- 不改采集源（腾讯 + 实习僧），不解决反爬
- 不做数据库（JSON 文件足够，量级 < 1 万条）

### 1.3 用户故事

| 编号 | 角色 | 故事 | 验收 |
|---|---|---|---|
| U1 | 求职者 | 我输入一句话需求，立刻看到筛好的岗位 | 输入 3 秒内出结果（有 key 时） |
| U2 | 求职者 | 我想知道系统怎么理解我的需求 | 页面展示解析出的条件，可改 |
| U3 | 求职者 | 我填自己的 DeepSeek key | key 只存本地、不进 HTML、不回显 |
| U4 | 求职者 | 我把筛选结果发给朋友/自己收藏 | 生成独立 HTML，双击可看 |
| U5 | 求职者 | 我没填 key 也要能用 | 本地规则解析，功能可用 |
| U6 | 维护者 | 数据要能刷新 | 命令行一键重抓，页面显示数据时间 |

---

## 2. 总体架构

```
┌─────────────────────────────────────────────────────────┐
│  浏览器（本地页面，原生 HTML/CSS/JS）                     │
│  ┌──────────────┐  ┌──────────────┐  ┌────────────────┐  │
│  │ 自然语言输入  │  │ 结构化筛选条  │  │ 结果列表/导出   │  │
│  └──────┬───────┘  └──────┬───────┘  └────────┬───────┘  │
└─────────┼─────────────────┼───────────────────┼──────────┘
          │ POST /api/interpret                │ POST /api/export
          ▼                  ▼                 ▼
┌─────────────────────────────────────────────────────────┐
│  本地 HTTP 服务 jobhunt/web.py（http.server，127.0.0.1）  │
│  ├─ GET  /            控制台页面                          │
│  ├─ GET  /api/state   数据时间 / 岗位数 / 是否有 key       │
│  ├─ POST /api/interpret  自然语言 → 筛选条件（LLM 或规则）  │
│  ├─ POST /api/key     保存/清除 DeepSeek key               │
│  └─ POST /api/export  当前筛选结果 → HTML 文件              │
└─────────┬───────────────────────────────────────────────┘
          │
┌─────────┴───────────────┐      ┌──────────────────────────┐
│ jobhunt/query.py        │      │ jobhunt/llm.py           │
│ 条件模型 + 过滤 + 规则解析 │◄────►│ DeepSeek Chat API        │
│ （纯函数、可单测）        │      │ 失败返回 None，由规则兜底  │
└─────────┬───────────────┘      └──────────────────────────┘
          │
┌─────────┴───────────────┐      ┌──────────────────────────┐
│ data/jobs_latest.json   │      │ data/settings.json       │
│ 岗位快照（含 uid）        │      │ key（本地，不进报告）      │
└─────────────────────────┘      └──────────────────────────┘
```

### 技术选型

| 层 | 选型 | 理由 |
|---|---|---|
| 服务 | Python 标准库 `http.server` + `ThreadingHTTPServer` | 零新依赖，本地工具够用 |
| 前端 | 原生 JS 单页 | 复用现有报告样式，无构建 |
| 数据 | JSON 文件（`data/`） | 量级小、可手工检查 |
| LLM | DeepSeek OpenAI 兼容接口 | 用户点名；`requests` 已有 |
| 生成 | 服务端拼 HTML 字符串 | 复用 `report.py` 的样式 |

---

## 3. 模块设计

### 3.1 `jobhunt/query.py` — 筛选条件与过滤

条件模型（JSON 友好）：

```python
{
  "keyword": "",      # 标题/公司/标签的自由关键词
  "track": "",        # "AI应用" | "Java" | ""
  "city": "",         # 广东省内城市名
  "tier": "",         # "央国企" | "中小厂" | "大厂" | ""
  "job_type": "",     # "实习" | "校招" | ""
  "degree": "",       # "本科"（本科可投）| ""
  "salary_min": 0,    # 日薪下限（元/天），0 = 不限
  "exclude": [],      # 额外排除词
}
```

函数：
- `empty_conditions() -> dict`
- `parse_local(text) -> dict`：纯规则。识别城市名、企业性质、实习/校招、方向（AI/Java）、
  「本科可投」「200/天以上」这类。识别不到就落到 `keyword`。
- `run_filter(jobs, cond) -> list[dict]`：纯函数、对 JSON 列表操作，服务端和 CLI 共用。
- `describe(cond) -> str`：把条件转成一句人话，用于页面回显。

### 3.2 `jobhunt/llm.py` — DeepSeek 接入

- `interpret(text, conditions) -> dict | None`：调 DeepSeek，把自然语言转成条件 JSON。
  - system prompt 里给死 schema 和「只输出 JSON」
  - `temperature=0`、`response_format={"type":"json_object"}`
  - 返回后用 `query.normalize()` 白名单校验；非法值丢弃
  - 任何异常（无 key、超时、429、解析失败）→ 返回 `None`，调用方回退 `parse_local`
- `reason(jobs, cond, limit=8) -> dict[str, str] | None`：可选，给前 N 条写一句推荐理由；
  失败不影响主流程
- API 调用走 `requests.post("https://api.deepseek.com/chat/completions")`，
  每次请求独立超时（默认 20s），不打印/不记录 key

### 3.3 `jobhunt/store.py` — 数据与配置

- `load_snapshot() -> dict`：读 `data/jobs_latest.json`，返回 `{generated_at, sources, jobs}`
- `save_snapshot(...)`：写回（采集后）
- `load_settings() / save_settings(...)`：`data/settings.json`，存 `deepseek_api_key`
- key 只存在服务端文件，`/api/state` 只返回 `has_key: bool`，永不回传明文

### 3.4 `jobhunt/web.py` — 本地服务

- `serve(host="127.0.0.1", port=8765)`
- 路由表（前缀匹配）：
  - `GET /` → `webui.PAGE`（内联 CSS/JS）
  - `GET /api/state` → `{generated_at, total, has_key, cities, sources}`
  - `POST /api/interpret` → `{conditions, how: "llm"|"rule"}`（失败也 200，带 fallback 说明）
  - `POST /api/key` → `{ok, has_key}`（`{"key": ""}` 表示清除）
  - `POST /api/export` → `{ok, filename, path}`，文件写到 `report/`
- 请求体上限 256KB；只允许本机访问（bind 127.0.0.1）
- 线程安全：快照只读；写 settings 用锁

### 3.5 `jobhunt/report.py` — 两种输出

- 保留现有 `build_html(jobs, source_status, out_path)`（全量报告）
- 新增 `build_filtered_html(jobs, conditions, meta, out_path)`：
  - 静态渲染（不用前端 JS 也能看）
  - 顶部显示筛选条件、数据时间、命中数
  - 每张卡片：标题 / 公司 / 城市 / 方向 / 类型 / 企业性质 / 薪资 / 链接
  - 复用 `CSS` 变量，风格一致

### 3.6 `cli.py` / `run.py` — 入口

```
python run.py                      # 全量抓取 → 报告（原有）
python run.py --query "深圳 AI 开发实习"   # 用最新快照筛选 → 出 HTML
python run.py web                  # 起本地平台
python run.py --port 8766 web      # 换端口
```

---

## 4. 关键流程

### 4.1 实时筛选

1. 页面输入「深圳中小厂 AI 开发实习，本科可投」
2. `POST /api/interpret` → 有 key 走 LLM，没有走规则
3. 返回条件 + 来源（llm/rule），页面回显，用户可改
4. 前端用条件做即时过滤（对已加载的岗位数组）
5. 点「导出 HTML」→ `POST /api/export` → 服务端用同一份条件再过滤一次 → 写文件 → 返回链接

> 关键点：**前端过滤和服务端过滤用同一套语义**（条件字段一致），避免「页面看到的」和
> 「导出的」不一致。服务端导出时以服务端过滤为准。

### 4.2 DeepSeek key

1. 页面输入框填入 `sk-...`，`POST /api/key`
2. 服务端写 `data/settings.json`（权限尽量收紧），返回 `has_key: true`
3. 之后 `/api/interpret` 自动带 key
4. 页面永远只显示「已配置/未配置」，不回显 key

### 4.3 降级

| 故障 | 表现 | 处理 |
|---|---|---|
| 无 key | 自然语言只能按规则解析 | 页面提示「未配置 key，使用规则解析」，仍可用 |
| LLM 超时/429 | `/api/interpret` 返回 rule 结果 | 响应里 `how: "rule"` 并带 `fallback_reason` |
| LLM 返回非法 JSON | 同上 | 校验后丢弃非法字段，必要时回退 |
| 快照不存在 | 页面提示先跑采集 | `/api/state` 返回 `total: 0` |
| 端口被占 | 启动报错 | 提示换 `--port` |

---

## 5. 安全与隐私

- 只监听 `127.0.0.1`，不对外暴露
- key 仅存本地 `data/settings.json`，不进 HTML、不进日志、不在响应体出现
- 调 LLM 时只发**筛选需求文本**和**条件 schema**，不发岗位数据
- 导出 HTML 不包含 key、不包含设置
- 页面无第三方资源（无 CDN），离线可用

## 6. 测试计划

| 层 | 测试 | 方式 |
|---|---|---|
| query | 规则解析覆盖：城市/企业性质/类型/方向/薪资/本科 | 单测（纯函数） |
| query | 过滤结果符合条件；空条件返回全部 | 单测 |
| llm | 无 key 不发起请求；异常回退 | 单测 + mock |
| web | state / interpret / key / export 四个端点 | 起服务后 curl |
| report | 导出 HTML 可打开、含岗位、含条件 | headless 截图 |
| 端到端 | run.py --query、web 页面输入一句话 | 手工 |

## 7. 里程碑

| 阶段 | 内容 | 产出 |
|---|---|---|
| M1 | query.py + 单测 | 规则解析与过滤可独立跑 |
| M2 | store.py + llm.py | key 存取、LLM 解析与降级 |
| M3 | report.build_filtered_html | 条件结果可导出 |
| M4 | web.py + webui | 页面可用、四个 API 通 |
| M5 | cli 接入 --query/web | 命令行入口 |
| M6 | 自测 + 截图 + 文档 | 交付 |

## 8. 风险

| 风险 | 影响 | 缓解 |
|---|---|---|
| LLM 把需求理解偏 | 筛错 | 回显条件 + 用户可改 + `temperature=0` |
| key 泄露 | 用户损失 | 只存本地、不回显、不进 HTML |
| 前后端过滤语义漂移 | 导出与页面不一致 | 条件字段统一、导出以服务端为准 |
| 无 key 体验差 | 卖点打折 | 规则解析覆盖常用条件 |
| 岗位数据陈旧 | 判断失误 | 页面显示快照时间 + 提醒先刷新 |
