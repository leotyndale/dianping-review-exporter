"""Polite, resumable Dianping personal review crawler via Chrome CDP WebSocket."""

from __future__ import annotations

import argparse
import json
import os
import random
import re
import subprocess
import sys
import time
import urllib.request
from datetime import datetime
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parent
RAW_PAGES_DIR = BASE_DIR / "raw_pages"

NODE_CDP_BRIDGE = r"""
const readline = require("readline");

const wsUrl = process.argv[1];
const userId = process.argv[2];

function buildExpr(pg) {
  return `(async () => {
    const resp = await fetch("/member/${userId}/reviews?pg=${pg}", { credentials: "include" });
    const html = await resp.text();
    const url = resp.url || "";
    if (
      resp.status !== 200 ||
      url.includes("pclogin") ||
      url.includes("verify.meituan.com") ||
      url.includes("yoda") ||
      html.includes("滑动验证") ||
      html.includes("验证中心") ||
      html.includes("安全验证")
    ) {
      return { error: "CAPTCHA_OR_AUTH", status: resp.status, url };
    }
    const doc = new DOMParser().parseFromString(html, "text/html");
    const pageNums = Array.from(doc.querySelectorAll(".pages a"))
      .map((a) => parseInt(a.textContent.trim(), 10))
      .filter((n) => !Number.isNaN(n) && n > 0);
    const maxPage = pageNums.length ? Math.max(...pageNums) : 1;

    const lis = Array.from(doc.querySelectorAll(".pic-txt > ul > li"));
    const items = lis.map((li) => {
      const shopLink = li.querySelector(".tit h6 a.J_rpttitle") || li.querySelector(".tit h6 a");
      const shopName = shopLink ? shopLink.textContent.trim() : "";
      let shopUrl = shopLink ? (shopLink.getAttribute("href") || "") : "";
      if (shopUrl.startsWith("http://")) shopUrl = "https://" + shopUrl.slice(7);

      const addrEl = li.querySelector(".addres .col-exp");
      const address = addrEl ? addrEl.textContent.trim() : "";

      const starEl = li.querySelector(".comm-rst .J-star");
      let rating = null;
      if (starEl) {
        const sm = (starEl.className || "").match(/sml-str(\\d+)/);
        if (sm) rating = parseInt(sm[1], 10) / 10.0;
      }

      const rstEl = li.querySelector(".comm-rst");
      const commRstText = rstEl ? rstEl.textContent.replace(/\\s+/g, " ").trim() : "";
      const priceMatch = commRstText.match(/人均[：:]\\s*￥?\\s*(\\d+(?:\\.\\d+)?)/);
      const avgPrice = priceMatch ? priceMatch[1] : "";

      const entryEl = li.querySelector(".comm-entry");
      let content = "";
      if (entryEl) {
        const clone = entryEl.cloneNode(true);
        clone.querySelectorAll("br").forEach((br) => br.replaceWith("\\n"));
        content = clone.textContent.replace(/\\r\\n/g, "\\n").trim();
      }

      const photoLink = li.querySelector(".comm-photo a");
      const photoText = photoLink ? photoLink.textContent.trim() : "";
      const pm = photoText.match(/(\\d+)\\s*张图片/);
      const photoCount = pm ? parseInt(pm[1], 10) : 0;
      let photoHref = photoLink ? (photoLink.getAttribute("href") || "") : "";
      if (photoHref.startsWith("http://")) photoHref = "https://" + photoHref.slice(7);

      const flowerEl = li.querySelector("a.J_flower");
      const replyEl = li.querySelector("a[mainnoteid]");
      const hrefIdMatch = photoHref.match(/\\/review\\/(\\d+)/);
      const reviewId =
        (flowerEl && flowerEl.getAttribute("data-id")) ||
        (replyEl && replyEl.getAttribute("mainnoteid")) ||
        (hrefIdMatch ? hrefIdMatch[1] : "");

      const reviewUrl = reviewId ? "https://www.dianping.com/review/" + reviewId : photoHref;
      const dateEl = li.querySelector(".info .col-exp");
      const publishDate = dateEl ? dateEl.textContent.replace(/^发表于\\s*/, "").trim() : "";
      const likeCount = flowerEl ? (parseInt(flowerEl.getAttribute("data-count") || "0", 10) || 0) : 0;
      const replyCount = replyEl ? (parseInt(replyEl.getAttribute("total") || "0", 10) || 0) : 0;

      return {
        review_id: reviewId,
        shop_name: shopName,
        shop_url: shopUrl,
        address,
        rating,
        avg_price: avgPrice,
        comm_rst_text: commRstText,
        content,
        photo_count: photoCount,
        like_count: likeCount,
        reply_count: replyCount,
        publish_date: publishDate,
        review_url: reviewUrl
      };
    });
    return { status: resp.status, url, maxPage, count: items.length, items };
  })()`;
}

const ws = new WebSocket(wsUrl);
let msgId = 0;
const pending = new Map();

ws.addEventListener("open", () => {
  const rl = readline.createInterface({ input: process.stdin, crlfDelay: Infinity });
  rl.on("line", (line) => {
    const pg = line.trim();
    if (!pg) return;
    if (pg === "QUIT") {
      ws.close();
      process.exit(0);
    }
    const id = ++msgId;
    pending.set(id, pg);
    ws.send(JSON.stringify({
      id,
      method: "Runtime.evaluate",
      params: {
        expression: buildExpr(pg),
        awaitPromise: true,
        returnByValue: true
      }
    }));
  });
  rl.on("close", () => {
    ws.close();
    process.exit(0);
  });
  console.log(JSON.stringify({ ready: true }));
});

ws.addEventListener("message", (event) => {
  const msg = JSON.parse(event.data);
  if (!msg.id || !pending.has(msg.id)) return;
  pending.delete(msg.id);
  if (msg.error) {
    console.log(JSON.stringify({ error: "CDP_ERROR", detail: msg.error }));
  } else if (msg.result && msg.result.exceptionDetails) {
    console.log(JSON.stringify({ error: "JS_EXCEPTION", detail: msg.result.exceptionDetails }));
  } else {
    const val = msg.result && msg.result.result ? msg.result.result.value : null;
    console.log(JSON.stringify(val || { error: "EMPTY_RESULT" }));
  }
});

ws.addEventListener("error", (err) => {
  console.log(JSON.stringify({ error: "WS_ERROR", detail: String(err.message || err) }));
  process.exit(1);
});

ws.addEventListener("close", () => {
  process.exit(0);
});
"""


def _cdp_tabs(cdp_port: str) -> list[dict[str, Any]]:
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(f"http://127.0.0.1:{cdp_port}/json/list", timeout=10) as resp:
        return json.loads(resp.read().decode("utf-8"))


def resolve_target(cdp_port: str, user_id: str) -> tuple[str, str]:
    """Find or open a Dianping reviews tab and return (ws_url, user_id)."""
    tabs = _cdp_tabs(cdp_port)
    resolved_uid = user_id.strip()

    if not resolved_uid:
        for tab in tabs:
            url = str(tab.get("url") or "")
            m = re.search(r"dianping\.com/member/(\d+)", url)
            if tab.get("type") == "page" and m:
                resolved_uid = m.group(1)
                break

    if not resolved_uid:
        raise RuntimeError(
            "Unable to auto-detect user ID. Please open https://www.dianping.com/member/<UID>/reviews in Chrome "
            "or pass --user-id <UID>."
        )

    for tab in tabs:
        if tab.get("type") == "page" and f"www.dianping.com/member/{resolved_uid}" in (tab.get("url") or ""):
            return str(tab["webSocketDebuggerUrl"]), resolved_uid
    for tab in tabs:
        if tab.get("type") == "page" and "dianping.com" in (tab.get("url") or ""):
            return str(tab["webSocketDebuggerUrl"]), resolved_uid

    target_url = f"https://www.dianping.com/member/{resolved_uid}/reviews"
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    req = urllib.request.Request(f"http://127.0.0.1:{cdp_port}/json/new?{target_url}", method="PUT")
    with opener.open(req, timeout=15) as resp:
        created = json.loads(resp.read().decode("utf-8"))
    time.sleep(3.0)
    return str(created["webSocketDebuggerUrl"]), resolved_uid


def open_bridge(ws_url: str, user_id: str) -> subprocess.Popen[str]:
    """Start persistent Node.js CDP WebSocket bridge."""
    proc = subprocess.Popen(
        ["node", "-e", NODE_CDP_BRIDGE, ws_url, user_id],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        bufsize=1,
    )
    assert proc.stdout is not None
    ready_line = proc.stdout.readline().strip()
    if not ready_line:
        err = proc.stderr.read() if proc.stderr else ""
        raise RuntimeError(f"CDP bridge failed to start: {err}")
    ready = json.loads(ready_line)
    if not ready.get("ready"):
        raise RuntimeError(f"CDP bridge error: {ready}")
    return proc


def fetch_page(proc: subprocess.Popen[str], pg: int) -> dict[str, Any]:
    """Send page number to Node CDP bridge and parse JSON response."""
    assert proc.stdin is not None and proc.stdout is not None
    proc.stdin.write(f"{pg}\n")
    proc.stdin.flush()
    line = proc.stdout.readline().strip()
    if not line:
        raise RuntimeError("CDP bridge closed unexpectedly")
    return json.loads(line)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Politely crawl your own Dianping PC review pages via a logged-in Chrome CDP session."
    )
    parser.add_argument(
        "--user-id",
        default="",
        help="Your Dianping member numeric ID (auto-detected from open member tab if omitted)",
    )
    parser.add_argument(
        "--cdp-port",
        default=os.environ.get("CDP_PORT", "9222"),
        help="Chrome remote debugging port (default: 9222 or $CDP_PORT)",
    )
    parser.add_argument("--start", type=int, default=1, help="First page to fetch (default: 1)")
    parser.add_argument(
        "--end",
        type=int,
        default=0,
        help="Last page to fetch (default: 0 = auto-detect max page from pagination)",
    )
    parser.add_argument("--min-delay", type=float, default=1.2, help="Minimum delay between pages in seconds")
    parser.add_argument("--max-delay", type=float, default=2.2, help="Maximum delay between pages in seconds")
    args = parser.parse_args()

    RAW_PAGES_DIR.mkdir(parents=True, exist_ok=True)
    ws_url, user_id = resolve_target(args.cdp_port, args.user_id)
    proc = open_bridge(ws_url, user_id)

    end_page = args.end
    pg = args.start
    consecutive_errors = 0
    total_fetched_now = 0
    total_items_seen = 0

    try:
        while end_page == 0 or pg <= end_page:
            out_file = RAW_PAGES_DIR / f"pg_{pg:04d}.json"
            if out_file.exists():
                try:
                    existing = json.loads(out_file.read_text(encoding="utf-8"))
                    if existing.get("items"):
                        total_items_seen += len(existing["items"])
                        if end_page == 0 and existing.get("max_page"):
                            end_page = int(existing["max_page"])
                        pg += 1
                        continue
                except (OSError, json.JSONDecodeError):
                    pass

            try:
                data = fetch_page(proc, pg)
            except Exception as exc:
                consecutive_errors += 1
                print(f"[pg={pg}] ERROR ({consecutive_errors}/3): {exc}", flush=True)
                if consecutive_errors >= 3:
                    print("Too many consecutive errors. Stopping safely for resume.", file=sys.stderr, flush=True)
                    sys.exit(2)
                try:
                    proc.kill()
                except OSError:
                    pass
                time.sleep(5.0)
                ws_url, user_id = resolve_target(args.cdp_port, user_id)
                proc = open_bridge(ws_url, user_id)
                continue

            if data.get("error"):
                err_type = data.get("error")
                if err_type == "CAPTCHA_OR_AUTH":
                    print(
                        f"[pg={pg}] STOPPED: {err_type} status={data.get('status')} url={data.get('url')}",
                        file=sys.stderr,
                        flush=True,
                    )
                    sys.exit(3)
                consecutive_errors += 1
                print(f"[pg={pg}] CDP/JS ERROR ({consecutive_errors}/3): {data}", flush=True)
                if consecutive_errors >= 3:
                    sys.exit(2)
                time.sleep(4.0)
                continue

            consecutive_errors = 0
            items = data.get("items", [])
            if end_page == 0:
                end_page = max(pg, int(data.get("maxPage") or 1))
                print(f"Auto-detected total pages: {end_page}", flush=True)

            if not items:
                print(f"[pg={pg}] Empty items returned, stopping cleanly.", flush=True)
                break

            payload = {
                "page": pg,
                "max_page": end_page,
                "fetched_at": datetime.now().isoformat(timespec="seconds"),
                "url": data.get("url", ""),
                "count": len(items),
                "items": items,
            }
            out_file.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

            total_fetched_now += 1
            total_items_seen += len(items)
            latest_date = items[-1].get("publish_date", "")
            if pg == args.start or pg % 10 == 0 or pg == end_page or total_fetched_now <= 2:
                print(
                    f"[{pg}/{end_page}] fetched_now={total_fetched_now} total_items={total_items_seen} "
                    f"page_items={len(items)} last_date={latest_date}",
                    flush=True,
                )

            if pg >= end_page:
                break

            pg += 1
            delay = random.uniform(args.min_delay, args.max_delay)
            if total_fetched_now % 40 == 0:
                delay += random.uniform(3.5, 5.5)
            time.sleep(delay)
    finally:
        if proc.poll() is None:
            try:
                assert proc.stdin is not None
                proc.stdin.write("QUIT\n")
                proc.stdin.flush()
                proc.wait(timeout=3)
            except Exception:
                proc.kill()

    print(f"DONE: pages {args.start}..{end_page} complete. total_items={total_items_seen}", flush=True)


if __name__ == "__main__":
    main()
