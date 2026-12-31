# 潜伏26年的Linux漏洞，改个语言设置就能拿最高权限

> 一个 AI 智能体在测试德语报错时，发现屏幕上多出一串不该出现的字符。顺着它往回查，安全公司 Wakefield 在 Linux 基础库 glibc 里挖出一个潜伏 26 年的漏洞：本地用户不用密码，就能拿到最高权限。漏洞已在 12 月 8 日修复，但不少系统还没更新。

作者 | 科技组

![封面：AI 机器人与企鹅检查生锈的挂锁](images/glibc-root-cover.png)

*封面为 AI 生成 APPSO 风示意漫画*

一个 AI 智能体在测试德语报错时，发现屏幕上多出一串不该出现的字符。顺着它往回查，安全公司 Wakefield 在 Linux 基础库 glibc 里挖出一个潜伏 26 年的漏洞：本地用户不用密码，就能拿到最高权限。

**起因：一句德语报错**

glibc 是 Linux 最基础的 C 语言库。Wakefield 的研究人员在 Debian 12 上让 AI 智能体测试 su 的报错信息：先把 LANGUAGE 设为 de（德语）、OUTPUT_CHARSET 设为 UTF-7，再给 su 传一个无效参数。结果报错里出现本不该有的“+AA”和一串数字——正是他们写在 OUTPUT_CHARSET 里的标记。

**漏洞是怎么变成 root 的**

根因在编码转换：glibc 的 UTF-7 转换器不直接传递空字节，而是编码成“+AA”；gettext 转换翻译文本后没有让字符串正常结束，su 的报错信息就会继续读入 OUTPUT_CHARSET 里攻击者塞入的字节。更关键的是，这段错误信息被 getopt 当成 fprintf 格式字符串，攻击者可用 %n 指令写内存，最终在密码提示前拿到 root shell。

**26 年是怎么算出来的**

漏洞的种子埋在 1999 年：glibc 引入 OUTPUT_CHARSET，允许覆盖错误信息编码；2000 年 glibc 列出 setuid 程序要清除的危险环境变量清单，却漏掉它；同年 9 月加入的 UTF-7 转换器，让遗漏变得可利用；2020 年两处字符集解析改动，又把可控数据放到错误信息后面。

2026 年 11 月，Wakefield 提交报告；12 月 8 日 glibc 发布修复。漏洞编号 CVE-2026-136270，CVSS 评分 7.8，影响 glibc 2.2 到 2.44。最早受影响的 glibc 2.2 发布于 2000 年 11 月 10 日，正好 26 年。

**AI 智能体做了什么**

漏洞是在 AI 智能体常规测试时冒头的：智能体执行上述设置并运行 su，异常输出引起团队注意；随后只花了几分钱就写出利用程序。团队在 Debian、Ubuntu、RHEL、Fedora、Amazon Linux 和 Arch 上复现，Debian 12 上约两小时拿到 root shell。

![Wakefield 研究页面截图：标题与终端输出](images/glibc-root-wakefield.png)

*截图来源：Wakefield 研究博客（2026-12-29 更新）*

**哪些系统受影响**

Wakefield 测试显示，Debian 11 到 13、Ubuntu 20.04 到 26.04 桌面版、Amazon Linux 2023、RHEL 8 和 9、Fedora 45、Arch、openSUSE Leap 15.6 均可被打穿；使用 musl 的 Alpine 不受影响。Ubuntu 服务器版和云镜像默认没装语言包，通常不受影响；多数容器镜像也删掉了翻译文件，但官方 postgres 和 postgis 镜像装了翻译，数据库用户或能执行 COPY TO PROGRAM 的用户可能在容器内拿到 root。

**现在该怎么办**

这不是远程漏洞：攻击者得先登录机器、控制运行环境并执行系统自带的 setuid 程序。但在共享主机、CI 运行器、多用户构建机上风险很现实；失败通常只是程序崩溃，Ubuntu 桌面版上平均一两百次尝试、几秒成功。

修复已于 12 月 8 日随各发行版更新发布：补丁把 OUTPUT_CHARSET 加入 setuid 程序启动前清除的名单，并让 gettext 在安全执行模式下忽略它。还没更新的 Debian、Ubuntu、RHEL、Fedora 应尽快更新；不能更新的，至少别让不受信任的本地用户登录共享环境。

**结论**

26 年的老代码、几分钱的 AI 利用程序、两小时拿到的 root——这次不是 AI“攻破”Linux，而是 AI 帮防守方更快翻出旧账。对普通用户，结论很简单：先更新 glibc，再检查允许陌生人登录的 Linux 机器；对安全行业，更该记住：AI 把找漏洞和写利用代码的成本一起打下来，补丁速度也得跟上。

资料来源：Wakefield 研究博客、glibc 安全公告、The Hacker News、IT 之家、FreeBuf 等。

---

## 编辑备注（发布时删除）

- 百度号版本：`drafts/2026-12-30-glibc-26-year-root-bug-baijiahao.txt`（纯文本，主标题 27 字，含字母与数字）
- 作者署名待替换：`作者 | 科技组`
- 封面图：`drafts/images/glibc-root-cover.png`（AI 生成 APPSO 风示意漫画）
- 内文图：`drafts/images/glibc-root-wakefield.png`（Wakefield 研究页面真实截图，含标题、日期与 `uid=0(root)` 终端输出）
- 事实核对：
  - 研究发布与更新时间 2026-12-29，报告提交 2026-11-11，修复发布 2026-12-08，最早受影响 glibc 2.2 发布于 2000-11-10，均据 Wakefield 研究页面与 glibc 公告。
  - CVE-2026-136270、CVSS 7.8、影响 glibc 2.2–2.44 据 oss-security/GLIBC-SA-2026-0033 与 The Hacker News。
  - AI 智能体测试场景、几分钱写出利用程序、约两小时拿到 root shell、受影响发行版清单与“不是远程漏洞”等，据 Wakefield 研究页面。
  - 容器例外（官方 postgres/postgis 镜像、COPY TO PROGRAM）与各发行版成功率/耗时均据 Wakefield 原文；未逐一实测。
  - 标题中的“最高权限”即 root 权限，正文已解释；未声称漏洞可远程利用。
