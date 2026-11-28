# dianping-review-exporter

[中文](./README.md) | **English**

> **Don't lose years of restaurant & place reviews to platform folding, takedowns, or lock-in.**  
> **One command, one QR scan**: automatically launch an isolated Chrome session, detect your member profile & pages, and archive your own Dianping (大众点评) reviews into **Obsidian Markdown**, **Excel CSV**, **JSON**, and an **offline interactive HTML report**.

[![Python 3.9+](https://img.shields.io/badge/Python-3.9%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Node.js 22+](https://img.shields.io/badge/Node.js-22%2B-339933?logo=node.js&logoColor=white)](https://nodejs.org/)
[![Zero Dependencies](https://img.shields.io/badge/Dependencies-Zero-brightgreen)](#requirements)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](./LICENSE)
[![Purpose: Personal Archive](https://img.shields.io/badge/Purpose-Personal%20Data%20Archive-blue)](#legal--compliance-disclaimer)

![Offline Visual Report Preview (Synthetic Demo Data)](./assets/demo-report.png)

---

## One-Command Quick Start

### Requirements

- **Python 3.9+** (standard library only — no `pip install`)
- **Node.js 22+** (built-in native `WebSocket` — no `npm install`)
- **Google Chrome / Chromium / Edge** (macOS, Windows, or Linux)

### Run

```bash
git clone https://github.com/leotyndale/dianping-review-exporter.git
cd dianping-review-exporter
python3 run.py
```

Everything runs automatically:
1. **Launches an isolated Chrome window** (`~/.chrome-dp-export`, leaving your daily browser profile untouched) and opens the Dianping QR login page.
2. **Scan once with your phone** (subsequent runs reuse the saved login session automatically).
3. **Auto-detects your numeric member UID & total pages**, fetching pages politely (`1.2s–2.2s` jitter) into `raw_pages/`.
4. **Generates all exports** in `output/`:
   - `output/report.html`: self-contained offline dashboard with charts & instant search
   - `output/all_reviews.json`: full structured JSON archive
   - `output/all_reviews.csv`: UTF-8 BOM CSV (opens cleanly in Excel / Numbers)
   - `output/markdown/<YYYY>/`: Obsidian-ready Markdown files with YAML frontmatter
   - `output/SUMMARY.md`: yearly/rating/top-shop statistics report

<details>
<summary>Advanced usage: custom ports, delays, or step-by-step execution</summary>

- **Custom CDP port or slower pacing**:
  ```bash
  python3 run.py --cdp-port 9222 --min-delay 1.5 --max-delay 2.8
  ```
- **Re-export & regenerate HTML report from existing `raw_pages/`**:
  ```bash
  python3 export.py && python3 visualize.py
  ```
- **Run crawler directly**:
  ```bash
  python3 crawl_reviews.py --cdp-port 9222 --user-id <YOUR_UID> --start 1 --end 0
  ```
- Interrupted runs resume cleanly from the last saved page when you re-run `python3 run.py`.

</details>

---

## Why This Approach?

| Feature | Traditional Scrapers / RPA | `dianping-review-exporter` |
| --- | --- | --- |
| **Workflow** | Manual cookies, proxy tools, multi-step setup | **Single command `python3 run.py`** |
| **Text Accuracy** | Susceptible to custom WOFF font garbling | **100% clean plain text** with ratings, prices & addresses |
| **Account Safety** | Signature reverse-engineering or high concurrency | **Zero reverse-engineering / zero CAPTCHA bypass**, polite low-rate pacing |
| **Dependencies** | Heavy headless browsers or pip/npm packages | **Zero third-party packages** (stdlib Python + Node 22 WebSocket) |
| **Outputs** | Raw JSON only | **Offline HTML dashboard**, **Obsidian Markdown**, **Excel CSV**, **JSON** |

---

## Sample Obsidian Markdown Output (Synthetic Data)

```markdown
---
review_id: "1000000001"
shop_name: "Sample Cafe (Demo Branch)"
address: "100 Demo Road"
rating: 5
avg_price: "48"
publish_date: "2026-01-15"
photo_count: 3
like_count: 0
reply_count: 0
shop_url: "https://www.dianping.com/shop/EXAMPLE"
review_url: "https://www.dianping.com/review/1000000001"
tags:
  - 大众点评
---
```

---

## Legal & Compliance Disclaimer

1. **Personal Data Portability & Local Archive**: Intended strictly for users to create read-only local backups of **their own** publicly displayed review history in an authenticated browser session (consistent with personal data access/portability principles).
2. **Strict Technical Boundaries**: Contains **no** protocol reverse-engineering, signature cracking, font-deobfuscation bypass, CAPTCHA/anti-bot bypass, or concurrent stress-testing logic. Any verification/login prompt halts execution immediately.
3. **No Misuse**: Strictly prohibited for scraping third-party users, commercial intelligence harvesting, or violating platform Terms of Service or applicable laws. Users assume full responsibility for their own usage.
4. **Non-Affiliation & Takedown**: Independent open-source project not affiliated with, endorsed by, or sponsored by Dianping or its affiliates. Rights holders may open a GitHub Issue for prompt review and response.

---

If this tool helped preserve your dining & travel memories, please consider giving it a **Star**!
