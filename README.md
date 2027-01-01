# Narthex

Narthex 是基于 [Zim Pro v0.5.4](https://github.com/magicstack-llp/zim-pro/tree/8591d52beeb5d1bc6f4f00dabcb20eb8ff85a458) 开发的本地知识查证系统。目标是让中文问题可以检索多语言离线 ZIM 资料，并把回答中的事实定位到对应的原文。

项目处于 P0 工程准备阶段。已有的阅读器、书库和问答来自上游。跨语言证据核验还在开发计划中，生成的回答需要打开原文复核。

- [开发计划和验收标准](docs/narthex/DEVELOPMENT_PLAN.zh-CN.md)
- [开发与上游同步](CONTRIBUTING.md)
- [Windows 源码部署与兼容性检查](https://github.com/Enoa-devteam/Narthex/pull/24) 与 [离线运行、模型配置和故障恢复](https://github.com/Enoa-devteam/Narthex/pull/25) 分别在对应 PR 中维护。使用相应功能前请核对当前分支是否已包含这些变更。
- [工作清单](https://github.com/Enoa-devteam/Narthex/issues)
- [原版说明](README.upstream.md) 仅供比对，其中的下载、镜像和安装命令指向原项目。

## 从源码构建

在干净克隆中使用 uv 和 Node.js 24。用独立环境保护已有部署。以下为 PowerShell 示例。

```powershell
$env:UV_PROJECT_ENVIRONMENT = ".venv-dev"
uv sync --frozen
npm --prefix web ci
npm --prefix web run build
uv run --frozen pytest
```

启动前设置 KIWIX_DATA_DIR 和 KIWIX_STATE_DIR，分别使用测试语料目录和新的状态目录。设置 KIWIX_HOST 为 127.0.0.1，再用 `uv run --frozen zim-pro serve` 启动。默认端口为 8080。开发环境不要直接指向有价值的原始书库。内置命令目前沿用上游命名。只在受控环境测试，离线验收进展见 [#3](https://github.com/Enoa-devteam/Narthex/issues/3)。

## 来源和发布

原作者 Kuldip Satpute 及 Zim Pro 贡献者。Narthex 的修改见 [变更记录](CHANGELOG.md)，代码沿用 [GPL-3.0-only](LICENSE)。书库和模型由用户自行提供，各自保留其许可。

当前 CI 只构建和检查，未设置 Narthex 的 PyPI、容器或 GitHub Release 发布目标。不要将上游包当作 Narthex 安装。
