# devflow-sop

一套独立的、以 GitHub 为核心的 AI 软件工程开发工作流工具包。

**目前处于 v0.2 设计草案的独立审核阶段；尚未开始实现，也没有可安装版本或已验证的宿主兼容性。**

[English](README.md) | [产品需求](docs/specs/product-requirements.md) | [架构](docs/architecture/overview.md) | [验收](docs/validation/acceptance.md) | [研发路线](docs/roadmap.md) | [决策](docs/decisions/v0.2-decision-proposals.md) | [研究](docs/research/github-native-capabilities.md) | [任务](https://github.com/ioldyao/devflow-sop/issues)

## 目标

让需求、项目书、开发进度、Bug、审核、验收和交接能够跨 Agent、会话与机器恢复。用户不需要备份整个开发工作区才能继续已经远端持久化的任务。

GitHub Issues 保存原生生命周期状态，Git 保存设计契约、检查点和任务恢复元数据，PR/CI 保存审核和验证事实，repository board / Projects 提供看板。未提交、未推送的工作以及本地密钥不在 GitHub 恢复保证内。

核心流程不依赖 Superpowers、PRP、gstack 或任何常驻管理 Agent。第三方能力可以按需启用。同一阶段只选择一套主执行流程。技术栈、分支策略、工作区和验证命令由项目配置决定。

## 当前阶段

先评审 v0.2 需求、架构、验收契约与决策，再进入实现。当前文档已进入独立设计审核阶段，不构成实施授权；尚未宣称任何宿主兼容性已经验证。MIT License，见 [LICENSE](LICENSE)。第三方源码和文本复用仍须遵守其许可证与版权声明；本项目的 MIT 许可不替代上游许可审查。v0.1 设计记录保留在 [`docs/history/v0.1/`](docs/history/v0.1/)。
