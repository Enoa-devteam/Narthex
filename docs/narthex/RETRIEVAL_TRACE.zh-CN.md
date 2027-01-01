# 本地检索追踪

仅在离线模式的 POST /api/ai/ask 请求中设置 trace。默认 off。metadata 记录规划器输出的查询与关键词、候选书库 UUID、重点范围、逐次实际检索词和命中数、初排及加权分数、精读与淘汰原因。passages 额外保存经过提示词转义及预算截取的证据正文。只应在允许留存资料的本地评测库中启用。

GET /api/ai/chats/{chat_id}/traces 按回答 message_id 返回追踪。DELETE 同一路径清除当前会话追踪并保留回答。删除会话和成功重新生成会级联清理原记录。继承 AI 的管理员鉴权，必须等流结束后再读。未设置管理员令牌的本机服务不提供用户间隔离。删除是 SQLite 逻辑删除，不涉及备份或文件安全擦除。

- candidates 按 initial_rank 排列。weighted_rank 用于判断是否进入 shortlist。read_limit 与 book_read_limit 分别表示全局和单书上限。read_failure、empty、below_floor、duplicate_title、book_source_limit、source_limit 区分淘汰阶段。selected 表示入选检索结果。
- sources 仅包含生成请求中实际保留的证据，省略的编号见 omitted_for_budget。body 不含外层 source 标签。sha256 为脱敏前实际正文的 UTF-8 摘要。redacted 表示可读副本已脱敏。estimated_input_tokens 使用上游字符估算。普通聊天接口中的 240 字符 excerpt 只供展示。
- 追踪不收集配置对象、认证标头、历史消息、原始模型输出和隐式推理。启用后也不把单独的推理字段写入该条聊天记录。会替换管理员令牌及常见凭据格式，无法保证识别馆藏中的任意私密信息。查询和标题也可能敏感，勿上传追踪库。

## B02 复测

```powershell
python -m pytest tests/test_retrieval_trace.py -q
python scripts/replay_rank.py D:/Narthex/data/wikipedia_zh_chemistry_nopic_2026-12.zim
```

CI 使用从冻结计划提取的标题和初排分数复算加权及截断。第二条命令读取真实快照，对照 39 篇候选、钨初排第 25、加权第 26、精读上限 24。它不启动模型，不改变原检索策略。
