# ai-memory-cli

[English](README.md) | [简体中文](README.zh-CN.md)

一个轻量级、基于 Git 的跨 Agent **个人 AI 记忆机制**，将**工具代码（本公开仓库）**与**个人记忆数据（你自己的私有仓库）**彻底分离。

> **重要说明：** 本仓库**仅开源机制、脚本与空白模板**，**不包含任何个人数据**。每位使用者都需要把自己的记忆存放在**自己的私有（Private）Git 仓库**中（支持 GitHub、GitLab、Gitee、CNB 或自建 Git）。

## 为什么做这个？

如果你在多台设备上同时使用多个 AI 编程助手（Claude Code、Codex、Gemini CLI、OpenCode 等），很快会遇到三个痛点：
1. 每次换工具或换电脑，都要重复交代自己的工程偏好、规范和踩过的坑。
2. 多机并行使用时，手动同步规则文件很容易互相覆盖或产生冲突。
3. 想让 AI 自动记录有价值的经验，但又担心它偷偷改写核心规则，或者把密钥/密码提交到远端。

`ai-memory-cli` 用纯 Markdown + Git + `bash` + Python 3 标准库解决了这些问题，**零第三方运行时依赖**。

## 架构设计：软件与数据分离

```text
┌────────────────────────────────────┐      ┌────────────────────────────────────┐
│  ai-memory-cli（本公开仓库）         │      │  ~/ai-memory（你的私有数据仓库）     │
│  ────────────────────────────────  │      │  ────────────────────────────────  │
│  install.sh                        │      │  CORE.md          （L0，只读保护）  │
│  bin/{ai-memory,memory-sync,       │      │  .gitattributes   （L0）           │
│       memory-approve}              │      │  .gitignore       （L0）           │
│  lib/{secret_scan,check_memory}.py │      │                                    │
│  templates/                        │      │  topics/*.md      （L1，长期主题）  │
└─────────────────┬──────────────────┘      │  journal/*.md     （L2，候选日志）  │
                  │ 原子复制（非软链）        │  proposals/       （L0 修改提案）   │
                  ▼                         └─────────────────┬──────────────────┘
   ~/.local/bin/  &  ~/.local/share/ai-memory/                │
   ~/.config/ai-memory/{agents.list, config}                  │ 注入托管块
   ~/.local/state/ai-memory/{sync.log, conflicts/}            ▼
                                               ~/.claude/CLAUDE.md
                                               ~/.codex/AGENTS.md
                                               ~/.gemini/GEMINI.md
                                               ~/.config/opencode/AGENTS.md ...
```

由于**数据仓库里不再存放任何可执行脚本**，即便 AI 在极端情况下修改了 `~/ai-memory` 中的文件，也无法篡改宿主机上运行的同步脚本。

## 核心特性

### 1. 分层记忆模型与按需加载
* **L0 受保护层（`CORE.md`、`.gitattributes`、`.gitignore`）**：`CORE.md` 自动锁定为只读（`chmod 444`）。AI 不能直接编辑，只能把修改后的完整内容写到 `proposals/CORE.md`，由你运行 `memory-approve` 审查 diff 后决定是否生效。
* **L1 长期主题层（`topics/*.md`）**：按领域拆分（后端、前端、工作流、工作区路径、踩坑记录、备忘），由 AI 在匹配场景下按需加载并可直接更新。
* **L2 候选日志层（`journal/YYYY-MM.md`）**：记录低置信度或待沉淀的经验；通过 `.gitattributes` 配置 `merge=union` 减少多机追加冲突。

### 2. 无侵入式多 Agent 注入
`memory-sync` 会把 `CORE.md` 写入以下托管标记块之间：
```markdown
<!-- AI-MEMORY:START (auto-synced from ~/ai-memory/CORE.md — DO NOT EDIT THIS BLOCK) -->
...
<!-- AI-MEMORY:END -->
```
标记块之外你原本写的任何内容都会被完整保留，且只会更新本机**父目录已存在**的 Agent 配置文件。

### 3. 安全护栏
* **仅复制安装**：`install.sh` 以原子方式把脚本复制到 `~/.local/bin/`（绝不使用符号链接），升级时会展示 diff 等待确认。
* **提交前敏感信息与二进制扫描（Fail-Closed）**：每次自动 commit 前都会拦截二进制文件、非法 UTF-8，以及新增行中的设备 IP 和常见密钥（各厂商 Token、私钥、JWT、URL 中的密码，以及 `DB_PASSWORD=`、`OPENAI_API_KEY=`、`密码：` 这类赋值）。`memory-approve` 修改 `CORE.md` 前也会执行同一扫描。占位符（`<your-password>`）、引用（`$DB_PASSWORD`、`~/path`、`https://...`）、回环地址、网段和文档示例 IP 不拦截。
* **失败可见**：未完成的同步以非零状态退出并记录原因，`ai-memory status` 会显示原因、上次完整同步的时间，以及后台服务是否在运行。在 macOS 上，如果“允许在后台”被关闭，服务会在下次登录后悄悄停掉，`status` 和 `install.sh` 都会提示。阻塞性问题立即通知，拉取或推送连续失败 5 次后通知。单个 Agent 文件损坏只会报告，不影响记忆仓库同步。
* **隔离 worktree 变基**：拉取 `origin/main` 合并时在临时 `git worktree` 中执行 `rebase`，成功后再用 `git reset --keep` 切换 live 分支，避免在 `~/ai-memory` 中留下冲突标记或覆盖 AI 的并发写入。

### 4. 智能冲突合并（带确定性校验）
当 `topics/*.md` 在多台机器上产生分歧时：
1. 若 `PATH` 中存在 headless Agent CLI（`omp`、`claude`、`agy`、`codex`，或通过 `AI_MEMORY_RESOLVER_CMD` 自定义），`memory-sync` 会尝试严格的语义三方合并（只读/沙箱执行、使用随机分隔符防注入）。
2. 合并结果必须通过**确定性校验器**：禁止凭空新增远端/本地均不存在的行、禁止静默丢失共有行或新增行、禁止复活单边删除的行、禁止残留冲突标记，并再次执行密钥扫描。
3. 遇到真正的语义矛盾、删改冲突、L0 文件冲突，或本机未安装 CLI 时，会优雅降级到 `~/.local/state/ai-memory/conflicts/` 并发送桌面通知。运行 `memory-approve` 即可查看彩色 diff（已装 `delta` 时优先使用，否则使用内置支持中文行内高亮的 ANSI diff），按键选择 `[r]emote` / `[l]ocal` / `[e]dit`。

### 5. 原生后台守护进程
* **macOS**：注册 `launchd` LaunchAgent（`ai.memory.sync`），监听 `CORE.md`、`topics/`、`journal/`、`proposals/` 变更并每 120 秒轮询。
* **Linux**：注册 `systemd --user`（`ai-memory-sync.service` / `.path` / `.timer`），监听路径变更并每 2 分钟轮询。

## 环境要求

* macOS 或 Linux（Windows 请在 WSL 中使用）
* `bash`、`git`、`python3`（仅需标准库）
* 可选：`delta`（更美观的并排 diff）；`claude` / `omp` / `agy` / `codex` 或自定义 CLI（用于自动语义合并）

## 快速开始

### 首次使用（第一台机器）

1. **安装 CLI 与后台守护进程：**
   ```bash
   git clone https://github.com/Zynoo71/ai-memory-cli.git ~/Code/ai-memory-cli
   cd ~/Code/ai-memory-cli
   ./install.sh
   ```
   *（请确保 `~/.local/bin` 已加入 `PATH`。）*

2. **新建一个私有（Private）远端仓库**（GitHub / GitLab / Gitee / CNB 均可，**切勿设为公开！**），然后一条命令完成初始化、绑定并首次同步：
   ```bash
   ai-memory init --remote git@github.com:<你的用户名>/<你的私有记忆仓库>.git
   ```
   *（也可以先执行 `ai-memory init`，之后再用 `ai-memory link <你的私有仓库地址>` 补绑或更换远端。）*

3. **查看状态：**
   ```bash
   ai-memory status
   ```

### 接入第二台机器

```bash
git clone https://github.com/Zynoo71/ai-memory-cli.git ~/Code/ai-memory-cli
cd ~/Code/ai-memory-cli
./install.sh
ai-memory init --remote git@github.com:<你的用户名>/<你的私有记忆仓库>.git
```
`ai-memory init --remote` 会自动克隆已有的私有记忆仓库、锁定 `CORE.md`、注入该机器已安装的 Agent 并完成同步。

## 常用命令

| 命令 | 说明 |
| --- | --- |
| `ai-memory init [dir] [--remote <url>]` | 初始化记忆仓库（默认 `~/ai-memory`），或直接克隆/绑定远端私有仓库并同步 |
| `ai-memory link <url> [--no-sync]` | 绑定或更换记忆仓库的 `origin` 远端并同步 |
| `ai-memory sync` | 手动执行同步（等同于 `memory-sync`） |
| `ai-memory approve` | 交互式处理待解决的 `topics/*.md` 冲突或审批 `proposals/CORE.md`（等同于 `memory-approve`） |
| `ai-memory approve --edit` | 用 `$EDITOR` 编辑 `CORE.md`，确认 diff 后提交、加锁并同步 |
| `ai-memory approve --conflicts` | 仅处理待解决的同步冲突 |
| `ai-memory check` | 检查没有日期的规则、重复规则、`CORE.md` 没有指向的主题文件（以及指向不存在文件的路由）、只适用于单台机器或单个项目的名称、超过 30 天的 journal 条目。`status` 会显示问题数量 |
| `ai-memory status` | 查看后台服务是否运行、上次同步时间与失败原因、L0 保护状态、冲突状态、各 Agent 文件状态（`mounted` / `stale` / `broken` / `pending` / `skip`）与 `git status` |
| `ai-memory version` | 查看已安装版本 |

*（`~/.local/bin/` 下的 `memory-sync` 与 `memory-approve` 同样可直接调用。）*

## 配置说明

### 1. Agent 挂载列表（`~/.config/ai-memory/agents.list`）
仅在首次安装时生成，后续升级不会覆盖。你可以按每台机器的实际情况自由增删：
```text
~/.claude/CLAUDE.md
~/.codex/AGENTS.md
~/.omp/agent/AGENTS.md
~/.pi/agent/AGENTS.md
~/.gemini/GEMINI.md
~/.config/opencode/AGENTS.md
```

### 2. 自定义数据目录或合并器（`~/.config/ai-memory/config`）
```ini
AI_MEMORY_DIR="~/my-ai-memory"
AI_MEMORY_RESOLVER_CMD="your-cli --flags"
```
* 也可以在安装时传入 `./install.sh --dir <path>`，或通过环境变量 `AI_MEMORY_DIR` 指定。
* 配置文件按纯 `KEY=VALUE` 解析，不会被 `source` 执行。
* 如果未安装任何 headless CLI，冲突会自动降级，通过 `memory-approve` 手动选择即可。

## 升级与卸载

**升级：**
```bash
cd ~/Code/ai-memory-cli
git pull
./install.sh          # 替换脚本前会展示 diff（加 --yes 可跳过确认）
```

**仅安装 CLI，不注册后台守护进程：**
```bash
./install.sh --no-daemon
```

**卸载：**
```bash
cd ~/Code/ai-memory-cli
./install.sh --uninstall
```
卸载会停止守护进程并移除 `~/.local/bin/{ai-memory,memory-sync,memory-approve}` 与 `~/.local/share/ai-memory`，但会**保留你的记忆仓库（`~/ai-memory`）与 `~/.config/ai-memory/agents.list`**。

## 测试

```bash
python3 -m unittest discover tests
```
同步类用例都把 CLI 装进临时 `HOME`，并使用本地裸仓库作远端，不会触碰真实的记忆仓库和守护进程，也不会调用模型。

## 常见问题

* **团队可以共用一个记忆仓库吗？**
  不建议。`workspace.md`、`notes.md` 和 `journal/` 包含个人路径和私密备忘，多人共用容易互相覆盖。建议每人维护自己的私有记忆仓库，团队公共规范放在各业务仓库自己的 `AGENTS.md` / `CLAUDE.md` 中。
* **可以用 HTTPS 代替 SSH 同步吗？**
  `memory-sync` 在后台以非交互模式运行（`GIT_TERMINAL_PROMPT=0`，SSH 开启 `BatchMode=yes`）。建议使用 SSH Key，或提前配好 Git Credential Helper，避免后台拉取/推送时卡在密码输入。
* **无界面 Linux 服务器退出登录后定时任务会停吗？**
  可以开启 systemd linger 让用户级定时器在登出后保持运行：
  ```bash
  loginctl enable-linger "$USER"
  ```

## 开源协议

[MIT](LICENSE)
