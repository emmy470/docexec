# Launch kit

This file contains drafts for maintainers. Nothing here is posted
automatically. Replace the date, links, and any claims that are not true at
posting time. Do not invent users, stars, or adoption.

## One-line description

中文：把 README 和 docs 里的命令块变成 CI 用例，命令失效时指出文件和行号。

English: Turn commands in your README and docs into real CI tests, with
source locations when they break.

## Show HN

**Title**

`Show HN: Docexec – run README and docs commands as CI tests`

**Body**

Documentation commands break quietly. A flag gets renamed, a package changes,
or an example output becomes stale, and nobody notices until a reader tries
the instructions.

I built `docexec` to make those blocks executable in CI. It extracts fenced
Markdown/MDX command blocks, runs supported shell languages, and checks exit
codes plus optional stdout/stderr assertions. Failures point to the source
file and fence line. There is a CLI and a composite GitHub Action that can
write a job summary and update a PR comment.

It is intentionally a command runner, not a sandbox. Start with read-only
examples, use `skip` for examples that need real infrastructure, and run
checks on disposable CI runners. The security boundary is documented here:
https://github.com/emmy470/docexec/blob/main/docs/security.md

Install: `pipx install docexec`

Feedback I would find most useful: which documentation formats and command
patterns are worth supporting next, and where the skip/annotation model feels
too heavy.

## Reddit

**Suggested community:** r/devops, r/opensource, or a community whose rules
allow project launches. Do not cross-post the same text to many communities on
the same day.

**Title**

`I made a small CI check for stale commands in README and docs`

**Body**

Our code had tests, but the commands in the README did not. Renamed flags and
stale install instructions were only discovered when someone tried to follow
the docs.

`docexec` extracts supported fenced command blocks, runs them in CI, and
asserts exit codes or output. It reports the exact file and line. It can skip
blocks that need a real cluster, require an environment variable, or accept a
timeout. There is a GitHub Action that writes a job summary and optionally
updates a PR comment.

It is deliberately not a sandbox: it runs real commands, so the CI runner is
the isolation boundary. I would especially like feedback on safe defaults for
install and deployment examples.

## 掘金

**标题**

`代码有 CI，README 没有：把文档命令变成可执行检查`

**正文骨架**

1. 用一个“参数已经改名，但 README 还写着旧参数”的合成例子说明问题。
2. 展示命令块注解：`assert-exit`、`stdout-contains`、`skip-reason`。
3. 展示 `docexec check README.md docs/` 的文件行号报告。
4. 展示 GitHub Action 的 PR 评论和 Job Summary。
5. 明确安全边界：不是沙箱，不提供网络隔离，必须在一次性 runner 上运行。
6. 给出渐进接入清单：先只读命令，再覆盖安装/启动，最后处理需要 mock 的示例。

结尾可以引导读者检查自己仓库里最常被复制的那一条命令，而不是直接要求 star。

## 知乎

**标题候选**

- `为什么 README 里的命令总会过期，以及如何让 CI 发现它`
- `文档也是代码：给 README 命令加一道回归检查`

**回答/文章开头**

代码接口一变，README 里的示例就可能失效；但大多数 CI 只测试代码，不执行
文档里的命令。`docexec` 用代码块注解和执行报告补上这一层，重点不是“让文档
自动生成”，而是让已有示例在 PR 阶段接受一次真实运行。

正文沿用中文长文的结构，并在安全边界部分明确：`allow-network` 不是网络开关，
执行器不是沙箱，命令仍可能读写文件和访问网络。

## V2EX

**标题**

`做了一个检查 README 命令是否过期的 CLI，想听听接入建议`

**正文**

最近把文档里最容易过期的一类问题做成了小工具：从 Markdown/MDX 抽取命令块，
在 CI 里真实执行，失败时给出文件和行号。支持退出码、stdout/stderr、超时、
环境变量和跳过原因，也有 GitHub Action。

它不试图成为沙箱。安装命令、部署命令和会写文件的示例仍然需要人工判断，建议
先在一次性 runner 上从只读命令开始。项目是 MIT：`pipx install docexec`。
如果有仓库正在被“文档命令过期”困扰，欢迎说说你最常见的失效类型；我更需要
真实接入反馈，而不是泛泛的功能清单。

## Posting checklist

- Use the current PyPI and GitHub links, not an old release tag.
- State that `allow-network` is a declaration, not network isolation.
- Do not call a pending pull request an external adoption.
- Do not use customer names, internal data, or real credentials in examples.
- Publish once per community and follow each community’s self-promotion rules.
- Reply with concrete limitations; do not promise container isolation in v0.1.
