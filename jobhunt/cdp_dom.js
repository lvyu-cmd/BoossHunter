// CDP 取渲染后 DOM：node cdp_dom.js <url> <outfile> [waitMs] [port]
// 用本机 Edge 无头模式，拿到 JS 渲染后的 HTML（BOSS / 51job 这类 SPA 才拿得到数据）
const { spawn, execSync } = require("child_process");
const fs = require("fs");
const os = require("os");
const path = require("path");

const url = process.argv[2];
const outFile = process.argv[3];
const waitMs = Number(process.argv[4] || 6000);
const port = Number(process.argv[5] || 9333);
const ua = process.argv[6] || "";
const EDGE = process.env.EDGE_PATH || "C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe";

if (!url || !outFile) {
  console.error("usage: node cdp_dom.js <url> <outfile> [waitMs] [port]");
  process.exit(2);
}

const profile = path.join(os.tmpdir(), "jobradar-edge-" + Date.now());
const args = [
  "--headless=new",
  `--remote-debugging-port=${port}`,
  `--user-data-dir=${profile}`,
  "--disable-gpu",
  "--no-first-run",
  "--no-default-browser-check",
  "--disable-blink-features=AutomationControlled",
  "--window-size=1400,900",
  "about:blank",
];
if (ua) args.push(`--user-agent=${ua}`);
const proc = spawn(EDGE, args, { stdio: "ignore" });

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function waitPort(maxMs = 20000) {
  const t0 = Date.now();
  while (Date.now() - t0 < maxMs) {
    try {
      const r = await fetch(`http://127.0.0.1:${port}/json/version`);
      if (r.ok) return true;
    } catch (e) { /* retry */ }
    await sleep(300);
  }
  return false;
}

async function main() {
  if (!(await waitPort())) throw new Error("edge debug port timeout");

  // 找到 about:blank 页
  const list = await fetch(`http://127.0.0.1:${port}/json/list`).then((r) => r.json());
  const page = list.find((t) => t.type === "page");
  if (!page) throw new Error("no page target");

  const ws = new WebSocket(page.webSocketDebuggerUrl);
  await new Promise((res, rej) => {
    ws.onopen = res;
    ws.onerror = (e) => rej(new Error("ws error"));
  });

  let id = 0;
  const pending = new Map();
  ws.onmessage = (ev) => {
    let msg;
    try { msg = JSON.parse(ev.data); } catch (e) { return; }
    if (msg.id && pending.has(msg.id)) {
      pending.get(msg.id)(msg);
      pending.delete(msg.id);
    }
  };
  const send = (method, params = {}) => new Promise((resolve) => {
    const i = ++id;
    pending.set(i, resolve);
    ws.send(JSON.stringify({ id: i, method, params }));
  });

  await send("Page.enable");
  await send("Runtime.enable");
  // 隐藏自动化特征（BOSS 这类站会看 navigator.webdriver）
  await send("Page.addScriptToEvaluateOnNewDocument", {
    source: "Object.defineProperty(navigator,'webdriver',{get:()=>undefined});",
  });
  await send("Page.navigate", { url });
  await sleep(waitMs);

  const r = await send("Runtime.evaluate", {
    expression: "document.documentElement.outerHTML",
    returnByValue: true,
  });
  const html = r && r.result && r.result.result && r.result.result.value;
  if (!html) throw new Error("empty dom");
  fs.writeFileSync(outFile, html, "utf8");
  console.log("OK " + html.length);

  ws.close();
}

main()
  .catch((e) => {
    console.error("ERR " + String(e).slice(0, 300));
    process.exitCode = 1;
  })
  .finally(() => {
    try { execSync(`taskkill /PID ${proc.pid} /T /F`, { stdio: "ignore" }); } catch (e) { /* ignore */ }
    setTimeout(() => process.exit(), 300);
  });
