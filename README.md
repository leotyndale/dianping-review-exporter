# dianping-review-exporter

基于本机已登录 Chrome 浏览器（CDP WebSocket）导出**个人**大众点评历史评价的轻量级备份工具。

## 为什么采用这套方案

- **零字体反爬乱码**：直接读取 PC 个人评价列表的纯文本 DOM，完整保留分段换行、评分、人均消费、地址与图片计数。
- **零协议逆向与低风控**：在本人真实登录态下以低频随机延迟（默认 1.2s～2.2s/页 + 每 40 页额外停顿）逐页拉取，不伪造签名；遇到任何登录失效或验证码立即停机，不做任何绕过。
- **断点续传与容错**：按页落盘到 `raw_pages/pg_XXXX.json`，遇到网络闪断或标签页关闭会自动重连并重试同一页；中断后重跑自动跳过已保存页面。
- **开箱即用多格式导出**：一键生成结构化 JSON、Excel 直开 CSV（UTF-8 BOM）、按年份归档的 Obsidian Markdown（含 YAML Frontmatter）与数据统计报告 `SUMMARY.md`。

## 环境要求

- Python 3.9+（仅使用标准库，无需 `pip install` 第三方包）
- Node.js 22+（内置原生 `WebSocket`，无需 `npm install`）
- Google Chrome / Chromium（开启远程调试端口）

## 快速开始

### 1. 启动带远程调试端口的 Chrome 并登录

使用独立临时数据目录启动 Chrome（避免影响日常浏览器配置）：

```bash
"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" \
  --remote-debugging-port=9222 \
  --user-data-dir="$HOME/.chrome-dp-export"
```

在打开的浏览器中访问 `https://www.dianping.com/` 完成本人扫码登录，然后打开自己的“评价”列表页：

```text
https://www.dianping.com/member/<你的会员UID>/reviews
```

### 2. 抓取全部历史评价页

若浏览器中已经打开了你的 `/member/<UID>/reviews` 页面，直接运行即可自动识别 UID 与总页数：

```bash
python3 crawl_reviews.py
```

也可以显式指定参数（例如自定义端口或断点重跑部分页码）：

```bash
python3 crawl_reviews.py --cdp-port 9222 --user-id <你的会员UID> --start 1 --end 0 --min-delay 1.2 --max-delay 2.2
```

- `--end 0`（默认）：自动从第 1 页分页器识别最大页码。
- 如中途遇到验证码或连接中断，脚本会自动退出并保留已完成页面，稍后重新执行同一命令即可从断点继续。

### 3. 导出 JSON / CSV / Obsidian Markdown

```bash
python3 export.py
```

导出文件位于 `output/` 目录：

- `output/all_reviews.json`：完整结构化 JSON 归档
- `output/all_reviews.csv`：带 UTF-8 BOM 的表格文件，可直接用 Excel / Numbers 打开
- `output/markdown/<YYYY>/`：按年份分组的 Obsidian Markdown 笔记（含 YAML 属性）
- `output/SUMMARY.md`：按年份分布、评分分布与高频商户统计报告

## 边界说明与免责声明

- 本工具仅用于**备份本人公开展示的历史点评数据**，请勿用于高频抓取他人数据或商业采集。
- PC 网页端仅展示个人开放的历史评价列表；仅在移动端 App / 小程序展示的“笔记”或已折叠归档内容不会出现在网页列表分页中。
- 为保护账号安全，默认脚本不会批量请求单条评价详情页下载原图，而是在导出记录中保留了每条点评的 `review_url` 与 `photo_count` 供按需查验。

## License

MIT
