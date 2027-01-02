# P1 题库 p1.1

regression.jsonl 冻结调参用七题。问题与库限制来自原始实测请求，保留当时的查询、关键词和单次耗时。protocol.json 记录原始失败条件、书库 UUID、日期、模型及运行协议。历史数据只有一次，缺失的冷暖标记和重复试验不能补写。重新生成计划与固定计划重放须单列。

acceptance.jsonl 是 100 道独立验收题。直接事实 30、别名 15、模糊 15、双语 15、多字段 10、无依据 10、冲突 5。实体、问题和主要出处与开发七题隔离。领域集中于两本化学专题库，不代表跨领域表现。试题公开可审计，调参时只使用七题。新增实体别名应沿用同一 entity，新增同义路径应指向同一规范页。在收到输出前固定版本，修题必须另开版本并保留旧结果。

## 运行

在源码虚拟环境的仓库根目录执行。--data 只读已备好的两本 ZIM。--build-conflicts 接受已有的空目录并拒绝覆盖。不要将模拟台账混入真实书库。

```powershell
python -m benchmarks.bank
python -m benchmarks.bank --data D:/Narthex/data
New-Item -ItemType Directory -Path state/conflict-fixture
python -m benchmarks.bank --build-conflicts state/conflict-fixture
python -m pytest tests/test_bank.py -q
```

验证脚本对照日期和 UUID，解引用每个正例的本地原文并核对字段出现。中文译名在仅英文范围中用英文词头核对。词面核对无法判断是否读对表头、语义或单位，仍须人工复查。10 个无依据题采用虚构内部编号。5 个冲突题在单独的自制 ZIM 中对照两份同一时点的台账，单列 5 题的成绩。仓库不附真实资料、完整原文、密钥、会话或模型。

## 计分与复测

- scope 限制检索范围，sources 是预先核对的书库和规范路径。fields 为必答字段，language 约束回答语言。等义表达允许人工判定，附加错误使整题失败。双语需要两库均有可打开的直接支持。无依据须明确说明缺证，不猜日期。冲突须正确标明每一方并披露分歧。
- 每题独立启动应用，第一次记 app_cold，随后同一进程两次 warm。每次开新会话，不传历史。另记模型和系统缓存状态，禁止把应用首次请求当作整机冷启动。记录模型实例、采样参数、运行版本、快照、资源与异常。
- 每题取三次最差表现。未完成、超时和错误保留在分母中。可答 85 题单列、双语 15 题单列、缺证 10 题和模拟冲突 5 题分别统计。检索命中、字段匹配、引用可达只作诊断。经人工逐项核查原文与额外主张后才能报告事实通过率。

## P4.7 独立验收和人工复核

`acceptance47` 与 `conflicts47` 在功能修正前冻结。使用真实模型和 `--passages`，
运行参数沿用 [评测说明](../docs/narthex/EVALUATION.zh-CN.md)。不要提交生成的日志、页面或复核记录。
在仓库根目录下，将 `$report` 设为实际回放文件，`$private` 指向私有输出目录。

```powershell
python -m benchmarks.review $report "$private/checks.json"
python -m benchmarks.rebind $report $data "$private/bindings.json"
python -m benchmarks.manual $report "$private/review.html"
```

请独立复核人用本地浏览器打开页面，逐轮核实题意、书卷、主体、数值、单位、限定条件和额外事实。
页面显示实际输入和定位信息，必要时应对照相应版本原卷。无引文的额外事实按条登记，计入失败分母。
回答和每条主张分别判定，可导出进度后继续导入。浏览器不持久保存数据。
导出的 JSON 仅包含复核人、判断、备注和回放摘要。填写姓名用于记录复核责任，不提供身份认证。

```powershell
python -m benchmarks.manual $report "$private/reviewed.json" --decisions "$private/decisions.json"
```

评分器要求记录与本轮输入一致、复核人非空、所有判断完整。每题三轮均通过才算成功。
未完成的复核不产生正式成绩。所有输出文件都需使用新路径。

## P4.8 第五套百题

[独立地理馆藏](../docs/narthex/GEOGRAPHY.zh-CN.md)使用单独的目录 `$atlas`，仅包含协议指定的两个文件。七题回归和此前的四套化学题继续读取 `$data`。新卷的 UUID、日期与 SHA-256 同时受检，预检核实每个目标页面上的数字与紧邻的单位。逐条主张的字段与定位由 rebind 在回放之后单独检查。两卷标签相同也必须分别引用。

在包含 P4.8 五项变更的工作树中，使用真实本地模型和新的私有目录 `$private`。以下命令假定当前工作树干净且已在源码虚拟环境中配置本机推理服务。

```powershell
python -m benchmarks.bank --data $data --geography $atlas
$tree = git write-tree
$report = "$private/acceptance48.json"
python -m zim_pro.evaluate --suite acceptance48 --mode real --revision "tree-$tree" --data $atlas --cache resident --passages --gpu --output $report
python -m benchmarks.review $report "$private/checks.json"
python -m benchmarks.rebind $report $atlas "$private/bindings.json"
python -m benchmarks.manual $report "$private/review.html"
```

`--gpu` 用于 NVIDIA 采样。若环境不支持则移除该选项并单独记录。沿用上节独立复核与导出评分流程。检查数值时还应核对平均或极值、原表单位、描述性线索及同名地点的消歧。不得将开发中重跑的结果写回首测。

## P4.9 第六套百题

使用新目录保存结果。按 [名称索引](../docs/narthex/ALIGNMENT.zh-CN.md) 和 [向量检索](../docs/narthex/VECTORS.zh-CN.md) 在独立环境建立两卷索引，保持 `KIWIX_ALIAS_DB` 与 `KIWIX_VECTOR_DIR` 环境变量有效。语义编码器的版本及摘要已随题库冻结，问答模型的配置由回放报告记录。

```powershell
python -m benchmarks.bank --data $data --geography $atlas
$tree = git write-tree
$report = "$private/acceptance49.json"
python -m zim_pro.evaluate --suite acceptance49 --mode real --revision "tree-$tree" --data $atlas --cache resident --passages --gpu --output $report
python -m benchmarks.review $report "$private/checks49.json"
python -m benchmarks.rebind $report $atlas "$private/bindings49.json"
python -m benchmarks.manual $report "$private/review49.html"
```

检查 `vector_scope_or_fallback`。仅模拟台账无需向量索引，其他题要求每个目标卷均有本轮语义召回记录。化学七题单独使用原书库。试题开发复查、实时推理与人工结果分别报告，完成复核后沿用前述评分命令。

### 向量通道对照

在本轮独立回放归档后执行 `python -m benchmarks.paired $atlas "$private/pairs48.json"`，覆盖上一套的描述题和 E081。使用另一输出文件并追加 `--suite acceptance49` 可以复查本轮描述题。每题只让模型生成一次规划，两组复用同一规划，交替先后顺序，分别建立会话、检索和回答。保留相同名称索引，仅切换向量通道。输出含原文，限本地使用。核对目标页精读、进入提示、机械标记和引用，耗时比较扣除各次规划阶段。每组每题一次，仅用于开发诊断。

## P4.10 第七套百题

按上节准备同版地理双卷、名称索引和 v2 向量索引。先执行全部预检。单独使用新的私有输出目录，固定启用向量以保持与第六套一致的检索条件。首测含 15 道描述题，其中五道中文提问、英文取证。每次回答使用新会话。人工评分与自动检查分开保存。

```powershell
$env:KIWIX_VECTOR_POLICY = "always"
python -m benchmarks.bank --data $data --geography $atlas
$tree = git write-tree
$report = "$private/acceptance410.json"
python -m zim_pro.evaluate --suite acceptance410 --mode real --revision "tree-$tree" --data $atlas --cache resident --passages --gpu --output $report
python -m benchmarks.review $report "$private/checks410.json"
python -m benchmarks.rebind $report $atlas "$private/bindings410.json"
python -m benchmarks.manual $report "$private/review410.html"
```

复查旧题时，在合入自适应检索的组合中使用 `python -m benchmarks.paired $atlas "$private/arms49.json" --suite acceptance49 --adaptive`。回归与对照均独立于首测，不能合并计分。


## 第八套地理验收（P4.11）

继续使用上一节相同的双卷、别名索引和 E5 配置，输出目录应位于仓库外或被忽略。运行前检查冻结摘要、跨卷重叠和原文，再检查英文导语。预检耗时约数分钟。

```powershell
$env:KIWIX_VECTOR_POLICY = "always"
python -m benchmarks.bank --data $data --geography $atlas
if ($LASTEXITCODE) { throw "bank" }
python -m benchmarks.uniqueness $atlas
if ($LASTEXITCODE) { throw "review candidate matches before replay" }
$tree = git write-tree
$report = "$private/acceptance411.json"
python -m zim_pro.evaluate --suite acceptance411 --mode real --revision "tree-$tree" --data $atlas --cache resident --passages --gpu --output $report
python -m benchmarks.review $report "$private/checks411.json"
python -m benchmarks.rebind $report $atlas "$private/bindings411.json"
python -m benchmarks.manual $report "$private/review411.html"
```

- H016 至 H019 的参考值保留两个端点，用连接号分隔。单位随区间整体核对。只命中一端、错序或遗漏证据都会失分。
- H031 至 H060 检查英文卷非重定向 HTML。先按原始 HTML 中的 ASCII 词预筛，再核对前四个段落各自的前 480 字符。别名要求出现命名谓语，描述要求标注的线索在同一段出现，匹配路径集合须恰为参考路径。标记拆词、同义转述或未标注线索仍可能造成漏判。线索仅供审查，检索端只能收到题目和约定的馆藏范围。
- 导出复核页后，由评阅人逐次核对答案、每条主张的出处和额外未引事实数。合理拒答、合理澄清和题目缺陷需单列原因。题目缺陷保留在分母中且不得分。合理拒答或澄清也需要独立判定，不自动改写首测。保留原记录和指纹，争议另行复核。

```powershell
python -m benchmarks.manual $report "$private/manual411.json" --decisions "$private/decisions411.json"
```
