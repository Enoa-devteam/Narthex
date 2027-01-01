# Windows 源码运行与 B01 验收

需要 PowerShell、uv 和 Node.js 24。第一次联网准备在当前工作树建立 `state/source-env`，选择 Python 3.14，按 uv.lock 和 web/package-lock.json 安装并构建。不要把历史评测目录作为工作树，也不要复用旧数据库。以下命令在仓库根目录执行。

```powershell
./scripts/start-source.ps1 -Prepare -Check
Copy-Item ./tests/fixtures/sample.zim ./state/source/data/
./scripts/start-source.ps1 -Check -Probe 'sample=Water'
./state/source-env/Scripts/python.exe -X utf8 -m pytest -q
uv run --no-project --python 3.14 --with libzim==4.1.0 python scripts/check_libzim4.py
```

最后一条单独取用 4.1.0，只有明确检出缺少 getResults 才算通过。生产锁为 3.13.1。升级时重新验证绑定、真实标题、全文、原文和问答检索，再决定是否放宽上限。API 单库或全部失败返回 503，部分成功的跨库结果包含 failed_books。正常空结果仍返回 200。

将两本化学包的副本放入 state/source/data，或用 -DataDir 指向专用资料目录。每个探针参数为去掉日期后缀的书 ID 和短查询。标题结果和全文前 20 项须有共同路径且能读到非空原文。全文数是估算值。

```powershell
$env:KIWIX_LOCAL_MODEL = 'narthex-e4b'
$env:KIWIX_LOCAL_CONTEXT = '12288'
./scripts/start-source.ps1 -Check -Probe 'wikipedia_zh_chemistry_nopic=钨','wikipedia_en_chemistry_nopic=Tungsten'
./scripts/start-source.ps1 -Port 8084
```

打开 http://127.0.0.1:8084 ，按 Ctrl+C 退出。启动器忽略 .env，检查实际导入路径，打印前端入口 SHA-256、依赖版本、书名、日期、UUID、当前有效提供方和模型。上下文是请求值，实际装载状态由 LM Studio 核对。-Check 构造应用并扫描，不启动后台任务。前端或锁文件变化后重跑 -Prepare。离线策略与 KIWIX_LOCAL_MODEL 生效依赖 P0-03，单独验收 P0-02 时请只用 -Check 或隔离网络，上游仍会预设云服务。
