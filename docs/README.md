# Narthex 文档地图

从[产品入口](../README.md)了解用途。当前状态见[进展](../progress.md)，进行中的改动见[任务清单](../feature_list.json)。

| 要完成的工作 | 起点 | 完成时应看到 |
| --- | --- | --- |
| 在 Windows 准备并启动 | [源码部署](narthex/WINDOWS_SOURCE.zh-CN.md) · [离线与恢复](narthex/OFFLINE.zh-CN.md) | 测试卷的标题、全文和原文探针都成功 |
| 接入本机引擎 | [模型与评测配置](narthex/EVALUATION.zh-CN.md) · [验收操作](verification.md) | 实例、上下文和采样参数与记录一致 |
| 跟踪一次问答 | [架构](architecture.md) · [检索轨迹](narthex/RETRIEVAL_TRACE.zh-CN.md) | 能区分召回、精读、输入、引用与复核 |
| 配置多语言检索 | [名称对齐](narthex/ALIGNMENT.zh-CN.md) · [向量](narthex/VECTORS.zh-CN.md) · [地理馆藏](narthex/GEOGRAPHY.zh-CN.md) | 卷版本与索引对应，回退可观察 |
| 提交改动 | [贡献指南](../CONTRIBUTING.md) · [验证手册](verification.md) · [安全报告](../SECURITY.md) | 变更范围和验证证据可复查 |
| 接续开发 | [智能体入口](../AGENTS.md) · [交接](../session-handoff.md) · [维护约定](maintenance.md) | 可从新检出恢复 |
| 复现评测 | [题库说明](../benchmarks/README.md) · [评测配置](narthex/EVALUATION.zh-CN.md) | 能独立重建引用，并区分自动和人工结论 |

## 历史与基线

[最初开发计划](narthex/DEVELOPMENT_PLAN.zh-CN.md)保留设计动机和验收条件。[上游说明](../README.upstream.md)及[早期反馈](feedback/r1/README.md)仅用于溯源。

按卷查阅各轮结果。不同卷的难度、语言、语料和软件版本可能不同。

- [第 1 套 · v0.1](narthex/ACCEPTANCE-v0.1.zh-CN.md)
- [第 2 套 · P4.5](narthex/ACCEPTANCE-P4.5.zh-CN.md)
- [第 3 套 · P4.6](narthex/ACCEPTANCE-P4.6.zh-CN.md)
- [第 4 套 · P4.7](narthex/ACCEPTANCE-P4.7.zh-CN.md)
- [第 5 套 · P4.8](narthex/ACCEPTANCE-P4.8.zh-CN.md)
- [第 6 套 · P4.9](narthex/ACCEPTANCE-P4.9.zh-CN.md)
- [第 7 套 · P4.10](narthex/ACCEPTANCE-P4.10.zh-CN.md)
- [第 8 套 · P4.11](narthex/ACCEPTANCE-P4.11.zh-CN.md)
