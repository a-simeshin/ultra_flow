# Ultra Flow

[![en](https://img.shields.io/badge/lang-en-blue.svg)](https://github.com/a-simeshin/ultra_flow/blob/main/README.md)
[![ru](https://img.shields.io/badge/lang-ru-blue.svg)](https://github.com/a-simeshin/ultra_flow/blob/main/README.ru.md)
[![zh-CN](https://img.shields.io/badge/lang-zh--CN-blue.svg)](https://github.com/a-simeshin/ultra_flow/blob/main/README.zh-CN.md)

> **正在重建。** Ultra Flow v2 正在 `main` 上从零重建。本 README 和 `docs/` 描述的是 v1，它已冻结在 [`v1`](https://github.com/a-simeshin/ultra_flow/tree/v1) 分支；下面的安装命令从该分支获取。

> 本项目是 [disler/claude-code-hooks-mastery](https://github.com/disler/claude-code-hooks-mastery) 的个人分支，基于 Claude Code 钩子构建，是一套适用于 **Java**、**React/TypeScript** 和 **Python** 项目的多智能体框架。

## 目标

让 Claude Code 智能体能够**独立、稳定地工作**：你描述任务，Claude Code 交付符合预期的高质量成果。

### 原则

1. **除决策外，一切自动化**：智能体负责调研、规划、构建、评审和验证；由人决定要构建什么并批准（`/approve`），未经批准不得开始构建
2. **通过确定性脚本实施控制**：审批、路由、变更规模分级、范围检查和构建检查均由脚本强制执行，不交由大语言模型自行判断
3. **环境只读，禁止破坏性命令**：智能体规则禁止操作基础设施、密钥或第三方服务；钩子会拦截 `rm -rf` 和对 `.env` 的读取，`permissions.deny` 则禁止访问机密信息。通过 `sh -c` 可以绕过模式匹配；真正的安全边界是沙箱，目前尚未提供
4. **将记录写入项目记忆**：把决策和结果写入项目级长期记忆（OpenSpec 规范、Serena）
5. **严格验证格式**：OpenSpec 变更必须通过 `validate --strict`，每项任务都要列明 `Files` 和 `Tests`，每个场景都要有测试，满足这些条件后才能批准
6. **按标签组织编码规范**：编排器为每项任务打上标签，只获取匹配的章节；项目层和仓库层的规则优先于基础层

## 快速开始

```bash
curl -fsSL https://raw.githubusercontent.com/a-simeshin/ultra_flow/v1/install.sh | bash
```

此命令会在当前项目中安装 `.claude/` 目录，其中包含参考资料、智能体、钩子和验证器。

**前置条件：** [Claude Code](https://docs.anthropic.com/en/docs/claude-code)、[Astral UV](https://docs.astral.sh/uv/)（自动安装）

```bash
# Non-interactive install (for CI/Claude Code automation)
bash install.sh --force


# Uninstall
curl -fsSL https://raw.githubusercontent.com/a-simeshin/ultra_flow/v1/uninstall.sh | bash
```

## 架构

[![Approval-gated agent flow: analyst, human approval, orchestrator with a script check after each builder](docs/architecture.png)](docs/architecture.html)

使用 [diagram-design](https://github.com/cathrynlavery/diagram-design) 绘制，源文件见 [docs/architecture.html](docs/architecture.html)。

执行 `/approve` 后再编辑变更会使原有批准失效。审批检查会比对内容哈希值，确保由人重新批准实际要执行的内容。

## 功能

本分支在 [@disler](https://github.com/disler) 的原始仓库基础上扩展了以下功能。

| 功能 | 作用 | 与原版的区别 | 文档 |
|---------|-------------|-------------|------|
| **上下文路由** | 按标签从基础层、项目层和仓库层选取章节，只加载任务所需的参考资料，不产生大语言模型调用费用 | 原版将所有参考资料加载到上下文中 | [docs/context-routing.md](docs/context-routing.md) |
| **分析师与审批** | `/ultra_flow` 将需求梳理成 OpenSpec 变更；只有人可以执行 `/approve`，未经批准，构建智能体无法启动 | 原版无此功能 | [docs/ultra_flow.md](docs/ultra_flow.md) |
| **计划评审** | 对于 L 级变更，`plan-reviewer`（Opus）会在任何构建智能体启动前进行评审；更小的变更跳过此步骤 | 原版无此功能 | [docs/ultra_flow.md](docs/ultra_flow.md) |
| **变更可视化** | 每个 S 级及以上的变更都附带 `delta.html`，其中包含用 [diagram-design](https://github.com/cathrynlavery/diagram-design) 绘制的代码、流程和技术变更前后对比图；缺少该文件时，`lint` 会阻止审批 | 原版无此功能 | [docs/ultra_flow.md](docs/ultra_flow.md) |
| **Context7** | 可选，通过 MCP 实时查询任意库的文档 | 原版无此功能 | [docs/context7.md](docs/context7.md) |
| **Serena** | 可选，通过 LSP 提供语义级代码导航，包括符号搜索、引用查找和类型层次结构 | 原版无此功能 | [docs/serena.md](docs/serena.md) |
| **验证器** | 智能分发器根据文件扩展名运行相应的验证器（Java/React/Python） | 原版为每个工具单独设置钩子 | [docs/validators.md](docs/validators.md) |
| **状态栏** | 推荐使用 [claude-hud](https://github.com/jarrodwatts/claude-hud)，可显示上下文进度条、用量限制、工具和智能体活动以及待办事项 | 原版仅提供基本功能 | [docs/status-line.md](docs/status-line.md) |
| **OpenSpec** | 变更目录是唯一的计划产物：场景即验收标准，审批前必须通过 `validate --strict`，`archive` 会持续更新规范 | 原版无此功能 | [docs/openspec.md](docs/openspec.md) |
| **安装与卸载** | 使用一行 `curl` 命令即可安装，并为 CI/Claude Code 提供非交互模式 | 原版需要手动设置 | [docs/install.md](docs/install.md) |

## CLAUDE.md 指南覆盖情况

本分支的工作流**全面覆盖**了 [andrej-karpathy-skills/CLAUDE.md](https://github.com/forrestchang/andrej-karpathy-skills/blob/main/CLAUDE.md) 中的四条行为准则（编码前先思考、简单优先、精准修改、目标驱动执行），每一节都由自动化机制强制落实，无须依赖大语言模型自行判断。

任何在根目录放置了自定义 `CLAUDE.md` 的项目都可以使用此工作流。Claude Code 会在这些默认规则的基础上，为每个智能体加载该文件。

| CLAUDE.md 章节 | 执行机制 | 约束强度 |
|-------------------|-------------|----------|
| **§1 编码前先思考**：假设、歧义、权衡 | `/ultra_flow` 进行第一轮和第二轮访谈（`AskUserQuestion`）；plan-reviewer 评审标准第 1 项「问题对齐」和第 3 项「遗漏的问题」 | 强，有明确的准入条件 |
| **§2 简单优先**：尽量少写代码，避免为假想需求做抽象 | plan-reviewer 评审标准第 5 项「过度设计」明确判定为 FAIL | 强，有准入检查 |
| **§3 精准修改**：只改必要的部分，避免范围蔓延 | 已批准的变更为每项任务列出 `Files`；每个构建智能体完成后，`change_scope.py` 都会将工作树（包括未跟踪的文件）与该清单比对，并根据变更规模升级处理 | 强，有准入检查和事后检查 |
| **§3 遵循现有风格** | `context_router.py` 根据任务标签选择参考资料，项目层和仓库层的规则优先于基础层，同时通过 Context7 实时查询 API 文档 | 强 |
| **§4 目标驱动执行**：成功标准可验证 | 规范中的场景就是验收标准，只要有任何场景缺少测试，`change_gate.py` 就会阻止审批；每次编辑都运行静态检查，每个构建智能体完成后运行一次构建 | 强，自动执行 |

## MCP 集成

### [Context7](https://github.com/upstash/context7)（可选）

实时查询任意库的文档。Context7 可用时，构建和验证智能体会在实现前查询最新的 API 参考资料，避免依赖训练数据。支持 Spring Boot、React、FastAPI 以及其他任何库。未配置时，智能体会改用参考资料和训练数据。

### [Serena](https://github.com/oraios/serena)（可选）

通过语言服务器协议（Language Server Protocol）提供语义级代码分析。Serena 可用时，所有智能体在探索代码时都会优先使用其符号级导航功能（`find_symbol`、`get_symbols_overview`、`find_referencing_symbols`），其次才使用 Glob/Grep。`/ultra_flow` 还会使用 Serena 的 `write_memory` / `read_memory` 跨会话保存和读取架构决策。未配置 Serena 时，智能体会改用 Glob/Grep/Read。

### [OpenSpec](https://www.npmjs.com/package/@fission-ai/openspec)（必需）

计划以 OpenSpec 变更的形式保存（安装命令为 `npm i -g @fission-ai/openspec`，已在 2.5 版上测试）。`/ultra_flow` 会运行 `openspec init --tools none` 来初始化尚无 `openspec/` 目录的项目。审批记录以扩展键 `x-approved` 的形式保存在变更的 `.openspec.yaml` 文件中。`openspec validate --strict` 接受该键，`openspec archive` 也会保留它。构建完成后，`openspec archive <name>` 会将规范的增量变更合并到 `openspec/specs/` 中。

### [diagram-design](https://github.com/cathrynlavery/diagram-design)（S 级及以上变更必需）

分析师使用此技能绘制变更前后的所有非 UI 对比图（类图、状态图、流程图、架构图、调用时序图、数据流图、流水线图、数据模型图），并写入 `openspec/changes/<name>/delta.html`。不提供 Mermaid 作为备选方案：如果缺少此技能，分析师会停止工作并请求安装。

```
/plugin marketplace add cathrynlavery/diagram-design
/plugin install diagram-design@diagram-design
```

### [claude-hud](https://github.com/jarrodwatts/claude-hud)（推荐）

功能丰富的 Claude Code 状态栏，可显示上下文窗口、用量与速率限制、工具和智能体活动、待办事项、Git 状态等。通过 Claude Code 插件市场安装：

```
/plugin marketplace add jarrodwatts/claude-hud
/plugin install claude-hud
/claude-hud:setup
```

使用 `/claude-hud:configure` 配置显示方式：选择布局（紧凑或展开）、切换各元素的显示状态、自定义颜色。

## 命令

| 命令 | 说明 |
|---------|-------------|
| `/ultra_flow <request>` | 分析师负责调研、查询 Context7、访谈，并创建包含可视化对比图（diagram-design）和任务的 OpenSpec 变更 |
| `/approve <change>` | 仅限人工批准变更（模型无法调用） |
| `/smart_build <change>` | 编排器通过构建智能体执行已批准的变更，检查产物并报告结果 |

## 致谢

- 原始仓库由 [@disler](https://github.com/disler) 创建
- 相关研究：[ACC-Collab (ICLR 2025)](https://openreview.net/forum?id=nfKfAzkiez)、[MAST (ICLR 2025)](https://arxiv.org/abs/2503.13657)、[AdaptOrch (2026)](https://arxiv.org/abs/2602.16873)
