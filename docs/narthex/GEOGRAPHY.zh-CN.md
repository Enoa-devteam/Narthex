# 地理馆藏与化学回归的隔离

从 [Kiwix 的 Wikipedia 目录](https://download.kiwix.org/zim/wikipedia/) 取下列两卷，分别用同名文件附加 `.meta4` 的 SHA-256 和字节数校验。使用专用空目录，勿复制到已有化学书库。两卷共 753,875,350 字节，模型、索引与运行输出另计。

|文件|字节数|SHA-256|
|---|---:|---|
|wikipedia_zh_geography_nopic_2026-12.zim|138945537|05928c220ef0009019739c4fe4a8603340fbec81023f47ade3348ee17d4e607a|
|wikipedia_en_geography_nopic_2026-10.zim|614929813|eb8e7c2d91fef97c3c6578c52b98894129afeaed58f1f2ec72543db2d61ad1e3|

PowerShell 可执行 `Get-ChildItem -LiteralPath .\atlas -Filter *.zim | Get-FileHash -Algorithm SHA256`。文件名和摘要必须同时核对。运行 `uv run --frozen pytest tests/test_geography.py` 检查字段边界。独立回放及原文核验由 #73 记录。

首个信息框中，海拔、面积、平均深度与最大深度分别取证。保留原始数字、单位和行列定位，括号中的第二单位不作另一来源。不从最高海拔推断海拔，不把列表邻行或不明年份混入读数。P4.11 已支持同一单元格内可核实的双端区间、峰名和高程基准，见[第八套实测](ACCEPTANCE-P4.11.zh-CN.md)。换算不一致、多个主体混杂、脚注嵌套和不确定数值仍需人工复核。
