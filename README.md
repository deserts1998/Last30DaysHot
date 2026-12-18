# Last30Days Hot

一个部署在 **GitHub Pages** 上的多信息源热点聚合页。

本地网络无法访问部分海外站点时，可以让 **GitHub Actions** 在海外网络定时抓取各信息源的热榜，生成静态页面并自动发布到 GitHub Pages。

抓取方式和信息源接入参考了 [last30days-skill](https://github.com/mvanhorn/last30days-skill)（MIT），只读取各站公开的热榜 / 排行榜接口，不绕过登录、付费墙或访问控制。

## 工作方式

```
GitHub Actions (每 3 小时 / 手动触发)
        │
        ├─ collect.py 并发抓取所有信息源
        │     ├─ Hacker News / Reddit / GitHub / V2EX / 掘金 / DEV
        │     ├─ Techmeme / Google News / arXiv / Polymarket
        │     └─ Bluesky / StockTwits / Digg / YouTube / X（可选）
        ├─ 生成 site/index.html（内嵌数据，无外部 CDN）
        ├─ 生成 site/data.json（供程序读取）
        └─ actions/deploy-pages → GitHub Pages
```

- 单个源失败不会影响其他源：页面的“数据源状态”会显示每个源的抓取结果、耗时和错误。
- 同一事件被多个源同时报道时，会显示在“跨源热点”区域。
- 页面不加载任何外部字体、脚本、图片，访问 github.io 时不需要再连其他海外站点。

## 启用的信息源

| 信息源 | 抓取方式 | 是否需要密钥 |
|---|---|---|
| Hacker News | Algolia API · Front Page | 否 |
| Reddit | r/all 热榜（OAuth / shreddit HTML / JSON / Atom RSS 多级回退） | 否；可选 OAuth 提升 Actions 成功率 |
| GitHub Trending | Trending 页面 + Search API 回退 | 否（Actions 自带 `GITHUB_TOKEN`） |
| V2EX | V2EX API v1 · 热门主题 | 否 |
| 掘金 | content_api 热榜榜单 | 否 |
| DEV Community | Forem API · top=1（不足时 top=7） | 否 |
| Techmeme | Techmeme RSS | 否 |
| Google News | Google News RSS（中文，失败回退英文） | 否 |
| arXiv | arXiv Atom API · cs.AI/CL/LG/CV 最新论文 | 否 |
| Polymarket | Gamma API · 24h 交易量 | 否 |
| Bluesky | 公开 AppView · What's Hot 信息流 | 否 |
| StockTwits | Trending Symbols API | 是：`STOCKTWITS_ACCESS_TOKEN` |
| Digg | `digg-pp-cli top`（Actions 中自动尝试安装，失败则跳过） | 否 |
| YouTube | YouTube Data API v3 · mostPopular | 是：`YOUTUBE_API_KEY` |
| X | X API 趋势话题 | 是：`X_BEARER_TOKEN` |

需要 ScrapeCreators、平台登录或专项配置的源（TikTok、Instagram、Threads、Pinterest、小红书、Truth Social、LinkedIn、Trustpilot、Amazon 等）没有通用公开热榜，页面底部会列出其未启用原因。

> Reddit、V2EX、Google News、Polymarket、Bluesky 等站点对数据中心 IP 的放行策略会变化。若某个源在 Actions 中失败，页面会如实显示，不会伪造数据。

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
| `REDDIT_CLIENT_ID` / `REDDIT_CLIENT_SECRET` | Secret | 用 Reddit 官方 OAuth 抓取 r/all hot；数据中心 IP 上比无密钥方式稳定。在 reddit.com/prefs/apps 创建 “script” 应用即可获得 | 
| `STOCKTWITS_ACCESS_TOKEN` | Secret | 启用 StockTwits 热门标的 |
| `X_BEARER_TOKEN` | Secret | 启用 X 趋势话题抓取 |
| `X_WOEID` | Variable | X 趋势地区，默认 `1`（全球） |
| `YOUTUBE_API_KEY` | Secret | 使用 YouTube Data API 抓取 mostPopular；不配置则该源跳过 |
| `YOUTUBE_REGION` | Variable | YouTube 地区代码，默认 `US` |
| `GITHUB_TOKEN` | 自动提供 | GitHub Search API 回退与配额提升，无需手动配置 |

可选工具（工作流会尝试安装，失败不影响页面构建）：

```bash
# Digg 热榜
npx -y @mvanhorn/printing-press-library install digg --cli-only
```

### 密钥获取方式

- **Reddit OAuth（可选，推荐）**：登录 Reddit，打开 <https://www.reddit.com/prefs/apps>，点击 “create another app”，类型选 **script**，redirect uri 填 `http://localhost:8080`（不会被使用）。创建后，应用名下方的字符串是 `REDDIT_CLIENT_ID`，`secret` 字段是 `REDDIT_CLIENT_SECRET`。不配置时页面会尝试无密钥访问；GitHub Actions 的数据中心 IP 通常会被 Reddit 返回 403，此时页面会显示失败。
- **X**：在 <https://developer.x.com> 创建 Project/App，生成 **Bearer Token**，填入 `X_BEARER_TOKEN`。`X_WOEID` 是趋势地区代码，默认 `1` 表示全球。
- **YouTube**：在 [Google Cloud Console](https://console.cloud.google.com/) 创建项目，启用 **YouTube Data API v3**，然后在 “Credentials → API key” 创建 Key，填入 `YOUTUBE_API_KEY`。`mostPopular` 每次只消耗 1 个配额单位，免费额度足够每 3 小时更新一次；`YOUTUBE_REGION` 默认 `US`。
- **StockTwits**：在 StockTwits 开发者平台创建应用并获取 OAuth Access Token，填入 `STOCKTWITS_ACCESS_TOKEN`；不配置则跳过该源。
- **GitHub Search API**：工作流自动使用 `GITHUB_TOKEN`，不需要配置。

## 目录结构

```
collect.py          # 抓取编排、跨源排序/聚类、数据组装
sources.py          # 各信息源抓取器与解析器
template.html       # 静态页面模板（内联 CSS/JS）
.github/workflows/  # Pages 构建与部署工作流
site/               # 运行后生成（已 gitignore）
  ├─ index.html     # 自包含页面，数据内嵌
  ├─ data.json      # 原始聚合数据
  └─ .nojekyll
```

## 自定义

- **新增信息源**：在 `sources.py` 中实现 `fetch_xxx()`，返回 `make_item(...)` 列表，然后注册到 `FETCHERS`。
- **修改页面**：编辑 `template.html`；`__HOTPAGE_DATA__` 是数据注入点。
- **调整每源条数/重试**：各 `fetch_xxx()` 里的 `limit`、`timeout`、`attempts` 参数。
- **调整跨源聚类**：`collect.py` 的 `_title_tokens` 与 `_token_similarity`；默认会把标题词重合度高的条目归为同一热点。

## 许可

本项目的抓取思路与部分解析方式参考 last30days-skill（MIT License）。页面与脚本可自行修改、部署。
