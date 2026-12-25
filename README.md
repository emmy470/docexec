<p align="right">
  <a href="https://github.com/emmy470/docexec/blob/main/README.md">简体中文</a> |
  <a href="https://github.com/emmy470/docexec/blob/main/README.en.md">English</a>
</p>

<p align="center">
  <img src="https://raw.githubusercontent.com/emmy470/docexec/main/assets/logo.svg" width="104" alt="docexec logo">
</p>

# docexec · 可执行文档守护

**把 README 和 docs 里的命令块变成 CI 用例：每次 PR 真实执行，命令失效时指到具体行号。**

[![CI](https://github.com/emmy470/docexec/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/emmy470/docexec/actions/workflows/ci.yml?query=branch%3Amain)
[![PyPI](https://img.shields.io/pypi/v/docexec.svg)](https://pypi.org/project/docexec/)
[![Standalone releases](https://img.shields.io/github/v/release/emmy470/docexec?label=standalone)](https://github.com/emmy470/docexec/releases/latest)
[![Container](https://img.shields.io/badge/ghcr.io-docexec-2496ED.svg?logo=docker&logoColor=white)](https://github.com/emmy470/docexec/pkgs/container/docexec)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB.svg?logo=python&logoColor=white)](https://www.python.org/)
[![License MIT](https://img.shields.io/badge/License-MIT-20765C.svg)](https://github.com/emmy470/docexec/blob/main/LICENSE)

[![README 参数从 --help 变成 --hlep 后，docexec 在 PR 阶段拦截失败；修复后检查恢复通过。](https://raw.githubusercontent.com/emmy470/docexec/main/assets/docexec-demo.gif)](https://github.com/emmy470/docexec/tree/main/examples)

演示使用合成项目：先改坏一个参数，CI 指出文件和行号并阻止合并；改回后检查通过。素材脚本见 [`scripts/generate_demo_gif.py`](scripts/generate_demo_gif.py)。

> 文档里最贵的一行字，是那句「复制粘贴运行」。
> `docexec` 让文档中的命令接受和代码一样的检查：命令挂了、输出变了、参数过期了，都会在 PR 阶段被拦下。

## 安装

需要 Python 3.11 或更新版本；CI 覆盖 Linux、Windows、macOS 上的 Python 3.11–3.14。[PyPI 项目](https://pypi.org/project/docexec/) · [pipx 安装说明](https://pipx.pypa.io/stable/installation/)

```shell
pipx install docexec
docexec --version
```

也可以用 uv 安装。[uv 安装说明](https://docs.astral.sh/uv/getting-started/installation/)

```shell
uv tool install docexec
```

当前版本同时提供无需安装 Python 的独立程序：

- Windows x86_64
- Linux x86_64
- macOS arm64
- macOS x86_64

从 [GitHub Releases](https://github.com/emmy470/docexec/releases/latest) 下载对应 one-dir 压缩包。产物未做代码签名，运行前应使用 `SHA256SUMS` 与 `manifest.json` 校验；`python` 代码块仍需要目标系统 `PATH` 中的 Python 解释器。详见 [独立程序说明](docs/standalone.md)。

## 快速开始

在 `README.md` 的命令块中加入期望：

```bash
# docexec: assert-exit 0
# docexec: stdout-contains "Usage:"
mytool --help
```

运行检查：

```shell
docexec check README.md
```

退出码：`0` 全部通过、命中基线或跳过，`1` 存在失败、执行错误或过期基线条目，`2` 配置或解析错误。

只列出文档里的命令块与解析出的注解：

```shell
docexec list README.md docs/
```

为已有命令生成建议注解，`init` 只打印建议，不修改文件：

```shell
docexec init README.md
```

## 它解决什么问题

| 场景 | 没有 docexec | 有 docexec |
| --- | --- | --- |
| 安装命令失效 | 新人照着 README 敲，报错后自己猜 | PR 阶段直接失败，指出所在文件与行号 |
| 参数改名 | 代码改了，文档没人改 | 断言失败，阻止合并 |
| 示例输出过期 | 没人发现文档与实际输出不一致 | `stdout-contains` 失败并展示实际输出 |

## 核心命令

| 命令 | 用途 |
| --- | --- |
| `docexec check [PATHS...]` | 抽取、执行并断言文档中的命令块。支持 `--format`、`--jobs`、`--fail-on`、`--config` 和 `--python` |
| `docexec baseline [PATHS...]` | 从当前断言失败创建显式基线，必须提供 `--reason`；过期条目会令检查失败 |
| `docexec links [PATHS...]` | 独立链接检查；默认只查本地链接，远端链接需显式 `--online` |
| `docexec init [PATHS...]` | 扫描文档并打印建议注解，不写入文件 |
| `docexec list [PATHS...]` | 列出命令块、语言、行号与已解析的注解 |
| `docexec --help` | 查看命令与参数 |

当前版本支持在仓库根目录放置 `docexec.toml`，用版本化配置声明默认路径、忽略规则、基线、超时和 Python 解释器（`version = 1` 旧配置仍兼容）：

```toml
version = 2
paths = ["README.md", "docs"]
ignore = ["docs/generated/**"]
# baseline = "docexec-baseline.json"

[defaults]
timeout = 60
python = "python3"
```

被配置忽略的路径会列在报告的 `ignored_paths` 中，不会被静默隐藏。基线只接受匹配的断言失败，不遮蔽执行错误；详细格式见 [失败基线](docs/baseline.md)。链接检查是独立能力，不改变 `check` 的执行保证，见 [链接检查](docs/links.md)。

合成示例位于 `examples/`：CLI 工具、Python 库、Python 原生代码块、RST 文档和运维文档。运维文档中故意保留了一条失效命令和一个缺失工具，用于演示拦截效果。

```shell
docexec check examples/cli-tool/README.md examples/python-lib/README.md
docexec check examples/ops-docs/README.md   # 预期退出码 1
```

失败报告会保留到输出尾部，并直接给出可定位的 `文件:行号`：

```text
docexec — 通过 1 · 失败 2 · 跳过 1 · 错误 0

FAIL README.md:14 (bash)
  - expected exit code 0, got 2
```

## 注解语法

注解可以写在代码块首行的注释里：

```bash
# docexec: assert-exit 0
# docexec: stdout-contains "Usage:"
mytool --help
```

也可以写在代码块前的 HTML 注释中，多个指令用分号分隔：

````markdown
<!-- docexec: assert-exit 0; stdout-contains "Usage:" -->
```bash
mytool --help
```
````

| 指令 | 作用 |
| --- | --- |
| `assert-exit <code>` | 断言退出码，默认 `0` |
| `stdout-contains <text>` | 标准输出必须包含指定文本 |
| `stdout-regex <pattern>` | 标准输出必须匹配正则 |
| `stdout-not-contains <text>` | 标准输出不得包含指定文本 |
| `stderr-contains <text>` | 标准错误必须包含指定文本 |
| `skip` / `skip-reason <text>` | 跳过该块并记录原因 |
| `require-env VAR1,VAR2` | 缺少环境变量时跳过 |
| `timeout <seconds>` | 覆盖默认的 60 秒超时 |
| `cwd <dir>` | 指定工作目录，默认为仓库根目录 |
| `allow-network` | 声明该块依赖网络；关闭默认的 `NO_PROXY=*` 处理，但不会创建或隔离网络 |
| `check-exists <cmd>` | 只检查命令是否在 `PATH` 中可用 |

支持 `bash`、`sh`、`shell`、`console`、`python`、`powershell`、`pwsh`、`cmd` 和 `bat` 语言标签。`python` 块交给选定的 Python 解释器执行；未注解的命令块按默认规则执行，期望退出码为 `0`。

## CI 集成

将下方工作流保存到 `.github/workflows/docexec.yml`，在 PR 中检查 README 与 `docs/` 的命令块：

```yaml
name: docexec
on: pull_request

permissions:
  contents: read
  pull-requests: write

jobs:
  docs:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: emmy470/docexec@v1.0.2
        with:
          paths: README.md,docs
          comment: true
          fail_on: fail
```

Action 以 Python 实现，不依赖 Bash 或 `gh`，自测覆盖 Linux、Windows 与 macOS。`comment: true` 会通过 GitHub REST API 创建或更新唯一一条报告评论；评论失败只告警，不会覆盖文档检查结果。不需要评论时去掉 `pull-requests: write` 权限并把 `comment` 设为 `false`。[Action 文档](docs/github-action.md)

同一套检查也可接入其他入口：

| 入口 | 用途 | 文档 |
| --- | --- | --- |
| GitHub Actions | Job Summary、PR 报告评论与退出码传播 | [GitHub Action](docs/github-action.md) |
| GitLab CI | merge request/default branch 检查与 Markdown 报告制品 | [GitLab CI](docs/gitlab-ci.md) |
| pre-commit | 提交前检查变更的 Markdown/MDX/RST 文件 | [pre-commit](docs/pre-commit.md) |
| OCI 镜像 | 可复现的 Linux `amd64`/`arm64` 执行环境 | [OCI 镜像](docs/container.md) |

默认不会把整个宿主环境复制给子进程，只透传白名单变量和显式 `require-env` 的变量；`GITHUB_TOKEN`、`GITHUB_ENV`、`GITHUB_OUTPUT`、`GITHUB_PATH`、`GITHUB_STEP_SUMMARY` 默认不传入，确需时需用 `require-env` 显式声明。需要联网的块可声明 `allow-network`，它只会关闭默认的 `NO_PROXY=*` 处理，不会复制父进程的代理变量，也不会开放网络。这不是网络或文件系统沙箱：普通块仍可直接联网，也能按当前进程权限读写文件。依赖外网时建议使用一次性 runner，并配合 `skip-reason` 或 mock。

## 谁在用

- **docexec 自身（dogfooding）**：`examples/` 与 Action 自测工作流每次提交都会运行真实命令块。

## 与其他方案的差异

| 方案 | 定位 | 与 docexec 的区别 |
| --- | --- | --- |
| [endocode/shelldoc](https://github.com/endocode/shelldoc) | Shell 脚本与 Markdown 互转 | 方向相反：生成文档，不执行文档 |
| [ondraulehla/readme-ci](https://github.com/ondraulehla/readme-ci) | README 校验 | 专注 README，功能范围较窄 |
| [maypress/RunDoc](https://github.com/maypress/RunDoc) | 文档代码执行 | 思路接近，生态与文档仍在早期 |
| [realazthat/snipinator](https://github.com/realazthat/snipinator) | 代码片段提取 | 以抽取为主，不做执行与断言 |
| CI 中手写 smoke 脚本 | 灵活 | 文档与脚本各写一遍，仍是两份事实源 |

## 常见问题

1. **会不会误报？** 支持 `skip`、`skip-reason` 和 `require-env` 豁免；需要暂时接受已知断言失败时使用显式 baseline，过期条目会让检查失败。未注解块使用宽松的默认规则。
2. **能跑 Windows 命令吗？** 支持 `powershell` 与 `cmd` 语言块；Windows 下缺少 bash 时会跳过并提示。
3. **会执行危险命令吗？** 会。docexec 执行的是文档里的真实命令，不是沙箱。它会缩小环境变量范围并默认清理代理配置，但不能限制文件读写、网络连接或子进程权限；请只在可信仓库和一次性 CI runner 中运行。
4. **和 doctest 有什么区别？** doctest 检查 Python 交互示例；docexec 面向 README、部署文档和多语言命令行示例。
5. **支持哪些文件？** 当前版本支持 `.md`、`.mdx` 与 `.rst`。`python` 代码块会交给选定 Python 解释器执行；如果文档写的是 shell 命令，请使用 `bash`/`shell` 标签。
6. **独立程序需要 Python 吗？** 启动和执行 shell 块不需要；`python` 代码块仍查找目标系统 `PATH` 中的 `python3` 或 `python`。独立程序未签名，系统可能显示安全警告，请先用发布页的 `SHA256SUMS` 校验。

配置格式与校验规则见 [配置契约](docs/configuration.md)，升级差异见 [迁移说明](docs/migrations.md)，JSON 字段见 [报告格式](docs/json-report.md)，独立程序见 [独立程序说明](docs/standalone.md)。更多边界与安全说明见 [安全边界](docs/security.md) 与 [FAQ](docs/faq.md)；扩展边界见 [扩展边界](docs/extensions.md)。

## 路线图

完整路线图、平台矩阵和发布门禁见 [docs/roadmap.md](docs/roadmap.md)。

- v0.1：Markdown/MDX 代码块执行、断言、GitHub Action 与 PR 评论
- v0.2：稳定配置契约、Python 块原生执行、`.rst`、稳定 JSON 字段与三平台 CLI smoke
- v0.3：Windows/Linux/macOS 四平台独立程序、校验清单与原生 runner smoke
- v0.4：GitLab CI、pre-commit、多架构 OCI 镜像与跨平台 Action 加固
- v0.5：显式基线、可见 ignore 策略、JSON schema v2、独立链接检查与扩展边界
- v1.0：稳定配置/报告 schema、1.x 兼容性承诺、keyless 来源证明与跨渠道发布验收
- v1.0.1：未匹配 glob 报错、报告围栏按输出长度生成、PEP 561 类型标记与 Dependabot 依赖维护
- v1.0.2：依赖升级与 GitHub Actions 版本更新，保持 1.0 冻结契约不变

## 许可、贡献与中文文档

- 许可证：[MIT](https://github.com/emmy470/docexec/blob/main/LICENSE)
- 问题与建议：[GitHub Issues](https://github.com/emmy470/docexec/issues)
- 贡献：[CONTRIBUTING.md](CONTRIBUTING.md)；提交前请先说明使用场景与期望行为
- 版本记录：[CHANGELOG.md](CHANGELOG.md)
- 中文文档：[docs/](docs/)

### 作者与致谢

- **作者**：GitHub：https://github.com/emmy470 ｜ Gitee：https://gitee.com/KingSleyF
