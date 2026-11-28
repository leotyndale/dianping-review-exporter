"""One-command cross-platform launcher: launch Chrome -> QR login -> crawl -> export."""

from __future__ import annotations

import argparse
import json
import os
import platform
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parent

NODE_CHECK_LOGIN = r"""
const wsUrl = process.argv[1];
const action = process.argv[2];
const targetUrl = process.argv[3] || "";

const ws = new WebSocket(wsUrl);
ws.addEventListener("open", () => {
  if (action === "navigate") {
    ws.send(JSON.stringify({ id: 1, method: "Page.navigate", params: { url: targetUrl } }));
    return;
  }
  const expr = `(async () => {
    const url = location.href || "";
    if (!url.startsWith("https://www.dianping.com")) {
      return { loggedIn: false, onDianpingWeb: false, url };
    }
    try {
      const resp = await fetch("/dpnav/userCardData", { credentials: "include" });
      if (!resp.ok) return { loggedIn: false, onDianpingWeb: true, url };
      const data = await resp.json();
      const card = data && data.msg && data.msg.userCard;
      if (data && data.code === 200 && card && card.userId) {
        return { loggedIn: true, userId: String(card.userId), url };
      }
    } catch (e) {}
    return { loggedIn: false, onDianpingWeb: true, url };
  })()`;
  ws.send(JSON.stringify({
    id: 1,
    method: "Runtime.evaluate",
    params: { expression: expr, awaitPromise: true, returnByValue: true }
  }));
});

ws.addEventListener("message", (event) => {
  const msg = JSON.parse(event.data);
  if (msg.id !== 1) return;
  if (action === "navigate") {
    console.log(JSON.stringify({ ok: !msg.error }));
  } else {
    const val = msg.result && msg.result.result ? msg.result.result.value : null;
    console.log(JSON.stringify(val || { loggedIn: false }));
  }
  ws.close();
  process.exit(0);
});

ws.addEventListener("error", (err) => {
  console.log(JSON.stringify({ error: String(err.message || err) }));
  process.exit(1);
});
"""


def _local_opener() -> urllib.request.OpenerDirector:
    return urllib.request.build_opener(urllib.request.ProxyHandler({}))


def check_node_version() -> None:
    """Ensure Node.js 22+ is available for native WebSocket CDP support."""
    try:
        out = subprocess.check_output(["node", "-v"], text=True, stderr=subprocess.STDOUT).strip()
    except (OSError, subprocess.CalledProcessError) as exc:
        raise SystemExit("未检测到 Node.js，请先安装 Node.js 22+（https://nodejs.org/）。") from exc

    ver_str = out.lstrip("v")
    major = int(ver_str.split(".", 1)[0]) if ver_str.split(".", 1)[0].isdigit() else 0
    if major < 22:
        raise SystemExit(f"当前 Node.js 版本为 {out}，需要 Node.js 22+（内置 WebSocket 支持）。")


def cdp_ready(port: str) -> bool:
    """Return True if Chrome CDP endpoint responds on localhost."""
    try:
        with _local_opener().open(f"http://127.0.0.1:{port}/json/version", timeout=2) as resp:
            return resp.status == 200
    except Exception:
        return False


def find_chrome_binary(custom_path: str) -> str:
    """Locate Chrome / Chromium / Edge executable across macOS, Windows, and Linux."""
    if custom_path:
        if Path(custom_path).exists():
            return custom_path
        raise SystemExit(f"指定的浏览器路径不存在: {custom_path}")

    system = platform.system()
    candidates: list[str] = []
    if system == "Darwin":
        candidates = [
            "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
            "/Applications/Google Chrome Canary.app/Contents/MacOS/Google Chrome Canary",
            "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
            "/Applications/Chromium.app/Contents/MacOS/Chromium",
        ]
    elif system == "Windows":
        local_app = os.environ.get("LOCALAPPDATA", "")
        prog_files = os.environ.get("PROGRAMFILES", r"C:\Program Files")
        prog_x86 = os.environ.get("PROGRAMFILES(X86)", r"C:\Program Files (x86)")
        candidates = [
            rf"{prog_files}\Google\Chrome\Application\chrome.exe",
            rf"{prog_x86}\Google\Chrome\Application\chrome.exe",
            rf"{local_app}\Google\Chrome\Application\chrome.exe",
            rf"{prog_x86}\Microsoft\Edge\Application\msedge.exe",
        ]
    else:
        for name in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "microsoft-edge"):
            found = shutil.which(name)
            if found:
                candidates.append(found)

    for path in candidates:
        if path and Path(path).exists():
            return path
    raise SystemExit("未能自动找到 Chrome/Chromium 浏览器，请通过 --chrome-path 指定可执行文件路径。")


def ensure_chrome_cdp(port: str, profile_dir: Path, custom_chrome: str) -> None:
    """Launch an isolated Chrome debug session if CDP port is not already listening."""
    if cdp_ready(port):
        print(f"检测到已有 Chrome 调试实例运行在端口 {port}。")
        return

    chrome_bin = find_chrome_binary(custom_chrome)
    profile_dir.mkdir(parents=True, exist_ok=True)
    cmd = [
        chrome_bin,
        f"--remote-debugging-port={port}",
        f"--user-data-dir={profile_dir}",
        "--no-first-run",
        "--no-default-browser-check",
    ]
    print(f"正在启动独立 Chrome 窗口（端口 {port}）...")
    subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)

    for _ in range(75):
        if cdp_ready(port):
            return
        time.sleep(0.2)
    raise SystemExit(f"等待 Chrome 调试端口 {port} 就绪超时，请检查浏览器是否正常启动。")


def get_or_open_dianping_tab(port: str) -> str:
    """Return WebSocket URL for a Dianping tab, opening www.dianping.com if needed."""
    opener = _local_opener()
    with opener.open(f"http://127.0.0.1:{port}/json/list", timeout=10) as resp:
        tabs = json.loads(resp.read().decode("utf-8"))

    for tab in tabs:
        if tab.get("type") == "page" and "dianping.com" in (tab.get("url") or ""):
            return str(tab["webSocketDebuggerUrl"])

    req = urllib.request.Request(
        f"http://127.0.0.1:{port}/json/new?https://www.dianping.com/",
        method="PUT",
    )
    with opener.open(req, timeout=15) as resp:
        created = json.loads(resp.read().decode("utf-8"))
    time.sleep(2.5)
    return str(created["webSocketDebuggerUrl"])


def cdp_call(ws_url: str, action: str, url: str = "") -> dict[str, Any]:
    """Run one short CDP action via Node.js WebSocket."""
    out = subprocess.check_output(
        ["node", "-e", NODE_CHECK_LOGIN, ws_url, action, url],
        text=True,
        timeout=20,
    ).strip()
    return json.loads(out)


def wait_for_login(port: str, ws_url: str) -> str:
    """Ensure the user is logged into Dianping and return their numeric userId."""
    state = cdp_call(ws_url, "check")
    if state.get("loggedIn") and state.get("userId"):
        return str(state["userId"])

    login_url = "https://account.dianping.com/pclogin?redir=https%3A%2F%2Fwww.dianping.com"
    if "pclogin" not in str(state.get("url") or ""):
        cdp_call(ws_url, "navigate", login_url)

    print("请在弹出的 Chrome 窗口中扫码登录大众点评（登录成功后将自动继续，最长等待 10 分钟）...")
    deadline = time.time() + 600
    while time.time() < deadline:
        time.sleep(2.5)
        try:
            ws_url = get_or_open_dianping_tab(port)
            state = cdp_call(ws_url, "check")
            if state.get("loggedIn") and state.get("userId"):
                return str(state["userId"])
        except Exception:
            continue
    raise SystemExit("等待扫码登录超时（10 分钟），请重新运行 python3 run.py。")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="One-command Dianping personal review archiver (Chrome launch -> QR login -> crawl -> export)."
    )
    parser.add_argument("--cdp-port", default=os.environ.get("CDP_PORT", "9222"))
    parser.add_argument("--profile-dir", type=Path, default=Path.home() / ".chrome-dp-export")
    parser.add_argument("--chrome-path", default="", help="Optional custom Chrome/Chromium executable path")
    parser.add_argument("--start", type=int, default=1)
    parser.add_argument("--end", type=int, default=0, help="0 = auto-detect max page")
    parser.add_argument("--min-delay", type=float, default=1.2)
    parser.add_argument("--max-delay", type=float, default=2.2)
    args = parser.parse_args()

    check_node_version()
    ensure_chrome_cdp(args.cdp_port, args.profile_dir, args.chrome_path)
    ws_url = get_or_open_dianping_tab(args.cdp_port)
    user_id = wait_for_login(args.cdp_port, ws_url)
    print(f"登录已就绪，正在跳转至个人评价页（UID: {user_id}）...")

    ws_url = get_or_open_dianping_tab(args.cdp_port)
    cdp_call(ws_url, "navigate", f"https://www.dianping.com/member/{user_id}/reviews")
    time.sleep(2.5)

    crawl_cmd = [
        sys.executable,
        str(BASE_DIR / "crawl_reviews.py"),
        "--cdp-port",
        str(args.cdp_port),
        "--user-id",
        user_id,
        "--start",
        str(args.start),
        "--end",
        str(args.end),
        "--min-delay",
        str(args.min_delay),
        "--max-delay",
        str(args.max_delay),
    ]
    crawl_ret = subprocess.run(crawl_cmd)
    if crawl_ret.returncode != 0:
        raise SystemExit(
            f"抓取在第 {args.start}..{args.end or '末'} 页区间中途停止（退出码 {crawl_ret.returncode}）。"
            "已完成页面已安全保存，稍后直接重新运行 python3 run.py 即可断点续传。"
        )

    export_cmd = [sys.executable, str(BASE_DIR / "export.py")]
    export_ret = subprocess.run(export_cmd)
    if export_ret.returncode != 0:
        raise SystemExit(f"导出脚本执行失败（退出码 {export_ret.returncode}）。")

    vis_cmd = [sys.executable, str(BASE_DIR / "visualize.py")]
    vis_ret = subprocess.run(vis_cmd)
    if vis_ret.returncode != 0:
        raise SystemExit(f"可视化报告生成失败（退出码 {vis_ret.returncode}）。")

    print("\n全部归档完成！请在 output/ 目录查看 all_reviews.json、all_reviews.csv、markdown/、SUMMARY.md 与 report.html。")


if __name__ == "__main__":
    main()
