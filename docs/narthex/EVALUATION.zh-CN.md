# P1 离线回归

从源码仓库根目录在对应虚拟环境运行。默认使用小型 sample.zim、自制固定计划和模拟回复。评测进程内通过 ASGI 调用问答路由，使用临时数据库。评测期间替换固定模式的规划及生成函数，禁止在正在服务用户的 Python 进程内调用。一次只运行一个问题。

```powershell
$rev = git rev-parse HEAD
python -m zim_pro.evaluate --revision $rev --output state/smoke.json
python -m zim_pro.evaluate --suite regression --revision $rev --data D:/Narthex/data --output state/seven.json
python -m zim_pro.evaluate --suite regression --revision $rev --data D:/Narthex/data --compare state/seven.json --output state/recheck.json
```

CI 测试运行一次命中、一次缺证，各三次。真实快照七题依赖 #4 题库，可用 --bank 指向其 benchmarks 目录。打开两本指定 UUID 和日期的馆藏，复用历史查询及关键词。fixed 仅检查检索流程，未调用任何推理服务。合入 #5 后自动记录精读、送入生成请求的来源和输入估算。没有追踪时不推断这几个指标。

## 计算资源空闲后再做的实机测试

只对已经启动、已加载目标模型的回环服务使用 --mode real。Strata 模式先检查 /health 的服务类型及 loaded，再核对 /v1/models 返回的原始模型、别名、状态和上下文。探测与 --prepare 不调用 Strata 加载端点。真实提问需要后端推理，必须先确认资源可用。授权令牌可用进程变量 KIWIX_STRATA_API_KEY 传入，避免写入报告或命令历史。默认后端仍是 LM Studio。

```powershell
$env:KIWIX_LOCAL_ENGINE = "strata"
$env:KIWIX_LOCAL_PORT = "8080"  # 按本机服务实际端口填写
$env:KIWIX_LOCAL_MODEL = "<已核对的实例 ID>"
python -m zim_pro.local_model
python -m zim_pro.evaluate --suite regression --mode real --revision $rev --cache resident --data D:/Narthex/data --gpu --output state/real-seven.json
```

--suite acceptance 只支持 real，须在已合入 #4 的检出目录运行。真实库 95 题与独立自制台账 5 题分开启动。不得把验收结果用来调参。程序默认拒绝覆盖旧报告。包含答案的文件只留本机。

## 读报告

- 每题第一次是新建应用和 SQLite 后的第一个请求，随后两次预热请求。三次独立会话。app_cold 不代表整机或模型冷启动。另记 startup_ms，--cache 描述外部缓存条件。
- categories 中 questions 为题数分母，completed_all_trials 为三次均完成的题数。with_target 为存在预标注出处的题数，target_selected_all_trials 要求三次均选中全部目标。诊断通过只表示未命中当前自动错误规则。缺证题无目标，须独立人工核对拒答。不以词面命中替代事实或语言判定。真实模式全部标记待人工复核，factual_pass_rate 保持空值。
- trials 保存错误、字段缺口、引用编号、回读、精读和生成输入路径。各题保留最差耗时和失败原因。按最近秩计算首段文字、请求总时长、规划、搜索、抽取、生成和事后核对的 P50/P95。请求时长包括服务端存储，事后核对另计。固定计划模式的生成耗时仅为模拟开销。
- 内存是评测进程 RSS，每 50 毫秒采样。I/O 为进程计数差值。--gpu 选用 nvidia-smi 每秒读取显存占用最高的设备，含其他程序。缺少工具时为 null。外部模型服务的独立 RAM、独占显存和真实分词用量不能由这些值推算。
- --compare 要求题目、资料、模式、模型、追踪和缓存等条件相同，按题报告新增与消失错误及最差延迟差。真实运行失败与 smoke 断言失败返回非零。七题已有检索失败保留在报告，避免把已知缺陷从基线中删掉。
