# Narthex 离线运行与故障演练

## 运行边界

源码进程默认绑定 127.0.0.1。第一次安装 Python、前端依赖和 LM Studio 属于准备工作。离线使用已经准备好的本地文件，复制资料后重启或调用 POST /api/library/rescan。未指定模型时，搜索和原文可独立使用。

离线时不启动目录调度、刷新、下载、构建、订阅、网络监测与远程队列。HTTP 接口按允许清单开放书库、检索、会话和本机问答等功能。MCP 不注册 start_update。旧库的提供方、密钥及联网选项仍在原库中，离线读取时应用临时配置，恢复在线模式会再次使用原配置。已有会话保留。网页限制自动加载的来源，阅读器禁用脚本、子框架和表单。需要脚本的交互式 ZIM 可能无法正常显示。用户主动打开外部链接和其他程序自身联网不属于进程策略覆盖范围。

确需维护时，停掉阅读服务，在独立的目录和状态库中显式指定 KIWIX_OFFLINE=false 重启。此时恢复上游行为，可能启用云服务、自动同步和下载。维护后关闭该进程，仅将审核过的资料复制到离线目录，并从环境中移除该变量。请勿让两个进程共用可写状态。容器镜像显式监听容器内部全部网卡，应只映射到宿主回环。容器回环不通宿主 LM Studio，本阶段的模型验收以 Windows 源码为准。

## Windows 与 LM Studio

以下命令结合 P0-02 的启动器，在已完成 -Prepare 的工作树中运行。启动器忽略 .env，请使用同一个 PowerShell 窗口设置进程变量。模型键可用 lms ls 核对，实例别名可用 lms ps 核对。样例仅供已装有对应模型的机器使用。

```powershell
$env:KIWIX_OFFLINE = "true"
$env:KIWIX_LOCAL_PORT = "1234"
$env:KIWIX_LOCAL_KEY = "google/gemma-4-e4b"
$env:KIWIX_LOCAL_MODEL = "narthex-e4b"
$env:KIWIX_LOCAL_CONTEXT = "12288"
$env:KIWIX_LOCAL_TEMPERATURE = "0.1"
$env:KIWIX_LOCAL_REASONING = "none"
$env:KIWIX_LOCAL_TIMEOUT = "120"
./state/source-env/Scripts/python.exe -m zim_pro.local_model --prepare --gpu 0.4 --ttl 1800
./state/source-env/Scripts/python.exe -m zim_pro.local_model
./scripts/start-source.ps1 -Port 8084
```

默认只探测，显式 --prepare 才调用 lms，尝试启动本机服务并加载清单中已有的指定模型。不会主动下载、替换同名异模型、卸载其他实例或停止共享服务。已有实例沿用其实际上下文。TTL 单位为秒。只读探测和每次提问均检查 LM Studio 原生清单 /api/v1/models 的 loaded_instances，生成仅发往同端口 /v1/chat/completions。使用 HTTP 回环地址，不继承代理或跟随重定向。只信任本机由自己管理的 LM Studio 服务，此处没有对进程身份做认证。未指定 KEY 时只能按别名匹配。其他模型可以省略 KIWIX_LOCAL_REASONING。

## 诊断与恢复

GET /api/ai/local 和命令行返回 state、detail 以及服务报告的 context。ready 表示选中的实例已载入，推理结果仍需单独验收。检查上限 5 秒，规划默认最多 25 秒，生成超时由 KIWIX_LOCAL_TIMEOUT 控制。无法规划时使用原问题继续检索，生成故障通过流式 error 返回，不自动尝试其他模型。

| 状态 | 处理 |
|---|---|
| unconfigured、cli_missing | 检查环境变量和 lms 的 PATH |
| unreachable、port_conflict、unauthorized | 核对回环端口、服务类型与访问设置，不要终止未知进程 |
| model_missing、alias_missing、alias_conflict | 检查本地清单，选择空闲别名或重新 --prepare，点击 Check again |
| vocabulary_missing、resource_exhausted | 检查本地词表文件、空闲内存和显存，降低上下文或 GPU 分配后重试 |
| timeout、model_error | 核对服务日志与负载，等待或调整上限。生成中途异常可重新提问 |

## 复测

1. 在独立环境执行 `python -m pytest tests/test_offline.py -q`。覆盖空库、已有云配置、端口异常、重定向、词表缺失、别名变更、资源不足、生成与恢复。继承的联网功能测试显式使用维护模式。
2. 对浏览器只放行应用回环来源。服务进程使用不可达代理并限制网络到回环，挂载两个化学资料副本，在 Ask 页提问并核对 SSE 的 done 和 error。检查网络记录，在 Search 页查询“钨”，打开原文核对 74。
3. 将实例别名改为未载入的名称，重启应用，确认提示 alias_missing、能进入检索并读到原文。恢复后点击 Check again。关闭测试专用实例或等 TTL 到期，保持原有实例不变。
4. 这组测试验证应用路径。独立的整机禁网、断网冷启动、全量语料和主机流量审计属于 P6。
