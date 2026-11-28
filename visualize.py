"""Generate a self-contained interactive offline HTML report from output/all_reviews.json."""

from __future__ import annotations

import argparse
import html
import json
from collections import Counter
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parent
DEFAULT_INPUT = BASE_DIR / "output" / "all_reviews.json"
DEFAULT_OUTPUT = BASE_DIR / "output" / "report.html"


def _build_bar_rows(items: list[tuple[str, int]], total: int, bar_color: str) -> str:
    if not items:
        return "<p class='empty'>暂无数据</p>"
    max_val = max(cnt for _, cnt in items) or 1
    rows: list[str] = []
    for label, cnt in items:
        width_pct = max(2.0, cnt * 100.0 / max_val)
        share_pct = cnt * 100.0 / (total or 1)
        rows.append(
            "<div class='bar-row'>"
            f"<div class='bar-label'>{html.escape(label)}</div>"
            "<div class='bar-track'>"
            f"<div class='bar-fill' style='width:{width_pct:.1f}%;background:{bar_color};'></div>"
            "</div>"
            f"<div class='bar-val'>{cnt} <span class='muted'>({share_pct:.1f}%)</span></div>"
            "</div>"
        )
    return "\n".join(rows)


def generate_html(reviews: list[dict[str, Any]], stats: dict[str, Any]) -> str:
    """Build a self-contained single-file HTML visual report."""
    total = len(reviews)
    dates = [str(r.get("publish_date") or "") for r in reviews if r.get("publish_date")]
    min_date = min(dates) if dates else "未知"
    max_date = max(dates) if dates else "未知"

    ratings = [float(r["rating"]) for r in reviews if r.get("rating") is not None]
    avg_rating = f"{sum(ratings) / len(ratings):.2f}" if ratings else "-"
    total_photos = sum(int(r.get("photo_count") or 0) for r in reviews)

    year_counter = Counter((str(r.get("publish_date") or "")[:4] or "未知") for r in reviews)
    year_items = sorted(year_counter.items(), reverse=True)
    top_year, top_year_cnt = year_counter.most_common(1)[0] if year_counter else ("-", 0)

    rating_counter = Counter(
        (f"{r['rating']} ★" if r.get("rating") is not None else "未评分") for r in reviews
    )
    rating_items = sorted(
        rating_counter.items(),
        key=lambda x: (-1.0 if x[0] == "未评分" else float(x[0].split()[0])),
        reverse=True,
    )

    shop_counter = Counter(str(r.get("shop_name") or "未知") for r in reviews)
    top_shops = shop_counter.most_common(15)
    top_shops_rows = "\n".join(
        f"<tr><td class='rank'>{idx}</td><td>{html.escape(shop)}</td><td class='num'>{cnt}</td></tr>"
        for idx, (shop, cnt) in enumerate(top_shops, start=1)
    )

    year_options = "\n".join(
        f"<option value='{html.escape(yr)}'>{html.escape(yr)} ({cnt})</option>"
        for yr, cnt in year_items
    )

    compact_reviews = [
        {
            "id": str(r.get("review_id") or ""),
            "date": str(r.get("publish_date") or ""),
            "shop": str(r.get("shop_name") or ""),
            "addr": str(r.get("address") or ""),
            "rating": r.get("rating"),
            "price": str(r.get("avg_price") or ""),
            "photos": int(r.get("photo_count") or 0),
            "content": str(r.get("content") or ""),
            "url": str(r.get("review_url") or ""),
        }
        for r in reviews
    ]
    embedded_json = json.dumps(compact_reviews, ensure_ascii=False).replace("</", "<\\/")
    exported_at = html.escape(str(stats.get("exported_at") or ""))

    year_bars_html = _build_bar_rows(year_items, total, "linear-gradient(90deg,#f97316,#fb923c)")
    rating_bars_html = _build_bar_rows(rating_items, total, "linear-gradient(90deg,#0ea5e9,#38bdf8)")

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>个人点评归档可视化报告</title>
<style>
  :root {{
    --bg: #f8fafc;
    --card: #ffffff;
    --text: #0f172a;
    --muted: #64748b;
    --border: #e2e8f0;
    --accent: #f97316;
    --accent-soft: #fff7ed;
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0;
    font-family: -apple-system, BlinkMacSystemFont, "PingFang SC", "Microsoft YaHei", "Segoe UI", sans-serif;
    background: var(--bg);
    color: var(--text);
    line-height: 1.55;
  }}
  .wrap {{ max-width: 1160px; margin: 0 auto; padding: 28px 20px 60px; }}
  header {{
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: flex-end;
    gap: 12px;
    margin-bottom: 22px;
  }}
  h1 {{ margin: 0; font-size: 26px; font-weight: 700; letter-spacing: -0.02em; }}
  .subtitle {{ color: var(--muted); font-size: 13px; margin-top: 4px; }}
  .badge {{
    display: inline-block;
    background: var(--accent-soft);
    color: #c2410c;
    border: 1px solid #fed7aa;
    padding: 4px 10px;
    border-radius: 999px;
    font-size: 12px;
    font-weight: 600;
  }}
  .kpi-grid {{
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(195px, 1fr));
    gap: 14px;
    margin-bottom: 20px;
  }}
  .kpi {{
    background: var(--card);
    border: 1px solid var(--border);
    border-radius: 14px;
    padding: 16px 18px;
    box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04);
  }}
  .kpi-title {{ font-size: 12px; color: var(--muted); font-weight: 600; }}
  .kpi-value {{ font-size: 26px; font-weight: 700; margin-top: 6px; }}
  .kpi-sub {{ font-size: 12px; color: var(--muted); margin-top: 4px; }}
  .charts-grid {{
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(340px, 1fr));
    gap: 16px;
    margin-bottom: 20px;
  }}
  .card {{
    background: var(--card);
    border: 1px solid var(--border);
    border-radius: 14px;
    padding: 18px 20px;
    box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04);
    margin-bottom: 18px;
  }}
  .card h2 {{ margin: 0 0 14px; font-size: 16px; font-weight: 700; }}
  .bar-row {{
    display: grid;
    grid-template-columns: 72px 1fr 112px;
    align-items: center;
    gap: 10px;
    margin-bottom: 9px;
    font-size: 13px;
  }}
  .bar-label {{ font-weight: 600; text-align: right; color: #334155; }}
  .bar-track {{
    background: #f1f5f9;
    height: 12px;
    border-radius: 999px;
    overflow: hidden;
  }}
  .bar-fill {{ height: 100%; border-radius: 999px; }}
  .bar-val {{ font-variant-numeric: tabular-nums; font-size: 12px; }}
  .muted {{ color: var(--muted); }}
  table {{ width: 100%; border-collapse: collapse; font-size: 13px; }}
  th, td {{ padding: 9px 10px; border-bottom: 1px solid var(--border); text-align: left; vertical-align: top; }}
  th {{ color: var(--muted); font-weight: 600; font-size: 12px; background: #f8fafc; }}
  td.rank {{ width: 48px; color: var(--muted); font-weight: 600; }}
  td.num {{ width: 80px; text-align: right; font-weight: 600; font-variant-numeric: tabular-nums; }}
  .controls {{
    display: flex;
    flex-wrap: wrap;
    gap: 10px;
    margin-bottom: 14px;
    align-items: center;
  }}
  input[type="search"], select {{
    border: 1px solid var(--border);
    border-radius: 9px;
    padding: 8px 12px;
    font-size: 13px;
    background: #fff;
    color: var(--text);
  }}
  input[type="search"] {{ flex: 1 1 240px; }}
  .pager {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-top: 14px;
    font-size: 13px;
    color: var(--muted);
  }}
  button {{
    border: 1px solid var(--border);
    background: #fff;
    color: var(--text);
    padding: 6px 12px;
    border-radius: 8px;
    cursor: pointer;
    font-size: 13px;
  }}
  button:disabled {{ opacity: 0.45; cursor: not-allowed; }}
  .star-pill {{
    display: inline-block;
    padding: 2px 7px;
    border-radius: 6px;
    background: #fef3c7;
    color: #b45309;
    font-weight: 600;
    font-size: 12px;
    white-space: nowrap;
  }}
  .content-cell {{ max-width: 520px; white-space: pre-wrap; word-break: break-word; color: #1e293b; }}
  a {{ color: #ea580c; text-decoration: none; }}
  a:hover {{ text-decoration: underline; }}
</style>
</head>
<body>
<div class="wrap">
  <header>
    <div>
      <h1>个人点评归档可视化报告</h1>
      <div class="subtitle">本地离线生成 · 零上传 · 导出时间：{exported_at or '刚刚'}</div>
    </div>
    <span class="badge">Personal Archive · Local First</span>
  </header>

  <section class="kpi-grid">
    <div class="kpi">
      <div class="kpi-title">累计归档点评</div>
      <div class="kpi-value">{total:,}</div>
      <div class="kpi-sub">去重后完整纯文本</div>
    </div>
    <div class="kpi">
      <div class="kpi-title">记录时间跨度</div>
      <div class="kpi-value" style="font-size:18px;margin-top:10px;">{html.escape(min_date)} ～ {html.escape(max_date)}</div>
      <div class="kpi-sub">共覆盖 {len(year_items)} 个年份</div>
    </div>
    <div class="kpi">
      <div class="kpi-title">平均评分</div>
      <div class="kpi-value">{avg_rating} ★</div>
      <div class="kpi-sub">含评分记录 {len(ratings):,} 条</div>
    </div>
    <div class="kpi">
      <div class="kpi-title">关联图片总数</div>
      <div class="kpi-value">{total_photos:,}</div>
      <div class="kpi-sub">最高产年份：{html.escape(top_year)}（{top_year_cnt:,} 条）</div>
    </div>
  </section>

  <section class="charts-grid">
    <div class="card" style="margin-bottom:0;">
      <h2>按年份分布</h2>
      {year_bars_html}
    </div>
    <div class="card" style="margin-bottom:0;">
      <h2>评分分布</h2>
      {rating_bars_html}
    </div>
  </section>

  <section class="card" style="margin-top:18px;">
    <h2>高频评价商户 Top 15</h2>
    <table>
      <thead><tr><th>排名</th><th>商户名称</th><th style="text-align:right;">次数</th></tr></thead>
      <tbody>{top_shops_rows}</tbody>
    </table>
  </section>

  <section class="card">
    <h2>离线全文检索与浏览</h2>
    <div class="controls">
      <input id="q" type="search" placeholder="搜索商户名、地址或评价正文..." />
      <select id="yr">
        <option value="">全部年份</option>
        {year_options}
      </select>
      <select id="minStar">
        <option value="">全部评分</option>
        <option value="5">仅 5.0 ★</option>
        <option value="4">4.0 ★ 及以上</option>
        <option value="3">3.0 ★ 及以上</option>
        <option value="low">2.5 ★ 及以下</option>
      </select>
    </div>
    <table>
      <thead>
        <tr>
          <th style="width:96px;">日期</th>
          <th style="width:190px;">商户 / 地址</th>
          <th style="width:74px;">评分</th>
          <th>正文</th>
          <th style="width:72px;">链接</th>
        </tr>
      </thead>
      <tbody id="tbody"></tbody>
    </table>
    <div class="pager">
      <span id="status"></span>
      <div>
        <button id="prev">上一页</button>
        <button id="next">下一页</button>
      </div>
    </div>
  </section>
</div>

<script id="reviews-data" type="application/json">{embedded_json}</script>
<script>
const ALL = JSON.parse(document.getElementById("reviews-data").textContent);
const PAGE_SIZE = 50;
let filtered = ALL;
let page = 1;

const qEl = document.getElementById("q");
const yrEl = document.getElementById("yr");
const starEl = document.getElementById("minStar");
const tbody = document.getElementById("tbody");
const statusEl = document.getElementById("status");
const prevBtn = document.getElementById("prev");
const nextBtn = document.getElementById("next");

function applyFilter() {{
  const q = qEl.value.trim().toLowerCase();
  const yr = yrEl.value;
  const ms = starEl.value;
  filtered = ALL.filter((r) => {{
    if (yr && !r.date.startsWith(yr)) return false;
    if (ms === "low") {{
      if (r.rating === null || r.rating > 2.5) return false;
    }} else if (ms) {{
      if (r.rating === null || r.rating < parseFloat(ms)) return false;
    }}
    if (q) {{
      const hay = (r.shop + " " + r.addr + " " + r.content).toLowerCase();
      if (!hay.includes(q)) return false;
    }}
    return true;
  }});
  page = 1;
  render();
}}

function render() {{
  const totalPages = Math.max(1, Math.ceil(filtered.length / PAGE_SIZE));
  page = Math.min(Math.max(1, page), totalPages);
  const slice = filtered.slice((page - 1) * PAGE_SIZE, page * PAGE_SIZE);
  tbody.innerHTML = "";
  for (const r of slice) {{
    const tr = document.createElement("tr");

    const tdDate = document.createElement("td");
    tdDate.textContent = r.date || "-";
    tr.appendChild(tdDate);

    const tdShop = document.createElement("td");
    const b = document.createElement("strong");
    b.textContent = r.shop || "-";
    tdShop.appendChild(b);
    if (r.addr) {{
      const br = document.createElement("div");
      br.className = "muted";
      br.style.fontSize = "12px";
      br.textContent = r.addr;
      tdShop.appendChild(br);
    }}
    tr.appendChild(tdShop);

    const tdStar = document.createElement("td");
    const span = document.createElement("span");
    span.className = "star-pill";
    span.textContent = r.rating !== null ? `${{r.rating}} ★` : "未评";
    tdStar.appendChild(span);
    tr.appendChild(tdStar);

    const tdText = document.createElement("td");
    tdText.className = "content-cell";
    tdText.textContent = r.content || "";
    tr.appendChild(tdText);

    const tdLink = document.createElement("td");
    if (r.url && r.url.startsWith("https://")) {{
      const a = document.createElement("a");
      a.href = r.url;
      a.target = "_blank";
      a.rel = "noopener noreferrer";
      a.textContent = "原文";
      tdLink.appendChild(a);
    }}
    tr.appendChild(tdLink);

    tbody.appendChild(tr);
  }}
  statusEl.textContent = `共匹配 ${{filtered.length}} 条（第 ${{page}} / ${{totalPages}} 页）`;
  prevBtn.disabled = page <= 1;
  nextBtn.disabled = page >= totalPages;
}}

qEl.addEventListener("input", applyFilter);
yrEl.addEventListener("change", applyFilter);
starEl.addEventListener("change", applyFilter);
prevBtn.addEventListener("click", () => {{ page--; render(); }});
nextBtn.addEventListener("click", () => {{ page++; render(); }});
render();
</script>
</body>
</html>
"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate offline visual HTML report from all_reviews.json")
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT, help="Path to all_reviews.json")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT, help="Output HTML file path")
    args = parser.parse_args()

    if not args.input.exists():
        raise SystemExit(f"Input JSON not found: {args.input}")

    payload = json.loads(args.input.read_text(encoding="utf-8"))
    reviews = payload.get("reviews", []) if isinstance(payload, dict) else payload
    stats = payload.get("crawl_stats", {}) if isinstance(payload, dict) else {}

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(generate_html(reviews, stats), encoding="utf-8")
    print(f"Generated visual report: {args.output} ({len(reviews)} reviews)")


if __name__ == "__main__":
    main()
