# Last30Days Hot

一个部署在 **GitHub Pages** 上的多信息源热点聚合页。

本地网络无法访问部分海外站点时，可以让 **GitHub Actions** 在海外网络定时抓取各信息源的热榜，生成静态页面并自动发布到 GitHub Pages。

抓取方式和信息源接入参考了 [last30days-skill](https://github.com/mvanhorn/last30days-skill)（MIT），只读取各站公开的热榜 / 排行榜接口，不绕过登录、付费墙或访问控制。

## 工作方式

```
GitHub Actions (每 3 小时 / 手动触发)
        │
        ├─ collect.py 并发抓取所有信息源
        │     ├─ Hacker News / Lobsters / GitHub / V2EX / 掘金 / DEV
        │     ├─ Techmeme / Google News / arXiv / Polymarket
        │     └─ Bluesky / Telegram / StockTwits / Digg / YouTube / X（Apify，可选）
        ├─ 生成 site/index.html（内嵌数据，无外部 CDN）
        ├─ 生成 site/data.json（供程序读取）
        ├─ 写入 site/history/ 快照并提交到 snapshots 分支（保留 14 天）
        └─ actions/deploy-pages → GitHub Pages
```

- 单个源失败不会影响其他源：页面的“数据源状态”会显示每个源的抓取结果、耗时和错误。
- 同一事件被多个源同时报道时，会显示在“跨源热点”区域。
- 页面不加载任何外部字体、脚本、图片，访问 github.io 时不需要再连其他海外站点。
- 每次运行都会保存一份热点快照，供后续做跨天切片分析和趋势看板，详见下文“快照历史”。

## 快照历史（跨天分析基础）

每次工作流运行（默认每 3 小时）都会生成一份紧凑快照，同时：

1. 提交到独立的 orphan 分支 **`snapshots`**（`main` 保持干净，不产生高频提交）；
2. 随 Pages 发布到 `https://<用户名>.github.io/<仓库名>/history/`，浏览器和后续看板可直接读取；
3. 自动清理超过保留期（默认 **14 天**）的快照。

文件结构：

```text
site/history/
  ├─ index.json                       # 滚动索引：快照列表、条目数、源状态、时间范围
  └─ 2026-12-21T07-45-58Z.json        # 每次运行一份，按 UTC 生成时间命名
```

快照 schema 为 `last30dayshot.snapshot.v1`，包含：

- `generated_at`、`meta`：本次运行时间、总条数、源状态计数、跨源聚类数、耗时
- `sources`：每个信息源的 `id / name / status / count / duration_ms`
- `items`：`source / source_name / rank / seq / title / url / discuss_url / author / container / published / published_ts / metrics / summary / tags`
- `clusters`：本次运行得到的跨源热点（与页面上“跨源热点”一致）
- `index.json` schema 为 `last30dayshot.history.v1`，记录 `retention_days`、`snapshot_count`、`first_snapshot_at`、`last_snapshot_at` 以及每份快照的 `file / generated_at / items / clusters / sources_ok / sources_error / sources_skipped`

后续做跨天切片分析时，可以按时间顺序读取 `history/index.json` 和各快照，例如：

- 用规范化后的 `url`（去 query/trailing slash）和标题 token 把同一事件在不同天的快照条目串起来；
- 比较同一话题跨天的 `rank / seq / sources / metrics` 变化，得到持续性和上升速度；
- 把本次 `clusters` 作为单次跨源切片，再与历史切片做时间序列连接。

调试运行（`workflow_dispatch` 填了 `only`）默认不记录新快照；本地可用 `--no-snapshot` 跳过写入，`--retention-days` 调整保留天数。
本地默认把历史放在 `site/history/`；也可以单独指定持久目录：

```bash
python3.12 collect.py --output site --history-dir ~/.cache/last30dayshot-history
```

## 启用的信息源

| 信息源 | 抓取方式 | 是否需要密钥 |
|---|---|---|
| Hacker News | Algolia API · Front Page | 否 |
| Lobsters | hottest.json 热榜 | 否 |
| GitHub Trending | Trending 页面 + Search API 回退 | 否（Actions 自带 `GITHUB_TOKEN`） |
| V2EX | V2EX API v1 · 热门主题 | 否 |
| 掘金 | content_api 热榜榜单 | 否 |
| DEV Community | Forem API · top=1（不足时 top=7） | 否 |
| Techmeme | Techmeme RSS | 否 |
| Google News | Google News RSS（中文，失败回退英文） | 否 |
| arXiv | arXiv Atom API · cs.AI/CL/LG/CV 最新论文 | 否 |
| Polymarket | Gamma API · 24h 交易量 | 否 |
| Bluesky | 公开 AppView · What's Hot 信息流 | 否 |
| Telegram | 公开频道网页预览（t.me/s，默认 @zaihuapd） | 否 |
| StockTwits | Trending Symbols API | 是：`STOCKTWITS_ACCESS_TOKEN` |
| Digg | `digg-pp-cli top`（Actions 中自动尝试安装，失败则跳过） | 否 |
| YouTube | YouTube Data API v3 · mostPopular | 是：`YOUTUBE_API_KEY` |
| X | Apify Actor（默认 `maged120/twitter-trends`）· 趋势话题 | 是：`APIFY_TOKEN` |

需要 ScrapeCreators、平台登录或专项配置的源（TikTok、Instagram、Threads、Pinterest、小红书、Truth Social、LinkedIn、Trustpilot、Amazon 等）没有通用公开热榜，页面底部会列出其未启用原因。

> V2EX、Google News、Polymarket、Bluesky、Telegram 等站点对数据中心 IP 的放行策略会变化。若某个源在 Actions 中失败，页面会如实显示，不会伪造数据。Telegram 公开频道抓取方式参考了开源项目 Horizon。

## 本地运行

要求 Python 3.12+（仅使用标准库）。

```bash
python3.12 collect.py --output site

# 本地预览
python3 -m http.server 8000 --directory site
# 打开 http://localhost:8000
```

只抓取部分源进行调试：

```bash
python3.12 collect.py --only hackernews,juejin,github --output site
```

macOS 上如果遇到 `CERTIFICATE_VERIFY_FAILED`，说明当前 Python 没有系统根证书，可以执行：

```bash
export SSL_CERT_FILE=/etc/ssl/cert.pem
# 或者运行 Python 安装目录里的 "Install Certificates.command"
```

## 部署到 GitHub Pages

1. 在 GitHub 新建一个仓库（例如 `Last30DaysHot`），将本项目推送到 `main` 分支。
2. 打开仓库 **Settings → Pages**，在 **Build and deployment → Source** 中选择 **GitHub Actions**。
3. 打开 **Actions** 页面，运行 **Update hot lists and deploy to Pages**（首次推送本身也会触发）。
4. 部署完成后，页面地址为 `https://<你的用户名>.github.io/<仓库名>/`。

之后工作流会按 `cron: "17 */3 * * *"` 每 3 小时自动更新一次（GitHub 的定时任务可能有几分钟到更长的延迟）。修改 `.github/workflows/pages.yml` 里的 cron 即可调整频率。

> GitHub Pages 对公开仓库免费；私有仓库需要相应的 GitHub 套餐。

## 可选配置

在本地可以通过环境变量或项目根目录的 `.env` 提供（参考 `.env.example`）；在 GitHub 上通过 **Settings → Secrets and variables → Actions** 配置。

| 名称 | 类型 | 作用 |
|---|---|---|
| `APIFY_TOKEN` | Secret | 启用 Apify 抓取 X 趋势话题 |
| `APIFY_X_ACTOR_ID` | Variable | 可选，Apify Actor ID，默认 `maged120/twitter-trends` |
| `APIFY_X_COUNTRY` | Variable | 可选，默认 Actor 的国家 slug（如 `united-states`），留空为全球 |
| `APIFY_X_INPUT_JSON` | Variable | 可选，自定义 Actor 的 JSON 输入覆盖（对象） |
| `STOCKTWITS_ACCESS_TOKEN` | Secret | 启用 StockTwits 热门标的 |
| `YOUTUBE_API_KEY` | Secret | 使用 YouTube Data API 抓取 mostPopular；不配置则该源跳过 |
| `YOUTUBE_REGION` | Variable | YouTube 地区代码，默认 `US` |
| `TELEGRAM_CHANNELS` | Variable | Telegram 公开频道列表，逗号分隔，默认 `zaihuapd`（最多 5 个） |
| `GITHUB_TOKEN` | 自动提供 | GitHub Search API 回退与配额提升，无需手动配置 |

可选工具（工作流会尝试安装，失败不影响页面构建）：

```bash
# Digg 热榜
npx -y @mvanhorn/printing-press-library install digg --cli-only
```

### 密钥获取方式

- **Lobsters（免密钥）**：直接读取 <https://lobste.rs/hottest.json>，无需配置。
- **X（Apify，可选）**：在 [Apify Console](https://console.apify.com/) 注册并登录，打开 Settings → API & integrations 复制个人 API Token，填入 `APIFY_TOKEN`（本地 `.env` 或 GitHub Secret）。默认使用 Actor `maged120/twitter-trends`（Apify Store：<https://apify.com/maged120/twitter-trends>），输入 `{"limit": 25}`（可选 `country`，留空为全球），输出字段为 `position / trend / tweets / ...`。该 Actor 按结果计费，使用前请确认 Apify 套餐价格；不配置 token 时该源跳过。若要换 Actor，用 `APIFY_X_ACTOR_ID=owner/actor-name`（或 `owner~actor-name`）；默认 Actor 可用 `APIFY_X_COUNTRY` 指定国家 slug；自定义 Actor 可用 `APIFY_X_INPUT_JSON` 覆盖默认输入 JSON。
- **YouTube**：在 [Google Cloud Console](https://console.cloud.google.com/) 创建项目，启用 **YouTube Data API v3**，然后在 “Credentials → API key” 创建 Key，填入 `YOUTUBE_API_KEY`。`mostPopular` 每次只消耗 1 个配额单位，免费额度足够每 3 小时更新一次；`YOUTUBE_REGION` 默认 `US`。
- **StockTwits**：在 StockTwits 开发者平台创建应用并获取 OAuth Access Token，填入 `STOCKTWITS_ACCESS_TOKEN`；不配置则跳过该源。
- **GitHub Search API**：工作流自动使用 `GITHUB_TOKEN`，不需要配置。

## 目录结构

```
collect.py          # 抓取编排、跨源排序/聚类、数据组装
snapshots.py        # 快照生成、索引、14 天清理、history 目录镜像
sources.py          # 各信息源抓取器与解析器
template.html       # 静态页面模板（内联 CSS/JS）
.github/workflows/  # Pages 构建与部署工作流（含 snapshots 分支持久化）
site/               # 运行后生成（已 gitignore）
  ├─ index.html     # 自包含页面，数据内嵌
  ├─ data.json      # 原始聚合数据
  ├─ history/       # 滚动快照窗口（index.json + 每次快照）
  └─ .nojekyll
```

## 自定义

- **新增信息源**：在 `sources.py` 中实现 `fetch_xxx()`，返回 `make_item(...)` 列表，然后注册到 `FETCHERS`。
- **修改页面**：编辑 `template.html`；`__HOTPAGE_DATA__` 是数据注入点。
- **调整每源条数/重试**：各 `fetch_xxx()` 里的 `limit`、`timeout`、`attempts` 参数。
- **调整跨源聚类**：`collect.py` 的 `_title_tokens` 与 `_token_similarity`；默认会把标题词重合度高的条目归为同一热点。
- **调整快照保留期**：`--retention-days`（默认 14 天）；工作流里的参数在 `.github/workflows/pages.yml` 的 Build static site 步骤。

## 许可

本项目的抓取思路与部分解析方式参考 last30days-skill（MIT License）。页面与脚本可自行修改、部署。
