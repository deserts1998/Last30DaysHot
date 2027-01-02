# SSH私钥别放笔记本，短期证书和硬件密钥怎么选

> 12月30日后量子密码声明把P-256、Ed25519列入加速淘汰清单。开发者Gavin Carothers检查发现自己的SSH密钥全是这类算法，于是把长期私钥移出笔记本，改用硬件芯片签名和12小时短期证书。

作者 | 科技组

![封面：Gavin Carothers博客《Keeping SSH keys off my laptop》页面截图](images/ssh-keys-off-laptop-cover.png)

*截图来源：Gavin Carothers博客（2026-12-31）*

12月30日，美国NSA、CISA、NIST等机构发布后量子密码后续声明，将P-256、Ed25519等列入加速淘汰范围。开发者Gavin Carothers检查发现自己的SSH密钥全是这类算法，于是把长期私钥移出笔记本，改用硬件芯片签名加12小时短期证书。适合常用SSH连服务器、担心本机脚本偷密钥的开发者。

**先分清两种做法**

普通SSH密钥是~/.ssh里的文件，任何以你身份运行的脚本都能复制，且长期有效；换电脑或丢电脑还要逐台改authorized_keys。硬件隔离密钥把私钥生成在安全芯片内（如iPhone Secure Enclave、YubiKey），签名在芯片内完成，私钥字节不出芯片。

短期SSH证书让服务器只在authorized_keys放一行CA公钥（cert-authority,principals="用户名" ...），每次用临时密钥换取短有效期证书，作者默认12小时，到期自动失效。OpenSSH原生支持，无需root或企业身份服务器。

![原作者博客截图：普通SSH密钥与短期SSH证书的比喻](images/ssh-keys-off-laptop-cert.png)

*截图来源：Gavin Carothers博客（2026-12-31）*

**第一步，盘点现有密钥和算法**

作者Mac上的SSH密钥和本地签名原语全是P-256、Ed25519或RSA；按他引述的声明，P-256、Ed25519在加速淘汰清单内，P-384、P-521过渡期更长，方向是ML-KEM/ML-DSA。可先运行ls -l ~/.ssh，再用ssh-keygen -l -f ~/.ssh/你的密钥查看类型和指纹。长期放在开发机的私钥优先迁移。

**第二步，服务器只认CA，不再逐台管公钥**

在服务器~/.ssh/authorized_keys加一行：cert-authority,principals="你的用户名" 加CA公钥。只放CA公钥，绝不能放CA私钥。作者示例用的是后量子混合算法，公钥约3600字符，但只需粘贴一次。个人GitHub、GitLab暂不支持用户CA证书，仍靠硬件代理签名；CA证书主要解决自有服务器和内网机器。

**第三步，每天领一张12小时通行证**

做法是：笔记本在内存生成一次性密钥对，请手机或硬件设备签发12小时证书，Face ID批准一次；当天ssh全速执行，到期自动失效。恶意脚本最多拿到一张今晚过期的证书，而非长期根密钥。示例（Pocket Signer，作者环境，发布时TestFlight审核中）：`pocket-signer cert mint --principals "$USER" --type p384 --valid-for 12h --out ~/.ssh/id_pocket_daily --load-agent`。不用它也可选YubiKey、FIDO2或Secure Enclave，并准备两把硬件令牌。

![原作者博客截图：Pocket Signer在iPhone安全隔区中的密钥列表](images/ssh-keys-off-laptop-phone.png)

*截图来源：Gavin Carothers博客（2026-12-31）*

**边界和风险**

作者是Pocket Signer开发者，测试环境为macOS和iPhone Air（iOS 27.2.1）；不同系统或sshd版本支持不同，先在测试机验证。CA私钥必须离线或硬件保管并准备恢复方案，不能留在同一台笔记本；短期证书依赖服务器信任CA和正确时钟，多用户环境用principals限定身份；硬件丢失或换机要有备用钥匙。这套方案主要防私钥被复制和旧算法淘汰，不防服务器被攻破或会话劫持。

**今天就能做的最小清单**

1. 运行ls -l ~/.ssh，用ssh-keygen -l -f查看类型，标出长期私钥。
2. 选一台测试服务器，在authorized_keys加cert-authority行，只放CA公钥。
3. 把CA私钥移到离线/硬件介质，准备备用钥匙或恢复流程。
4. 用硬件签名设备每天签12小时证书，验证登录和过期。
5. GitHub/GitLab继续用硬件公钥或逐次批准，新算法小范围试点。

资料来源：Gavin Carothers博客《Keeping SSH keys off my laptop》（2026-12-31）、NSA/CISA/NIST等2026-12-30后量子密码后续声明（经原文引述）等。

---

## 编辑备注（发布时删除）

- 平台归属：头条号，模板 G（技术干货/实操指南，800–1500 字）。已查 drafts 历史稿：与 2026-12-31 头条号/百家号/企鹅号《NSA点名一批高风险加密算法，AI正在加速淘汰老密码》及 2027-01-01 企鹅号《以太坊研究员再催退出三类隐私协议》不同题（本篇聚焦 SSH 私钥存放与短期证书操作，而非算法清单/加密货币政策）；与今日其他稿件无同题。按 2027-01-01 用户补充规则，技术干货类可分配给头条号。
- 作者署名待替换：`作者 | 科技组`
- 头条号纯文本：`drafts/2027-01-01-ssh-keys-off-laptop-toutiao.txt`
- 微头条：`drafts/2027-01-01-ssh-keys-off-laptop-weitoutiao.txt`（2 条）
- 主标题 23 字；备选标题：22 字、22 字。正文 1487 字（不含空白、图注和来源，含小标题与清单）。
- 封面图：`drafts/images/ssh-keys-off-laptop-cover.png`（Gavin Carothers 博客文章页截图，2880×1620，显示标题/日期/导语）。
- 内文图1：`drafts/images/ssh-keys-off-laptop-cert.png`（博客“访客名单 vs 12 小时访客证”段落截图）。
- 内文图2：`drafts/images/ssh-keys-off-laptop-phone.png`（博客中 Pocket Signer 密钥列表截图，显示 iPhone Secure Enclave 标识与 ssh-mldsa87-p384 等）。
- 选题来自[最新快照](https://deserts1998.github.io/Last30DaysHot/history/2027-01-01T10-30-10Z.json)：Hacker News + Lobsters 跨源聚类「Keeping SSH keys off my laptop」；HN 123 分/36 评论（发布时间 2027-01-01T01:13:03Z），Lobsters 4 分/3 评论（2027-01-01T08:25:07Z）。
- 事实核对：
  - 原文：Gavin Carothers《Keeping SSH keys off my laptop》，2026-12-31，CC BY 4.0；作者称 12 月 30 日晚 NSA、CISA、NIST、ODNI、ONCD 发布后量子密码 follow-up joint statement，将 P-256、Ed25519 等 prime-field 曲线列入加速淘汰（P-384、P-521 过渡期更长），方向 ML-KEM/ML-DSA；正文已注明“经原文引述”，未独立核对机构公告。
  - 作者检查其 MacBook 上所有 SSH key 与本地签名原语为 P-256、Ed25519 或 RSA；硬件安全芯片（iPhone Secure Enclave / YubiKey）私钥字节不出芯片；短期证书在 authorized_keys 放一行 `cert-authority,principals="..." <CA公钥>`，无需 root/企业身份服务器；作者示例公钥约 3600 字符；12 小时证书、Face ID 一次批准、当天 ssh 本地执行；Pocket Signer 开源、文章发布时 TestFlight 在苹果审核中；作者环境 macOS + iPhone Air（iOS 27.2.1）；上述均据原文。
  - 个人 GitHub/GitLab 账号目前仍要求普通 SSH 公钥、不支持用户 CA 证书（GitHub Enterprise 支持 SSH CA），据原文；正文已写明。
  - 文中 `ls -l ~/.ssh`、`ssh-keygen -l -f ~/.ssh/你的密钥` 为常规 OpenSSH 命令，未在作者或本项目环境实测；`pocket-signer cert mint ...` 命令直接引自原文示例，未实际运行；正文已标注来源和作者环境。
  - 风险：作者是 Pocket Signer 开发者，存在自建工具倾向；正文已披露；未验证所有系统/硬件/sshd 版本兼容性，未把方案包装成万能。
- 信息增量：把“后量子算法淘汰”落到普通开发者可执行的 SSH 密钥迁移；用“文件 vs 硬件隔离 vs 短期证书”三层对比讲清安全边界；补充个人 GitHub/GitLab 不支持用户 CA 证书的例外；说明作者自建工具属性、测试环境与恢复/备份风险；给出 5 条最小行动清单。
- 原始来源：<https://gavin.carothers.name/2026/12/31/keeping-ssh-keys-off-my-laptop/>；讨论：<https://news.ycombinator.com/item?id=51141224>、<https://lobste.rs/s/qythxe/keeping_ssh_keys_off_my_laptop>。
