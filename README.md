# dianping-review-exporter · 大众点评个人评价本地归档工具

> **写了好几年的美食与探店点评，担心被折叠、下线或换平台丢失？**  
> 3 步把你自己写过的全部大众点评历史评价，零依赖、无乱码地归档为 **Obsidian Markdown 知识库**、**Excel 表格（CSV）** 与 **结构化 JSON**。

[![Python 3.9+](https://img.shields.io/badge/Python-3.9%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Node.js 22+](https://img.shields.io/badge/Node.js-22%2B-339933?logo=node.js&logoColor=white)](https://nodejs.org/)
[![Zero Dependencies](https://img.shields.io/badge/Dependencies-Zero-brightgreen)](#环境要求)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](./LICENSE)
[![Purpose: Personal Archive](https://img.shields.io/badge/Purpose-Personal%20Data%20Archive-blue)](#合规声明与免责条款)

**English Summary**: *A zero-dependency personal data portability & local archiving tool for backing up your own Dianping (大众点评) reviews via an authenticated Chrome CDP session. Exports clean, un-obfuscated text into structured JSON, Excel-ready CSV, and Obsidian-ready Markdown with YAML frontmatter.*

---

## 为什么选择这个工具？

市面上的第三方工具要么年久失修、要么需要复杂环境甚至伪造接口签名，高等级账号一跑就容易触发风控。`dianping-review-exporter` 采用极简、透明的**“本人已登录浏览器只读归档”**思路：

| 维度 | 传统脚本 / RPA 工具 | `dianping-review-exporter` |
| --- | --- | --- |
| **文字完整性** | 直接扒取易遇自定义字体乱码 | **100% 纯文本**，完整保留段落换行、评分、人均与地址 |
| **账号安全性** | 伪造签名或高频并发，易弹验证 | **不逆向协议、不绕过风控**，默认 1.2s～2.2s 随机间隔低速拉取 |
| **依赖安装** | 需要 `pip` / `playwright` / 浏览器内核 | **真正零第三方依赖**（仅 Python 标准库 + Node.js 22 原生 WebSocket） |
| **断点容错** | 中途断网只能从头再来 | **逐页落盘断点续传**，断连自动重连并重试当前页 |
| **导出格式** | 仅原始 JSON 或杂乱文本 | 一键生成 **Obsidian Markdown**、**Excel 直开 CSV**、**JSON** 与 **年度统计报告** |

---

## 导出效果预览（示例占位数据）

### 1. Obsidian Markdown（按年份自动分目录）

每条评价都会生成一篇带完整 YAML 属性的 `.md` 笔记，可直接拖入 **Obsidian / Logseq / Notion** 构建个人探店地图与消费复盘库：

```markdown
---
review_id: "1000000001"
shop_name: "示例咖啡馆(示例店)"
address: "示例路 100 号"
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

# 示例咖啡馆(示例店)

- **发布日期**：2026-01-15 | **评分**：5 ★ | **人均**：￥48
- **地址**：示例路 100 号
- **图片数**：3 | **赞**：0 | **回应**：0
- **链接**：[查看点评原文](https://www.dianping.com/review/1000000001) | [商户主页](https://www.dianping.com/shop/EXAMPLE)

## 正文

手冲风味干净，午后窗边采光很好，适合安静看书或工作。
```

### 2. 自动生成的其他产物

- `output/all_reviews.json`：包含导出时间、页数、时间跨度与完整点评数组的 JSON 归档。
- `output/all_reviews.csv`：带 UTF-8 BOM 头，Windows / macOS **双击直接用 Excel 或 Numbers 打开不乱码**。
- `output/SUMMARY.md`：自动统计总条数、年份分布、评分分布与高频消费商户 Top 15。

---

## 环境要求

- **Python 3.9+**（仅使用标准库，无需 `pip install`）
- **Node.js 22+**（内置原生 `WebSocket`，无需 `npm install`）
- **Google Chrome / Chromium**（用于你本人手动扫码登录并开启本地调试端口）

---

## 3 步快速开始

### 第 1 步：以调试模式启动独立的 Chrome 并登录

使用独立的临时数据目录启动 Chrome（不会影响你日常使用的浏览器配置与书签）：

- **macOS**：
  ```bash
  "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" \
    --remote-debugging-port=9222 \
    --user-data-dir="$HOME/.chrome-dp-export"
  ```
- **Windows (PowerShell)**：
  ```powershell
  & "C:\Program Files\Google\Chrome\Application\chrome.exe" `
    --remote-debugging-port=9222 `
    --user-data-dir="$env:USERPROFILE\.chrome-dp-export"
  ```
- **Linux**：
  ```bash
  google-chrome --remote-debugging-port=9222 --user-data-dir="$HOME/.chrome-dp-export"
  ```

在打开的浏览器窗口中访问 `https://www.dianping.com/` 完成**本人扫码登录**，然后进入你自己的评价列表页：

```text
https://www.dianping.com/member/<你的会员UID>/reviews
```

### 第 2 步：拉取全部历史评价页

保持上述标签页处于打开状态，在仓库目录执行：

```bash
python3 crawl_reviews.py
```

脚本会自动从打开的标签页识别你的会员 UID 与最大页码，按低频随机延迟逐页保存到 `raw_pages/pg_XXXX.json`。如果中途网络抖动或手动中断，再次运行同一命令会自动跳过已完成页面继续拉取。

#### 常用参数说明

| 参数 | 默认值 | 说明 |
| --- | --- | --- |
| `--cdp-port` | `9222`（或 `$CDP_PORT`） | Chrome 远程调试端口 |
| `--user-id` | 自动识别 | 显式指定会员数字 UID（未打开会员页时使用） |
| `--start` | `1` | 起始页码 |
| `--end` | `0`（自动识别） | 结束页码；为 `0` 时自动从第 1 页分页器读取最大页数 |
| `--min-delay` | `1.2` | 每页最小等待秒数 |
| `--max-delay` | `2.2` | 每页最大等待秒数 |

### 第 3 步：一键导出为 JSON / CSV / Obsidian Markdown

```bash
python3 export.py
```

所有结果默认生成在 `output/` 目录（已默认加入 `.gitignore`，不会误提交个人数据）。

---

## 常见问题（FAQ）

1. **为什么通过 Chrome CDP，而不是直接抓手机 App 或写纯协议爬虫？**  
   纯协议爬虫需要逆向签名参数与加密通道，不仅维护成本高，而且极易触发平台风控导致账号受限；本工具完全复用你本人正常登录后的 Chrome 会话以低速只读方式翻页，安全可控。
2. **为什么不顺带批量下载全部原图？**  
   如果历史点评有数千条，连续请求数千个单条详情页容易触发异常访问限制。因此本工具默认只拉取轻量的列表分页，并在每条记录中保留 `review_url` 与 `photo_count` 供按需查看，最大限度保护账号安全。
3. **手机端“笔记”或很早期的评价能导出吗？**  
   本工具仅导出 PC 网页端个人主页公开展示的历史评价分页。仅在移动端 App 或小程序展示的“笔记”以及平台未在网页端展示的历史归档不会出现在结果中。
4. **运行途中如果遇到登录失效或验证码怎么办？**  
   脚本检测到任何登录跳转或安全验证提示会**立即自动停机退出**（绝不尝试绕过任何验证机制）。你可以稍后在浏览器中确认状态正常后，重新运行 `python3 crawl_reviews.py` 从断点继续。

---

## 合规声明与免责条款

请在使用前仔细阅读并遵守以下原则：

1. **个人数据可携与本地归档定位**：本项目旨在帮助个人用户对自己创作并公开展示的历史评价内容进行只读备份与本地整理（参考《中华人民共和国个人信息保护法》第四十五条关于个人对其个人信息享有查阅、复制权的精神），所有数据均仅保存于用户本地设备。
2. **严格的技术边界**：本仓库代码不包含任何网络协议逆向、加密签名破解、字体混淆破解、验证码/人机校验绕过、提权或自动化并发压测逻辑；遇到任何安全校验或未授权响应即自动终止执行。
3. **禁止滥用与侵权**：**严禁**将本工具用于采集他人公开或非公开数据、商户竞争情报监控、批量传播分发或任何违反法律法规及目标平台服务协议的商业/非个人用途。请合理设置访问间隔，避免对目标服务器造成额外负载。
4. **责任自负**：本工具按“现状（AS IS）”依据 MIT 协议开源提供，作者不对因使用本工具而产生的任何直接或间接后果（包括但不限于账号状态变化、数据完整性差异或合规风险）承担责任，一切使用行为及法律责任均由使用者自行承担。
5. **非官方关系与权利通知**：本项目为独立个人开源项目，与“大众点评”及其所属或关联公司之间不存在任何隶属、授权、赞助或合作关系。如相关权利人认为本项目的任何内容或表述存在不妥之处，请通过 GitHub Issue 与作者联系，作者将在核实后第一时间配合修改或下架处理。

---

## 支持项目

如果这个小工具帮你顺利抢救并整理好了多年的探店记忆，欢迎点击右上角 **Star** 支持一下！也欢迎提交 PR 完善字段解析或导出模板。

<sub>关键词：大众点评导出 · 大众点评点评备份 · 大众点评个人数据导出 · Obsidian 大众点评归档 · Dianping Review Exporter · Personal Data Portability · Chrome CDP Archiver</sub>
