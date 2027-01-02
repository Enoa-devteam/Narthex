# 本地混合检索

这是可选的 CPU 检索通道。问答不会下载模型。保持现有安装可不设置 `KIWIX_VECTOR_DIR`。

在独立的 Python 3.13 环境中执行 `uv sync --frozen`，再执行 `uv pip install numpy==2.6.0 onnxruntime==1.32.0 tokenizers==0.22.2`。后续重新同步项目可能清除这三项可选依赖。

从 [intfloat/multilingual-e5-small 固定版本](https://huggingface.co/intfloat/multilingual-e5-small/tree/614241f622f53c4eeff9890bdc4f31cfecc418b3/onnx) 将 `model_qint8_avx512_vnni.onnx`、`tokenizer.json` 放在专用目录。核对模型许可证和机器兼容性。编码器打开前检查两文件的固定 SHA-256。不要加载他人制作的未核验索引。

```powershell
$env:KIWIX_VECTOR_DIR = (Resolve-Path .\vectors).Path
python -m zim_pro.vectors $env:KIWIX_VECTOR_DIR $zh $en --threads 6
```

`$zh`、`$en` 为本地 ZIM 路径。构建时扫描正文条目，跳过原生重定向、HTML 刷新跳转、分类/模板/文件页和没有足够正文的页面。`e5-small-v2-48` 使用标题与前八段中首个至少 24 字符的段落，最长 48 个 token，按 attention mask 做均值池化并进行 L2 归一化。每卷生成一个按 UUID 命名的 NPZ，单条向量 384 个 float32，另需路径与标题。构建器会在临时文件完成后替换同名索引。更换模型、卷或分段规则需重建并重启应用。

使用上述环境中的应用进程。在离线问答中只检索当前范围内的重点卷。对每卷最多取八个结果，以双倍权重加入倒数排名融合，按书卷和路径去重。精读预算、标题保留位及原文校验继续生效。跟踪中的 vectors 记录耗时、分数和回退原因。首次加载模型和索引开销较大，进程最多缓存两卷。六秒超时后忽略晚到结果，后台计算可能短暂继续。缺依赖、索引缺失或不兼容时保留原检索。清除环境变量并重启即可关闭。

## 按需使用

未配置 `KIWIX_VECTOR_DIR` 时仍只做原生检索。配置后 `KIWIX_VECTOR_POLICY` 支持以下选择。

- `always` 保持已有行为，每次尝试语义检索。
- `off` 保留目录配置，跳过编码。
- `adaptive` 遇到描述、别称或缺少明确目标时尝试语义检索。只有问题中的原名都命中，且每个重点卷恰有一个对应候选时才跳过。精确标题不能替代原文验证。

修改后重启应用。跟踪记录 policy、reason、attempted、各卷状态和毫秒耗时。取消、超时、原有精读限制和回退继续生效。运行 `python -m benchmarks.paired $atlas "$private/arms.json" --suite acceptance49 --adaptive` 对照三个模式。共享一次规划，按题轮换三种执行顺序。另选前三题直接查询与前两题双语查询作为对照。结果包含私有原文，应保存在仓库之外或忽略目录中。
