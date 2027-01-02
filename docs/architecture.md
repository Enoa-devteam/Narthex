# 从问题到原文

前端位于 [web/src](../web/src)。追踪离线问答先看 [API 流程](../src/zim_pro/api/ai.py) 中的检索、生成、核验与保存顺序。先检查数据是否进入下一个阶段，再调整模型。

| 阶段 | 实现 | 应检查的边界 |
| --- | --- | --- |
| 选择馆藏 | [intent](../src/zim_pro/intent.py) · [coverage](../src/zim_pro/coverage.py) | 用户明确的语言和书目范围优先。别名、重定向和翻译只辅助搜索 |
| 候选与精读 | [retrieval](../src/zim_pro/retrieval.py) · [reread](../src/zim_pro/reread.py) | 先查初排和读页上限，再看原文片段、同卷配额及去重 |
| 结构与排序 | [fields](../src/zim_pro/fields.py) · [geography](../src/zim_pro/geography.py) · [semantic](../src/zim_pro/semantic.py) | 原始单元格、主体、单位、上下限和限定词必须能共同回查。排序意见不能生成证据 |
| 模型输入与裁定 | [guard](../src/zim_pro/guard.py) · [verification](../src/zim_pro/verification.py) | 仅以实际进入输入的内容核验。区分检索中断、无命中、缺证、多解澄清和矛盾 |
| 重开与审计 | [evidence](../src/zim_pro/evidence.py) · [anchors](../src/zim_pro/anchors.py) · [重建](../benchmarks/rebind.py) | 卷身份、路径、原文片段和位置必须匹配。卷替换后不得静默跳转到新版 |

## 故障起点

- 没找到目标页时检查范围、检索词、向量版本和回退，再查看候选初排。
- 找到了却未引用时按顺序查看精读、选用、输入、截断和裁定。若来自同名或不同统计口径，先复核限定词。
- 引用无法重开时保留原卷版本和复现步骤。对照[轨迹说明](narthex/RETRIEVAL_TRACE.zh-CN.md)，共享问题报告时移除用户文本和原文。

模型服务、ZIM 和索引由部署侧提供。可写状态与只读测试语料分开，真实运行按[离线手册](narthex/OFFLINE.zh-CN.md)隔离。
