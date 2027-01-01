# Grok 5发布：跑分第四，部分任务成本不到对手一半 / Grok 5是什么？能力、价格与竞品对比解析

平台归属：同源两稿（头条号 + 百家号）

> 同一事件的两套加工：头条号写“快讯+判断”（追 24–72 小时推荐爆发），百家号写“原理解析+竞品对比”（吃搜索长尾）。两稿标题、开头、结构、正文分别重写，不互相复制；企鹅号不参与。

作者 | 科技组

## 头条号版

![封面：Grok 5 官方主视觉](images/grok5-card.png)

*图片来源：SpaceX Super Intelligence 官网*

马斯克旗下 SpaceX Super Intelligence 在 2026 年最后一天放出 Grok 5 测试版。它没有拿下榜首：Artificial Analysis 智能指数排第四，落后 Claude Opus 5.6、Fable 5.2 和 GPT-6.3 Astra，略高于 Gemini 4 Neon；但价格和工程场景是它的两张牌。

**跑分第四，工程是长板**

官方介绍，Grok 5 是一个 1.8 万亿参数的循环 Transformer 模型，用 100 万亿 Token 训练，在新 C++ 栈上跑了 22 万块 NVIDIA GPU、训练 11 天。官方给出的测试里，它在 SpaceX GNC 工程评测拿到 94.8%（Grok 4.7 为 33.1%），TeslaBench 85.3%，超过 Claude Opus 5.6 的 82.7% 和 GPT-6.3 Astra 的 82.0%；CodeBench 4.1 为 67.5%，与 GPT-6.3 的 67.7% 接近。但在 HLE-Diamond 上只有 60.2%，落后 Opus 5.6 的 75.9% 和 GPT-6.3 的 73.9%。

![Grok 5 官网页面截图](images/grok5-page.png)

*截图来源：SpaceX Super Intelligence 官网（2027-01-01 访问）*

**价格是杀手锏**

Grok 5 标准 API 定价为每百万输入 Token 2 美元、输出 6 美元、缓存 0.2 美元；测试期五折，并提供更高用量上限；1M 长上下文会在测试期后以 3 倍标准价提供。官方称，在 CodeBench 4.1 上每任务成本 4.27 美元，而 Opus 5.6 为 15.62 美元；AA Briefcase 上 7.93 美元，GPT-6.3 Astra 为 17.58 美元、Opus 5.6 为 22.29 美元；OfficeQA Pro V2 上 3.13 美元，Gemini 4 Neon 约 5 美元、Fable 5.2 约 8 美元。以上是厂商口径，和第三方评测会有差异。

**谁该关注**

Grok 5 目前是测试版，面向 Ultra 订阅用户和受邀测试者，企业客户需联系销售；官方称在 Grok Bot 里每轮速度快 25%-40%，首条回复快约 60%。如果你是做工程、代码代理、长上下文任务的团队，它值得申请测试；但综合推理和知识问答仍要看 Opus 5.6、GPT-6.3 Astra，且测试期五折结束后性价比会收窄。

**结论**

Grok 5 不是“最强模型”，而是把工程/代码能力和低价打成组合拳的挑战者。对成本敏感的开发者，它可能比榜首模型更实用；对普通用户，等正式版价格、模型卡和独立评测出来再判断也不迟。

## 百家号版

![Grok 5 官网页面截图](images/grok5-page.png)

*封面/内文图：SpaceX Super Intelligence 官网页面截图*

Grok 5 是什么？简单说，它是 SpaceX Super Intelligence（SpaceXSI）在 2026 年 12 月 31 日推出的新一代前沿模型测试版，主打编程、工程和知识工作。它把工程基准、API 价格和超长上下文一起摆上了桌。

**一、能力：工程和代码是长板，综合排第四**

先看第三方排名：Artificial Analysis 的智能指数里，Grok 5 排第四，落后 Claude Opus 5.6、Fable 5.2 和 GPT-6.3 Astra，略高于 Gemini 4 Neon。官方给出的内部/合作基准则更强调工程：SpaceX GNC 评测 94.8%（Grok 4.7 为 33.1%），TeslaBench 85.3%，高于 Opus 5.6 的 82.7% 和 GPT-6.3 Astra 的 82.0%；CodeBench 4.1 为 67.5%，与 GPT-6.3 的 67.7% 基本持平，高于 Opus 5.6 的 63.9%。短板在高难推理：HLE-Diamond 为 60.2%，低于 Opus 5.6 的 75.9% 与 GPT-6.3 的 73.9%；Terminal-Bench 4.1 为 67.7%，也低于 Opus 5.6 的 73.7%。

技术规格上，官方称 Grok 5 是 1.8 万亿参数的循环 Transformer，训练数据 100 万亿 Token，用新的 C++ 栈在 22 万块 NVIDIA GPU 上训练 11 天，长上下文最高支持 1M。

**二、价格：比榜首模型便宜不少**

Grok 5 标准 API 定价为每百万输入 Token 2 美元、输出 6 美元、缓存 0.2 美元；测试期五折，用量上限也更高；1M 长上下文将在测试期后以 3 倍标准价提供。官方给出的每任务成本对比是：CodeBench 4.1 上 Grok 5 为 4.27 美元，Opus 5.6 为 15.62 美元；AA Briefcase 上 Grok 5 为 7.93 美元，GPT-6.3 Astra 为 17.58 美元，Opus 5.6 为 22.29 美元；Databricks OfficeQA Pro V2 上 Grok 5 为 3.13 美元，Gemini 4 Neon 约 5 美元，Fable 5.2 约 8 美元。这些是厂商口径，测试期折扣结束后价格优势会缩小。

![Grok 5 官方主视觉](images/grok5-card.png)

*图片：SpaceX Super Intelligence 官方主视觉*

**三、竞品对比：怎么选**

- 追求工程、代码代理、长上下文与成本：Grok 5 值得申请测试；官方称 Grok Bot 每轮快 25%-40%、首条回复快约 60%。
- 追求高难推理和知识问答：Claude Opus 5.6 在 HLE-Diamond、Terminal-Bench、法律等维度仍领先；GPT-6.3 Astra 综合指数 61、Terminal-Bench-Science 82.9% 也有优势。
- 追求低成本文档问答：Grok 5 的 OfficeQA 成本 3.13 美元低于 Gemini 4 Neon 约 5 美元；但 Gemini 综合指数 59，生态与工具链要另行评估。
- 想要完全开箱即用：Grok 5 仍是 Beta，先面向 Ultra 订阅用户和受邀测试者，企业需联系销售；普通用户还要等正式版。

**四、边界与风险**

第一，官方基准和成本数据由厂商提供，和第三方排名有差异；第二，Beta 价格五折不是长期价，1M 上下文还要额外加价；第三，安全评估虽有外部机构参与部分高风险领域，但模型卡尚未发布；第四，日常聊天、写作、知识问答是否值得迁移，需要用自己的任务做 A/B 测试，不要只看跑分。

**结论**

Grok 5 不是综合能力第一，但用“工程/代码长板 + 较低 API 价格 + 1M 上下文”切出了一个清晰位置。对工程团队和成本敏感的开发者，它值得进入测试名单；对主要做高难推理和通用知识问答的用户，Claude Opus 5.6、GPT-6.3 Astra 仍是更稳的基准。等 Beta 结束、正式价格和模型卡公布后，再做长期选型。

资料来源：SpaceX Super Intelligence 官网、Artificial Analysis、9to5Mac、Techmeme 等。

---

## 编辑备注（发布时删除）

- 平台归属：同源两稿（头条号 + 百家号），企鹅号不参与
  - 头条号：`drafts/2027-01-01-grok-5-toutiao.txt`（推流：快讯+判断，标题冲点击率、短段落、结论明确）
  - 百家号：`drafts/2027-01-01-grok-5-baijiahao.txt`（搜索流：是什么/能力/价格/竞品对比/适用人群，关键词前置）
- 作者署名待替换：`作者 | 科技组`
- 图片：`drafts/images/grok5-card.png`（官方主视觉）；`drafts/images/grok5-page.png`（官网页面截图，含 CodeBench 图表）
- 事实核对：
  - 发布日期 2026-12-31、Beta、1.8 万亿参数循环 Transformer、100 万亿 Token、C++ 栈、22 万块 NVIDIA GPU 训练 11 天、TeslaBench/CodeBench/HLE 等基准、API 价格 2/6/0.2 美元、测试期五折、1M 上下文 3 倍价、Grok Bot 速度提升，据 SpaceX Super Intelligence 官网《Introducing Grok 5》。
  - Artificial Analysis 智能指数排名第四（落后 Claude Opus 5.6、Fable 5.2、GPT-6.3 Astra，略高于 Gemini 4 Neon）及综合分数（Grok 5 60、Opus 5.6 65、GPT-6.3 Astra 61、Gemini 4 Neon 59）据官网引用与 Techmeme/Artificial Analysis 文章摘要。
  - 每任务成本对比为厂商官网口径，正文已明确提示与第三方评测存在差异；Beta 折扣结束及正式版价格待官方后续公布。
