# Narthex 开发入口

目标是从用户选定的本地 ZIM 给出可回到原文的回答。入口见[项目地图](docs/README.md)。

## Startup Workflow · 开始前

1. 核对用户目标、`git status -sb`、`git remote -v` 和 `git log -1 --oneline`。保留已有改动。origin 对应 Enoa-devteam/Narthex，upstream 用于比对 Zim Pro。
2. 读 [progress.md](progress.md)、[session-handoff.md](session-handoff.md) 和 [feature_list.json](feature_list.json)。分支快照可能落后，先核对目标 Issue 及 PR 当前状态和提交。
3. 从仓库根目录运行 `python scripts/check_docs.py`，再按改动选择[验证路径](docs/verification.md)。

## Scope · One feature at a time

每个分支聚焦一个 Issue，批量任务按用户指定顺序分别跟踪。只在隔离工作区做合并验证。不要提交书库、私有模型、原文、令牌、用户会话或本机配置。默认使用离线测试环境。候选、生成文本和模型记忆均不能代替可回查的证据。

## Verification Commands · Definition of Done

- 已完成依赖准备的 clean checkout 可用 `./init.sh` 或 `./init.ps1` 运行 lint、pytest、前端测试和 build。首次准备见[验证手册](docs/verification.md)。
- 记录测试命令、版本、结果和缺口。行为变化须补回归，模型或界面结论须有对应实测。仅能声称已经验证的层次。
- 以 PR 的当前提交检查 CI 和关闭关联。合并后再核对 main 工作流及 Issue 状态。评测失分保留在报告里，不以 CI 代替发布验收。

## End of Session · 交接

阶段变化时更新状态清单、进度和交接。保留未完成项与恢复命令，检查 git diff 和未跟踪文件。只释放本次启动的服务。
