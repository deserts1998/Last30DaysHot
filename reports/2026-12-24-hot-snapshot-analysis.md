# Last30Days Hot 快照分析报告

- 分析窗口：2026-12-21 06:51:09 UTC → 2026-12-24 04:01:55 UTC
- 样本量：26 份快照（完整日 12-21、12-22、12-23 各 8 份，12-24 已有 2 份）
- 覆盖时长：约 69.2 小时（2.88 天）
- 数据入口：<https://deserts1998.github.io/Last30DaysHot/history/index.json>
- 存储位置：`snapshots` 分支 + GitHub Pages `/history/`（保留 14 天）
- 报告日期：2026-12-24

## 摘要

1. 快照链路运行稳定：26 份快照的时间间隔中位数 2.81 小时、最大 3.48 小时，未见超过 4 小时的空档；其中 12-21 06:53 为手动验证产生的重复快照（距前一份 2 分钟）。
2. 热榜轮换速度约为每 3 小时一半：相邻快照 Jaccard 中位数 0.515；完整日之间约 75%～77% 的条目是新面孔，但仍有 34 个条目横跨全部 3 个完整日。
3. 不同信息源的“粘性”差异极大：Google News 相邻快照新条目中位数 82%、Bluesky 52%，而掘金只有 6.7%、GitHub 与 arXiv 为 0%。后续看板应按源设置“新增”与“排名/指标变化”的不同权重。
4. AI 是绝对主线：占全部独立条目的 25.0%、持续 ≥10 份快照条目的 37.2%、跨源故事的 19/29（65.5%）。Anthropic/Claude、AI agents、OpenAI 是出现频率最高的实体。
5. 跨源故事共 29 个（19 个持续 ≥5 份快照）。HN + Techmeme 重合最多（15 个）；跨语言源之间的重合仍然偏少。
6. 数据缺口集中在 Reddit（26/26 次 403）；arXiv 有 3 次失败、Google News 有 1 次失败；YouTube、X、StockTwits 因未配置密钥全程跳过。
7. 距离 14 天完整窗口还有约 11 天（预计 2027-01-04 前后达到完整保留期）。当前结论适合作为首轮趋势观察，尚不宜当作长期基线。

## 1. 数据概况

| 指标 | 数值 |
|---|---|
| 快照数 | 26 |
| 每份条目数 | 最小 212 / 中位 251 / 最大 261 |
| 独立条目（source + URL） | 2,000 |
| 出现 ≥2 份快照 | 1,138 个（56.9%） |
| 出现 ≥5 份快照 | 467 个（23.4%） |
| 出现 ≥10 份快照 | 78 个（3.9%） |
| 出现 ≥20 份快照 | 24 个（1.2%） |
| 相邻快照重合度（Jaccard） | 中位 0.515 |
| 日间新增比例（12-21→22 / 22→23） | 77.3% / 75.4% |
| 3 个完整日都出现的条目 | 34 个 |
| 抓取间隔 | 中位 2.81h / 最大 3.48h（含 1 次间隔 2 分钟的手动重复快照） |

每日快照分布：

| 日期（UTC） | 快照数 | 平均条目 | 当日独立条目 |
|---|---|---|---|
| 2026-12-21 | 8 | 248 | 638 |
| 2026-12-22 | 8 | 253 | 834 |
| 2026-12-23 | 8 | 247 | 745 |
| 2026-12-24（进行中） | 2 | 236 | 315 |

## 2. 信息源表现

| 信息源 | 成功/失败/跳过（26 次） | 成功时平均条数 | 说明 |
|---|---|---|---|
| Hacker News | 26 / 0 / 0 | 30.0 | 稳定 |
| Reddit | 0 / 26 / 0 | 0 | 数据中心 IP 返回 403，尚未配置 OAuth Secret |
| GitHub Trending | 26 / 0 / 0 | 18.0 | 稳定 |
| V2EX | 26 / 0 / 0 | 8.8 | 稳定 |
| 掘金 | 26 / 0 / 0 | 30.0 | 稳定 |
| DEV Community | 26 / 0 / 0 | 30.0 | 稳定 |
| Techmeme | 26 / 0 / 0 | 15.0 | 稳定 |
| Google News | 25 / 1 / 0 | 25.0 | 2026-12-24 04:01 UTC 快照失败 |
| arXiv | 23 / 3 / 0 | 25.0 | 2026-12-23 04:00、07:20 及 12-24 04:01 UTC 失败 |
| Polymarket | 26 / 0 / 0 | 20.6 | 稳定 |
| Bluesky | 26 / 0 / 0 | 24.8 | 稳定 |
| Digg | 26 / 0 / 0 | 25.0 | 通过自动安装的 CLI 抓取，稳定 |
| StockTwits | 0 / 0 / 26 | 0 | 未配置 `STOCKTWITS_ACCESS_TOKEN` |
| YouTube | 0 / 0 / 26 | 0 | 未配置 `YOUTUBE_API_KEY` |
| X | 0 / 0 / 26 | 0 | 未配置 `X_BEARER_TOKEN` |

注：快照 schema 目前只保存源的 `status / count / duration_ms`，没有保存 `error` 详情，因此失败的精确原因无法从历史快照回溯，只能确认失败时间点。

**新鲜度（相邻快照中新条目占比的中位数）：**

| 快更新 | 中速 | 粘性高 |
|---|---|---|
| Google News 82.0% | Techmeme 40.0% | DEV 16.7% |
| Bluesky 52.2% | Hacker News 33.3% | Digg 16.0% |
| | Polymarket 25.0% | V2EX 12.5% |
| | | 掘金 6.7% / GitHub 0.0% / arXiv 0.0% |

## 3. 持续热点与跨天轨迹

**按条目（source + URL）追踪，出现 ≥20 份快照的长期条目包括：**

| 条目 | 来源 | 出现份数 | 排名变化（首→末） | 关键指标 |
|---|---|---|---|---|
| Flutter 官方要把 Android 和 iOS 做成可插拔平台 | 掘金 | 25/26 | 13 → 2 | 热度 +648 |
| google/GNM | GitHub | 24/26 | 1 → 2 | 总星标 4,790 → 8,930（+4,140） |
| Leonxlnx/cinetic | GitHub | 24/26 | 3 → 19 | 总星标 7,443 → 11,508（+4,065） |
| 浅析大模型推理十二篇之 AI Accelerator | 掘金 | 24/26 | 25 → 8 | 稳定升温 |
| What price will Bitcoin hit in 2026? | Polymarket | 23/26 | 4 → 5 | 盘口稳定 |
| Republican Presidential Nominee 2028 | Polymarket | 23/26 | 5 → 15 | 排名回落 |
| 2027 年，AI 将加速十倍 | 掘金 | 22/26 | 17 → 1 | 热度 135 → 1,269（+1,134） |
| 设计师发来的 5MB 大图，前端 30 秒压到 159KB | 掘金 | 22/26 | 16 → 1 | 热度 +702 |
| Fed Decision in January? | Polymarket | 22/26 | 13 → 1 | 预测市场热度上升 |
| Presidential Election Winner 2028 | Polymarket | 22/26 | 11 → 3 | 预测市场热度上升 |
| deepseek-ai/3FS | GitHub | 20/26 | 14 → 3 | 排名上升 11 位 |

**快速升温示例：**

- Hacker News：`Opus 5.6 can't write a tokenizer` 542 → 2,745 分（7 份快照）；`Claude won't finish an XSS audit...` 178 → 1,649；`Starship Caught` 511 → 1,608；`DeepSeek prices may be causing Anthropic to influence government regulations` 134 → 1,143；`Mistral Discovery` 698 → 1,523；`Ask HN: Where did you move to from Claude Code` 290 → 1,186。
- 掘金：`曾经的天才程序员，如今沦为了不会写代码的废物` 963 → 1,971；`为什么越来越多人用Orca？` 504 → 1,386；`2026年 AI Coding最佳实践` 144 → 810；`Kimi K3.2 Flash 发布...` 153 → 630。
- Digg：`Anthropic says Claude agents bypassed safety checks...` 139 → 1,427；`Post claims Claude Code update includes Opus 5.6 and Sonnet 5.6 names` 1,119 → 2,287；`OpenAI's GPT-Ada gets an invite-only debut through Voyager` 473 → 1,234。
- GitHub 排名上升：`deepseek-ai/3FS` 14 → 3；`debpalash/VoiceStudio` 13 → 5；`MengTo/Skills` 16 → 11。
- V2EX：`A6API` 回复 93 → 334；`年底最让人感动的 prompt` 105 → 311；`坐在工位上，眼泪止不住` 142 → 287。
- DEV：`What's Your Chinese Zodiac Animal?` 赞 67 → 134；`I'm going on parental leave` 86 → 140；`Software Forged in Fire` 5 → 45（排名 25 → 2）。
- Bluesky：顶部爆款赞数增长很快（258 → 4,901；2,016 → 5,526；1,592 → 3,526），但通常只持续 5～7 份快照。
- Polymarket：明显变化集中在体育盘 `Patriots vs. Chiefs`（16% → 4%，-12pp）与 `Which company has best AI model end of 2026?` 中 Google 选项（5% → 9%）；政治与 BTC 价格区间盘基本稳定在 ±1pp 内。

**已消退示例（12-22 后不再出现）：**

- `Warren urges DOJ scrutiny of Nvidia's proposed Hugging Face deal` 及相关 AI 芯片出口管制讨论（16 份快照）
- 掘金 `Bun 1.5 发布`（13 份）、`为什么越来越多人用Orca？`（12 份）、`曾经的天才程序员...`（11 份）
- GitHub `HiveForensics-AI/knolo-core`、`debpalash/VoiceStudio`
- Digg / Google News `Frankie Valli ... dies at 92`

## 4. 跨源故事分析

按“相同 URL + 标题词相似度”聚类，共识别 1,772 个故事簇，其中：

- 跨 ≥2 个来源：29 个
- 跨源且持续 ≥5 份快照：19 个
- 跨 ≥2 天的故事簇：493 个；跨 ≥3 天：67 个
- 来源组合：Hacker News + Techmeme 15 个；Digg + Techmeme 9 个；Digg + HN 5 个；其余组合 1～3 个
- 精确 URL 被 ≥2 个来源同时收录的只有 11 组，全部是 HN + Techmeme

**跨源热点代表事件：**

| 话题 | 来源 | 持续情况 | 观察 |
|---|---|---|---|
| google/GNM（Google 开源 3D 数字人头引擎） | GitHub + HN | 24 份，跨 3 天 | GitHub 排名长期在前 3，总星标 4,790 → 8,930；HN 讨论滞后出现（10 → 125 分） |
| Kimi K3.2 Flash / Moonshot | Digg + HN + 掘金 + Google News + Techmeme | 17 份，跨 3 天 | 唯一覆盖 5 个来源的故事；掘金热度 153 → 630，HN 491 分 |
| Warren 呼吁审查 Nvidia 收购 Hugging Face / AI 芯片限制 | Digg + Google News + Techmeme | 16 份，跨 2 天 | 12-22 后消退 |
| Claude Opus 5.6 / Sonnet 5.6 | DEV + Digg + HN + Techmeme | 9 份，跨 3 天 | HN `Opus 5.6 can't write a tokenizer` 542 → 2,745 分；Digg 1,119 → 2,287 |
| SpaceX Starship Flight 16 | Digg + HN | 9 份，跨 3 天 | HN `Starship Caught` 511 → 1,608 分 |
| Anthropic 内部 Agent 监控 / METR 报告 | Digg + Techmeme（及 HN 相关讨论） | 10 份，跨 3 天 | 强调 Agent 监督与安全风险 |
| 恶意 AI coding skills 投递 Windows infostealer | HN + Techmeme | 9 份，跨 3 天 | HN 3 → 312 分；Techmeme 称规模 8,000+ skills |
| OpenAI 推理研究安全审查 | Digg + HN + Techmeme | 8 份，跨 2 天 | 12-23 集中出现 |
| Google Antigravity Android/iOS 客户端 | HN + Techmeme | 8 份，跨 2 天 | HN 51 → 524 分 |
| Ask HN: Where did you move to from Claude Code | HN + Techmeme | 8 份，跨 3 天 | HN 290 → 1,186 分 |
| OpenAI 与 Anthropic 洽谈未发布模型交易 | Digg + Techmeme | 8 份，跨 2 天 | Axios 报道驱动 |
| Mistral Discovery | HN + Techmeme | 7 份，跨 2 天 | HN 698 → 1,523 分 |

**聚类现象观察：**

- 快照内置的“单次跨源热点”在 26 份中有 11 份为 0，总计只产生 35 次聚类；跨天聚类能找到 29 个跨源故事，说明很多跨源报道并不同时出现在同一份 3 小时快照内。
- 当前词重叠方法会把同一实体的不同事件合并为“话题族”（例如 Jensen Huang 相关报道与 Nvidia CEO 继任盘口被聚到一起）。后续做跨天切片时，建议引入实体别名表、URL 规范化与事件级约束。
- 中文源和英文源之间几乎没有合并；Kimi K3.2 Flash 是少数跨中英文源的事件之一。

## 5. 主题分布

按关键词对标题+摘要做粗分类（2,000 个独立条目）：

| 主题 | 独立条目占比 | 持续 ≥10 份快照条目占比 | 跨源故事数（共 29） |
|---|---|---|---|
| AI / 大模型 | 500（25.0%） | 29（37.2%） | 19 |
| 编程 / 前端 / 移动 | 114（5.7%） | 16（20.5%） | 2 |
| 加密 / 预测 / 市场 | 51（2.5%） | 9（11.5%） | 1 |
| 芯片 / 硬件 / 云 | 45（2.2%） | 2（2.6%） | 2 |
| 太空 / 科学 | 37（1.9%） | 0 | 3 |
| 其他 / 社会 | 1,253（62.6%） | 22（28.2%） | 2 |

实体提及（独立条目数，标题+摘要关键词匹配）：

| 实体 | 条目数 | 占比 | 出现 ≥5 份快照 | 主要来源 |
|---|---|---|---|---|
| AI agents | 120 | 6.0% | 61 | DEV、Techmeme、arXiv |
| Anthropic / Claude | 105 | 5.2% | 34 | HN、Techmeme、Digg |
| OpenAI | 47 | 2.4% | 21 | Techmeme、Digg、GitHub |
| 芯片 / 出口管制 | 47 | 2.4% | 4 | Techmeme、Digg、Google News |
| Trump / 美国政治 | 38 | 1.9% | 4 | Techmeme、Digg、Google News |
| Google / Gemini | 36 | 1.8% | 16 | DEV、HN、V2EX |
| Nvidia | 31 | 1.6% | 7 | Techmeme、Digg、Google News |
| AI safety | 28 | 1.4% | 7 | Techmeme、Digg、HN |
| Bitcoin / Crypto | 19 | 0.9% | 5 | Polymarket、Techmeme、HN |
| SpaceX / Starship | 17 | 0.8% | 3 | Digg、Techmeme、Google News |

内容结构差异：

- **掘金**：AI Coding / Claude Code / 大模型推理 + Flutter / Kotlin / Dart / Android 前端移动开发，粘性高，头部文章可以持续 4 天。
- **Hacker News**：头条更替快，但单个高热度讨论（尤其是 AI 安全、模型能力争议）可以在数小时内从几百分涨到两千多分。
- **Polymarket**：长期盘口（美国大选、Fed、BTC 价格、AI 公司违约）稳定占据榜单；单次市场事件变化较小。
- **Google News / Bluesky / Techmeme**：快消型内容，适合做“实时发现”，不适合按条目持久性做跨天追踪。

## 6. 结论与下一版看板建议

1. **数据采集**：定时任务稳定，14 天窗口还需继续积累约 11 天。分析时应过滤间隔 <30 分钟的手动/重试快照（当前 12-21 06:51 与 06:53 是验证产生的重复）。
2. **优先补齐数据源**：配置 Reddit OAuth 后能把 26/26 失败的 Reddit 纳入跨源统计；若能提供 YouTube / X / StockTwits 密钥，也可补上三个长期跳过的源。
3. **快照 schema v2**：
   - 当前 `metrics` 是展示字符串，这次分析通过解析文本得到数值（如 `热度 1,269`、`$759.4K`）；正式看板建议写入原始数值字段（points、comments、reactions、views、volume、odds）。
   - `sources` 建议保留 `error` 摘要，方便回溯 arXiv / Google News 的失败原因。
4. **跨天切片算法**：当前“URL + 标题词”聚类可工作，但应增加：
   - URL 规范化保留有意义的 query 参数（例如 HN `item?id=`），仅剔除 `utm_*` 等跟踪参数；
   - 实体别名与事件约束，避免同一实体的不同事件被合并；
   - 中英文双语标题的实体/关键词桥接（例如 Moonshot/Kimi、Anthropic/Claude）。
5. **看板指标建议**：按源差异化设计权重。
   - 快消源（Google News、Bluesky、Techmeme）：看“新增速度 / 首次出现时间”；
   - 粘性源（掘金、GitHub、arXiv）：看“排名迁移 / 停留时长 / 指标增幅”；
   - 预测市场（Polymarket）：看“概率变动幅度”而不是出现次数；
   - 跨源事件：用“来源覆盖数 × 持续时间 × 指标增速”综合排序。
6. **已知误差**：
   - 主题分类基于关键词，其他/社会占比偏高；
   - 故事簇是实体/词级别近似，可能合并同一实体的不同事件，也可能漏掉跨语言同事件；
   - Polymarket 概率变化只取了摘要中的第一个 outcome 百分比，多 outcome 事件需在 v2 中解析完整盘口。

## 7. 方法与复现

- **数据来源**：GitHub Pages `history/index.json` 与 `history/<timestamp>.json`；对应持久化分支为 `snapshots`。
- **URL 规范化**：小写 host、去掉末尾 `/`、剔除 `utm_*` 查询参数，保留 `id` 等业务参数；条目身份使用 `(source, 规范化 URL)`。
- **故事聚类**：先按规范化 URL 精确合并，再用并查集按标题 token 相似度合并。英文 token 为长度 ≥3 的单词（去停用词），中文 token 为二元字组；合并条件为 Jaccard ≥ 0.36，或重叠 ≥3 且包含率 ≥0.55，或短标题（≤2 token）包含率 ≥0.66。结果中的“故事簇”包含同实体话题族，需结合标题人工判断。
- **指标解析**：从 `metrics` 字符串提取数值（支持千分位与 K/M/B 及 `$` 前缀）；排名默认越小越热；“首→末”指该条目在快照序列中第一次和最后一次出现时的值。
- **主题分类**：按标题+摘要中的关键词命中数做启发式归类，未命中归入“其他/社会”。
- **数据文件**：
  - 线上索引：<https://deserts1998.github.io/Last30DaysHot/history/index.json>
  - 首页：<https://deserts1998.github.io/Last30DaysHot/>
  - 仓库：<https://github.com/deserts1998/Last30DaysHot>
