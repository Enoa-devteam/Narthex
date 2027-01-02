# 离线跨卷名称索引

在源码虚拟环境中，`$zh` 和 `$en` 指向已授权的中、英文 ZIM 文件，`$private` 是私有工作目录。

```powershell
$env:KIWIX_ALIAS_DB = Join-Path $private "aliases.sqlite"
python -m zim_pro.alignment $zh $en $env:KIWIX_ALIAS_DB
```

构建器解析重定向链，以及中文导语明确标记的英文名。英文卷有对应标题时才添加双向检索提示。重建成功后替换指定的派生文件，请勿指向应用数据库。换卷后重新构建。查询按目标卷 UUID 过滤，排除多义映射，最多加入四个提示。源卷版本和路径记录于检索追踪的 `intent.aligned`。名称索引只提供检索词，不能证明翻译等价或单独支撑事实回答。

未配置时无需该文件。删除环境变量并重启服务即可停用。此次地理双卷生成 1,713 条英名映射和 118,405 条重定向提示。测试中“北冰洋”和 Arctic Ocean、“巴倫支海”和 Barents Sea 可双向查找。简繁异形或缺少标记的名称可能不命中。
