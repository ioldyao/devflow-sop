# devflow-sop

一套独立的、以 GitHub 为核心的 AI 软件工程开发工作流工具包。

**目前处于需求与架构设计阶段，尚未提供可安装版本。**

[English](README.md) | [产品需求](docs/specs/product-requirements.md) | [架构草案](docs/architecture/overview.md) | [研发路线](docs/roadmap.md) | [任务](https://github.com/ioldyao/devflow-sop/issues)

## 目标

让需求、项目书、开发进度、Bug、审核、验收和交接能够跨 Agent、会话与机器恢复。用户不需要备份整个开发工作区才能继续已经远端持久化的任务。

GitHub Issues 保存当前任务状态，Git 保存设计契约和代码检查点，PR/CI 保存审核和验证记录，Projects 提供统一看板。未提交、未推送的工作以及本地密钥不在 GitHub 恢复保证内。

核心流程不依赖 Superpowers、PRP、gstack 或任何常驻管理 Agent。第三方能力可以按需启用。同一阶段只选择一套主执行流程。技术栈、分支策略、工作区和验证命令由项目配置决定。

## 当前阶段

先评审需求、架构和验收契约，再开发 Skills、安装工具和适配层。当前没有宣称任何宿主兼容性已经验证。许可证尚待维护者选择。
