# 证据目录 · 江岸听街（SAIG #23）

这里只放**真实运行**产生的材料：截图来自本机运行中的应用，报告来自真实 API 冻结的回答。脱敏后不含令牌、密钥或个人信息。设计参考图在 `docs/design/`，与这里分开。

## 截图（`screenshots/`）

由 `frontend/tools/capture-evidence.mjs` 驱动真实 Chrome 点击运行中的 dev 服务（5123/8123）拍摄。移动端为 426×923 @2x，评委页为 1440×900。拍摄过程中浏览器报错为 0（`capture-log.json`）。

| 文件 | 内容 |
|---|---|
| `01-catalog.png` | 01 建筑目录：10 栋、AI 示意标注、讲解播放入口 |
| `02-narration.png` | 02 沉浸讲解：本机 TTS 播放中，快进 15 秒后，文字同步与引用 |
| `03-ask-zh-en.png` | 03 问答：中文问建成年份、英文追问层数（代词），回答带 [n] 引用和朗读按钮 |
| `04-source.png` | 04 出处详情：来源、发布平台、日期、核验时间、高亮摘录、原文链接 |
| `05-unknown.png` | 05 暂无确切资料：“第一块砖是谁铺的？”无出处拒答，附“你可以问” |
| `06-judge-overview.png`、`07-judge-batch-run.png` | 评委页：隔离演示中批量盲测 20 题的执行、冻结、独立评分结果，以及导出按钮 |

## 评测报告

| 目录 | 内容 |
|---|---|
| `benchmark/` | 基准 20 问（10 中 10 英，含 2 道证据不足题），经评委流程执行：先冻结回答，再由独立评分程序比对 answer-key.csv。有 JSON、CSV、可打印 HTML 三种格式。 |
| `blind/`、`blind2/`、`blind3/` | 三套独立盲测：冻结的回答（`*-frozen.json`）与评分报告（`*-report.md/csv`）。首跑结果和修复后复跑分开保存，见 `BLIND-RESULTS.md`。第三套在返修代码提交冻结之后才首次运行。 |
| `blind4/` | 第四套独立盲测（30 题），在第二轮返修中由未参与开发的子代理编写。冻结前从未打开。`r2-*` 是首跑（两条路径），`r2b-rule-rerun-*` 是规则路径因评测脚本节奏触发本服务 429 后用同一代码重跑，`r3-*`（ade1eaa）和 `r4-*`（ab0a990）是修复后复跑（已非盲测）。`r6-*` 到 `r9-*` 是改为模型写回答之后的复跑（火山方舟），见 `BLIND-RESULTS.md` 的“第三轮”；`blind/` 到 `blind3/` 里的同名文件也是。 |
| `benchmark/r2-*`、`r3-*`、`r4-*`、`r6-*` 到 `r9-*` | 基准 20 问在规则路径和模型路径（文件名里的 `saig`）下分别执行；r2–r4 是 SAIG 网关 qwen4-max，r6 起是火山方舟 doubao-seed-2-1-pro。r8、r9 只跑模型路径，规则路径代码与 r7 相同。`*-rescored.json` 是修正评分程序后对同一批冻结回答的重新评分，不是重新提问。 |
| `saig/` | SAIG 大模型真实联调证据（已脱敏）：网关兼容性探测 `gateway-compat.json`、浏览器 → 本服务 → SAIG 的“只回复 SAIG OK”实测 `probe.json` 与截图 `judge-saig-probe.png`、产品内 SAIG 措辞回答截图 `product-saig-answer.png`、`test-real.sh` 的真实网关用例结果 `test-real-saig.json`。这些都是 2026-12-19 的旧版界面和代码。`test-real-ark.json` 是同一组用例 2026-12-23 在火山方舟上的结果。 |
| `volc/` | 豆包语音合成（火山引擎）真实联调证据：一次性探测 `probe.json`（TTS 以 PCM 返回 200；ASR 极速版 403 资源未开通）、浏览器 → 本服务 → 豆包 → 播放的记录 `browser-evidence.json`，截图 `narration-zh-doubao.png`（中文讲解）与 `answer-en-doubao.png`（英文回答朗读）。不含任何音频文件或密钥。 |
| `motion/` | 讲解页 three.js 声场动效：426/390/375/320/1280/1440 宽度的播放中截图、减少动态效果时的静态降级截图、包体与许可说明 `README.md`。 |
| `test-runs/` | 最近一次 `scripts/test-all.sh` 的分层结果摘要，以及 `scripts/test-real.sh` 的来源在线复核结果。 |

所有报告的自动判定**只核对客观项**，不是老师打分，也不预示现场成绩。需要判断的题标为“待人工”。

## 最近一次实跑

见 `test-runs/SUMMARY.md`。
