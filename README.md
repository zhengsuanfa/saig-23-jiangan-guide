# 江岸听街 · 江岸老街故事讲解智能体

**SAIG #23　/　T04 文化创意与内容**　·　江岸区墨以文化

[题目及评分](BRIEF.md)　·　[评委手册](JUDGE.md)　·　[5 分钟演示稿](docs/DEMO-5MIN.md)　·　[出处清单](docs/sources-list.md)　·　[验收矩阵](docs/ACCEPTANCE.md)　·　[API 与错误码](docs/API.md)　·　[测试与证据](evidence/README.md)

游客站在老房子前选一栋楼，听一段讲解，再用中文或英文（打字或说话）追问。每一句史实都能点回政府公开原文；资料里查不到的内容，回答“暂无确切资料”，不编造。

本仓库是**可在本机运行的完整实现**：React 前端（5 个产品画面和独立的 /judge 评委页）、FastAPI 后端、SQLite 数据库与迁移、可恢复任务 worker、本机语音识别与合成、单元/集成/契约/浏览器端到端测试。只在本地运行，没有部署到任何地方。

## 环境要求

- macOS：朗读用系统自带的 `say`，测试用 `afconvert` 生成音频。
- Python 3.9+（`python3`）。
- Node.js 20+ 和 npm。如果 Node 装在 `~/.local/node/bin`，脚本会自动加入 PATH。
- Google Chrome：浏览器端到端测试用（Playwright 使用 `channel: chrome`）。
- 磁盘约 800 MB：Python 依赖约 230 MB，前端依赖约 90 MB，ASR 模型约 470 MB。

## 一次初始化、启动、停止、重置

从新的工作副本开始，在仓库根目录依次运行：

```bash
./scripts/init.sh
```

`init.sh` 会依次：复制 `.env.example` 为 `.env`（仅在 `.env` 不存在时）、建 Python 虚拟环境并按锁文件安装依赖、`npm ci`、下载 ASR 模型（只在首次）、迁移数据库并导入知识库。

```bash
./scripts/start.sh
```

```bash
./scripts/stop.sh
```

```bash
./scripts/reset-demo.sh
```

- `start.sh`（默认 dev）在后台启动 API、worker 和前端，日志与 pid 写在 `var/dev/run/`。
- `stop.sh` 只停止 pid 文件里记录的、本项目启动的进程。
- `reset-demo.sh` 只清除演示数据：演示会话、对话、转写、评测批次、导入材料、任务和缓存音频，并重新导入知识库。它不会删除知识库或源数据。

| 入口 | 地址 |
|---|---|
| 游客产品 | http://127.0.0.1:5123/ |
| 评委页 | http://127.0.0.1:5123/judge |
| API 健康 / 就绪 | http://127.0.0.1:8123/api/v1/health · http://127.0.0.1:8123/api/v1/ready |
| OpenAPI 交互文档 | http://127.0.0.1:8123/api/v1/docs （机器可读：`docs/openapi.json`） |

### 开发与测试隔离

| 环境 | API | 前端 | 数据库与文件 |
|---|---|---|---|
| dev | 8123 | 5123 | `var/dev/`（`app.sqlite`、`files/`、`run/`） |
| test | 9123 | 6123 | 后端 pytest 每次用新的临时目录；E2E 用 `var/test/`（每次重建、跑完删除） |

两套环境的数据库、文件目录、任务队列（SQLite 里的 job 表）和端口互不共用。若 9123/6123 已被别的检出占用（例如另一份克隆正在跑测试），`test-all.sh` 会拒绝运行；可改用空闲端口：`TEST_API_PORT=7231 TEST_WEB_PORT=7232 ./scripts/test-all.sh`。`./scripts/stop.sh test` 停止测试环境；运行 `rm -rf var/test var/test-reports` 可清除全部隔离测试数据和报告，开发数据不受影响。

## 测试

```bash
./scripts/test-all.sh
```

```bash
./scripts/test-real.sh
```

- **`test-all.sh`**：依次运行后端 pytest，前端类型检查与生产构建，以及 Playwright + Chrome 的浏览器 E2E。
  - 后端 pytest 会在测试端口起真实的 uvicorn 与 worker，覆盖单元、真实数据库集成、API 契约、评委流程、本机 ASR/TTS 真实往返、故障注入和限流。
  - E2E 是真实点击、填写、上传、下载并解析，Chrome 假麦克风喂入 `say` 生成的真实语音。每个用例都会记录 console 报错、失败请求和 5xx，出现即判失败。
  - 报告写在 `var/test-reports/`。
- **`test-real.sh`**：真实服务补测，分三段。
  - 重新联网抓取全部来源页，逐字核对每条摘录。
  - 若已配置 SAIG，跑真实网关用例 R01–R05，并在 `var/test-reports/saig-real.json` 记下本次调用次数。
  - 报告火山引擎是否已配置（不论是否配置都不调用）。
- `test-all.sh` 不会发起任何付费调用：测试环境默认关闭 SAIG，网关相关用例 L01–L13 用测试内的假传输层。

独立盲测分两步，答案表绝不传给问答服务：

```bash
python3 scripts/run_blind.py --questions tests/blind2/blind-questions.csv --out evidence/blind2
```

```bash
python3 scripts/score_blind.py --frozen evidence/blind2/blind-frozen.json --key tests/blind2/blind-key.csv
```

- `run_blind.py` 只发送问题，并冻结真实回答。`--engine rule|saig` 指定回答路径。
- `score_blind.py` 是之后单独运行的评分程序。
- `scripts/eval_dual.sh <标签>`：基准 20 题与盲测集 1–4 在规则路径和 SAIG 路径下各跑一遍，全部冻结后再统一评分。SAIG 路径会产生付费调用。

最近一次实跑的数字见 [evidence/README.md](evidence/README.md)，盲测的完整过程（含修复前的失败）见 [evidence/BLIND-RESULTS.md](evidence/BLIND-RESULTS.md)。

## 怎样保证“每条史实有出处、不编造”

1. **知识库只收录公开资料。**
   - 来源共 40 个：江岸区和湖北省文物保护单位名录、国务院第八批国保通知、武汉地方志数字方志馆的《汉口租界志》《武汉市志》、武汉市政府网站及其转载报道、湖北日报、长江日报（长江网）、人民网、新华社、中国日报、中国网等官方媒体。
   - 每条证据是表格单行或单句的逐字短摘，带定位和 sha256；全部 131 条摘录都在线逐字核验过（`scripts/verify_sources.py`）。原站点已失效的方志和旧专题页，使用 Internet Archive 快照核验，来源记录同时写明原始地址。
   - 191 条事实各自关联明确的证据 ID，中英文表述共用同一个事实 ID；媒体报道或转述的说法，在陈述中写明出处（如“长江网2013年的介绍称…”“据报道中物业负责人介绍…”）。
   - 2026-12-19 补充的游客常问项（建成年份、设计者、原用途/现用途、风格、层数/高度、结构、曾用名）及取舍理由见 [docs/SOURCES-ROUND2.md](docs/SOURCES-ROUND2.md)。找不到可靠出处的项目（例如电话局和赞育药房的设计者）仍回答“暂无确切资料”。
2. **检索与生成分开。**
   - 先识别是哪栋楼和问的是什么属性。处理了别名、拼写错误、代词、比较对象，以及名录里其余 59 处“不在本导览范围”的建筑，再取出事实。
   - 回答只能由复核过的事实陈述拼成。
   - `compose.validate` 逐句检查：事实句必须正是复核过的陈述，句中每个数字都必须出现在证据摘录里，否则整题降级为“暂无确切资料”。
3. **会拒答的情形：**
   - 资料里没有的属性；
   - 精确到时、分、日或“第一块砖”这类细节；
   - 鬼故事、传闻、戏说人物；
   - 追问资料没写的原因；
   - 证据冲突无法化解。
4. **错误前提会被纠正。** 题目里写错的年份、级别、地址，按资料纠正并附出处。几份资料记载不一致时，如实说明“记载不一”，并列出各自的出处。
5. **网络或服务故障单独显示。** 显示为“网络故障 / 服务不可用”并提供重试，不会冒充“暂无确切资料”。
6. **大模型只帮忙理解问题和组织措辞，不决定内容。** 见下文“SAIG 大模型接入”。
   - 是否拒答、引用哪几条证据，仍由检索决定。
   - 模型写出的每一句都要逐句对照证据：数字、引号内文字、专有名词、字词覆盖，都必须能在该句所依据的摘录和陈述里找到。不合格的句子删除；删到不能覆盖全部事实时，退回复核过的陈述原句。
   - 每个回答都标明走的是哪条路径。

已知的资料差异在问答和出处页里如实呈现，不替资料下结论：
- 花旗银行大楼的国保公布年份：名录“公布时间”栏为 2019，湖北省资料备注为 2006 年并入第六批全国重点文物保护单位。
- 名录“时代”栏与建成年份不同（例如德明饭店、新泰大楼、景明大楼）。

## 语音

| 环节 | 实现 | 说明 |
|---|---|---|
| 录音 | 浏览器 MediaRecorder：按住说话，或点一下开始、再点一下结束 | 第一次使用会说明用途与保存方式；不支持或被拒时自动切到键盘 |
| 识别 ASR | 本机 faster-whisper `small`（CTranslate2 int8，CPU） | 服务端适配器 `backend/app/speech.py`；识别稿可修改后再发送 |
| 合成 TTS | 豆包语音合成（火山引擎 doubao-seed-tts-3.0，云端）；或 macOS `say`（Tingting 中文 / Samantha 英文，本机）。由 `TTS_ENGINE` 选择，豆包失败时自动用本机语音并在播放处标明 | 逐句合成后拼成一个 WAV，带分段时间，用于文字同步 |
| 播放 | 全局只有一个播放器 | 暂停、±15 秒、0.75–1.5× 语速、进度条；切楼或离开页面就停止，不会叠音 |

**隐私与保存：**
- 原始录音只在识别期间存在服务器临时文件里，识别结束立即删除；数据库只保存文字转写和音频哈希。
- 合成音频缓存 24 小时（`AUDIO_TTL_HOURS`），worker 每 10 分钟清理过期文件和超过 10 分钟的临时文件。
- 演示令牌 12 小时有效。
- 要清空全部演示数据，运行 `./scripts/reset-demo.sh`，或在评委页对本次演示“一键重置”。

## 外部服务

| 能力 | 提供方 | 环境变量 | 当前状态 | 说明 |
|---|---|---|---|---|
| ASR | faster-whisper（本机，开源） | `ASR_ENGINE`、`ASR_MODEL` | **真实，本机运行** | 免费，无需账号 |
| TTS（本机） | macOS `say` | `TTS_ENGINE`、`TTS_VOICE_ZH`、`TTS_VOICE_EN` | **真实，本机运行**；离线和降级路径 | 免费 |
| 大模型网关 | SAIG 网关（OpenAI 兼容 `/chat/completions`） | `SAIG_BASE_URL`、`SAIG_API_KEY`、`SAIG_MODEL` 及调参变量（见下文） | **真实可用**（本机 `.env` 已配置，2026-12-19 实测） | 付费；用户已授权本题接入 |
| TTS（云端） | 豆包语音合成（火山引擎） | `VOLC_TTS_API_KEY` 及可选变量（见下文） | **真实可用**（本机 `.env` 已配置，2026-12-19 实测） | 按字数计费；用户已授权本题接入 |
| ASR（云端） | 豆包录音文件识别极速版 | 同一个 `VOLC_TTS_API_KEY` | **未接入**：2026-12-19 用同一 Key 实测 1 次，返回 403 `45000030 requested resource not granted`（资源 `volc.bigasr.auc_turbo` 未开通）。识别继续用本机 faster-whisper | 开通需在火山引擎控制台操作，属付费资源 |

- `/ready` 和评委页如实显示每个外部服务的状态：真实可用 / 已配置未验证 / 上游故障 / 未配置 / 测试环境停用。
- 测试桩只出现在测试文件里（`test_failures.py` 注入故障，`test_llm.py`、`test_volc.py` 用假的网关）；业务代码里没有桩，也不会在服务缺失时返回演示结果。
- 密钥只放在被 gitignore 的 `.env` 里，不会进入前端、日志或报告。

## 豆包语音合成接入

**改动的文件**
- 新增：
  - `backend/app/volc_tts.py`：豆包 TTS 服务端适配器，唯一和豆包通信的地方；
  - `backend/migrations/0004_tts_calls.sql`：`tts_calls` 调用记录表（不存 Key，文本只记哈希和长度）；
  - 测试 `backend/tests/test_volc.py`（V01–V10，假的豆包接口，只在测试进程内）和 `backend/tests/test_volc_real.py`（VR01–VR02，真实调用）；
  - 探测脚本 `scripts/volc_probe.py`；浏览器取证 `frontend/tools/doubao-evidence.mjs`。
- 修改：
  - 后端 `speech.py`（引擎选择、逐句合成拼接、回落）、`main_services.py`（按实际引擎缓存）、`main.py`（`/ready`）、`config.py`；
  - 前端 `NarrationPage.tsx`、`AskPage.tsx`、`shared.tsx`、`JudgePage.tsx`、`ui.tsx`、`styles.css`；
  - `scripts/test-real.sh`、`.env.example`。

**怎样切换豆包和本机 say**
- `TTS_ENGINE=auto`（默认）：配置了 `VOLC_TTS_API_KEY` 就用豆包，否则用本机 say。
- `TTS_ENGINE=doubao`：要求用豆包；没配置 Key 时用本机 say，`/ready` 写明原因。
- `TTS_ENGINE=macos_say`：只用本机 say，不调用豆包。
- 改 `.env` 后重启 `./scripts/start.sh`。也可以临时覆盖：`TTS_ENGINE=doubao ./scripts/start.sh`。
- 本机 `.env` 现为 `TTS_ENGINE=auto`（主控 2026-12-19 改；旧版 `.env.example` 默认是 `macos_say`）。重启后 `/ready` 的 `checks.tts.engine` 为 `doubao`，评委页“语音合成”一行显示“豆包语音合成（云端）”。

**怎样调用**
- 前端只调用本服务：`POST /api/v1/speech/synthesize`（讲解 `kind=narration`、回答 `kind=answer`、任意文本 `kind=text`），返回音频的 `engine`（`doubao` / `macos_say`）、`mode`（`real-cloud` / `real-local`）、`sha256`、分段时间；`GET /api/v1/audio/:id` 返回真实 WAV 字节，带 `X-Content-SHA256`。
- 讲解和回答都逐句请求豆包（PCM 24 kHz），拼成一个 WAV，所以同步文字、暂停、±15 秒、语速、切楼停止、不叠音都和本机语音一样。
- 豆包失败时，同一段文字改用本机语音，返回 `fallbackFrom: "doubao"` 和 `fallbackReason.category`；页面上写“语音：本机语音（豆包语音暂不可用：原因）”。回落录音按本机语音的缓存键存放，下次仍会先试豆包。
- 请求体：`{"text", "model_id": "doubao-seed-tts-3.0", "output_format": {"format": "pcm", "sample_rate": 24000}, "enable_inline_tag": false}`，语速不是 1 时加 `voice_settings.speed`。`enable_inline_tag=false`，方括号按字面处理；出处角标 `[n]` 在送去合成前已经去掉。

**容错与计费控制**
- 单次超时、每句总预算、并发上限（默认 4）、每分钟限流（默认 120）都可配置。
- 401/403 不重试；429 和 `rate_limit_error` 按 Retry-After 有限重试；5xx、超时、网络错误有限退避重试（默认最多 2 次）；参数错误不重试。
- 每句按“模型 + 音色 + 语速 + 采样率 + 文本”缓存在 `var/<环境>/files/tts-cache/`（默认 7 天，`VOLC_TTS_CACHE_DAYS`），同一句话不会重复计费；整段音频另有 24 小时缓存。
- 测试环境默认停用豆包（`VOLC_IN_TESTS=1` 只在 `test-real.sh` 里设置），`test-all.sh` 不产生付费调用。
- 管理员预热 `POST /api/v1/admin/prewarm` 会合成全部 10 栋中英讲解；用豆包时会按字数计费，只在需要时手动触发。

**环境变量（只列名字）**
- 必填：`VOLC_TTS_API_KEY`（新版控制台的单个 API Key，不需要 `VOLC_TTS_APP_ID`）。
- 可选：`VOLC_TTS_BASE_URL`、`VOLC_TTS_MODEL`、`VOLC_TTS_VOICE`、`VOLC_TTS_VOICE_EN`、`VOLC_TTS_SAMPLE_RATE`、`VOLC_TTS_SPEED`、`VOLC_TTS_TIMEOUT_S`、`VOLC_TTS_BUDGET_S`、`VOLC_TTS_MAX_RETRIES`、`VOLC_TTS_MAX_CONCURRENCY`、`VOLC_TTS_RATE_LIMIT_PER_MIN`、`VOLC_TTS_CACHE_DAYS`、`VOLC_TTS_DISABLED`。

**真实测试结果（2026-12-19，doubao-seed-tts-3.0）**
- 探测（`scripts/volc_probe.py`，`evidence/volc/probe.json`）：TTS 以 PCM 格式返回 HTTP 200 和 105 KB 原始音频；ASR 极速版返回 403 资源未开通。
- 浏览器 → 本服务 → 豆包 → 播放（`evidence/volc/browser-evidence.json` 和两张截图）：
  - 景明大楼中文讲解 24 句由豆包合成，WAV 230 秒，下载字节的 sha256 与接口一致；播放、暂停（时间不走）、快进 15 秒都正常；页面标明“语音：豆包语音合成（云端）”。
  - 英文回答 3 句由豆包英文音色合成并播放。
  - 本次启动共 27 次请求，0 失败，浏览器报错 0。
- `test-real.sh` 的豆包用例见 `evidence/test-runs/SUMMARY.md`。

## SAIG 大模型接入

**改动的文件**
- 新增：
  - `backend/app/llm.py`：唯一的模型调用服务；
  - `backend/app/saig_qa.py`：问题理解和受约束措辞；
  - `backend/migrations/0003_llm.sql`：`llm_calls` 调用记录表；
  - 测试 `backend/tests/test_llm.py`（L01–L13）和 `backend/tests/test_saig_real.py`（R01–R05）；
  - `frontend/tools/saig-evidence.mjs`。
- 修改：
  - 后端 `qa.py`、`retrieval.py`、`compose.py`、`main.py`；
  - 评测 `judge.py`、`worker.py`；
  - 脚本 `scripts/test-real.sh`、`scripts/_env.sh`、`scripts/run_blind.py`、`scripts/score_blind.py`、`scripts/export_benchmark.py`；
  - 前端 `api.ts`、`AskPage.tsx`、`JudgePage.tsx`；
  - `.env.example`。

**怎样启动**
- 在被 gitignore 的根目录 `.env` 里填好 `SAIG_BASE_URL`、`SAIG_API_KEY`、`SAIG_MODEL`，然后照常运行 `./scripts/start.sh`。
- 开发模式下，如果环境变量和 `.env` 都没有密钥，启动脚本会在关闭回显的情况下尝试读取 macOS 钥匙串项 `SAIG-2026-Claude-Code`（账户 qidu），读不到就当作未配置。
- 测试环境默认关闭 SAIG（`SAIG_IN_TESTS=1` 才打开），所以 `test-all.sh` 不产生付费调用。

**怎样调用模型**
- 前端只调用本服务。
- 问答接口 `POST /api/v1/questions` 的 `engine` 字段：
  - `auto`（默认，SAIG 可用时使用 SAIG）；
  - `saig`（要求走 SAIG，失败则回落并标明）；
  - `rule`（只用规则）。
- 回答里的 `generation.path` 说明实际走的路径：`saig`（SAIG 组织措辞，每句已核对）、`saig_nlu_template`（SAIG 只参与理解问题，措辞用复核陈述）、`rule_fallback`（SAIG 不可用或超时，回到规则）、`rule`。同一处还记录了调用次数、耗时和 requestId。
- 连通性自检：`POST /api/v1/llm/probe`，需要演示令牌，每分钟限 3 次。只能发送固定提示“只回复 SAIG OK”。评委页的“SAIG 实测”按钮就是走这条链路。
- 调用记录：`GET /api/v1/llm/calls`，需要演示令牌。不保存密钥，提示词只记哈希和长度。

**怎样切换模型**
- 改 `.env` 里的 `SAIG_MODEL`，若换了网关再改 `SAIG_BASE_URL`，然后重启。
- 网关需兼容 OpenAI `/chat/completions`，并支持 `response_format: json_object`。不支持时会自动去掉该参数重试，并用 schema 校验加有限次修复兜底。

**生产环境变量（只列名字）**
- 必填：`SAIG_BASE_URL`、`SAIG_API_KEY`、`SAIG_MODEL`。
- 调优：`SAIG_TIMEOUT_S`、`SAIG_BUDGET_S`、`SAIG_QA_BUDGET_S`、`SAIG_MAX_RETRIES`、`SAIG_MAX_CONCURRENCY`、`SAIG_RATE_LIMIT_PER_MIN`、`SAIG_JSON_MODE`、`SAIG_MAX_REPAIRS`、`SAIG_TEMPERATURE`。
- 开关：`SAIG_DISABLED`；`SAIG_IN_TESTS` 仅测试用。

**容错**
- 单次超时、每题总预算、并发上限和每分钟限流都可配置。
- 401/403 判为鉴权失败，不重试；429 按 Retry-After 有限重试；5xx、超时和网络错误有限退避重试。
- 每次调用都带 `X-Request-Id`，并记录上游 id。日志已脱敏。

**真实测试结果（2026-12-19，qwen4-max）**
- 浏览器 → 本服务 → SAIG 的链路实测：回复 “SAIG OK”。脱敏证据见 `evidence/saig/probe.json` 和两张截图。
- `test-real.sh` 中 R01–R05 5/5 通过，本次网关调用 6 次（`evidence/saig/test-real-saig.json`）。
- 双路径评测（ab0a990，`scripts/eval_dual.sh r4`）：

  | 集合 | 规则路径 | SAIG 路径 |
  |---|---|---|
  | 基准 20 | 20/20 | 20/20 |
  | 盲测集 1（已非盲测） | 35 通过，1 待人工 | 35 通过，1 待人工 |
  | 盲测集 2（已非盲测） | 30/30 | 30/30 |
  | 盲测集 3（已非盲测） | 16/30 | 16/30 |
  | 盲测集 4（已非盲测） | 21/30 | 21/30 |

  - 两条路径的越界作答都是 0。
  - 盲测集 3 有 12 题、盲测集 4 有 7 题只差答案表指定的来源，仍计为失败。
  - SAIG 路径共 146 题，网关调用 236 次，单题耗时中位数 7–10 秒。
- **盲测集 4 首跑（真盲测，580ba50）**：SAIG 路径 18/30。规则路径 14 通过、6 题被本服务限流阻塞；同一代码补跑为 18/30。详情见 [evidence/BLIND-RESULTS.md](evidence/BLIND-RESULTS.md)。
- 自动判定只核对客观项，不是老师打分，也不预示现场成绩。

## 评审演示视频

`scripts/video/` 是录制评委演示视频的工具。它来自同一团队的视频工具包，按本项目改写过：配色、目录分组、Python 代码高亮、对照推送分支、麦克风参数。录制脚本是 `scripts/video/q23.mjs`，全片约 4 分钟，按评委评分表分 7 段：

1. 产品介绍
2. 本地文件夹
3. 前后端代码
4. Git 与 GitHub
5. 完整演示
6. 亮点
7. AI 使用声明

```bash
node scripts/video/q23.mjs --slides     # 只把自做页面渲染成 PNG，看版面（不启动服务、不调用付费接口）
node scripts/video/q23.mjs --preview    # 系统语音预览：完整走一遍，输出 提交视频/预览/
node scripts/video/q23.mjs              # 正式版：豆包配音，输出 提交视频/SAIG-23-演示视频.mp4 + .srt + 视频讲稿.md
```

- **真实执行：**
  - 脚本在 7230/7231 端口另起一套隔离的后端、worker 和前端，数据库在 `var/video/`，每次重建；讲解配音缓存保留。
  - 演示段接真实的 SAIG 模型、豆包语音合成和本机 Whisper，用真实 Chrome 点击。
  - 麦克风输入是一段 macOS `say` 合成的提问录音，做法和端到端用例 E06 相同，视频里会说明。
  - 录屏本身不带页面声音，所以讲解原声是从接口取回的同一段 WAV，截前 7.5 秒放进音轨。
- **录制时核对：**
  - 口播里的数字（来源数、事实数、测试数、基准与盲测成绩）和提交号，录制时都从仓库文件和 `/ready` 核对。
  - 正式版还要求本地 HEAD 与 GitHub 公开仓库 `feat/saig-23` 分支的最新提交一致。
  - 任何一项对不上就中止，不出片。
- **费用：**
  - 每次正式录制调用豆包语音合成约 40 句旁白，按内容缓存，重录只合成改过的句子。
  - 讲解预热：巴公房子中文讲解约 14 句。录制前会清掉演示栈自己的语音缓存，所以每次都真实调用豆包，镜头里的“豆包语音合成”才是本次的真实结果。
  - SAIG 每次录制约 4 个问题。
- **密钥：**
  - 旁白配音读的是 `.env` 里已有的 `VOLC_TTS_API_KEY`，只读进内存，不打印。
  - 不新增变量，也不改 `.env`。
- **不进 git：** 视频输出目录 `提交视频/` 已加入 `.gitignore`。

## 线上静态演示版（只读回放，不连后端）

**线上地址：** https://saig-23-jiangan-guide.netlify.app
- 2026-12-19 16:35 部署到 Netlify 免费站点（项目 ID `7cfa0b79-9879-4456-9f2d-244248ba6856`），未关联 GitHub。
- 线上验证：426 与 390 两个宽度 44/44 通过，见 `evidence/deploy/online-verify.json`，截图为 `online-*`。
- Netlify 会在页面右下角注入一个浮动徽标。静态版在每页底部留了空白，滚到页面末尾时，问答输入栏在徽标上方。

完整产品要在本地运行：真实检索与问答、SAIG 大模型、录音与识别、朗读回答、评委实测都依赖本地后端。线上版只用于先看一眼。

- **开关：** 前端构建开关 `VITE_STATIC_DEMO=1`，代码在 `frontend/src/staticDemo.ts`。
  - 打开后，API 客户端不连任何后端，改读 `/demo/` 下的预置快照。
  - 每页顶部固定横幅：“线上为静态演示版：数据为预置演示数据，不调用模型，完整功能需本地运行（见 README）”。
  - 不设这个开关时，本地默认构建和 `test-all` 的行为不变。
- **快照来源：** `scripts/static_demo/export.mjs` 从本地真实后端导出，输出在 `var/` 下，不进 git。
  - 10 栋建筑、中英讲解文字、40 个来源详情、评委页概览与考题、公开测试材料：从后端只读接口导出。
  - 问答：基准 20 问第 4 轮 SAIG 路径的真实冻结回答（`evidence/benchmark/r4-saig-benchmark-report.json`）。导出时核对知识库版本与当前一致；不重新提问，也不调用模型。
  - 音频：只放巴公房子中英文讲解两段，由本地后端经豆包合成后转成 AAC，页面标明“AI 合成语音（豆包，预先生成的音频）”。
  - 写入前替换掉所有本地地址、本机路径和邮箱。
- **线上能用：**
  - 目录与预置检索词（如 Yokohama）；
  - 10 栋楼的中英讲解文字；
  - 巴公房子讲解音频；
  - 引用 → 来源详情 → 原文链接；
  - 每栋楼的预置问题，回放真实冻结回答，包括 2 道拒答题；
  - 出处清单；
  - 评委页概览、考题列表、测试材料下载。
- **只有本地能用：**
  - 自由提问、其他检索词；
  - 录音与语音识别、朗读回答；
  - 其他楼的讲解音频；
  - 评委页的演示会话、单题与批量实测、模型探测、材料导入。
  - 线上点这些会明确提示“演示版不可用，请本地运行”，不会假装成功。
  - 评委页的系统状态是导出时的快照，页面写明了不是实时状态。
- **构建与检查：** 运行下面的命令。

  ```bash
  scripts/static_demo/build.sh
  ```

  - 导出快照，并构建到 `var/static-demo/dist`，不带 sourcemap。
  - 用 `.env` 的实际值逐个匹配产物里的每个文件，只输出变量名和命中数。密钥类变量和网址必须 0 命中。
  - 检查本地地址、模型网关、本机路径、邮箱，并解开 zip 检查内容；体积须小于 50 MB。
- **验证：** 用真实 Chrome 在 426 和 390 两个宽度下点完主流程，并检查控制台报错、对外请求和下载。截图在 `evidence/deploy/`。

  ```bash
  node scripts/static_demo/verify.mjs local
  ```

- **部署：** 用 Netlify CLI 上传本地已构建的目录。
  - 免费站点，不让 Netlify 构建，不建 Functions，不设环境变量，不关联 GitHub。
  - `netlify.toml` 只有 SPA 回退和响应头。

## 依赖与许可

| 依赖 | 用途 | 许可 | 来源 |
|---|---|---|---|
| FastAPI 0.115、uvicorn 0.32、pydantic 2 | API | MIT / BSD-3 / MIT | PyPI |
| faster-whisper 1.2、ctranslate2 4.9、onnxruntime、av | 本机 ASR | MIT / MIT / MIT / BSD-3 | PyPI |
| Systran/faster-whisper-small 模型（约 470 MB） | ASR 权重，存放在 `backend/models/`（已 gitignore） | MIT | Hugging Face，`scripts/download_asr_model.py` |
| httpx、python-multipart、jsonschema、pytest | 客户端 / 上传 / 校验 / 测试 | BSD-3 / Apache-2.0 / MIT / MIT | PyPI |
| React 18、react-router-dom 6 | 前端 | MIT | npm |
| Vite 5、TypeScript 5.6 | 构建 | MIT / Apache-2.0 | npm |
| @playwright/test | 浏览器 E2E（使用本机 Chrome） | Apache-2.0 | npm |
| three 0.187.0（开发依赖 @types/three 0.187.0） | 讲解页声场动效，仅在讲解页按需加载 | MIT / MIT | npm |

所有版本都锁定在 `backend/requirements.lock` 和 `frontend/package-lock.json`。没有系统级安装。唯一的付费外部服务是 SAIG 大模型网关，已获授权。

three.js 的包体变化（生产构建）：
- 主包 246,406 → 252,889 字节，gzip 后 79,831 → 82,520，增加约 2.7 KB。
- 按需加载的 `three-lite` 分包 517,426 字节，gzip 后 127,212，只在讲解页下载。

细节见 [evidence/motion/README.md](evidence/motion/README.md)。

## 已知风险与未做事项（2026-12-19）

- **SAIG 路径耗时。** 单题中位数 7–10 秒，最长约 24 秒（每题预算）。超时会回到规则路径，并在 `generation.path` 标明 `rule_fallback`。
- **豆包讲解首次出声慢。** 一段讲解要逐句合成全部 24 句左右，首次约 15–25 秒才能出声，之后命中缓存即时播放。整段 WAV 约 0.05 MB/秒（230 秒约 11 MB），仅限本机运行。
- **豆包 ASR 未接入。** 同一 Key 未开通识别资源（403），识别用本机 faster-whisper。
- **资料冲突与缺口。**
  - 德明饭店的建成年份（1910/1914/1919）和层数（3/5）在不同资料中说法不一，问到时如实列出各说法，按“暂无确切资料”处理。
  - 赞育药房、电话局、天主堂的设计者仍没有可核验的资料。
- **主控私有 20 题第 3 轮（提交 e56c69b，开发栈）结果 18/20。**
  - 题目从未给过开发会话，但已按类别反馈过两轮，所以不算首轮盲测。
  - 可答题直答正确 13/15；诱导题 5/5 正确拒答；编造 0；抽查的引用都能支撑结论。
  - 仍有两题拒答：
    - 问上海路天主堂的建筑风格：资料缺口，知识库里没有可核验的风格表述；
    - 问赞育药房卖什么：被归到“原始用途”槽位，最终拒答。
  - 表述问题，未修：
    - 有两题把同一事实用同一条引用说了两遍；
    - 问德明饭店改名的那题，回答附了 7 条引用，夹带了火灾、店名含义等离题信息。
  - 按主控要求，这一轮只记录，不改代码。
- **依赖审计（只读，未升级）。**
  - `npm audit`：4 项，均有修复版本。
    - `vite` 严重：开发服务器路径穿越，以及 Windows 下 launch-editor 的问题；
    - `esbuild` 中等：开发服务器可被任意网站请求；
    - `react-router` 高：`<Link>`/`useNavigate` 反斜杠开放重定向、SSR 反序列化（本应用无 SSR，导航目标都是站内固定路径）；
    - `react-router-dom` 中等：随 react-router。
  - 前两项只影响开发服务器（本项目只绑定 127.0.0.1）。升级需要重新回归，本轮未做。
  - `pip-audit` 本机未安装，按要求不安装，未审计 Python 依赖。Python 版本保持 3.9（主控决定不升级）。

## 目录

```text
backend/app/          FastAPI：retrieval.py 检索 · compose.py 组答与逐句校验 · qa.py 对话 · speech.py ASR/TTS 适配
                      judge.py / evaluator.py 评委与独立评分 · worker.py 可恢复任务 · main.py 路由
backend/migrations/   SQL 迁移       backend/data/  知识库、来源在线核验记录
backend/tests/        pytest         frontend/src/  React 画面与 API 客户端     frontend/e2e/  Playwright
scripts/              init/start/stop/reset-demo/test-all/test-real、知识库构建、来源核验、盲测执行与评分、文档生成
tests/blind*/         独立盲测题与答案表（只给评分程序用）
evidence/             真实应用截图、冻结的评测报告、测试报告
docs/                 设计图、评审离线页 index.html、出处清单、API、验收矩阵、演示稿
```

## 设计交接（原有材料，保留）

[画框、尺寸与跳转关系 JSON](figma-map.json)只包含本题节点。设计基准为 426×923。下表中的图片为 AI 生成的设计参考，不是程序截图；真实应用截图在 `evidence/screenshots/`。

| 主画面 | Figma | 操作 |
| --- | --- | --- |
| [01 建筑目录](docs/design/01.png) | [定位](https://www.figma.com/design/o9pyJblk2NvUkRUOFDsgUY/数命科技?node-id=105-32) | 从十栋建筑选巴公房子 |
| [02 沉浸讲解播放器](docs/design/02.png) | [定位](https://www.figma.com/design/o9pyJblk2NvUkRUOFDsgUY/数命科技?node-id=105-44) | 试听讲解，检查暂停与切换 |
| [03 中英语音问答](docs/design/03.png) | [定位](https://www.figma.com/design/o9pyJblk2NvUkRUOFDsgUY/数命科技?node-id=105-46) | 中英文各问一题 |
| [04 出处详情](docs/design/04.png) | [定位](https://www.figma.com/design/o9pyJblk2NvUkRUOFDsgUY/数命科技?node-id=105-47) | 点开脚注核对来源 |
| [05 暂无确切资料](docs/design/05.png) | [定位](https://www.figma.com/design/o9pyJblk2NvUkRUOFDsgUY/数命科技?node-id=105-50) | 问谁铺了第一块砖，观察拒答 |

离线评审页 `docs/index.html` 仍可直接打开使用（`python3 tests/verify.py` 用来校验交接素材）。

公开仓库请勿提交环境密钥、真实报名记录、私有文档或评委上传的样本。

Figma：[画布](https://www.figma.com/design/o9pyJblk2NvUkRUOFDsgUY/数命科技?node-id=103-4)（只读）· [播放原型](https://www.figma.com/proto/o9pyJblk2NvUkRUOFDsgUY/数命科技?page-id=103%3A4&node-id=105-32&starting-point-node-id=105%3A32&scaling=scale-down) · [下载实测材料 kit.zip](docs/kit.zip)

开发入口：[本题 Claude 独立任务](CLAUDE.md) · [四项目总调度提示词](COORDINATOR.md)
