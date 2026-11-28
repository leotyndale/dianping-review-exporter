"""Export crawled Dianping reviews to JSON, Excel-ready CSV, Obsidian Markdown, and SUMMARY.md."""

from __future__ import annotations

import argparse
import csv
import json
import re
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parent
DEFAULT_INPUT_DIR = BASE_DIR / "raw_pages"
DEFAULT_OUTPUT_DIR = BASE_DIR / "output"


def safe_filename(text: str, max_len: int = 40) -> str:
    """Convert arbitrary shop name into a clean, cross-platform filename fragment."""
    cleaned = re.sub(r'[\\/:*?"<>|\r\n\t]+', "_", text).strip(" ._")
    if not cleaned:
        cleaned = "untitled"
    return cleaned[:max_len].rstrip(" ._") or "untitled"


def yaml_quote(value: Any) -> str:
    """Serialize a scalar safely for YAML frontmatter."""
    if value is None:
        return "null"
    if isinstance(value, (int, float)):
        return str(value)
    return json.dumps(str(value), ensure_ascii=False)


def parse_sort_key(item: dict[str, Any]) -> tuple[str, int]:
    """Sort newest publish_date first, then highest numeric review_id."""
    pub = str(item.get("publish_date") or "0000-00-00")
    rid_str = str(item.get("review_id") or "0")
    rid_num = int(rid_str) if rid_str.isdigit() else 0
    return (pub, rid_num)


def load_all_reviews(input_dir: Path) -> tuple[list[dict[str, Any]], int]:
    """Load and deduplicate all reviews from raw_pages/pg_*.json."""
    page_files = sorted(input_dir.glob("pg_*.json"))
    seen: dict[str, dict[str, Any]] = {}
    pages_loaded = 0

    for pf in page_files:
        data = json.loads(pf.read_text(encoding="utf-8"))
        items = data.get("items", [])
        if not items:
            continue
        pages_loaded += 1
        for item in items:
            rid = str(item.get("review_id") or "").strip()
            if not rid:
                rid = f"{item.get('shop_name', '')}|{item.get('publish_date', '')}|{str(item.get('content', ''))[:40]}"
            if rid not in seen:
                seen[rid] = item

    reviews = sorted(seen.values(), key=parse_sort_key, reverse=True)
    return reviews, pages_loaded


def export_json(reviews: list[dict[str, Any]], pages_loaded: int, output_dir: Path) -> Path:
    """Write complete structured JSON archive."""
    dates = [str(r.get("publish_date") or "") for r in reviews if r.get("publish_date")]
    payload = {
        "crawl_stats": {
            "exported_at": datetime.now().isoformat(timespec="seconds"),
            "pages_loaded": pages_loaded,
            "total_captured": len(reviews),
            "min_publish_date": min(dates) if dates else "",
            "max_publish_date": max(dates) if dates else "",
        },
        "reviews": reviews,
    }
    out_path = output_dir / "all_reviews.json"
    out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return out_path


def export_csv(reviews: list[dict[str, Any]], output_dir: Path) -> Path:
    """Write UTF-8-SIG BOM CSV for direct opening in Excel or Numbers."""
    out_path = output_dir / "all_reviews.csv"
    fieldnames = [
        "review_id",
        "publish_date",
        "shop_name",
        "rating",
        "avg_price",
        "address",
        "photo_count",
        "like_count",
        "reply_count",
        "content",
        "shop_url",
        "review_url",
    ]
    with out_path.open("w", encoding="utf-8-sig", newline="") as fp:
        writer = csv.DictWriter(fp, fieldnames=fieldnames)
        writer.writeheader()
        for r in reviews:
            writer.writerow({k: r.get(k, "") for k in fieldnames})
    return out_path


def export_markdown(reviews: list[dict[str, Any]], md_dir: Path) -> int:
    """Write Obsidian-ready Markdown files grouped by publish year."""
    md_dir.mkdir(parents=True, exist_ok=True)
    written = 0
    for r in reviews:
        pub = str(r.get("publish_date") or "unknown-date").strip()
        year = pub[:4] if len(pub) >= 4 and pub[:4].isdigit() else "unknown"
        year_dir = md_dir / year
        year_dir.mkdir(parents=True, exist_ok=True)

        rid = str(r.get("review_id") or "noid").strip()
        shop = str(r.get("shop_name") or "未命名商户").strip()
        fname = f"{pub}_{safe_filename(shop)}_{safe_filename(rid, 24)}.md"
        md_path = year_dir / fname

        rating_str = f"{r.get('rating')} ★" if r.get("rating") is not None else "未评分"
        price_str = f"￥{r.get('avg_price')}" if r.get("avg_price") else "未标注"
        addr = str(r.get("address") or "").strip()
        shop_url = str(r.get("shop_url") or "").strip()
        review_url = str(r.get("review_url") or "").strip()
        content = str(r.get("content") or "").strip()

        lines = [
            "---",
            f"review_id: {yaml_quote(rid)}",
            f"shop_name: {yaml_quote(shop)}",
            f"address: {yaml_quote(addr)}",
            f"rating: {yaml_quote(r.get('rating'))}",
            f"avg_price: {yaml_quote(r.get('avg_price') or '')}",
            f"publish_date: {yaml_quote(pub)}",
            f"photo_count: {int(r.get('photo_count') or 0)}",
            f"like_count: {int(r.get('like_count') or 0)}",
            f"reply_count: {int(r.get('reply_count') or 0)}",
            f"shop_url: {yaml_quote(shop_url)}",
            f"review_url: {yaml_quote(review_url)}",
            "tags:",
            "  - 大众点评",
            "---",
            "",
            f"# {shop}",
            "",
            f"- **发布日期**：{pub} | **评分**：{rating_str} | **人均**：{price_str}",
            f"- **地址**：{addr or '无'}",
            f"- **图片数**：{int(r.get('photo_count') or 0)} | **赞**：{int(r.get('like_count') or 0)} | **回应**：{int(r.get('reply_count') or 0)}",
            f"- **链接**：[查看点评原文]({review_url}) | [商户主页]({shop_url})",
            "",
            "## 正文",
            "",
            content or "（无正文）",
            "",
        ]
        md_path.write_text("\n".join(lines), encoding="utf-8")
        written += 1
    return written


def export_summary(reviews: list[dict[str, Any]], pages_loaded: int, md_count: int, output_dir: Path) -> Path:
    """Write human-readable SUMMARY.md statistics report."""
    dates = [str(r.get("publish_date") or "") for r in reviews if r.get("publish_date")]
    min_date = min(dates) if dates else "未知"
    max_date = max(dates) if dates else "未知"
    total_photos = sum(int(r.get("photo_count") or 0) for r in reviews)

    year_counts = Counter((str(r.get("publish_date") or "")[:4] or "未知") for r in reviews)
    rating_counts = Counter(
        (str(r.get("rating")) if r.get("rating") is not None else "未评分") for r in reviews
    )
    shop_counts = Counter(str(r.get("shop_name") or "未知") for r in reviews)

    total = max(1, len(reviews))
    lines = [
        "# 大众点评历史点评导出报告",
        "",
        f"- **导出时间**：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        f"- **抓取页数**：{pages_loaded} 页",
        f"- **去重后点评总数**：**{len(reviews)} 条**",
        f"- **时间跨度**：{min_date} ～ {max_date}",
        f"- **累计关联图片数**：{total_photos} 张",
        f"- **导出文件**：`all_reviews.json`、`all_reviews.csv`（Excel 直开 UTF-8 BOM）、`markdown/`（共 {md_count} 篇 Obsidian Markdown）",
        "",
        "## 按年份分布",
        "",
        "| 年份 | 点评数 | 占比 |",
        "| --- | ---: | ---: |",
    ]
    for yr, cnt in sorted(year_counts.items(), reverse=True):
        lines.append(f"| {yr} | {cnt} | {cnt * 100 / total:.1f}% |")

    lines.extend(
        [
            "",
            "## 评分分布",
            "",
            "| 评分 | 数量 | 占比 |",
            "| --- | ---: | ---: |",
        ]
    )
    for rt, cnt in sorted(rating_counts.items(), key=lambda x: (x[0] == "未评分", x[0]), reverse=True):
        label = f"{rt} ★" if rt != "未评分" else rt
        lines.append(f"| {label} | {cnt} | {cnt * 100 / total:.1f}% |")

    lines.extend(
        [
            "",
            "## 点评次数 Top 15 商户",
            "",
            "| 排名 | 商户名称 | 次数 |",
            "| ---: | --- | ---: |",
        ]
    )
    for idx, (shop, cnt) in enumerate(shop_counts.most_common(15), start=1):
        lines.append(f"| {idx} | {shop} | {cnt} |")

    lines.append("")
    out_path = output_dir / "SUMMARY.md"
    out_path.write_text("\n".join(lines), encoding="utf-8")
    return out_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Export crawled Dianping review pages to JSON, CSV, and Markdown.")
    parser.add_argument("--input-dir", type=Path, default=DEFAULT_INPUT_DIR, help="Directory with pg_*.json files")
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR, help="Output directory")
    args = parser.parse_args()

    args.output_dir.mkdir(parents=True, exist_ok=True)
    md_dir = args.output_dir / "markdown"
    reviews, pages_loaded = load_all_reviews(args.input_dir)
    if not reviews:
        raise SystemExit(f"No reviews found in {args.input_dir}")

    json_path = export_json(reviews, pages_loaded, args.output_dir)
    csv_path = export_csv(reviews, args.output_dir)
    md_count = export_markdown(reviews, md_dir)
    summary_path = export_summary(reviews, pages_loaded, md_count, args.output_dir)
    print(f"Exported {len(reviews)} reviews from {pages_loaded} pages:")
    print(f"  JSON:    {json_path}")
    print(f"  CSV:     {csv_path}")
    print(f"  MD:      {md_dir} ({md_count} files)")
    print(f"  SUMMARY: {summary_path}")


if __name__ == "__main__":
    main()
