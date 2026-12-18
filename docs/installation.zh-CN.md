# 项目本地安装

状态：**项目本地安装已实现；本地、隔离文件系统、clean-host Feature/Bug 及共存测试已有证据。** A01–A28 拟定结论待独立最终验收；active board 与 High-risk merge 尚未声明。见 [`validation/issue-6-acceptance-plan.md`](validation/issue-6-acceptance-plan.md) 及 [`evidence/issue-6/`](evidence/issue-6/)。

MVP 只把一个固定分发安装到一个项目：

```text
.devflow/
  bin/devflow.py
  kit/devflow/
  distribution.json
  installation.json
  LICENSE
  THIRD_PARTY_NOTICES.md
  METADATA.json
  config.json                 # 仅显式 init 后存在
.claude/skills/
  _shared/references/
  devflow-*/
```

不进行全局安装，不修改宿主设置，不安装插件，不修改 `.gitignore`，也不自动 commit/push。需要 Python 3.10+ 标准库；只有 configured init 和 `doctor --online` 需要 `gh`。

## 1. 从源码构建固定分发

当前没有 release artifact。在已审核的本地源码 checkout 中：

```bash
python3 -m devflow distribution build \
  --root . \
  --output /tmp/devflow-dist \
  --version 0.2.0 \
  --source-commit <完整40位commit>
```

`--source-commit` 必须等于仓库当前 checkout 的 `HEAD`。构建器读取精确 Git commit tree，不读取工作目录；未提交或未跟踪的 payload 修改不会进入产物。它拒绝 symlink、gitlink、特殊文件和 allowlist 外路径，不联网、不信任移动分支。产物只是本地固定构建，不是 release 声明。

校验已有分发：

```bash
python3 -m devflow distribution verify \
  --root /tmp/devflow-dist \
  --version 0.2.0 \
  --source-commit <完整40位commit> \
  --distribution-sha256 <独立取得的digest>
```

## 2. 预览与安装

默认 dry-run；实际写入必须 `--apply`：

```bash
python3 -m devflow install \
  --project-root /path/to/project \
  --source /tmp/devflow-dist \
  --version 0.2.0 \
  --source-commit <完整40位commit> \
  --distribution-sha256 <可选独立digest>

python3 -m devflow install ... --apply
```

已存在且不是“已证所有权且未修改”的目标会被拒绝。字节相同但没有既有所有权仍是冲突。相同 pin 且完整验证一致的安装是 no-op；不同 pin 或不完整/已修改安装必须走 `upgrade`，不能用 `install` 绕过。安装器与首次 Installation Manifest 使用 no-clobber，最后写 metadata；部分/未知结果会如实报告，不声称跨文件事务。

## 3. 独立初始化项目配置

安装不会创建 `.devflow/config.json`。

未完成模板：

```bash
python3 .devflow/bin/devflow.py init --template --apply --authorize-config
```

写入 `.devflow/config.template.json`，报告 `initialized: false`，不创建有效项目配置。

configured init 使用只读 `gh` repository facts，并要求显式策略：

```bash
python3 .devflow/bin/devflow.py init \
  --repository owner/name \
  --integration-branch main \
  --lifecycle-authority native_status \
  --classification-mode native_fields \
  --risk-field Risk \
  --apply --authorize-config
```

Repository ID/full name 来自实际观测的 GitHub 仓库，不猜测；生成对象由现有 config validator 校验。不会创建 label、field、project，也不修改 GitHub 状态；已有配置永不覆盖。

### 项目 CI 策略

项目 CI 触发与资源策略写在宿主项目现有规则/文档（例如 `AGENTS.md`、`CLAUDE.md` 或项目策略文档）及其 CI workflow 文件中。DevFlow SOP 只读这些内容；不要求新增配置字段、不强加单一 CI 策略，也绝不修改宿主 CI 配置。

不同项目可能在每个 PR、仅 Ready、特定路径、任意任务分支 Push（即使没有 PR）、PR 分支 Push 时运行完整 CI，或完全不运行。任何会触发 CI 的 PR 操作或远程分支 Push 之前，都要识别并报告宿主策略及可能的资源影响；不要把“没有 PR”等同于“没有 CI”。这是现有操作授权范围内的信息检查，不是新的授权门禁：不得重复询问已覆盖的授权。策略事实未知时如实报告；仅在需要判断是否符合策略时询问一个聚焦的事实问题；已知策略要求未覆盖授权时停止。Ready PR 与 Merge Ready 保持独立。

## 4. Doctor

本地只读：

```bash
python3 .devflow/bin/devflow.py doctor
```

报告 manifest/inventory/文件一致性、独立基线状态、配置状态、静态 Skill/reference 链接、journal 状态及可安全观测的本地宿主事实。不修复、不写入，不在目标项目产生 `__pycache__`。可用 `--baseline <distribution.json>` 与独立取得的 inventory 比较。

显式只读在线能力：

```bash
python3 .devflow/bin/devflow.py doctor --online
```

复用现有 identity、auth evidence、capability、config validation、authority 和 board 报告；不修改 GitHub、不扩大权限。Repository board 是否真正启用仍属于外部/Issue #6 事实。

## 5. 升级

升级必须同时提供目标分发和显式旧基线：

```bash
python3 .devflow/bin/devflow.py upgrade \
  --project-root /path/to/project \
  --source /tmp/devflow-dist-new \
  --version 0.2.1 \
  --source-commit <新完整SHA> \
  --prior-source /tmp/devflow-dist-old
```

或 `--prior-inventory <path>`。不会静默把项目本地 inventory 当作独立真实性证明。只替换已验证 owned 文件；只在目标不存在时新增；被移除的 owned 文件必须经过显式预览且旧 hash 匹配才删除。修改过的文件保留，并阻止“完整成功”声明。

已有项目保持其固定的项目本地 kit。新 distribution 和 CLI 修复不会自动应用；必须从已验证 distribution 显式执行 `upgrade`，并在项目跟踪 `.devflow` 时提交升级结果。fresh clone 会继续使用该项目已提交的 kit，直到执行该显式升级。

## 6. 卸载

```bash
python3 .devflow/bin/devflow.py uninstall \
  --project-root /path/to/project \
  --prior-source /tmp/devflow-dist-old
```

只删除 path/role 合法且当前 hash 与可信基线一致的文件。修改/未拥有文件、`.devflow/config.json`、Task Manifests、任务文档、`AGENTS.md`、`CLAUDE.md`、settings、用户 Skills 和 Git 历史均保留。preview 会列出受影响的父目录；实际删除不删除任何目录，因此空的受管目录和 `.devflow` 都会保留，报告为 `directories_preserved: true`。若有残留，Installation Manifest 与恢复 journal 保留，供后续显式对账。

## 7. 中断恢复

`.devflow/installation.pending.json` 是有限操作 journal，不是所有权。操作中断后：

1. 不要删除或认领状态不明的文件。
2. 运行 `doctor`，它会报告 `operation_incomplete`。
3. 检查报告的具体路径后，才用相同 pin 重跑相同操作。
4. `planned`/`attempted` 加 hash 匹配不构成创建证明；此类文件仍是 `unknown`。

同操作、同 pin 的显式恢复使用 `--resume-journal` 与 `--apply`：已完成项重新验证后跳过；planned 项仅在 pre-state 仍匹配时继续；attempted/unknown、用户修改或冲突状态停止并等待人工处理。install、upgrade、uninstall 都支持在 payload 与 manifest 状态全部重新验证后的 journal-only 完成。journal 不得登记 distribution metadata 或重复路径；被其他写入者改变的 journal 会停止操作，不会被覆盖。

## 8. Git 与 fresh clone

为保证可复现的项目本地 vendoring，可提交已安装的 `.devflow/` payload/manifest 与 `.claude/skills/` 树，并记录 version/source pin。只有项目明确希望版本化 policy 时才提交 `.devflow/config.json`；其中不得有凭据。不要提交 `installation.pending.json`。

Fresh clone 可以使用已提交的 vendored copy，或重新构建/取得固定版本后重装；都不依赖原机器目录。安装器从不 stage、commit、push 或修改 ignore 规则。

## 9. 限制

- 本环境没有 Python 3.10；测试在 Python 3.13.5 上执行。
- 在隔离宿主记录证据前，不声明 Claude Code discovery、invocation 或 shared-reference access 通过。
- Issue #6 证据覆盖 clean-host Feature/Bug 交付、fresh-agent 接续、共存探针及拟定 A01–A28 矩阵；active repository board 激活、Projects Status sync、High-risk merge/人工批准、公开仓库安全、其他宿主及物理跨机器恢复仍为 blocked/unexecuted/not claimed。
- Hash 只证明字节一致，不证明发布者真实性；请使用独立审核过的 source revision/pin。
