# 文档维护与交接

采用 [WalkingLabs 课程](https://walkinglabs.github.io/learn-harness-engineering/zh/)的仓库可追溯、分层入口和可复现验证思路。使用 [harness-creator](https://github.com/walkinglabs/learn-harness-engineering/tree/fe2c4ebd2010aa877b504e141437729296c934e8/skills/harness-creator) 初始化并按本项目改写。无需安装全局技能。

| 变更 | 同步位置 | 核对方法 |
| --- | --- | --- |
| 运行参数、目录或部署流程 | 根 README、对应部署手册 | 用临时状态目录运行探针 |
| 检索、证据或权限边界 | [架构](architecture.md)、对应操作手册 | 代码路径、失败样例和回归 |
| 新评测卷 | 题库 README、新报告与[索引](README.md) | 记录冻结提交、运行树、原始指标和开发复测 |
| 阶段切换 | [状态清单](../feature_list.json)、[日志](../progress.md)、[交接](../session-handoff.md) | 检查 GitHub 的 PR、合并提交和 Issue |

功能清单按阶段记录快照，多个在研任务分别对应独立分支。dependencies 表示启动前提。验收任务可以先冻结样本，组合实测应等相关实现就绪。状态为 not-started、in-progress、blocked 或 done。完成必须给出仓库内证据路径，依赖已完成，并在进度中说明验收缺口。历史报告只补勘误，另起报告记录新结果。

运行 `python scripts/check_docs.py` 检查本地链接、索引覆盖、状态与依赖。它不访问网络，不判断外链、段落锚点或技术结论。结构评分可用技能仓库中的 `node skills/harness-creator/scripts/validate-harness.mjs --target <项目路径>` 复现。需要实际运行测试来评价行为。
