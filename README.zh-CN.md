# devflow-sop

一套独立的、以 GitHub 为核心的 AI 软件工程开发工作流工具包。

**v0.2 总体设计已于 2026-12-13 批准。Issue #2 Slice A 只读能力与 Slice B 授权生命周期已实现并合并至 `main`；D10 已在一次性私有仓库完成真实平台主路径验证。Issue #3 原生 Skill 契约与实现已完成并经过本地验证；最终集成状态见 Issue #3 与 PR #9。Issue #4 checkpoint/handoff/recovery 已合并。Issue #5 项目本地安装已实现并通过本地验证；Claude Code 宿主 E2E、release 分发、完整 A01–A28 验收及后续阶段尚未完成。Issue #2 集成记录见 merge `f29adf5`；Issue #3 状态见对应 Issue。**

[English](README.md) | [产品需求](docs/specs/product-requirements.md) | [架构](docs/architecture/overview.md) | [验收](docs/validation/acceptance.md) | [研发路线](docs/roadmap.md) | [决策](docs/decisions/v0.2-decision-proposals.md) | [研究](docs/research/github-native-capabilities.md) | [任务](https://github.com/ioldyao/devflow-sop/issues)

## 目标

让需求、项目书、开发进度、Bug、审核、验收和交接能够跨 Agent、会话与机器恢复。用户不需要备份整个开发工作区才能继续已经远端持久化的任务。

GitHub Issues 保存原生生命周期状态，Git 保存设计契约、检查点和任务恢复元数据，PR/CI 保存审核和验证事实，repository board / Projects 提供看板。未提交、未推送的工作以及本地密钥不在 GitHub 恢复保证内。

核心流程不依赖 Superpowers、PRP、gstack 或任何常驻管理 Agent。第三方能力可以按需启用。同一阶段只选择一套主执行流程。技术栈、分支策略、工作区和验证命令由项目配置决定。

## 当前阶段

项目本地安装已实现并通过本地验证；尚无 release artifact，也未验证 Claude Code 宿主兼容性。可从源码构建固定分发，预览/安装到项目，独立初始化配置，并运行 Doctor。见 [项目本地安装](docs/installation.zh-CN.md)。

```bash
python3 -m devflow distribution build --root . --output /tmp/devflow-dist --version 0.2.0 --source-commit <完整commit>
python3 -m devflow install --project-root /path/to/project --source /tmp/devflow-dist --version 0.2.0 --source-commit <完整commit>
python3 /path/to/project/.devflow/bin/devflow.py doctor
```

安装不会创建 `.devflow/config.json`；请使用显式 `init --template` 或 configured `init`。安装不修改全局宿主设置、插件或 Git 历史。构建要求 `--source-commit` 等于当前 checkout 的 Git `HEAD`，读取该 commit tree，而不是未提交的工作树修改。需要 Python 3.10+；本环境测试使用 Python 3.13.5，未声明 Python 3.10 已执行。

Issue #2 当前提供：

- **Slice A：** 只读 config/identity/capabilities/status/audit，以及 `devflow-status` / `devflow-task` audit Skills。
- **Slice B：** 显式授权的 issue create/update、Native 与 Compatible 生命周期、type、labels、risk、dependencies、sub-issues、snapshot 维护、前后读验证、冲突控制与四种写入结果。
- **D10：** 在两个一次性私有仓库验证 native status、Compatible labels、type、labels、dependency/sub-issue、snapshot 及拒绝路径等真实平台主路径。结果见 [`docs/evidence/d10-20261213t143804z/matrix.md`](docs/evidence/d10-20261213t143804z/matrix.md)。

Issue #3 原生工程 Skills（已实现并完成本地测试；真实宿主/GitHub E2E 未执行）：

- 已有只读/intake：`devflow-status`、`devflow-task`。
- 新阶段 Skills：`devflow-design-plan`、`devflow-implement`（含只读 Bug 调查）、`devflow-review`、`devflow-deliver`。
- 共享契约：`skills/_shared/references/`。
- [工作流设计](docs/specs/issue-3-engineering-workflow-design.md) · [W1–W10 收尾](docs/specs/issue-3-design-closure-w1-w10.md) · [L1–L6 收尾](docs/specs/issue-3-l1-l6-closure.md) · [Skill 契约](docs/specs/issue-3-skill-contracts.md) · [实施计划](docs/plans/issue-3-implementation-plan.md) · [验收计划](docs/validation/issue-3-acceptance-plan.md) · [行为证据](docs/evidence/issue-3/behavior/README.md)

支持等级：

1. **真实平台主路径已验证：** native status、Compatible labels、type、risk labels、labels、dependencies/sub-issues、parent/child、snapshot、label setup、Duplicate reference，以及拒绝/冲突路径。
2. **已实现且本地验证通过、真实写入未验证：** native Issue Fields/risk field 写入、多账户 owner/takeover、read-only/triage/App/Actions 凭据、刻意网络丢失/部分失败/并发、Windows-native、Python 3.10。
3. **未实现或可选：** Projects/Status 同步、release 分发、真实宿主/看板/插件 E2E 验收、其他宿主。

Risk 推荐使用真实已验的 `native_status` + risk labels 组合。Native Fields 已实现但真实写入未验证，不默认推荐、不自动迁移，也不创建账户级 Issue Fields。

A01–A28 **未完整验收**。D10 只覆盖代表性主路径；blocked/unexecuted 行作为限制记录，不计为通过。Board 启用/观察及 A09/A27 看板验收属于 Issue #6 端到端验证责任。不得把 `Done`、CI 或 merge 事实当作工程验收。MIT License，见 [LICENSE](LICENSE)。v0.1 设计记录保留在 [`docs/history/v0.1/`](docs/history/v0.1/)。
