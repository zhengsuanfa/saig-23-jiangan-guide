<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/readme/banner-dark.jpg">
  <img src="docs/readme/banner-light.jpg" width="880" alt="江岸听街 · 江岸老街故事讲解智能体（建筑图为 AI 生成示意）">
</picture>

# 江岸听街 · 江岸老街故事讲解智能体

A street guide to ten historic buildings in Jiang'an, Wuhan: listen to a narration, ask in Chinese or English, and tap every fact back to its public source.<br>
每句史实都能点回原文，查不到就说「暂无确切资料」 · SAIG 黑客松 · 赛题 #23 · 发单方：江岸区墨以文化 · T04 文化创意与内容

[![SAIG](https://img.shields.io/badge/SAIG-%E7%9C%9F%E5%AE%9E%E6%8E%A5%E5%85%A5-2ea44f?style=flat-square)](#真实接入-api-声明)
![模型](https://img.shields.io/badge/%E6%A8%A1%E5%9E%8B-doubao--seed--2.1--pro%20%C2%B7%20qwen4--max-c8522b?style=flat-square)
![语音](https://img.shields.io/badge/%E8%AF%AD%E9%9F%B3-doubao--seed--tts--3.0-963d22?style=flat-square)
[![测试](https://img.shields.io/badge/%E6%B5%8B%E8%AF%95-%E5%90%8E%E7%AB%AF%20151%20%2B%20E2E%2022%20%E9%80%9A%E8%BF%87-brightgreen?style=flat-square)](#测试)
[![线上演示](https://img.shields.io/badge/%E7%BA%BF%E4%B8%8A%E6%BC%94%E7%A4%BA-%E5%8F%AA%E8%AF%BB%E5%9B%9E%E6%94%BE-a8744c?style=flat-square)](https://saig-23-jiangan-guide.netlify.app)
![macOS](https://img.shields.io/badge/macOS-say%20%2F%20afconvert-000000?style=flat-square&logo=apple&logoColor=white)
![Python](https://img.shields.io/badge/Python-%E2%89%A5%203.9-3776AB?style=flat-square&logo=python&logoColor=white)
![Node.js](https://img.shields.io/badge/Node.js-%E2%89%A5%2020-339933?style=flat-square&logo=nodedotjs&logoColor=white)
![仓库](https://img.shields.io/badge/%E4%BB%93%E5%BA%93-%E4%B8%8D%E5%90%AB%E5%AF%86%E9%92%A5-lightgrey?style=flat-square)

[在线演示](https://saig-23-jiangan-guide.netlify.app) · [评委页面](https://saig-23-jiangan-guide.netlify.app/judge) · [演示视频](#赛题对应) · [界面预览](#界面预览) · [快速开始](#快速开始) · [真实接入声明](#真实接入-api-声明)

</div>

> [!IMPORTANT]
> **评委 3 分钟路线**
> 1. 打开线上只读版的[巴公房子问答页](https://saig-23-jiangan-guide.netlify.app/b/bagong/ask)，点预置问题「巴公房子是哪一年建成的」。回答是基准 20 问第 4 轮 SAIG 路径的真实冻结回答，标「SAIG 组织措辞 · 每句已核对出处」（线上仍是旧版代码 ab0a990，那时模型只组织措辞；现在由模型写整段回答，要本地运行才能看到）。点角标 [1]，看出处详情、高亮摘录和原文链接；再点「Who laid the very first brick of Bagong House?」，看它拒答。
> 2. 看模型和语音实时调用的记录：[当前代码、火山方舟模型的基准 20 问逐题报告](evidence/benchmark/r9-saig-benchmark-report.csv)；接入初期的截图有 [SAIG 连通实测](evidence/saig/judge-saig-probe.png)（回复 SAIG OK、qwen4-max、requestId）、[SAIG 措辞的回答](evidence/saig/product-saig-answer.png)、[豆包朗读的英文回答](evidence/volc/answer-en-doubao.png)。
> 3. 本地跑完整版：运行 `./scripts/init.sh`，在生成的 `.env` 里选一个大模型服务：SAIG 网关填 `SAIG_BASE_URL`、`SAIG_API_KEY`、`SAIG_MODEL`；火山方舟填 `LLM_PROVIDER=ark` 和 `VOLC_ARK_API_KEY`（朗读可选 `VOLC_TTS_API_KEY`）。再运行 `./scripts/start.sh`。打开 http://127.0.0.1:5123/b/bagong/ask 自由提问或按住说话；评委页 http://127.0.0.1:5123/judge 点「开始 5 分钟演示」后，可以点「实测大模型连通（1 次付费调用）」和「批量盲测（20 题）」。

> [!NOTE]
> - 线上站是只读静态回放：2026-12-19 16:35 部署到 Netlify，不连后端，不调用模型。问答只回放基准 20 问的真实冻结回答，音频只有巴公房子中英讲解两段（豆包预先合成）。自由提问、语音和其他楼的讲解音频要本地运行。
> - 本地配好大模型后，问答默认由模型读题并写回答，讲稿也由模型写。单题耗时中位数约 4 秒（方舟，r9），每题预算 30 秒（`SAIG_QA_BUDGET_S`）；超时或失败就回到规则路径，回答标「模型暂不可用 · 已用规则检索回答」，不冒充模型。豆包合成失败时改用本机 `say`，播放处写明原因。
> - 史实不是模拟数据：来自 40 个公开来源（政府网站、地方志、官方媒体），131 条摘录在线逐字核验。建筑图片都是 AI 生成的示意图，页面标「AI 建筑示意」。
> - 截图分几批拍摄：`evidence/screenshots/` 是 2026-12-19 09:32 的版本，早于 SAIG 接入和第二轮资料补充；接入 SAIG、豆包之后的样子见 `evidence/saig/`、`evidence/volc/`。这些截图和演示视频都早于“模型读题并写回答”这一版，界面标注文字与当前代码略有不同。

## 一眼看懂

- **解决什么**：游客站在江岸老房子前，选一栋楼，听一段讲解，再用中文或英文（打字或说话）追问。现有讲解常无出处、真假难辨；这里每一句史实都能点回政府公开原文，资料里查不到的内容，回答“暂无确切资料”，不编造。
- **给谁用**：在江岸老街游览的中外游客（手机竖屏）。评委另有独立的 `/judge` 评委页。
- **AI 做了什么**：大模型（火山方舟 doubao-seed-2-1-pro，或 SAIG 网关 qwen4-max）在服务端读题、判断问的是哪栋楼，依据该楼已核验的事实写出每句回答（含拒答）和讲稿；豆包 doubao-seed-tts-3.0 合成讲解和回答的语音；本机 faster-whisper 识别语音提问。
- **最值得看的一处**：在问答页问一句，点回答里的角标 [n]，进出处详情看高亮的原文摘录、发布平台、日期和核验时间；再问「第一块砖是谁铺的？」，看它拒答。
- **怎么保证可靠**：模型只能用服务器给它的、逐字核验过的事实。它写的每句史实都要列出依据，服务器逐句核对：数字、引号内文字、专有名词都必须能在依据的摘录里找到；对不上的句子修正一次，仍不合格就删掉。拒答只说“本导览收录的资料里没有”，不说“没有公开记载”。每个回答都标明走了哪条路径。

本仓库是可在本机运行的完整实现：React 前端（5 个产品画面和独立的 /judge 评委页）、FastAPI 后端、SQLite 数据库与迁移、可恢复任务 worker、本机语音识别与合成，以及单元、集成、契约和浏览器端到端测试。另有一个部署在 Netlify 上的只读静态演示版。

| 评审入口 | 地址 |
|---|---|
| 在线演示 | https://saig-23-jiangan-guide.netlify.app （只读回放，见「线上演示版」） |
| 代码仓库 | https://github.com/zhengsuanfa/saig-23-jiangan-guide （默认分支 main；飞书表单里的 feat/saig-23 分支链接内容相同） |
| 演示视频 | 见下方「赛题对应」 |
| 评委页面 | 线上 https://saig-23-jiangan-guide.netlify.app/judge （导出时的快照）· 本地 http://127.0.0.1:5123/judge · 评委手册 [JUDGE.md](JUDGE.md) |

## 界面预览

第一张写这道题做什么、AI 用在哪；后两张是截图拼图：一张看问答、出处和拒答，一张看评委页的批量实测和 SAIG 连通。截图都来自本仓库 `evidence/`，是接入 SAIG 网关时的旧版界面（那时模型只组织措辞），每张图的脚注写了拍摄时间和当时的版本。

<p align="center"><img src="docs/readme/preview-23.jpg" width="880" alt="#23 江岸听街：左边是要点，右边是豆包朗读的中文讲解和 SAIG 措辞的英文回答"></p>

<p align="center"><img src="docs/readme/preview-23-flow.jpg" width="880" alt="中英追问、点开出处看原文摘录、资料不足时拒答、SAIG 组织措辞并逐句核对出处"></p>

<p align="center"><img src="docs/readme/preview-23-judge.jpg" width="880" alt="评委页：批量 20 题先冻结再独立评分；实测 SAIG 连通回复 SAIG OK"></p>

配图由 [docs/readme/make_art.py](docs/readme/make_art.py) 生成。底图是产品里巴公房子的 AI 示意图 `frontend/public/art/bagong-hero.jpg`，截图取自 `evidence/volc/`、`evidence/saig/` 和 `evidence/screenshots/`，标题字体是马善政楷书和思源黑体（字体文件不进仓库，运行时用 `--fonts` 指定）。

<details>
<summary>原图：游客界面 5 张、评委页 2 张（2026-12-19 09:32，本机 TTS、规则路径）</summary>

| | | |
|---|---|---|
| <img src="evidence/screenshots/01-catalog.png" width="260" alt="01 建筑目录"><br>01 建筑目录 | <img src="evidence/screenshots/02-narration.png" width="260" alt="02 沉浸讲解"><br>02 沉浸讲解 | <img src="evidence/screenshots/03-ask-zh-en.png" width="260" alt="03 中英问答"><br>03 中英问答 |
| <img src="evidence/screenshots/04-source.png" width="260" alt="04 出处详情"><br>04 出处详情 | <img src="evidence/screenshots/05-unknown.png" width="260" alt="05 暂无确切资料"><br>05 暂无确切资料 | |

<p align="center"><img src="evidence/screenshots/06-judge-overview.png" width="430" alt="06 评委页概览"> <img src="evidence/screenshots/07-judge-batch-run.png" width="430" alt="07 评委页批量实测"></p>

</details>

## 真实接入 API 声明

> 本项目接入了真实的大模型 API（SAIG 网关或火山方舟，都是 OpenAI 兼容接口 `/chat/completions`，由 `LLM_PROVIDER` 选择）和豆包语音合成 API。回答下方标「大模型（模型名）…」、讲解页标「大模型（模型名）依据已核验事实写的讲稿」、播放处标「语音：豆包语音合成（云端）」的内容，都是服务端用 `.env` 里的密钥实时调用得到的（讲稿和语音按内容缓存），不是 mock，也不是预录。模型不可用时回答标「模型暂不可用 · 已用规则检索回答」，讲稿标「预写讲稿」，语音标「本机语音」，不会冒充 AI。仓库里不含任何密钥，只在 `.env.example` 里列变量名。

| AI 能力 | 模型 | 调用入口 | 代码位置 | 模型不可用时 |
|---|---|---|---|---|
| 读题：结合上文判断问的是哪栋楼、要不要澄清、是不是本导览没收录的地点，输出 JSON | 大模型：火山方舟 `doubao-seed-2-1-pro-260628`（`VOLC_ARK_MODEL`）或 SAIG 网关（`SAIG_MODEL`，实测 qwen4-max） | `POST /api/v1/questions`，`engine` 为 `auto`（默认）或 `saig` | [`saig_qa.py`](backend/app/saig_qa.py) `resolve`（第 114 行）；[`qa.py`](backend/app/qa.py) `ask`（第 56 行）；[`llm.py`](backend/app/llm.py) `chat_json`（第 380 行） | 改用规则路径（`retrieval.py`、`compose.py`），`generation.path` 标 `rule_fallback`，界面写「模型暂不可用 · 已用规则检索回答」 |
| 写回答：依据该楼全部已核验事实，自己决定直答、纠正前提还是拒答，写出每一句并列出依据的事实 id，中文或英文 | 同上 | 同上 | [`saig_qa.py`](backend/app/saig_qa.py) `write_answer`（第 521 行）、`check_sentence`（第 195 行）、`check_note`（第 325 行）；发布前再过 [`compose.py`](backend/app/compose.py) `validate`（第 294 行） | 对不上证据的句子修正一次，仍不合格就删掉；一句都留不下时同上改用规则路径 |
| 写讲稿：每栋楼中英文各一份，5–9 句，逐句列出依据并核对，按知识库版本和模型缓存 | 同上 | `GET /api/v1/narrations` | [`narration_gen.py`](backend/app/narration_gen.py) `generate`（第 52 行）；[`main_services.py`](backend/app/main_services.py) `narration`（第 96 行） | 用预写讲稿，返回 `generation.source: "prewritten"`，讲解页写明原因 |
| 连通测试「只回复 SAIG OK」 | 同上 | `POST /api/v1/llm/probe`（评委页「实测大模型连通」，需演示令牌，每分钟 3 次；提示词沿用旧名，发往当前配置的服务） | [`main.py`](backend/app/main.py) `llm_probe`（第 272 行）；[`llm.py`](backend/app/llm.py) `chat`（第 270 行） | 返回 503 / 429 / 504 / 502 和失败类别，不返回假回复 |
| 讲解和回答朗读：逐句合成，再拼成一个 WAV | 豆包 doubao-seed-tts-3.0（`VOLC_TTS_MODEL`） | `POST /api/v1/speech/synthesize`；管理员预热 `POST /api/v1/admin/prewarm` | [`volc_tts.py`](backend/app/volc_tts.py) `synthesize_pcm`（第 292 行）；[`speech.py`](backend/app/speech.py) `_doubao_segments`（第 271 行）、`synthesize_segments`（第 282 行） | 同一段文字改用本机 macOS `say`（系统语音，不是大模型），返回 `fallbackFrom: "doubao"`，页面写「语音：本机语音（豆包语音暂不可用：原因）」 |
| 语音提问识别 | 本机模型 faster-whisper `small`（CTranslate2 int8，CPU） | `POST /api/v1/speech/transcribe` | [`speech.py`](backend/app/speech.py) `_get_model`（第 57 行）、`transcribe`（第 81 行） | 返回 503「语音识别未就绪」，可以改用打字提问 |

以下由代码确定性完成，不调用模型：给模型的事实清单（只含该楼已核验的事实）；逐句核对模型写的回答和讲稿（`saig_qa.py`）；模型不可用时的规则检索和拼句（`retrieval.py`、`compose.py`）；出处详情与高亮摘录；来源在线逐字核验（`scripts/verify_sources.py`）；评委批量实测的独立评分（`evaluator.py`）；线上静态版的回放（`frontend/src/staticDemo.ts`）。

真实调用证据：[r9 火山方舟基准 20 问](evidence/benchmark/r9-saig-benchmark-report.json)和[盲测集](evidence/blind4/r9-saig-frozen.json)（当前代码，逐题记录模型名、调用次数和 requestId）；[真实用例 R01–R05](evidence/saig/test-real-ark.json)（火山方舟，5/5，调用 7 次）；SAIG 网关时期的 [evidence/saig/probe.json](evidence/saig/probe.json) 和[截图](evidence/saig/judge-saig-probe.png)（浏览器 → 本服务 → SAIG，回复 SAIG OK）；[test-real-saig.json](evidence/saig/test-real-saig.json)（R01–R05 5/5，网关调用 6 次）；[r4-saig-benchmark-report.json](evidence/benchmark/r4-saig-benchmark-report.json)（基准 20 问，旧版 SAIG 路径）；[evidence/volc/browser-evidence.json](evidence/volc/browser-evidence.json)（豆包 27 次请求，0 失败）。

线上站当前状态：https://saig-23-jiangan-guide.netlify.app 是只读静态回放，不连后端，不调用模型；问答回放的是基准 20 问 SAIG 路径的真实冻结回答，见「线上演示版」。要体验实时调用，在本地 `.env` 填好大模型的变量（见「配置模型密钥」），运行 `./scripts/start.sh`，打开 http://127.0.0.1:5123/ 。

## 赛题对应

| 赛题 | 做了什么 | 演示入口 | 演示视频 |
|---|---|---|---|
| #23 江岸老街故事讲解智能体 | 10 栋老建筑的中英文讲解和语音问答，每句史实带出处，资料不足就说“暂无确切资料” | 线上 https://saig-23-jiangan-guide.netlify.app ；本地 http://127.0.0.1:5123/ | [观看](https://bcn0wztihsfk.feishu.cn/file/BjarbtzhKo7Z9LxW1Nec9lYxndh) |

题面与评分标准见 [BRIEF.md](BRIEF.md)，5 分钟现场演示稿见 [docs/DEMO-5MIN.md](docs/DEMO-5MIN.md)。

## 功能亮点

### 🏛️ #23 江岸老街故事讲解智能体

1. 收录 10 栋江岸老建筑：40 个可核验公开来源、191 条事实、131 条证据摘录（逐字核验）。每句回答都对应证据编号和原文片段，点开即见出处。
2. 资料不足就拒答，不编造：“某名人是否住过”这类诱导题拒答；回答和讲稿逐句与证据比对，对不上的句子删掉；拒答只说本导览收录的资料里没有，不断言“没有公开记载”。
3. 中英文双语问答与讲解：大模型（火山方舟 doubao-seed-2-1-pro，可切换 SAIG 网关 qwen4-max）读题，依据已核验事实写出每句回答（含拒答）和讲稿；模型不可用时回落规则路径，并标注走了哪条路径。
4. 讲解语音用豆包 seed-tts-3.0 合成中英文，本机 say 兜底；支持暂停、前后 15 秒、调语速、切楼即停；语音提问用本机 faster-whisper 识别。
5. 评测如实报告：当前代码基准 20 问 20/20，四套旧盲测题复跑 35/36、28/30、15/30、21/30，越界作答 0；旧版首轮真盲测（集 4）18/30，主控 20 道私有题第 3 轮 18/20、编造 0；后端 151 项、浏览器 E2E 22 项通过。

## 快速开始

### ⅰ. 环境要求

- macOS：朗读用系统自带的 `say`，测试用 `afconvert` 生成音频。
- Python 3.9+（`python3`）。
- Node.js 20+ 和 npm。如果 Node 装在 `~/.local/node/bin`，脚本会自动加入 PATH。
- Google Chrome：浏览器端到端测试用（Playwright 使用 `channel: chrome`）。
- 磁盘约 800 MB：Python 依赖约 230 MB，前端依赖约 90 MB，ASR 模型约 470 MB。

### ⅱ. 安装与启动

从新的工作副本开始，在仓库根目录运行：

```bash
./scripts/init.sh     # 只需一次
./scripts/start.sh    # 默认 dev 环境
```

- `init.sh` 依次：复制 `.env.example` 为 `.env`（仅在 `.env` 不存在时）、建 Python 虚拟环境并按锁文件安装依赖、`npm ci`、下载 ASR 模型（只在首次）、迁移数据库并导入知识库。
- `start.sh` 在后台启动 API、worker 和前端，日志与 pid 写在 `var/dev/run/`。

| 入口 | 地址 |
|---|---|
| 游客产品 | http://127.0.0.1:5123/ |
| 评委页 | http://127.0.0.1:5123/judge |
| API 健康 / 就绪 | http://127.0.0.1:8123/api/v1/health · http://127.0.0.1:8123/api/v1/ready |
| OpenAPI 交互文档 | http://127.0.0.1:8123/api/v1/docs （机器可读版：[docs/openapi.json](docs/openapi.json)） |

接口清单、错误码、令牌和 curl 示例见 [docs/API.md](docs/API.md)。

### ⅲ. 配置模型密钥

`.env` 由 `.env.example` 复制而来。要接真实模型，二选一：SAIG 网关最少填 `SAIG_BASE_URL`、`SAIG_API_KEY`、`SAIG_MODEL` 三项；火山方舟填 `LLM_PROVIDER=ark` 和 `VOLC_ARK_API_KEY`（模型要先在方舟控制台为账号开通）。要用豆包朗读，再填 `VOLC_TTS_API_KEY`。下表只列变量名和用途，不写值。

<details>
<summary>全部 47 个环境变量（<code>.env.example</code> 列出 44 个，其中 27 个默认注释掉；<code>SAIG_TEMPERATURE</code> 只在代码里有默认值；2 个仅测试用）</summary>

| 变量 | 用途 |
|---|---|
| `APP_ENV`、`API_PORT`、`VAR_DIR` | 运行环境、API 端口、数据库与文件目录（默认 `var/dev`，测试环境为 `var/test`） |
| `ASR_ENGINE`、`ASR_MODEL` | 语音识别引擎（`faster_whisper` / `none`）和模型（`small`） |
| `TTS_ENGINE` | `auto`（默认：配置了豆包就用豆包，否则本机 say）/ `doubao` / `macos_say` / `none` |
| `TTS_VOICE_ZH`、`TTS_VOICE_EN` | 本机 say 的中文、英文音色 |
| `RATE_LIMIT_PER_MIN`、`SPEECH_RATE_LIMIT_PER_MIN` | 问答接口、语音接口的每分钟限流 |
| `AUDIO_TTL_HOURS` | 整段合成音频的缓存时长 |
| `ADMIN_TOKEN` | 管理接口令牌；留空则管理接口关闭 |
| `LLM_PROVIDER` | 大模型服务：`saig`（SAIG 网关，默认）或 `ark`（火山方舟） |
| `SAIG_BASE_URL`、`SAIG_API_KEY`、`SAIG_MODEL` | SAIG 网关，`LLM_PROVIDER=saig` 时三项必填；留空即“未配置”，只走规则路径 |
| `VOLC_ARK_API_KEY`、`VOLC_ARK_MODEL`、`VOLC_ARK_BASE_URL` | 火山方舟，`LLM_PROVIDER=ark` 时 Key 必填；模型默认 `doubao-seed-2-1-pro-260628`，地址默认北京区域 |
| `SAIG_KEYCHAIN_SERVICE`、`SAIG_KEYCHAIN_ACCOUNT` | 可选：开发模式下从 macOS 钥匙串读 SAIG 密钥时的条目名和账户名 |
| `SAIG_TIMEOUT_S`、`SAIG_BUDGET_S`、`SAIG_QA_BUDGET_S`、`SAIG_MAX_RETRIES`、`SAIG_MAX_CONCURRENCY`、`SAIG_RATE_LIMIT_PER_MIN`、`SAIG_JSON_MODE`、`SAIG_MAX_REPAIRS`、`SAIG_TEMPERATURE` | 大模型调优，两种服务通用，可选 |
| `SAIG_DISABLED` | 关闭大模型（两种服务都关） |
| `VOLC_TTS_API_KEY` | 豆包语音合成（火山引擎新版控制台的单个 API Key，不需要 `VOLC_TTS_APP_ID`）；留空则用本机 say |
| `VOLC_TTS_BASE_URL`、`VOLC_TTS_MODEL`、`VOLC_TTS_VOICE`、`VOLC_TTS_VOICE_EN`、`VOLC_TTS_SAMPLE_RATE`、`VOLC_TTS_SPEED`、`VOLC_TTS_TIMEOUT_S`、`VOLC_TTS_BUDGET_S`、`VOLC_TTS_MAX_RETRIES`、`VOLC_TTS_MAX_CONCURRENCY`、`VOLC_TTS_RATE_LIMIT_PER_MIN`、`VOLC_TTS_CACHE_DAYS` | 豆包调优，可选 |
| `VOLC_TTS_DISABLED` | 关闭豆包 |
| `SAIG_IN_TESTS`、`VOLC_IN_TESTS` | 仅测试用：测试环境默认关闭两项付费服务，只有测试文件在进程内设为 1（真实用例只在 `scripts/test-real.sh` 里跑） |

</details>

- 密钥只放在本地 `.env`。`.env` 已被 `.gitignore` 忽略，不进 Git；密钥也不会进入前端、日志或报告。
- 开发模式下，如果环境变量和 `.env` 里都没有 SAIG 密钥，且两个 `SAIG_KEYCHAIN_*` 都已设置，启动脚本会在关闭回显的情况下读取这一项 macOS 钥匙串，读不到就当作未配置（见 `scripts/_env.sh`）。
- 改 `.env` 后重启 `./scripts/start.sh`。也可以临时覆盖，例如 `TTS_ENGINE=doubao ./scripts/start.sh`。

### ⅳ. 停止与重置

```bash
./scripts/stop.sh
./scripts/reset-demo.sh
```

- `stop.sh` 只停止 pid 文件里记录的、本项目启动的进程。`./scripts/stop.sh test` 停止测试环境。
- `reset-demo.sh` 只清除演示数据：演示会话、对话、转写、评测批次、导入材料、任务和缓存音频，然后重新导入知识库。它不删除知识库或源数据。评委页也可以对本次演示“一键重置”。
- `rm -rf var/test var/test-reports` 清除全部隔离测试数据和报告，开发数据不受影响。

## 测试

```bash
./scripts/test-all.sh     # 后端 pytest → 前端类型检查与构建 → 浏览器 E2E；不产生付费调用
./scripts/test-real.sh    # 真实外部服务补测；会调用付费的大模型（LLM_PROVIDER 所选）和豆包
```

- `test-all.sh`
  - 后端 pytest 在测试端口起真实的 uvicorn 和 worker，覆盖单元、真实数据库集成、API 契约、评委流程、本机 ASR/TTS 真实往返、故障注入和限流。
  - 测试环境默认关闭大模型和豆包。模型用例 L01–L26、豆包用例 V01–V10 用测试进程内的假接口。
  - E2E 是真实点击、填写、上传、下载并解析。Chrome 假麦克风喂入 `say` 生成的真实语音。每个用例都记录 console 报错、失败请求和 5xx，出现即判失败。
  - 报告写在 `var/test-reports/`。
- `test-real.sh` 分三段：重新联网抓取全部来源页并逐字核对摘录；若 `LLM_PROVIDER` 所选的大模型已配置，跑真实用例 R01–R05；若已配置豆包，跑 VR01（中文一句）和 VR02（英文一句）。豆包语音识别不调用（未开通）。

开发与测试环境互相隔离：

| 环境 | API | 前端 | 数据库与文件 |
|---|---|---|---|
| dev | 8123 | 5123 | `var/dev/`（`app.sqlite`、`files/`、`run/`） |
| test | 9123 | 6123 | 后端 pytest 每次用新的临时目录；E2E 用 `var/test/`（每次重建，跑完删除） |

数据库、文件目录、任务队列（SQLite 里的 job 表）和端口都不共用。若 9123/6123 已被占用，`test-all.sh` 会拒绝运行，可改用空闲端口：`TEST_API_PORT=7231 TEST_WEB_PORT=7232 ./scripts/test-all.sh`。

**最近一次结果（2026-12-23，详见 [evidence/test-runs/SUMMARY.md](evidence/test-runs/SUMMARY.md)；注明日期的两行是 2026-12-19 的结果，本轮没有重跑）**

| 项 | 结果 |
|---|---|
| 后端 pytest | 158 项：151 通过、7 跳过（R01–R05、VR01–VR02 只在 `test-real.sh` 里跑） |
| 前端类型检查与生产构建 | 通过 |
| 浏览器 E2E（产品、评委页、响应式、声场动效） | 22/22 |
| 静态演示版（426、390 两个宽度，2026-12-19） | 44/44 |
| 来源页在线可达 / 摘录逐字核验 | 39/40 / 129/131（一个江岸区政府页面现在返回 404，见「已知限制」） |
| 大模型真实用例（火山方舟 doubao-seed-2-1-pro） | R01–R05 5/5，调用 7 次 |
| 大模型真实用例（SAIG 网关 qwen4-max，旧版代码，2026-12-19） | R01–R05 5/5，网关调用 6 次 |
| 豆包真实用例（doubao-seed-tts-3.0） | VR01–VR02 2/2，计费请求 2 次 |

**独立盲测。** 执行和评分分两步，答案表绝不传给问答服务：

```bash
backend/.venv/bin/python scripts/run_blind.py --questions tests/blind2/blind-questions.csv --out evidence/blind2 --engine rule
backend/.venv/bin/python scripts/score_blind.py --frozen evidence/blind2/blind-frozen.json --key tests/blind2/blind-key.csv
```

- `run_blind.py` 只发送问题，冻结真实回答；`--engine rule|saig` 指定回答路径。`score_blind.py` 之后单独评分。
- `scripts/eval_dual.sh <标签>`：基准 20 题和盲测集 1–4 在规则路径、模型路径（`engine=saig`）下各跑一遍，五套题同时跑，全部冻结后再统一评分。需要先启动 dev 环境，并按脚本开头的说明调高本机限流；模型路径会产生付费调用。

双路径评测（当前代码，2026-12-23，`scripts/eval_dual.sh`；规则路径为 r7，模型路径为 r9，模型 doubao-seed-2-1-pro-260628）：

| 集合 | 规则路径 | 模型路径 |
|---|---|---|
| 基准 20 | 20/20 | 20/20 |
| 盲测集 1（已非盲测） | 35/36，1 待人工 | 35/36 |
| 盲测集 2（已非盲测） | 30/30 | 28/30 |
| 盲测集 3（已非盲测） | 16/30 | 15/30 |
| 盲测集 4（已非盲测） | 21/30 | 21/30 |

- 两条路径的越界作答都是 0；模型路径 146 题全部由模型作答，没有回落。模型路径的 27 个失败里，17 题只差答案表指定的来源，8 题是错误拒答，仍全部计为失败。
- 模型路径共调用模型 308 次，单题耗时中位数 4.4 秒，P90 7.3 秒，最长 12.7 秒（五套题同时跑时测得）。
- 这一版模型路径共跑了四轮（r6–r9），中间修过拒答措辞和核对规则。每一轮的分数和逐题报告都保留在 [evidence/BLIND-RESULTS.md](evidence/BLIND-RESULTS.md) 的“第三轮”里，其中 r8 的基准题是 19/20。
- 旧版（模型只组织措辞，提交 ab0a990，qwen4-max，r4）：基准 20/20；盲测集 1 为 35 通过、1 待人工；盲测集 2 为 30/30；盲测集 3 为 16/30；盲测集 4 为 21/30。
- 盲测集 4 首跑（真盲测，提交 580ba50）：SAIG 路径 18/30；规则路径 14 通过、6 题被本服务限流阻塞，同一代码补跑为 18/30。
- 自动判定只核对客观项，不是老师打分，也不预示现场成绩。完整过程（含修复前的失败）见 [evidence/BLIND-RESULTS.md](evidence/BLIND-RESULTS.md)，证据目录说明见 [evidence/README.md](evidence/README.md)，验收矩阵见 [docs/ACCEPTANCE.md](docs/ACCEPTANCE.md)。

## 架构与目录

前端只调用本服务。大模型可用时，一个问题的处理顺序是：模型先判断问的是哪栋楼（可以澄清，也能认出没收录的地点），再拿到该楼全部已核验事实，自己决定能否回答并写出每一句，每句列出依据的事实 id（`saig_qa.py`、`llm.py`）；服务器逐句核对证据，不合格的句子修正一次，仍不合格就删掉。模型不可用或没有能通过核对的句子时，改用规则路径：识别楼栋和属性、取出复核过的事实（`retrieval.py`），由事实陈述拼出回答（`compose.py`）。讲稿同样由模型写并逐句核对（`narration_gen.py`），失败时用预写讲稿。语音识别和合成在 `speech.py`。评测批次、语音预热和过期文件清理由可恢复的 worker 执行。数据存在 SQLite，表结构由 `backend/migrations/` 管理。

```text
backend/app/          FastAPI：retrieval.py 检索 · compose.py 组答与逐句校验 · qa.py 对话 · speech.py ASR/TTS
                      llm.py 大模型调用（SAIG / 方舟）· saig_qa.py 模型读题与写答 · narration_gen.py 模型讲稿 · volc_tts.py 豆包 TTS · judge.py / evaluator.py 评委与独立评分
                      worker.py 可恢复任务 · main.py 路由
backend/migrations/   SQL 迁移          backend/data/   知识库、来源在线核验记录
backend/tests/        pytest            frontend/src/   React 画面与 API 客户端      frontend/e2e/  Playwright
scripts/              init/start/stop/reset-demo/test-all/test-real、知识库构建、来源核验、盲测、文档生成
scripts/static_demo/  线上静态版的导出、构建、验证      scripts/video/  评审演示视频录制工具
tests/blind*/         独立盲测题与答案表（只给评分程序用）
evidence/             真实应用截图、冻结的评测报告、测试报告
docs/                 设计图、离线评审页 index.html、出处清单、API、验收矩阵、演示稿；docs/readme/ 本页配图
```

主要文档：[出处清单](docs/sources-list.md) · [第二轮资料补充](docs/SOURCES-ROUND2.md) · [API 与错误码](docs/API.md) · [验收矩阵](docs/ACCEPTANCE.md) · [5 分钟演示稿](docs/DEMO-5MIN.md) · [测试与证据](evidence/README.md)。

## SAIG 大模型与外部服务

哪些内容由模型生成、代码在哪、模型不可用时怎么办，见上方[真实接入 API 声明](#真实接入-api-声明)。本节是配置、限流和降级的细节。

| 能力 | 提供方 | 环境变量 | 状态 | 说明 |
|---|---|---|---|---|
| 大模型 | 火山方舟 doubao-seed-2-1-pro（OpenAI 兼容 `/chat/completions`） | `LLM_PROVIDER=ark`、`VOLC_ARK_*` | 2026-12-23 实测可用，本机当前使用 | 按 token 计费，已获授权 |
| 大模型 | SAIG 网关 qwen4-max（OpenAI 兼容 `/chat/completions`） | `LLM_PROVIDER=saig`（默认）、`SAIG_*` | 2026-12-19 实测可用，当天下午起多次超时或 503，之后没有再测 | 付费，已获授权 |
| TTS（云端） | 豆包语音合成（火山引擎） | `VOLC_TTS_*` | 2026-12-19 实测可用 | 按字数计费，已获授权 |
| TTS（本机） | macOS `say` | `TTS_ENGINE`、`TTS_VOICE_ZH`、`TTS_VOICE_EN` | 本机运行 | 免费；离线和降级路径 |
| ASR | faster-whisper（本机，开源） | `ASR_ENGINE`、`ASR_MODEL` | 本机运行 | 免费，无需账号 |
| ASR（云端） | 豆包录音文件识别极速版 | 同一个 `VOLC_TTS_API_KEY` | 未接入 | 2026-12-19 实测 1 次返回 403 `45000030`（资源 `volc.bigasr.auc_turbo` 未开通） |

- `/ready` 和评委页如实显示每个服务的状态：真实可用 / 已配置未验证 / 上游故障 / 未配置 / 测试环境停用。
- 测试桩只出现在测试文件里（`test_failures.py` 注入故障，`test_llm.py`、`test_volc.py` 用假的接口）。业务代码里没有桩，服务缺失时也不会返回演示结果。

### 大模型（SAIG 网关 / 火山方舟）

- **代码位置。** `backend/app/llm.py` 是唯一的模型调用服务，按 `LLM_PROVIDER` 选 SAIG 或火山方舟；`backend/app/saig_qa.py` 负责读题、写答和逐句核对；`backend/app/narration_gen.py` 写讲稿。调用记录表在 `backend/migrations/0003_llm.sql`，讲稿缓存在 `0005_narration_cache.sql`。测试：`test_llm.py`（L01–L26，假接口）、`test_saig_real.py`（R01–R05，真实调用）。
- **模型主导，服务器把关。** 模型读该楼全部已核验事实，自己决定回答、拒答还是纠正前提，写出每一句并列出依据的事实 id。服务器逐句核对：
  - 数字、引号内文字、专有名词、字词覆盖，都必须能在所引事实的摘录和陈述里找到；所引事实的数字和主要内容必须写进句子。
  - 记载不一致的事实不能只引其中一条。
  - 不引事实的句子只能是拒答、澄清或对题目前提的说明，不得带新的数字、名称或推测；“是的”这类确认只能复述所引事实。
  - 拒答只能说本导览收录的资料里没有，说成“没有公开记载”的句子会被删掉；英文回答不能混入中文句子。
  - 不合格的句子给模型修正一次，仍不合格就删掉；一句都留不下时改用规则路径。
- **调用方式。** 问答接口 `POST /api/v1/questions` 的 `engine` 字段：`auto`（默认，模型可用时使用）/ `saig`（要求走模型路径，失败则回落并标明；字段值沿用旧名，方舟也用它）/ `rule`（只用规则）。讲稿接口 `GET /api/v1/narrations` 首次请求时由模型生成，之后读缓存，返回 `generation.source`（`model` / `prewritten`）。
- **路径标注。** 回答里的 `generation.path`：`saig`（模型读题并写答，每句已核对；`generation.model` 是实际模型名）、`rule_fallback`（模型不可用、超时或没有能通过核对的句子，回到规则）、`rule`。所有回答卡片（含拒答和澄清）都显示路径，讲解页显示讲稿来源。同一处记录调用次数、耗时和 requestId。
- **自检与记录。** `POST /api/v1/llm/probe` 只发送固定提示“只回复 SAIG OK”（提示词沿用旧名，发往当前配置的服务），需要演示令牌，每分钟限 3 次；评委页的“实测大模型连通”按钮走这条链路。`GET /api/v1/llm/calls` 查看调用记录，不保存密钥，提示词只记哈希和长度。
- **切换模型。** 改 `.env` 里的 `LLM_PROVIDER`，再改对应的 `SAIG_MODEL` 或 `VOLC_ARK_MODEL`（换地址时改 `SAIG_BASE_URL` / `VOLC_ARK_BASE_URL`），然后重启。方舟请求带 `thinking: disabled`，否则豆包 seed 默认先思考，会变慢。接口需支持 `response_format: json_object`；不支持时自动去掉该参数重试，并用 schema 校验加有限次修复兜底。
- **容错。** 单次超时、每题总预算、并发上限和每分钟限流都可配置。401/403 判为鉴权或账户问题（如欠费），不重试；429 按 Retry-After 有限重试；5xx、超时和网络错误有限退避重试。每次调用带 `X-Request-Id` 并记录上游 id，日志已脱敏。
- **实测。** 火山方舟：r9 评测 146 题和真实用例 R01–R05，见上文「测试」。SAIG 网关：浏览器 → 本服务 → SAIG 的链路回复 “SAIG OK”，见 [evidence/saig/probe.json](evidence/saig/probe.json) 和 [截图](evidence/saig/judge-saig-probe.png)（2026-12-19，旧版界面）。

### 豆包语音合成

- **代码位置。** `backend/app/volc_tts.py` 是唯一和豆包通信的地方；`backend/migrations/0004_tts_calls.sql` 记录调用（不存 Key，文本只记哈希和长度）。`speech.py` 负责引擎选择、逐句合成拼接和回落。测试：`test_volc.py`（V01–V10，假接口）、`test_volc_real.py`（VR01–VR02，真实调用）；探测脚本 `scripts/volc_probe.py`。
- **切换。** `TTS_ENGINE=auto`：配置了 `VOLC_TTS_API_KEY` 就用豆包，否则用本机 say。`doubao`：要求用豆包，没配 Key 时用本机 say，`/ready` 写明原因。`macos_say`：只用本机 say。
- **调用方式。** 前端只调 `POST /api/v1/speech/synthesize`（`kind` 为 `narration` / `answer` / `text`），返回 `engine`（`doubao` / `macos_say`）、`mode`、`sha256` 和分段时间；`GET /api/v1/audio/:id` 返回 WAV，带 `X-Content-SHA256`。
- **逐句合成。** 讲解和回答都逐句请求豆包（PCM 24 kHz），再拼成一个 WAV，所以文字同步、暂停、±15 秒、语速、切楼即停、不叠音都和本机语音一致。`enable_inline_tag=false`，出处角标 `[n]` 在送去合成前已去掉。
- **回落。** 豆包失败时，同一段文字改用本机语音，返回 `fallbackFrom: "doubao"` 和 `fallbackReason.category`，页面写明“语音：本机语音（豆包语音暂不可用：原因）”。下次仍会先试豆包。
- **容错与计费。** 超时、每句预算、并发上限（默认 4）、每分钟限流（默认 120）可配置。401/403 和参数错误不重试；429 按 Retry-After 有限重试；5xx、超时、网络错误有限退避重试（默认最多 2 次）。每句按“模型 + 音色 + 语速 + 采样率 + 文本”缓存在 `var/<环境>/files/tts-cache/`（默认 7 天），同一句不重复计费。管理员预热 `POST /api/v1/admin/prewarm` 会合成全部 10 栋中英讲解，用豆包时按字数计费，只在需要时手动触发。
- **实测。** 探测返回 HTTP 200 和 105 KB 原始音频（[evidence/volc/probe.json](evidence/volc/probe.json)）。浏览器链路：景明大楼中文讲解 24 句（WAV 230 秒，下载字节的 sha256 与接口一致）和英文回答 3 句由豆包合成并播放，共 27 次请求，0 失败，浏览器报错 0（[evidence/volc/browser-evidence.json](evidence/volc/browser-evidence.json)）。

### 语音链路

| 环节 | 实现 | 说明 |
|---|---|---|
| 录音 | 浏览器 MediaRecorder：按住说话，或点一下开始、再点一下结束 | 第一次使用会说明用途与保存方式；不支持或被拒时自动切到键盘 |
| 识别 | 本机 faster-whisper `small`（CTranslate2 int8，CPU） | 识别稿可修改后再发送 |
| 合成 | 豆包语音合成，或 macOS `say`（Tingting 中文 / Samantha 英文） | 由 `TTS_ENGINE` 选择；带分段时间，用于文字同步 |
| 播放 | 全局只有一个播放器 | 暂停、±15 秒、0.75–1.5× 语速、进度条；切楼或离开页面就停止 |

## 线上演示版

地址：https://saig-23-jiangan-guide.netlify.app 。这是只读的静态回放版，不连后端，不调用模型。完整产品要在本地运行。线上仍是 2026-12-19 部署的旧版（提交 53ecf8d）：那时模型只组织措辞，讲稿是预写的。当前代码（模型写回答和讲稿）还没有重新部署。

- **部署。** 2026-12-19 16:35 部署到 Netlify 免费站点（项目 ID `7cfa0b79-9879-4456-9f2d-244248ba6856`），用 Netlify CLI 上传本地已构建的目录。不让 Netlify 构建，不建 Functions，不设环境变量，不关联 GitHub。[netlify.toml](scripts/static_demo/netlify.toml) 只有 SPA 回退和响应头。
- **开关。** 前端构建开关 `VITE_STATIC_DEMO=1`，代码在 `frontend/src/staticDemo.ts`。打开后 API 客户端改读 `/demo/` 下的预置快照；每页顶部有固定横幅，说明这是静态演示版。不设这个开关时，本地构建和 `test-all.sh` 的行为不变。
- **快照来源。** `scripts/static_demo/export.mjs` 从本地真实后端导出，输出在 `var/` 下，不进 Git。
  - 10 栋建筑、中英讲解文字、40 个来源详情、评委页概览与考题、公开测试材料：从后端只读接口导出。
  - 问答：基准 20 问第 4 轮 SAIG 路径的真实冻结回答（[r4-saig-benchmark-report.json](evidence/benchmark/r4-saig-benchmark-report.json)）。导出时核对知识库版本一致，不重新提问。
  - 音频：只有巴公房子中英文讲解两段，由豆包合成后转成 AAC，页面标明“AI 合成语音（豆包，预先生成的音频）”。
  - 写入前替换掉所有本地地址、本机路径和邮箱。
- **线上能用：** 目录与预置检索词（如 Yokohama）；10 栋楼的中英讲解文字；巴公房子讲解音频；引用 → 来源详情 → 原文链接；每栋楼的预置问题（回放真实冻结回答，含 2 道拒答题）；出处清单；评委页概览、考题列表、测试材料下载。
- **只有本地能用：** 自由提问和其他检索词；录音、语音识别、朗读回答；其他楼的讲解音频；评委页的演示会话、单题与批量实测、模型探测、材料导入。线上点这些会提示“演示版不可用，请本地运行”，不会假装成功。评委页的系统状态是导出时的快照，页面写明不是实时状态。
- **Netlify 徽标。** Netlify 会在页面右下角注入浮动徽标。静态版在每页底部留了空白，滚到底时问答输入栏在徽标上方。
- **构建与检查。** `scripts/static_demo/build.sh` 导出快照并构建到 `var/static-demo/dist`（不带 sourcemap）；用 `.env` 的实际值逐个匹配产物里的每个文件，只输出变量名和命中数，密钥类变量和网址必须 0 命中；再检查本地地址、模型网关、本机路径、邮箱，并解开 zip 检查内容；体积须小于 50 MB。
- **验证。** `node scripts/static_demo/verify.mjs local` 用真实 Chrome 在 426 和 390 两个宽度下点完主流程，并检查控制台报错、对外请求和下载。本地和线上都是 44/44，见 [local-verify.json](evidence/deploy/local-verify.json)、[online-verify.json](evidence/deploy/online-verify.json)，截图在 `evidence/deploy/`。

## 安全、隐私与红线

### 红线：不编造史实、不戏说历史人物

1. **知识库只收录公开资料。** 40 个来源：江岸区和湖北省文物保护单位名录、国务院第八批国保通知、武汉地方志数字方志馆的《汉口租界志》《武汉市志》、武汉市政府网站及其转载报道，以及湖北日报、长江日报（长江网）、人民网、新华社、中国日报、中国网等官方媒体。
   - 每条证据是表格单行或单句的逐字短摘，带定位和 sha256。131 条摘录都在线逐字核验过（`scripts/verify_sources.py`）。原站点已失效的方志和旧专题页用 Internet Archive 快照核验，来源记录同时写明原始地址。
   - 191 条事实各自关联明确的证据 ID，中英文表述共用同一个事实 ID。媒体报道或转述的说法，在陈述中写明出处（如“长江网2013年的介绍称…”）。
   - 2026-12-19 补充的游客常问项（建成年份、设计者、原用途/现用途、风格、层数/高度、结构、曾用名）及取舍理由见 [docs/SOURCES-ROUND2.md](docs/SOURCES-ROUND2.md)。
2. **证据与生成分开。** 模型只拿到该楼已核验的事实，写出的每句史实都要列出事实 id 并通过服务器核对。规则路径处理别名、拼写错误、代词、比较对象，以及名录里其余 59 处“不在本导览范围”的建筑，回答由复核过的事实陈述拼成。`compose.validate` 对两条路径都逐句检查：句中每个数字都必须出现在证据摘录里，否则不发布；规则路径不合格时整题降级为“暂无确切资料”。
3. **会拒答的情形：** 资料里没有的属性；资料没写到的精确细节；本导览没收录的地点或范围；鬼故事、传闻、戏说人物；追问资料没写的原因；证据冲突无法化解。
4. **错误前提会被纠正。** 题目里写错的年份、级别、地址，按资料纠正并附出处。几份资料记载不一致时，如实说明“记载不一”，并列出各自的出处。例如：花旗银行大楼的国保公布年份，名录“公布时间”栏为 2019，湖北省资料备注为 2006 年并入第六批；名录“时代”栏与建成年份不同（如德明饭店、新泰大楼、景明大楼）。
5. **网络或服务故障单独显示。** 显示为“网络故障 / 服务不可用”并提供重试，不冒充“暂无确切资料”。
6. **大模型写，服务器核。** 见上文「大模型（SAIG 网关 / 火山方舟）」。每个回答都标明走的是哪条路径。

### 密钥

- 密钥只放在被 gitignore 的 `.env` 里，不进 Git、前端、日志或报告。调用记录不存 Key，提示词和合成文本只记哈希和长度。
- 线上静态版构建时逐个文件比对 `.env` 的值，密钥类变量必须 0 命中。
- 公开仓库不提交环境密钥、真实报名记录、私有文档或评委上传的样本。

### 录音与个人信息

- 原始录音只在识别期间存在服务器临时文件里，识别结束立即删除。数据库只保存文字转写和音频哈希。
- 合成音频缓存 24 小时（`AUDIO_TTL_HOURS`）。worker 每 10 分钟清理过期文件和超过 10 分钟的临时文件。
- 对话令牌只能读取、删除自己的对话；演示令牌 12 小时有效，评测、复核、导入和重置只作用于本次演示。
- 清空全部演示数据：运行 `./scripts/reset-demo.sh`，或在评委页对本次演示“一键重置”。

### 演示数据

- 建筑图片都是 AI 示意，页面已标注。`docs/design/` 里的设计图是 AI 生成的设计参考，不是程序截图；真实应用截图在 `evidence/screenshots/`。
- `evidence/` 里的截图和报告都来自真实运行，已脱敏，不含令牌、密钥或个人信息（见 [evidence/README.md](evidence/README.md)）。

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

- 所有版本锁定在 `backend/requirements.lock` 和 `frontend/package-lock.json`，没有系统级安装。
- 付费外部服务是大模型（SAIG 网关或火山方舟）和豆包语音合成，都已获授权。
- three.js 的包体变化（生产构建）：主包 246,406 → 252,889 字节，gzip 后 79,831 → 82,520，增加约 2.7 KB；按需加载的 `three-lite` 分包 517,426 字节，gzip 后 127,212，只在讲解页下载。细节见 [evidence/motion/README.md](evidence/motion/README.md)。

## 已知限制

截至 2026-12-23：

- **模型路径耗时。** 单题中位数约 4 秒，最长 13 秒（方舟，r9，五套题并行）；每题预算 30 秒。超时会回到规则路径，`generation.path` 标明 `rule_fallback`。
- **大模型服务依赖账户状态。** 火山方舟账户欠费时返回 403，SAIG 网关在 2026-12-19 下午起多次超时或 503。两种情况都会回到规则路径并在界面标明；开场前先在评委页点一次“实测大模型连通”。
- **豆包讲解首次出声慢。** 一段讲解要逐句合成约 24 句，首次约 15–25 秒才能出声，之后命中缓存即时播放。整段 WAV 约 0.05 MB/秒（230 秒约 11 MB），仅限本机运行。
- **豆包 ASR 未接入。** 同一 Key 未开通识别资源（403），识别用本机 faster-whisper。开通需在火山引擎控制台操作，属付费资源。
- **线上版只是回放，而且是旧版。** 只回放 20 道预置问题在旧版代码（ab0a990）上的真实冻结回答；模型写的回答和讲稿还没有导出到线上。自由提问和语音需要本地运行。
- **截图早于部分改动。** `evidence/screenshots/` 拍摄于 2026-12-19 09:32，早于 SAIG 接入、豆包接入和第二轮资料补充：画面里朗读是本机 TTS，回答走规则路径，出处页的知识库版本是 kb-1437f37d5c8f。接入后的样子见 `evidence/saig/`、`evidence/volc/` 和 `evidence/deploy/`。
- **资料冲突与缺口。**
  - 德明饭店的建成年份（1910/1914/1919）和层数（3/5）在不同资料中说法不一，问到时如实列出各说法，按“暂无确切资料”处理。
  - 赞育药房、电话局、天主堂的设计者仍没有可核验的资料。
  - 江岸区政府网站的一个页面（2021 年建议办理意见，`S-JA-PROPOSAL`）在 2026-12-23 返回 404，Internet Archive 也没有快照。它支撑 2 条事实（赞育药房腾退、德明饭店修缮方案研讨）；这两条在 2026-12-19 逐字核验过，但现在点“查看原文”打不开。
- **主控私有 20 题第 3 轮（旧版，提交 e56c69b，开发栈）：18/20。** 改成模型写回答之后没有重测过这套题。
  - 题目从未给过开发会话，但已按类别反馈过两轮，所以不算首轮盲测。
  - 可答题直答正确 13/15；诱导题 5/5 正确拒答；编造 0；抽查的引用都能支撑结论。
  - 仍有两题拒答：问上海路天主堂的建筑风格（知识库里没有可核验的风格表述）；问赞育药房卖什么（被归到“原始用途”槽位，最终拒答）。
  - 表述问题，未修：有两题把同一事实用同一条引用说了两遍；问德明饭店改名的那题附了 7 条引用，夹带了火灾、店名含义等离题信息。
  - 这一轮按要求只记录，不改代码。
- **待人工。** 盲测 B18 复述了错误前提中的 “municipal” 仅用于否定，自动评分标为待人工，不算自动通过。真人街头噪声下的识别、耳机播放、评委网络下原文链接能否打开、措辞是否恰当、与设计稿逐屏比对，都需要人工检查。
- **依赖审计（只读，未升级）。**
  - `npm audit` 4 项，均有修复版本：`vite` 严重（开发服务器路径穿越，以及 Windows 下 launch-editor 的问题）；`esbuild` 中等（开发服务器可被任意网站请求）；`react-router` 高（`<Link>`/`useNavigate` 反斜杠开放重定向、SSR 反序列化；本应用无 SSR，导航目标都是站内固定路径）；`react-router-dom` 中等（随 react-router）。
  - 前两项只影响开发服务器（本项目只绑定 127.0.0.1）。升级需要重新回归，本轮未做。
  - `pip-audit` 本机未安装，按要求不安装，未审计 Python 依赖。Python 版本保持 3.9。

### 有意不做

以下几项是刻意不做的，不是遗漏：

- **让模型自己补史实**：模型只能用服务器给它的已核验事实；每句史实都要列出依据并通过核对，对不上的删掉，不会因为“模型知道”就放行。
- **讲资料以外的故事**：鬼故事、传闻、戏说人物、精确到时分的细节一律拒答，不为“讲得好听”补内容。
- **保存原始录音**：录音只在识别期间存在临时文件里，识别结束立即删除，数据库只存文字转写和音频哈希。
- **在业务代码里放桩或演示结果**：测试桩只在测试文件里；服务缺失时如实报错或回落并标明，不返回假结果。
- **让线上版调用模型**：线上只回放真实冻结回答，不连后端，不设环境变量，自由提问和语音一律提示本地运行。

## 鸣谢

- [马善政毛笔楷书 Ma Shan Zheng](https://github.com/googlefonts/mashanzheng)：本页横幅和预览卡的标题用字，SIL Open Font License 1.1。只在生成 README 配图时用，字体文件不进仓库。
- [思源黑体 Noto Sans SC](https://github.com/notofonts/noto-cjk)：本页配图的正文用字，SIL Open Font License 1.1。
- [faster-whisper](https://github.com/SYSTRAN/faster-whisper)、CTranslate2 和 Systran/faster-whisper-small 模型：本机语音识别。
- FastAPI、uvicorn、pydantic、httpx、React、Vite、three.js、Playwright 等开源项目，见「依赖与许可」。
- 公开资料：江岸区和湖北省文物保护单位名录、国务院第八批国保通知、武汉地方志数字方志馆、武汉市政府网站和各官方媒体的报道；原站点失效的页面用 Internet Archive 快照核验。完整清单见 [docs/sources-list.md](docs/sources-list.md)。
- 赛题交接包提供的设计参考图、Figma 原型和离线评审页（`docs/design/`、[figma-map.json](figma-map.json)、`docs/index.html`）。
- SAIG 黑客松提供的大模型接口（qwen4-max）；火山方舟 doubao-seed-2-1-pro；火山引擎豆包语音合成。

## 附录

### 评审演示视频

`scripts/video/` 是录制评委演示视频的工具，来自同一团队的视频工具包，按本项目改写过（配色、目录分组、Python 代码高亮、对照推送分支、麦克风参数），工具包说明见 [scripts/video/README.md](scripts/video/README.md)。已提交的视频在旧版代码上录制（模型只组织措辞）。录制脚本是 `scripts/video/q23.mjs`，全片约 4 分钟，按评委评分表分 7 段：产品介绍、本地文件夹、前后端代码、Git 与 GitHub、完整演示、亮点、AI 使用声明。

```bash
node scripts/video/q23.mjs --slides     # 只把自做页面渲染成 PNG，看版面（不启动服务、不调用付费接口）
node scripts/video/q23.mjs --preview    # 系统语音预览：完整走一遍，输出 提交视频/预览/
node scripts/video/q23.mjs              # 正式版：豆包配音，输出 提交视频/SAIG-23-演示视频.mp4 + .srt + 视频讲稿.md
```

- **真实执行。** 脚本在 7230/7231 端口另起一套隔离的后端、worker 和前端，数据库在 `var/video/`，每次重建，讲解配音缓存保留。演示段接真实的 SAIG、豆包语音合成和本机 Whisper，用真实 Chrome 点击。麦克风输入是一段 macOS `say` 合成的提问录音（做法同 E2E 用例 E06），视频里会说明。录屏不带页面声音，讲解原声是从接口取回的同一段 WAV，截前 7.5 秒放进音轨。
- **录制时核对。** 口播里的数字（来源数、事实数、测试数、基准与盲测成绩）和提交号，录制时都从仓库文件和 `/ready` 核对。正式版还要求本地 HEAD 与 GitHub 上 `feat/saig-23` 分支的最新提交一致。任何一项对不上就中止，不出片。
- **费用。** 每次正式录制调用豆包约 40 句旁白，按内容缓存，重录只合成改过的句子。讲解预热是巴公房子中文讲解约 14 句；录制前会清掉演示栈自己的语音缓存，所以镜头里的“豆包语音合成”是本次的真实调用。SAIG 每次录制约 4 个问题。
- **密钥。** 旁白配音读 `.env` 里已有的 `VOLC_TTS_API_KEY`，只读进内存，不打印；不新增变量，也不改 `.env`。
- **不进 Git。** 视频输出目录 `提交视频/` 已加入 `.gitignore`。

### 设计交接

[画框、尺寸与跳转关系 JSON](figma-map.json) 只包含本题节点，设计基准为 426×923。下表图片是 AI 生成的设计参考，不是程序截图。

| 主画面 | Figma | 操作 |
| --- | --- | --- |
| [01 建筑目录](docs/design/01.png) | [定位](https://www.figma.com/design/o9pyJblk2NvUkRUOFDsgUY/数命科技?node-id=105-32) | 从十栋建筑选巴公房子 |
| [02 沉浸讲解播放器](docs/design/02.png) | [定位](https://www.figma.com/design/o9pyJblk2NvUkRUOFDsgUY/数命科技?node-id=105-44) | 试听讲解，检查暂停与切换 |
| [03 中英语音问答](docs/design/03.png) | [定位](https://www.figma.com/design/o9pyJblk2NvUkRUOFDsgUY/数命科技?node-id=105-46) | 中英文各问一题 |
| [04 出处详情](docs/design/04.png) | [定位](https://www.figma.com/design/o9pyJblk2NvUkRUOFDsgUY/数命科技?node-id=105-47) | 点开脚注核对来源 |
| [05 暂无确切资料](docs/design/05.png) | [定位](https://www.figma.com/design/o9pyJblk2NvUkRUOFDsgUY/数命科技?node-id=105-50) | 问谁铺了第一块砖，观察拒答 |

- 离线评审页 [docs/index.html](docs/index.html) 仍可直接打开使用；`python3 tests/verify.py` 用来校验交接素材。
- Figma：[画布](https://www.figma.com/design/o9pyJblk2NvUkRUOFDsgUY/数命科技?node-id=103-4)（只读）· [播放原型](https://www.figma.com/proto/o9pyJblk2NvUkRUOFDsgUY/数命科技?page-id=103%3A4&node-id=105-32&starting-point-node-id=105%3A32&scaling=scale-down) · [下载实测材料 kit.zip](docs/kit.zip)

### 开发入口

[本题 Claude 独立任务](CLAUDE.md) · [四项目总调度提示词](COORDINATOR.md)
