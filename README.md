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
| 合成 TTS | macOS `say`（Tingting 中文 / Samantha 英文）生成 WAV | 带分段时间，用于文字同步 |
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
| TTS | macOS `say`（本机） | `TTS_ENGINE`、`TTS_VOICE_ZH`、`TTS_VOICE_EN` | **真实，本机运行** | 免费 |
| 大模型网关 | SAIG 网关（OpenAI 兼容 `/chat/completions`） | `SAIG_BASE_URL`、`SAIG_API_KEY`、`SAIG_MODEL` 及调参变量（见下文） | **真实可用**（本机 `.env` 已配置，2026-12-19 实测） | 付费；用户已授权本题接入 |
| 云端 TTS | 火山引擎 | `VOLC_TTS_API_KEY`、`VOLC_TTS_APP_ID` | **本版本不接入、不调用**。只报告变量是否存在：存在时状态为“已配置·未接入”，否则为“未配置”。朗读始终用本机 TTS | 付费，需另行授权 |

- `/ready` 和评委页如实显示每个外部服务的状态：真实可用 / 已配置未验证 / 上游故障 / 未配置 / 测试环境停用。
- 测试桩只出现在 `backend/tests/test_failures.py`，用于注入故障；业务代码里没有桩，也不会在服务缺失时返回演示结果。
- 密钥只放在被 gitignore 的 `.env` 里，不会进入前端、日志或报告。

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
