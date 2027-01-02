# Narthex 进展记录

## Current State · 2027-01-02

基线 `4fed3b4`。P4.11 的 #104 至 #108 已依次合并。每次主分支 CI 和 Windows source 均成功，#99 至 #103 关闭。P4.12 从 #109 至 #113 开始。此记录是分支快照，实时状态以 [GitHub](https://github.com/Enoa-devteam/Narthex/pulls) 为准。

## Verification Evidence

[第八套报告](docs/narthex/ACCEPTANCE-P4.11.zh-CN.md)记录 300 次独立请求。首测正题 69/85、双语 8/15。引用定位 405/405，匹配参考 396/405。修复后单独复试，未改写分数。发布要求未满足。历史背景见[原始规划](docs/narthex/DEVELOPMENT_PLAN.zh-CN.md)。

## Next

按[功能清单](feature_list.json)核实 PR 进度。合并后追加一条包含日期、提交、受影响 Issue、验证结果与未决问题的记录。不要把后续复试追加成同一轮盲测。


## P4.12 · 开发分支快照

在 `4fed3b4` 上分离文档与五项功能。下表为审阅顺序。合并情况请直接打开链接核对。

| 任务 | 改动 | PR |
| --- | --- | --- |
| 工程文档 | 入口、状态、验证与交接 | [#114](https://github.com/Enoa-devteam/Narthex/pull/114) |
| [#109](https://github.com/Enoa-devteam/Narthex/issues/109) | 跨语言地名识别与候选召回 | [#115](https://github.com/Enoa-devteam/Narthex/pull/115) |
| [#110](https://github.com/Enoa-devteam/Narthex/issues/110) | 复合关系分解与多层语义验证 | [#116](https://github.com/Enoa-devteam/Narthex/pull/116) |
| [#111](https://github.com/Enoa-devteam/Narthex/issues/111) | 高相关候选证据的延迟淘汰 | [#117](https://github.com/Enoa-devteam/Narthex/pull/117) |
| [#112](https://github.com/Enoa-devteam/Narthex/issues/112) | 统计口径识别与多值事实裁定 | [#118](https://github.com/Enoa-devteam/Narthex/pull/118) |
| [#113](https://github.com/Enoa-devteam/Narthex/issues/113) | 第九套独立验收与双人裁定机制 | [#119](https://github.com/Enoa-devteam/Narthex/pull/119) |

文档分支在 Windows 上分别用 Git Bash 和 PowerShell 完整运行初始化检查。两次均为 650 项后端通过、1 项可选测试跳过、21 项前端通过、生产构建成功。组合测试使用含向量依赖的环境，验收结果独立记录在评测 PR。
