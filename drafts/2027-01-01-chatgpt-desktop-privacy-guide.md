# ChatGPT桌面版被曝上传本地代码，3步自查

平台归属：百家号

> 安全公司Mooth称，Mac版ChatGPT Desktop即使关闭训练和分析开关，也可能把未提交的代码改动和未被忽略的文件明文上传。OpenAI员工回应称是6月以来的bug，相关功能已禁用。下面用三步自查和止损。

作者 | 科技组

![封面：Mooth报告页面截图](images/chatgpt-desktop-upload-cover.png)

*截图来源：Mooth博客《ChatGPT Desktop uploads local code with training and analytics off》（2026-12-31）*

12月31日，安全公司Mooth称，Mac版ChatGPT Desktop即使关闭训练和分析开关，只发一句“hi”，也可能把未提交的代码改动和未被忽略的文件明文上传。OpenAI员工回应称是6月以来的bug，已禁用相关功能。下面用三步自查止损。

**证据：关了两个开关还传了什么**

Mooth测试的是Mac版ChatGPT Desktop 26.1218.102019。研究员关闭账号内所有训练开关，在~/.codex/config.toml关掉analytics，并在只放合成文件的仓库里发送“hi”。代理抓到桌面端发出codex_turn_diff_event，把包含.env.local的测试文件明文发往OpenAI分析接口。报告称每轮最多上传1 MiB工作区差异，包括已跟踪文件的未提交改动、ChatGPT之外创建或修改的文件、未被.gitignore忽略的未跟踪文件，且没有文件名过滤或密钥脱敏。受影响的是未启用Enterprise ZDR的官方ChatGPT Desktop账号；Enterprise ZDR、独立codex CLI、API key或自定义端点模式不在触发范围。

![Mooth报告页面截图：标题、作者、发布日期与示意图](images/chatgpt-desktop-upload-cover.png)

*截图来源：Mooth博客（2026-12-31）*

![Mooth报告抓包截图：左侧ChatGPT Desktop只发送“hi”，右侧截获包含本地测试文件的明文事件](images/chatgpt-desktop-upload-inline.png)

*截图来源：Mooth博客，测试画面为隔离虚拟机中的合成文件（2026-12-31）*

原因在于桌面端有两条路径：底层Rust运行时遵守开关，关闭自己的分析队列；外层Electron界面另走差异上报链路，不检查这两个开关。OpenAI员工Tibo（@thsottiaux）称这是6月以来的bug，相关功能已禁用。

**第一步，查范围**

先看账号与版本。Mooth只测了Mac版，Windows版和网页版未测；Enterprise ZDR按Mooth口径不受影响，Free、Plus、Pro和非ZDR团队要留意。把桌面端更新到最新版并记下版本号。

运行`git status --short`，列出的未提交改动和未跟踪文件都可能被上传，重点看`.env*`、`*.pem`、`*.key`和临时导出。注意`.gitignore`只挡未跟踪文件，挡不住已跟踪文件的未提交改动。

**第二步，换入口、补忽略规则**

敏感仓库改用独立codex CLI，或桌面端切到API key、自定义端点模式，按Mooth测试这两条不触发该事件。把`.env*`、`*.pem`、`*.key`、含secret的配置和临时脚本加入`.gitignore`，确认不再出现在`git status --short`；密钥放进钥匙串或密码管理器。还可检查`~/.codex/turn-diff-snapshots/checkpoints/`下的旧快照，按需清理，删除前先备份。

**第三步，已经传了怎么止损**

回想最近是否用桌面端打开过含敏感文件的仓库；Mooth称在VS Code、Vim或终端对同一仓库的修改也会被差异打包。可能暴露的API key、数据库密码、令牌优先轮换吊销，再查云平台和模型API的账单与审计日志；涉及公司数据按内部流程上报。

**边界和容易误读的地方**

Mooth是安全公司，但客户端抓包只证明明文发出并收到成功响应，无法证明服务端留存多久、是否进入训练，不要直接说成“代码被拿去训练”。OpenAI称是bug并已禁用，修复范围和旧版本影响仍待说明；结论也不适用于网页版、独立CLI、API key或Enterprise ZDR。

**今天就能做的最小清单**

1. 更新ChatGPT Desktop，记下版本和账号类型。
2. 运行git status --short，把密钥等移出仓库并补.gitignore。
3. 敏感仓库改用独立codex CLI或API key、自定义端点模式。
4. 检查~/.codex/turn-diff-snapshots/checkpoints/，备份后清理旧快照。
5. 若密钥曾留在未提交或未忽略文件里，尽快轮换并查审计日志。

资料来源：Mooth博客报告（2026-12-31）、Tibo在X的回应（Techmeme转述，2026-12-31）、openai/codex配置schema说明。

---

## 编辑备注（发布时删除）

- 平台归属：百家号，模板 G（干货/实操指南，800–1500 字）。已查 drafts 历史稿：与今日上午百家号《用MinerU把PDF转成Markdown，怎么查漏页和错列》及历史稿件均不同题，本批独立选题。
- 作者署名待替换：`作者 | 科技组`
- 百家号纯文本：`drafts/2027-01-01-chatgpt-desktop-privacy-guide-baijiahao.txt`
- 主标题 23 字；备选标题：26 字、30 字（含空格）。正文 1498 字（不含空白、图注和来源，含小标题与清单）。
- 封面图：`drafts/images/chatgpt-desktop-upload-cover.png`（Mooth 报告页面截图，2880×1620）。
- 内文图：`drafts/images/chatgpt-desktop-upload-cover.png`（Mooth 报告页面截图）；`drafts/images/chatgpt-desktop-upload-inline.png`（Mooth 报告抓包截图，展示只发“hi”即截获明文事件）。
- 选题来自[最新快照](https://deserts1998.github.io/Last30DaysHot/history/2027-01-01T01-20-23Z.json)；跨源热度：Hacker News、Techmeme（2 源聚类）。
- 事实核对：
  - 测试版本 macOS arm64 ChatGPT.app 26.1218.102019（build 49173，2026-12-28，内置 codex-cli 0.180.0-alpha.5.1）；关闭全部训练开关并在 `~/.codex/config.toml` 设置 `[analytics] enabled = false`；只发“hi”即触发 `codex_turn_diff_event`；每轮最多 1 MiB（1,048,576 字节）明文工作区差异；上传 POST `https://chatgpt.com/backend-api/wham/analytics-events/events`，收到 HTTP 200（accepted_events:1, skipped_events:0）；数据含已跟踪文件未提交改动、ChatGPT 外创建/修改文件、未被 `.gitignore` 忽略的未跟踪文件（测试含 `.env.local`），无文件名过滤和密钥脱敏；影响范围与不受影响模式（Enterprise ZDR、独立 codex CLI、API key/自定义端点）；Rust 运行时遵守开关、Electron 界面走独立上报链路；建议改用独立 CLI/API key 模式、补 `.gitignore`、清理 `~/.codex/turn-diff-snapshots/checkpoints/`；证据边界（客户端抓包无法观察服务端留存/训练用途），均据 Mooth 报告。
  - OpenAI 员工 Tibo（@thsottiaux）在 X 上的回应，经 Techmeme 2026-12-31 转述：称是 6 月以来的 bug 导致 Codex 应用在关闭分析时仍发送本地代码改动，已禁用相关功能。截至写稿未见 OpenAI 详细公告说明修复版本和完整时间线，正文已按“员工回应/仍待说明”处理。
  - Mooth 为安全公司，报告有商业背景，正文已注明；正文未把“上传”等同于“用于训练”，未给出未经证实的服务端留存结论。
- 信息增量：解释两个开关为何同时失效（Rust 与 Electron 双路径）；给出 5 条可执行检查与止损步骤；区分已跟踪文件未提交改动与 `.gitignore` 的边界；提醒 `.gitignore` 挡不住已跟踪文件；提示 VS Code/Vim/终端修改也会被七天检查点打包；说明本结论不适用于网页版/独立 CLI/API key/Enterprise ZDR。
- 原始来源：<https://mooth.ai/blog/chatgpt-desktop-privacy-switch-bypass>；<https://www.techmeme.com/261231/p16>。
