// 把页面里的 window.__NUXT__ 函数式表达式执行还原成 JSON
// 用法: node nuxt_eval.js <html文件路径> <输出json路径>
const fs = require("fs");
const vm = require("vm");

const inPath = process.argv[2];
const outPath = process.argv[3];
const html = fs.readFileSync(inPath, "utf8");

const idx = html.indexOf("window.__NUXT__=");
if (idx < 0) {
  console.error("NO_NUXT");
  process.exit(2);
}

let rest = html.slice(idx + "window.__NUXT__=".length);
const end = rest.indexOf("</script>");
if (end > 0) rest = rest.slice(0, end);
rest = rest.replace(/;\s*$/, "");

const sandbox = { window: {}, console: { log: () => {}, error: () => {} } };
try {
  vm.createContext(sandbox);
  const val = vm.runInContext("(" + rest + ")", sandbox, { timeout: 8000 });
  fs.writeFileSync(outPath, JSON.stringify(val), "utf8");
  console.log("OK");
} catch (e) {
  try {
    const val2 = JSON.parse(rest);
    fs.writeFileSync(outPath, JSON.stringify(val2), "utf8");
    console.log("OK_JSON");
  } catch (e2) {
    console.error("EVAL_FAIL " + String(e).slice(0, 200));
    process.exit(3);
  }
}
