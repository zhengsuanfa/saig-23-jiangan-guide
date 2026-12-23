# 验收矩阵 · 江岸听街（SAIG #23）

每个可操作控件：控件 → 方法 + URL → 请求/响应 → 数据库表/文件 → 异常处理 → 测试编号。
测试编号：
- 后端 `backend/tests/`：U 单元、A API 契约与集成、J 评委、S 真实语音、F 故障注入、Z 限流、L SAIG 网关（假传输层）、R 真实 SAIG（仅 test-real）。
- 浏览器 `frontend/e2e/`：E 产品、J-E 评委页、R 响应式、M 动效。

运行方式：
- 全部可执行测试由 `scripts/test-all.sh` 一次运行，不产生付费调用。
- 在线来源复核和真实 SAIG 网关用例由 `scripts/test-real.sh` 单独运行。

## 产品（游客）

| 画面 · 控件 | 方法 + URL | 请求 → 响应 | 数据库 / 文件 | 异常与边界 | 测试 |
|---|---|---|---|---|---|
| 01 目录 · 列表 | GET `/api/v1/buildings` | — → `[{id,name_zh,search_alias_en,image,…}]` | building, alias | 网络失败 → 错误卡 + 重试 | A03, E01 |
| 01 目录 · 搜索 | GET `/api/v1/buildings?q=` | q（中/英/拼写变体）→ 命中列表或空 + 范围外说明 | alias, other_site | 范围外名称 → “不在收录的 10 栋中” | A04, U13, E01 |
| 01 目录 · 播放 / 行内播放 | POST `/api/v1/speech/synthesize` {kind:narration} → GET `/api/v1/audio/:id` | → audioId、sha256、分段时间、engine（doubao / macos_say）、mode → WAV 字节（支持 Range） | audio；`var/<env>/files/audio/`；豆包逐句缓存 `files/tts-cache/`；`tts_calls` | 豆包失败 → 本机语音并返回 fallbackFrom/fallbackReason；两者都不可用 → 502/504/429；24 h 到期清理 | A13, S03, F04, E02, V02, V03, V05, V10 |
| 01 目录 · 出处清单 | 前端路由 `/sources`、`/sources/S-JA-LIST` | GET `/api/v1/sources` | source, evidence | — | A12, R* |
| 02 讲解 · 文本同步 | GET `/api/v1/narrations?building_id=&lang=` | → segments[{text, fact_id, citations}] | narration_segment, fact_evidence | 未知楼 → 404 | A05, E02 |
| 02 讲解 · 讲稿由模型生成 | 同上 | 首次请求时大模型依据该楼全部已核验事实写讲稿，每句列事实 id，服务器按问答同一套核对规则逐句检查（`narration_gen.py`）；修正一轮后仍不合格的句子删掉；合格句不足 3 句、模型未配置或调用失败时用预写讲稿。返回 generation{source: model/prewritten, model, reason}，页面 `script-source` 行写明 | narration_cache（按楼、语言、知识库版本、模型缓存），narration_segment | 模型失败 → 预写讲稿并标明 | L21, L22 |
| 02 讲解 · 播放/暂停、±15 s、语速、进度条 | 本地单一播放器（`audio.ts`） | — | — | 切楼/离开页面释放，不叠音 | E02 |
| 02 讲解 · 引用 [n] | 路由 `/sources/:id?evidence=&fact=&from=` | GET `/api/v1/sources/:id` | evidence | 返回仅接受站内路径 | E02, E03 |
| 03 问答 · 键盘提问 | POST `/api/v1/questions`（Idempotency-Key） | {question, building_id, lang, conversation_id?} → {answer, language, status, claims, citationIds, sources, …} | conversation, turn, citation | 422 校验；重复提交同 key 只生成一个回答；网络失败 ≠ 暂无确切资料 | A07, A08, A10, A11, E03, E08 |
| 03 问答 · 澄清按钮 | POST `/api/v1/questions` {focus_building_id} | → direct | turn | 两楼并提 / 泛称“银行” | U08, U09, E05 |
| 03 问答 · 追问代词 / 切楼 | 同上（conversation_id） | → contextReset 提示 | conversation | 切楼清空上下文 | U07, U14, E05 |
| 03 问答 · 按住说话 / 点按录音 | 浏览器 MediaRecorder → POST `/api/v1/speech/transcribe`（multipart） | 音频 → {text, lang, engine, transcriptId} | transcript（只存文字与音频哈希）；原始音频处理完即删 | 拒绝麦克风/不支持 → 键盘；413 过长、415 类型、504 超时、503 未配置；可取消；点按结束录音只结束一次，不再误报“录音太短”（2026-12-19 录视频时发现，E06 增加断言） | A15, S01, S04, F02, F03, E06, E07 |
| 03 问答 · 识别稿编辑 / 发送 / 重录 | POST `/api/v1/questions` {input_mode:voice, transcript_id} | → 回答 | turn | — | S01, E06 |
| 03 问答 · 朗读回答 | POST `/api/v1/speech/synthesize` {kind:answer, turn_id} + 对话令牌 | → audioId、engine；页面在回答卡底部标明“语音：豆包语音合成（云端）/ 本机语音（原因）” | audio | 他人令牌 403 | S02, E06, V02 |
| 02 讲解 · 语音来源说明 | 同上 {kind:narration} | `audio-engine` 行写明由谁朗读；回落时写原因 | — | — | E02, V05 |
| 03 问答 · 历史 / 清除 | GET/DELETE `/api/v1/conversations/:id`（X-Conversation-Token） | → turns | conversation, turn | 无令牌 401、错令牌 403 | A09 |
| 05 暂无确切资料 · 你可以问 | POST `/api/v1/questions` | → unknown，无引用；建议问题可直接再问 | turn | 诱导编造、精确到时分、鬼故事、原因臆测 | U11, U27, E04 |
| 05 暂无确切资料 · 拒答说明点名的槽位 | POST `/api/v1/questions` | 说明里点名的槽位必须与所问一致（现状用途/原始用途、高度/层数、入住人物…），识别不出或多个槽位时用通用拒答 | — | 楼名中的词（Hotel、药房）不作为槽位线索 | U30–U33 |
| 03 问答 · 游客常问项 | POST `/api/v1/questions` | 建成年份、设计者、原/现用途、风格、层数/高度、曾用名、后来用途按资料直答；报道年份与名录“时代”栏不同时并列给出 | knowledge.json（supplement-visitor.json） | 英文别名（Panoff Mansion、Jianghan Hotel、St. Joseph's）、“X 是什么？”概览、询问人物私生活一律拒答 | U35–U42 |
| 03 问答 · 回答路径标注 | POST `/api/v1/questions` {engine: auto/rule/saig} | → generation{path, nlu, compose, model, llmCalls, llmLatencyMs, llmRequestIds}，requestId；path=saig 为模型判断楼栋并写出回答，rule_fallback 为改用规则路径 | turn（generation 随轮次保存）；llm_calls | SAIG 不可用/超时，或没有能通过核对的句子 → rule_fallback 并标明 | L09–L20, R02–R05 |
| 05 暂无确切资料 · 拒答只说本导览的资料 | 同上 | 说明句只能说“本导览收录的资料里没有……”或“本导览只收录江岸区 10 栋老建筑……”；资料说法不一时说“说法不一”并列出各条 | turn（generation.compose.dropped 记录被删的句子和原因） | 说成“没有公开记载”、把说法不一说成没有记载、英文回答混入中文句子 → 先让模型重写，仍不合格即删除 | L23–L26 |
| 03 问答 · 模型主导回答 | 同上 | 模型先判断问哪栋楼（可澄清、可识别未收录地点），再拿到该楼全部已核验事实，自己判断能否回答并写出每一句，包括拒答、前提更正和反问；当前所在楼的回答与判断楼栋同时写，楼栋不同则作废重写 | turn.retrieval（candidate_fact_ids、fact_ids、rewritten） | 不带引用的句子只能拒答/更正/确认/反问：不得含数字、引号、人名、“据说”类说法或问题与楼名以外的内容；确认/更正问题里的数字必须与所引证据一致；几份资料说法不一时不得只引其一；不合格句先让模型重写一次，仍不合格即删除 | L10, L11, L15–L19 |
| 03 问答 · 最高级问法（最早/第一/最大） | 同上 | 资料有明确年份/事实时直答，并说明资料没有作出该排名判断 | — | 资料本身有“最早…”时照资料说 | U43 |
| 03 问答 · 句句可独立阅读 | 同上 | 不出现“该文同时称/此楼/The same report…” | knowledge.json 构建检查 | SAIG 写出回指句：先让模型重写，仍不合格即删除 | U44, L13 |
| 03 问答 · “什么时候”只用带日期的事实；同一摘录不重复 | 同上 | — | — | — | U46, U47 |
| 02 讲解 · 声场动效（three.js） | 前端按需 `import('./three-lite')` | — | — | 减少动态效果 / 无 WebGL / 加载失败 / 上下文丢失 → 静态图；页面隐藏、暂停、关闭动效即停；卸载释放 WebGL 上下文；不挡点击与焦点 | M01–M05 |
| 02 讲解 · 动效 开/关 | 本地 `localStorage jg.motion` | — | — | aria-pressed | M01 |
| 04 出处 · 查看原文 / 复制 / 返回 | 外链 `target=_blank rel=noopener` | — | — | 返回回到提问位置，问答保留 | E03 |

## 评委页 /judge

| 控件 | 方法 + URL | 请求 → 响应 | 数据库 / 文件 | 异常与边界 | 测试 |
|---|---|---|---|---|---|
| 首屏概览 / 系统状态 | GET `/api/v1/judge/overview`、GET `/api/v1/ready` | → 题号、评分、红线、模型/数据库/外部服务状态（付费服务显示“未配置”） | kb_meta | 无令牌可看 | A01, J02, J-E1 |
| SAIG 实测（只回复 SAIG OK） | POST `/api/v1/llm/probe`（演示令牌） | 固定提示 → {reply, model, latencyMs, requestId, upstreamId} | llm_calls | 每分钟 3 次；未配置/鉴权失败/上游故障分别显示 | L02, R01 |
| 下载测试材料（kit/questions/answer-key/cases/sources/sources-list） | GET `/api/v1/judge/materials/:name` | → 文件字节 + `X-Content-SHA256` | `docs/` 文件 | 非白名单 / 路径穿越 404 | J02 |
| 开始 5 分钟演示 | POST `/api/v1/judge/demos` | → {id, token} | demo_session | 每分钟限额 429 | J01, Z01, J-E2 |
| 一键加载样本 | POST `/api/v1/questions`（演示令牌） | 3 道真实提问 | conversation, turn（带 demo_id） | — | J-E2 |
| 一键重置本演示（需确认） | DELETE `/api/v1/judge/demos/:id?confirm=RESET` | → 计数归零 | 只删本 demo 的行 | 缺确认 409；他人演示 403 | J04, J-E2 |
| 剧本直达链接 | 前端路由 `?demo=` | — | — | — | J-E2 |
| 用例筛选 / 复制 / 在产品中问 | 前端 | GET `/api/v1/judge/cases` | `docs/fixtures/cases.json` | — | J-E1 |
| 文字单测 / 批量盲测 | POST `/api/v1/judge/runs`（Idempotency-Key）→ 轮询 GET `/api/v1/judge/runs/:id` → POST `/score` | 先执行冻结（只发问题）→ 再独立评分 | job, eval_run, eval_item, eval_verdict | 冻结前评分 409；重复创建同 key 同一批次 | J03, J06, J07, J-E2 |
| 语音单测 | 录音 → `/speech/transcribe` → 人工确认文字 → adhoc 运行 | → 需人工复核 | transcript, eval_item | 不标自动通过 | J05 |
| 导入评委新材料（CSV） | POST `/api/v1/judge/materials`（multipart）→ “执行这批新材料” | → 题数、sha256 → 运行结果全部“待人工” | judge_material | zip/GBK/缺列/超大 → 415/415/422/413 | J05, J-E3 |
| 人工复核 通过/不通过 + 备注 | POST `/api/v1/judge/runs/:id/reviews` | → 人工判定与自动判定分开显示 | eval_verdict | — | J03 |
| 导出 JSON / CSV / 可打印报告 | GET `/api/v1/judge/runs/:id/report?format=json|csv|html` | → 文件（含“示例分不是老师打分”、真实/沙箱标识、证据链接） | — | 不含令牌 | J03, J-E2 |

## 系统与非功能

| 要求 | 实现 | 测试 |
|---|---|---|
| GET /health、/ready、任务状态与取消 | `/api/v1/health`、`/api/v1/ready`、`/api/v1/jobs/:id`、`/cancel` | A01, A16 |
| 统一错误 + requestId | `{"error":{code,message,requestId,details}}`，响应头 `X-Request-Id` | A07, A18 |
| 限流 | 每 IP 每分钟（问答、语音、演示创建）→ 429 + Retry-After | Z01 |
| 幂等 / 防重复提交 | `Idempotency-Key` 对问题与评测批次 | A10, J06 |
| 并发 | 20 个并发独立提问；6 个并发重复提交 | A10, A11 |
| 任务恢复 / 退避 | SQLite 任务表；超时心跳重排；指数退避 | U16 |
| 重启后可查 | 对话与音频在重启后仍可读取 | F05 |
| 上游故障 ≠ 证据不足 | QA 崩溃 → 503 + status=unavailable；前端“网络故障，这不是暂无确切资料” | F01, E08 |
| 校验每句事实可追溯 | `compose.validate`：事实句必须是复核过的陈述，数字必须出现在证据中，否则降级为 unknown；SAIG 写的带引用句另经 `check_sentence` 逐句核对（数字、引号、专名、字词覆盖、无回指、点名建筑），句子没有说出其内容的引用会被去掉；不带引用的句子经 `check_note` 核对；没有一句带引用的句子通过时，改用规则路径作答 | U15, L09–L11, L13–L16 |
| 豆包 TTS 适配 | 请求体（model_id、PCM 24 kHz、enable_inline_tag=false、语速≠1 才带 voice_settings）、中英音色、JSON 行解析、拼接 WAV 且分句时间连续 | V02, V03 |
| 豆包 TTS 容错 | 401/403 不重试并回落；429 / rate_limit_error、5xx、超时有限重试；参数错误不重试；无 final 或流中报错判为异常；本地限流与并发上限；不留半写缓存 | V05–V08 |
| 豆包 TTS 计费控制 | 按“模型+音色+语速+采样率+文本”缓存，同句不重复请求；回落录音不冒充豆包，下次仍先试豆包；测试环境未显式开启时不发请求 | V01, V04, V10 |
| 豆包 TTS 状态与脱敏 | `/ready` 显示真实可用 / 已配置未调用 / 上游故障 / 未配置 / 本环境停用；Key 不出现在响应、`/ready` 与 `tts_calls` | V09, J-E1 |
| 豆包 TTS 真实调用 | `test-real.sh`：中文一句、英文一句，经真实接口合成，记录请求数 | VR01, VR02 |
| 豆包 ASR | 同一 Key 调用录音文件识别极速版返回 403 资源未开通（`evidence/volc/probe.json`），未接入；识别用本机 faster-whisper | 人工记录（探测 1 次） |
| 外部模型容错 | 超时、每题预算、并发上限、每分钟限流；401/403 不重试，429/5xx/超时有限退避；requestId 贯通；日志脱敏 | L01–L08, L12 |
| 拒答由模型判断，但不能夹带史实 | 模型判断事实能否回答；拒答必须以“暂无确切资料。/No reliable information is currently available.”开头（缺了由服务端补上），说明句不得含史实；“据说……”这类夹带一律删除 | L11, L15 |
| 序数不是排名；过细细节拒答 | “第一位客人 / 开业第一天 / 几号房”拒答且不带出处；“第一层”等序数不当作最高级 | U49 |
| 级别+年份、租界、年代问法 | 同时问级别和公布年份两项都答；“在哪个租界”只用写明租界的资料，否则说明缺“所在租界”；“多少年了 / date back”在无建成记录时用名录时代栏并保留说明 | U50 |
| 评分程序计入 SAIG 句 | 评委评分与盲测评分把 `generated` 句当作事实句，必须逐句带引用 | U48 |
| 来源页解析稳健 | 声明 UTF-8 但夹杂坏字节的页面按声明解码；畸形条件注释不吞正文 | U45 |
| 答案表防火墙 | 检索/问答代码不读取 answer-key；评测只发 question/lang/input_mode/transcript_id 与路径选择 engine | J03, J07 |
| 响应式与可达性 | 1440/1280/390/375/320 无横向溢出、触控目标 ≥ 40 px、键盘焦点可见 | R ×5 |
| 浏览器报错 | 每个 E2E 用例记录 console error、pageerror、失败请求、5xx，出现即失败 | E*, J-E*, R* |

## 人工复核（自动测试不覆盖）

- 语音识别与朗读的听感、口音、嘈杂环境（自动测试用 macOS `say` 生成的真实语音和 Chrome 假麦克风输入）。
- 原文链接在评委网络下能否打开（`scripts/test-real.sh` 只验证本机网络下的 HTTP 200 与逐字摘录）。
- 史实表述是否恰当、英文措辞是否准确；“待人工”的错误前提题需人工确认只在否定中复述了错误值。
- 视觉与设计稿的逐屏比对（截图见 `evidence/screenshots/`）。
