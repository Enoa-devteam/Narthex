# 开发验证手册

## 从干净检出开始

依赖准备需要 uv、Node.js 24、npm 和网络。先确认位于独立工作树。准备阶段会在该工作树创建环境，npm ci 会重新安装前端依赖。

```powershell
uv sync --frozen
npm --prefix web ci
./init.ps1
```

Bash 使用 `./init.sh`。两个入口都在第一项失败处退出。请为 [E5 可选依赖](narthex/VECTORS.zh-CN.md)另备环境，以免 uv 同步清除它们。只改文档时可独立运行 `python scripts/check_docs.py`，不需要模型、npm 或外部服务。

## 按风险补充验证

| 改动 | 验证 | 保存的证据 |
| --- | --- | --- |
| 后端、检索、裁定 | `uv run --frozen pytest` 并加边界测试 | 目标命令、测试数、失败样例、提交 |
| Web | `npm --prefix web test` 和 `npm --prefix web run build` | 类型检查、构建与界面结果 |
| 打包和启动 | [CI](../.github/workflows/ci.yml) 和 [Windows source](../.github/workflows/windows-source.yml) | 对应提交的工作流结果 |
| 问答与定位 | [原始七题](narthex/EVALUATION.zh-CN.md)、[独立验收](../benchmarks/README.md)、浏览器重启复查 | 模型实际设置、冻结协议、原文重建、未核实项 |

## Strata 本地实测

先由部署侧启动对应模型。下列示例使用预置的本机服务，端口和实例名应与健康检查一致。按[地理隔离](narthex/GEOGRAPHY.zh-CN.md)、[名称索引](narthex/ALIGNMENT.zh-CN.md)和[向量手册](narthex/VECTORS.zh-CN.md)准备卷及索引。使用独立输出路径，禁止覆盖已有结果。

```powershell
$env:KIWIX_LOCAL_ENGINE = 'strata'
$env:KIWIX_LOCAL_PORT = '8081'
$env:KIWIX_LOCAL_MODEL = 'qwen4-35b-a3b-compact'
$env:KIWIX_LOCAL_TEMPERATURE = '0.1'
$env:KIWIX_LOCAL_REASONING = 'none'
$env:KIWIX_LOCAL_TIMEOUT = '120'
Invoke-RestMethod http://127.0.0.1:8081/health | Select-Object model,loaded
```

先确认工作树干净并记下 `git write-tree`，它只表示暂存区内容。用[题库说明](../benchmarks/README.md)预检、回放、复核。浏览器测试需要已构建的 web、可用的 Playwright Chromium 和原化学卷。将 `$data` 设为化学卷目录，`$private` 设为私有证据目录。

```powershell
$py = uv run --frozen python -c "import sys;print(sys.executable)"
python scripts/check_browser.py --python $py --data $data --output "$private/browser"
```

模型请求成功、自动检查通过、人工裁定通过和达到发布门槛分别记录。不能把指定路径提取当成端到端检索，不能用已知题复试改写首测。
