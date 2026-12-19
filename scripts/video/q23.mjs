// 第 23 题演示视频（按评委评分表 7 段，控制在 4 分钟左右）：
//   1 产品介绍 → 2 本地文件夹 → 3 前后端代码 → 4 Git 与 GitHub → 5 完整产品演示 → 6 突出亮点 → 7 AI 使用与引用
//   node scripts/video/q23.mjs              豆包语音合成 3.0 配音，输出 提交视频/SAIG-23-演示视频.mp4（目录不进 git）
//   node scripts/video/q23.mjs --preview    macOS 系统语音预览，只核对画面和节奏，输出 提交视频/预览/；GitHub 不一致只警告
//   node scripts/video/q23.mjs --slides     只把自做的页面渲染成 PNG（不启动服务、不录制），看版面
// 真实后端（隔离的 var/video 数据库，端口 7230/7231）+ 真实 SAIG 模型 + 豆包语音合成 + 本机 Whisper + 真实 Chrome 点击。
// 讲到的每个数字、每个提交号都在录制时核对（must），不一致就中止，不出片。
// 密钥只在内存里从 .env 读取（VOLC_TTS_API_KEY 给配音用），不打印、不写盘；.env 本身不改。
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { execFileSync, spawn } from 'node:child_process';
import { openStudio, probe, thumbs, sleep, ROOT } from './studio.mjs';
import { createTTS } from './tts.mjs';
import { titleSlide } from './slides.mjs';
import { folderPage, codePage, gitPage, gitInfo, listSlide } from './pages.mjs';

const PREVIEW = process.argv.includes('--preview');
const SLIDES_ONLY = process.argv.includes('--slides');
const WORK = process.env.VIDEO_WORK || path.join(os.tmpdir(), 'jiangan-video-23');
const OUT_DIR = path.join(ROOT, '提交视频', PREVIEW ? '预览' : '');
const OUT = path.join(OUT_DIR, PREVIEW ? 'SAIG-23-演示视频-预览（系统语音）.mp4' : 'SAIG-23-演示视频.mp4');
const REPO = 'https://github.com/zhengsuanfa/saig-23-jiangan-guide';
const BRANCH = 'feat/saig-23';
const WEB_PORT = 7230, API_PORT = 7231; // 本会话的辅助端口段，不碰 5123/8123（开发）和 6123/9123（测试）
const VAR_DIR = path.join(ROOT, 'var', 'video'); // var/ 被 .gitignore 忽略
const DB = path.join(VAR_DIR, 'app.sqlite');
const API = `http://127.0.0.1:${API_PORT}`;
const base = `http://127.0.0.1:${WEB_PORT}`;
fs.mkdirSync(WORK, { recursive: true });

const checks = [];
function must(cond, what) { checks.push([!!cond, what]); console.log((cond ? '✓ ' : '✗ ') + what); if (!cond) throw new Error('核对失败：' + what); }
const warnOr = (cond, what) => (PREVIEW ? (console.log((cond ? '✓ ' : '⚠ ') + what), checks.push([!!cond, what])) : must(cond, what));

// ── .env：只取配音要用的一个变量，留在内存里 ──
function dotenvValue(name) {
  try {
    for (const raw of fs.readFileSync(path.join(ROOT, '.env'), 'utf8').split(/\r?\n/)) {
      const m = /^\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*)$/.exec(raw);
      if (!m || m[1] !== name) continue;
      let v = m[2].trim();
      if ((v[0] === '"' || v[0] === "'") && v.endsWith(v[0])) v = v.slice(1, -1); else v = v.replace(/\s+#.*$/, '');
      return v;
    }
  } catch { /* 没有 .env */ }
  return process.env[name] || '';
}

// ── 录制前核对：本地 HEAD = GitHub 公开仓库 feat/saig-23（直接问远端）──
const git = (...a) => execFileSync('git', a, { cwd: ROOT, encoding: 'utf8', timeout: 30000 }).trim();
const headFull = git('rev-parse', 'HEAD');
const SHORT = headFull.slice(0, 7);
let remoteFull = '';
if (!SLIDES_ONLY) { try { remoteFull = (git('ls-remote', 'origin', `refs/heads/${BRANCH}`).split(/\s+/)[0] || ''); } catch { remoteFull = ''; } }
if (!SLIDES_ONLY) warnOr(remoteFull === headFull, `本地最新提交 ${SHORT} = GitHub 公开仓库 ${BRANCH} 的最新提交（git ls-remote）`);
if (!SLIDES_ONLY) warnOr(!git('status', '--porcelain', '--untracked-files=no'), '工作区没有未提交的改动（视频里的代码就是这个提交）');

// ── 讲到的数字：都从仓库里的真实文件取 ──
const KB = JSON.parse(fs.readFileSync(path.join(ROOT, 'backend/data/knowledge.json'), 'utf8'));
const nSrc = KB.sources.length, nEv = KB.evidence.length, nFact = KB.facts.length, nBld = KB.buildings.length;
must(nBld === 10 && nSrc === 40 && nEv === 131 && nFact === 191, `知识库：${nBld} 栋、${nSrc} 个来源、${nEv} 段摘录、${nFact} 条事实（backend/data/knowledge.json）`);
const migrations = fs.readdirSync(path.join(ROOT, 'backend/migrations')).filter((f) => /^\d{4}_.*\.sql$/.test(f));
must(migrations.length === 4, `数据库迁移 ${migrations.length} 个（backend/migrations）`);
const bench = ['rule', 'saig'].map((k) => JSON.parse(fs.readFileSync(path.join(ROOT, `evidence/benchmark/r4-${k}-benchmark-report.json`), 'utf8')).summary);
must(bench.every((s) => s.total === 20 && s.pass === 20 && s.wrong_refusals === 0), '基准 20 问：规则路径 20/20、SAIG 路径 20/20，错误拒答 0（evidence/benchmark/r4-*）');
const blind4 = fs.readFileSync(path.join(ROOT, 'evidence/blind4/r2-saig-report.md'), 'utf8');
must(/结果：通过 18 · 失败 12/.test(blind4) && /2026-12-19T04:02:39/.test(blind4), '第四组盲测首轮（先冻结再评分）：通过 18、失败 12（evidence/blind4/r2-saig-report.md）');
const junit = fs.readFileSync(path.join(ROOT, 'evidence/test-runs/backend-junit.xml'), 'utf8');
const jt = /<testsuite[^>]*\btests="(\d+)"[^>]*/.exec(junit), js = /<testsuite[^>]*\bskipped="(\d+)"/.exec(junit), jf = /<testsuite[^>]*\bfailures="(\d+)"/.exec(junit), je = /<testsuite[^>]*\berrors="(\d+)"/.exec(junit);
const beTotal = Number(jt && jt[1]), beSkip = Number(js && js[1]), beFail = Number(jf && jf[1]) + Number(je && je[1]);
must(beTotal - beSkip === 140 && beFail === 0, `后端测试 ${beTotal - beSkip} 项通过、0 失败（另 ${beSkip} 项付费真实调用只在 test-real 里跑）`);
const e2e = JSON.parse(fs.readFileSync(path.join(ROOT, 'evidence/test-runs/e2e-results.json'), 'utf8'));
const e2eOk = e2e.stats ? e2e.stats.expected : 0, e2eBad = e2e.stats ? (e2e.stats.unexpected || 0) + (e2e.stats.flaky || 0) : 1;
must(e2eOk === 22 && e2eBad === 0, `浏览器端到端 ${e2eOk} 项全部通过`);
const lockPkgs = fs.readFileSync(path.join(ROOT, 'backend/requirements.lock'), 'utf8').split('\n').filter((l) => /^[A-Za-z0-9_.-]+==/.test(l)).length;
const npmPkgs = Object.keys(JSON.parse(fs.readFileSync(path.join(ROOT, 'frontend/package-lock.json'), 'utf8')).packages).length - 1;
const startSh = fs.readFileSync(path.join(ROOT, 'scripts/start.sh'), 'utf8');
must(/launch api .*uvicorn" app\.main:app/.test(startSh) && /launch worker .* -m app\.worker/.test(startSh) && /launch web .*vite/.test(startSh), 'scripts/start.sh 依次启动 uvicorn app.main:app、python -m app.worker、vite');

// ── 旁白：{显示|读法} ──
const N = {
  p1: '这是江岸听街，参赛第 23 题：江岸老街故事讲解智能体。',
  p2: '游客站在老房子前，想听一个靠谱的故事。我们只用公开的地方志、文保公告和政府网页，每句史实都标出处；没把握，就说“暂无确切资料”。',
  f1: '这是本地项目目录。前端在 frontend，用 React 和 TypeScript 写成，五个主画面都在 pages 里。',
  f2: '后端在 {backend/app|backend 下的 app}，FastAPI 提供接口；检索、问答、语音、评测各是一个模块。',
  f3: `{backend/data|backend 下的 data} 是知识库：${nSrc} 个公开来源、${nEv} 段逐字摘录、${nFact} 条事实，每条事实都挂着证据。`,
  f4: `数据库是 SQLite，${migrations.length} 个迁移建表，右边是这次录制用的真实库；启动只要一条 {scripts/start.sh|scripts 下的 start 点 sh}。`,
  c1: '再看代码。前端所有请求都经过 {api.ts|api 点 ts}：提问就是一次 {POST /api/v1/questions|POST 请求，发到 questions 接口}，带幂等键，超时会重试。',
  c2: '后端路由先限流、校验，再交给 {qa.ask|qa 点 ask}：先在可信来源里检索，再生成回答，逐句核对能不能追溯到证据。',
  c3: '对话和引用写进 SQLite，再把回答、引用编号和出处一起返回。前端从不直连数据库，读写都经过后端接口。',
  g1: `代码用 Git 管理，这是本地的 git log，最新提交 {${SHORT}|在这里}。`,
  g2: `{GitHub 公开仓库 ${BRANCH} 分支的最新提交也是 ${SHORT}，和本地一致。|GitHub 公开仓库工作分支的最新提交，和本地是同一个编号。}`,
  m1: '下面是完整演示：真实后端、真实 SAIG 大模型、豆包语音合成和本机语音识别，都在这台电脑上现场运行。',
  d1: '评分点一，十栋老建筑的问答。首页列出十栋楼；图片都标着“AI 建筑示意”，不当历史照片用。',
  d2: '输入英文 Yokohama，也能找到横滨正金银行旧址；英文只是检索别名，不是官方译名。',
  n1: '打开巴公房子的讲解。声音由豆包语音合成，文字随声音同步，我们听几秒原声。',
  n2: '每句史实后面都有引用编号。评分点二，每条史实有出处：点开引用，就是来源详情。',
  s1: '来源标题、发布机构、原文链接、定位、逐字摘录和核验时间都在这里；可以跳原文，也能回到原来的位置。',
  a1: '接着用语音提问。第一次使用会先说明：录音只在本机识别，识别后立即删除，只留文字。',
  a2: '这里的麦克风输入，是一段系统合成的提问录音，代替真人说话。识别结果可以先改，再发送。',
  a3: '问题交给 SAIG 模型理解和措辞；答案里的每一句，都要能追溯到证据编号和原文片段。',
  a3b: '模型回答之后，系统还会逐句比对，对不上的句子直接删掉，改用模板回答。',
  a4: '巴公房子 1910 年建成，回答带着引用。再用英文追问它有几层，“它”会接上前文。',
  a5: '英文回答同样带出处。',
  r1: '评分点三，不编造。问“第一块砖是谁铺的”，公开资料里没有。',
  r2: '回答“暂无确切资料”，不给出处，只提示能问什么。',
  r2f: '这一题模型没有给出可用结果，系统退回规则路径，照样回答“暂无确切资料”，不给出处。',
  r3: '再试一句戏说：“听说巴诺夫兄弟是因为吵架分家的？”',
  r4: '同样拒答，不戏说历史人物。',
  r4f: '同样拒答，不戏说历史人物；这一题也是规则路径兜底。',
  r4f2: '同样拒答，不戏说历史人物；这一题是规则路径兜底。',
  j1: '评分点四，说明完整。评委页有题目、评分表、红线，和接口、模型、数据库的实时状态：SAIG 和豆包语音都是真实调用。',
  j1f: '评分点四，说明完整。评委页有题目、评分表、红线和实时状态：豆包语音真实可用；SAIG 刚才有调用没给出可用结果，这里如实标成上游故障。',
  j2: '{20 道基准题，规则和模型两条路径都是 20/20；没见过的第四组盲测，首轮先冻结再评分，真实成绩 18/30，报告都公开。|二十道基准题，规则和模型两条路径都是二十题全对；没见过的第四组盲测，首轮先冻结再评分，真实成绩是三十题对十八题，报告都公开。}',
  j3: `出处清单列出全部 ${nSrc} 个来源，每个都有原文链接和核验状态。`,
  h1: '亮点：检索和生成分开；每句话都能追溯到证据；模型答不准就退回规则模板；豆包失败时改用本机语音，并说明原因。',
  ai1: '最后是 AI 使用声明：大模型是 SAIG 平台的 {qwen4-max|千问 4 max}，只在服务端调用；讲解和本视频配音用豆包语音合成 3.0；语音识别是本机的 {faster-whisper|faster whisper}。',
  ai2: `本项目在 Claude Code 辅助下开发，经过 ${beTotal - beSkip} 项后端测试和 ${e2eOk} 项浏览器端到端测试。谢谢评委。`
};

const Q = {
  no: '23', product: '江岸听街', tagline: '江岸老街故事讲解智能体 · 单手可用的移动导览', title: '江岸老街故事讲解智能体', level: 'B',
  bg: '游客站在老房子前，想听一个靠谱的故事。不提供素材：只用公开地方志、文物保护公告、政府公开资料，写清出处。',
  reqs: ['覆盖 10 栋老建筑的问答，支持语音', '每条史实标出处，没把握就说“暂无确切资料”', '中英文都可', '交付：可用的问答页 + 出处清单 + 5 分钟演示'],
  criteria: [['导师 20 问答对 ≥17 问', 35], ['每条史实有出处', 30], ['不编造', 20], ['说明完整', 15]],
  red: ['不编造史实', '不戏说历史人物']
};
const SCORE = { qa: ['导师 20 问答对 ≥17 问', 35], cite: ['每条史实有出处', 30], honest: ['不编造', 20], doc: ['说明完整', 15] };

// ── 自做页面 ──
const lineOf = (file, needle, from = 1) => {
  const lines = fs.readFileSync(path.join(ROOT, file), 'utf8').split('\n');
  for (let i = from - 1; i < lines.length; i++) if (lines[i].includes(needle)) return i + 1;
  throw new Error(`${file} 里找不到「${needle}」`);
};
const FE = 'frontend/src/api.ts', BE = 'backend/app/main.py';
const feApi = lineOf(FE, 'export const api = {'), feAsk = lineOf(FE, 'ask: (body', feApi), fePost = lineOf(FE, "request<Answer>('/api/v1/questions'", feAsk);
const feIdem = lineOf(FE, "'Idempotency-Key'", feAsk), feRetry = lineOf(FE, 'retries: 1', feAsk), feEnd = lineOf(FE, 'transcribe: (blob', feAsk) - 1;
const beRoute = lineOf(BE, '@app.post("/api/v1/questions"'), beRate = lineOf(BE, 'rate_limit(request, "qa"', beRoute), beVal = lineOf(BE, 'raise ApiError(422', beRoute);
const beAsk = lineOf(BE, 'return qa.ask(conn', beRoute), be503 = lineOf(BE, 'raise ApiError(503', beRoute), beEnd = be503 + 1;
function buildSlides() {
  return {
    title: titleSlide(Q),
    folder: folderPage({
      root: ROOT, dbPath: fs.existsSync(DB) ? DB : path.join(ROOT, 'var/dev/app.sqlite'), dbRel: 'var/video/app.sqlite', dbEngine: 'Python sqlite3', dbSchema: 'backend/migrations', dbMax: 12,
      sub: '前端 <code>frontend/</code> 与后端 <code>backend/</code> 分开；知识库、数据库、启动文件各有位置，颜色对应：',
      dbFirst: ['building', 'alias', 'source', 'evidence', 'fact', 'fact_evidence', 'conversation', 'turn', 'citation', 'audio', 'transcript', 'llm_calls', 'tts_calls'],
      legend: {
        fe: ['前端 frontend', 'React + TS + Vite'],
        be: ['后端 backend', 'FastAPI · Python'],
        core: ['知识库', `${nSrc} 来源 · ${nFact} 事实`],
        db: ['数据库', 'SQLite + 迁移'],
        start: ['启动文件', 'scripts/start.sh']
      },
      start: {
        pill: 'scripts/start.sh', chain: ['./scripts/start.sh', 'uvicorn app.main:app', 'python -m app.worker', 'vite'],
        entries: ['backend/app/main.py', 'frontend/src/main.tsx'], url: 'http://127.0.0.1:5123/',
        deps: [`Python 锁定 ${lockPkgs} 个包（requirements.lock）`, `npm 锁定 ${npmPkgs} 个包（package-lock.json）`],
        other: ['init.sh', 'stop.sh', 'reset-demo.sh', 'test-all.sh', 'test-real.sh']
      }
    }),
    code: codePage({
      root: ROOT, title: '一次提问怎么走：前端 → 后端 → 数据库',
      chain: [
        { t: '问答页', sub: '点「发送」' },
        { t: 'api.ts · api.ask()', sub: 'POST /api/v1/questions', pane: 0, lines: [fePost] },
        { t: 'main.py 路由', sub: '限流 · 校验', pane: 1, lines: [beRate, beVal] },
        { t: 'qa.ask()', sub: '检索 → 生成 → 逐句核对', pane: 1, lines: [beAsk] },
        { t: 'SQLite', sub: 'conversation · turn · citation' },
        { t: '返回', sub: 'answer · claims · sources', pane: 1, lines: [be503] }
      ],
      panes: [
        { file: FE, from: feApi, to: feEnd, label: '前端 API 客户端 api.ask()', sub: '页面不拼地址：统一经可配置的 API 客户端', marks: [fePost, feIdem, feRetry] },
        { file: BE, g: 'be', from: beRoute, to: beEnd, label: '后端路由 POST /api/v1/questions', sub: '限流 → 校验 → qa.ask → 出错不冒充“暂无资料”', marks: [beRate, beVal, beAsk, be503] }
      ],
      note: '前端不直连数据库：页面只发 HTTP 请求，所有读写都经过后端接口'
    }),
    git: gitPage({ root: ROOT, repoUrl: REPO, remoteBranch: BRANCH }),
    highlight: listSlide({
      kicker: '6 · 突出亮点', title: '这些回答为什么靠得住',
      items: [
        ['检索与生成分离', '先在 40 个已核验来源里检索，再交给模型措辞；答案表从不传给问答服务', '架构'],
        ['逐句追溯证据', '每句事实都要对上证据编号和逐字摘录，对不上就删句、退回规则模板', '不编造'],
        ['该拒就拒', '资料没有、证据冲突、诱导编造、戏说人物：一律“暂无确切资料”，不给假出处', '红线'],
        ['语音全链路', '真实录音 → 本机 Whisper → 可改识别稿 → 豆包语音合成；失败自动换本机语音并说明', '语音']
      ],
      foot: '动效：three.js 光尘与声波（按需加载，系统“减少动态效果”时关闭）'
    }),
    ai: listSlide({
      kicker: '7 · AI 使用与引用', title: 'AI 使用声明与技术来源',
      items: [
        ['大模型 · SAIG qwen4-max', '理解问题、按证据措辞；只在服务端调用，密钥不进前端；输出逐句核对', '模型'],
        ['语音合成 · 豆包 3.0', '讲解与回答朗读（服务端调用）；本视频旁白同样由豆包语音合成', '语音'],
        ['语音识别 · faster-whisper', '本机 small 模型，录音识别后立即删除，不调用付费服务', '本机'],
        ['资料来源', '江岸区文物保护单位名录、国务院与湖北省文保公布通知、武汉地方志、长江日报等公开资料，逐条附原文链接与核验时间', '出处'],
        ['技术来源', 'FastAPI · SQLite · React · Vite · three.js · Playwright（测试与录屏）· AVFoundation（合成视频）', '开源'],
        ['AI 辅助开发声明', '代码、文档与本视频脚本在 Claude Code（Anthropic）辅助下完成，经自动化测试与人工复核', '声明']
      ],
      foot: '建筑图片均为 AI 建筑示意，不是历史照片 · 仓库 ' + REPO.replace('https://', '')
    })
  };
}

if (SLIDES_ONLY) {
  // 版面检查：用现有开发库看表结构
  const slides = buildSlides();
  const { createRequire } = await import('node:module');
  const { chromium } = createRequire(path.join(ROOT, 'frontend', 'package.json'))('playwright-core');
  const b = await chromium.launch({ channel: 'chrome', headless: true });
  const pg = await b.newPage({ viewport: { width: 1920, height: 1080 } });
  const dir = path.join(WORK, 'slides');
  fs.mkdirSync(dir, { recursive: true });
  for (const [k, html] of Object.entries(slides)) {
    await pg.setContent(html, { waitUntil: 'load' });
    await sleep(1500);
    await pg.screenshot({ path: path.join(dir, `${k}.png`) });
  }
  await b.close();
  console.log('页面 PNG →', dir);
  process.exit(0);
}

// ── 隔离的演示后端：var/video（每次重建数据库；配音缓存保留，免得重复计费）──
for (const port of [WEB_PORT, API_PORT]) {
  let busy = false;
  try { execFileSync('lsof', ['-nP', `-iTCP:${port}`, '-sTCP:LISTEN'], { stdio: 'pipe' }); busy = true; } catch { /* 空闲 */ }
  must(!busy, `端口 ${port} 空闲`);
}
for (const f of ['app.sqlite', 'app.sqlite-wal', 'app.sqlite-shm']) fs.rmSync(path.join(VAR_DIR, f), { force: true });
// 演示栈自己的语音缓存也清掉：镜头里说“声音由豆包合成”，就要在本次录制里真的调用豆包（约 14 句），不拿上一轮的缓存充数
fs.rmSync(path.join(VAR_DIR, 'files', 'tts-cache'), { recursive: true, force: true });
fs.mkdirSync(path.join(VAR_DIR, 'run'), { recursive: true });
const PY = path.join(ROOT, 'backend/.venv/bin/python');
const NODE_BIN = path.join(os.homedir(), '.local/node/bin');
const childEnv = { ...process.env, APP_ENV: 'development', VAR_DIR, PATH: `${NODE_BIN}:${process.env.PATH}` };
execFileSync(PY, ['-m', 'app.manage', 'init'], { cwd: path.join(ROOT, 'backend'), env: childEnv, stdio: 'ignore', timeout: 120000 });
const kids = [];
const launch = (name, cmd, args, cwd, env = childEnv) => {
  const log = fs.openSync(path.join(VAR_DIR, 'run', `${name}.log`), 'w');
  const p = spawn(cmd, args, { cwd, env, stdio: ['ignore', log, log] });
  kids.push(p);
  return p;
};
const stopKids = () => { for (const p of kids) { try { p.kill('SIGTERM'); } catch { /* 已退出 */ } } };
process.on('exit', stopKids);
launch('api', path.join(ROOT, 'backend/.venv/bin/uvicorn'), ['app.main:app', '--host', '127.0.0.1', '--port', String(API_PORT)], path.join(ROOT, 'backend'));
launch('worker', PY, ['-m', 'app.worker'], path.join(ROOT, 'backend'));
launch('web', path.join(ROOT, 'frontend/node_modules/.bin/vite'), ['--host', '127.0.0.1', '--port', String(WEB_PORT), '--strictPort'], path.join(ROOT, 'frontend'),
  { ...childEnv, VITE_PORT: String(WEB_PORT), API_PROXY: API });
const getJson = async (url, init) => { const r = await fetch(url, init); const j = await r.json().catch(() => ({})); return { ok: r.ok, status: r.status, j }; };
for (let i = 0; i < 90; i++) {
  try { const a = await fetch(`${API}/api/v1/health`), w = await fetch(`${base}/`); if (a.ok && w.ok) break; } catch { /* 还在启动 */ }
  await sleep(1000);
}
let ready = (await getJson(`${API}/api/v1/ready`)).j;
must(ready.env === 'development' && ready.git === SHORT, `演示后端已就绪：环境 ${ready.env}，代码 ${ready.git}，数据库 var/video/app.sqlite`);
must(ready.checks && ready.checks.knowledge && ready.checks.knowledge.version === KB.kb_version, `知识库版本 ${KB.kb_version}`);
const ext = ready.checks.external || {};
must(ext.saig_llm_gateway && /configured|real/.test(ext.saig_llm_gateway.state), `SAIG 大模型已配置（${ext.saig_llm_gateway && ext.saig_llm_gateway.state}）`);
must(ready.checks.tts && ready.checks.tts.engine === 'doubao', `朗读引擎：${ready.checks.tts && ready.checks.tts.engine}（${ready.checks.tts && ready.checks.tts.mode}）`);

// 讲解音频先在镜头外合成一次（豆包，逐句）：镜头里点播放直接出声，不让评委等 20 秒
const t0w = Date.now();
const narr = await getJson(`${API}/api/v1/speech/synthesize`, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ kind: 'narration', building_id: 'bagong', lang: 'zh' }) });
must(narr.ok && narr.j.engine === 'doubao' && narr.j.segments && narr.j.segments.length > 5, `巴公房子中文讲解：豆包合成 ${narr.j.segments && narr.j.segments.length} 句，用时 ${((Date.now() - t0w) / 1000).toFixed(1)} 秒`);
const wavRes = await fetch(API + narr.j.url);
const wavBuf = Buffer.from(await wavRes.arrayBuffer());
const sha = (await import('node:crypto')).createHash('sha256').update(wavBuf).digest('hex');
must(wavBuf.length === narr.j.bytes && sha === narr.j.sha256 && wavBuf.slice(0, 4).toString() === 'RIFF', `讲解 WAV ${wavBuf.length} 字节，sha256 与接口一致`);
{
  const vt = ((await getJson(`${API}/api/v1/ready`)).j.checks.external || {}).volcengine_tts || {};
  must(vt.state === 'real' && vt.calls_since_start > 0 && !vt.cache_hits_since_start,
    `豆包语音合成本次真实调用 ${vt.calls_since_start} 次、缓存命中 ${vt.cache_hits_since_start || 0} 次，状态 ${vt.state}`);
}
// 从讲解开头截 7.5 秒原声，放进视频音轨（录屏本身不带页面声音）
function wavClip(buf, secs) {
  const ch = buf.readUInt16LE(22), rate = buf.readUInt32LE(24), bits = buf.readUInt16LE(34);
  let off = 12;
  while (off < buf.length - 8 && buf.slice(off, off + 4).toString() !== 'data') off += 8 + buf.readUInt32LE(off + 4);
  const start = off + 8, n = Math.min(buf.length - start, Math.floor(secs * rate) * ch * bits / 8);
  const h = Buffer.alloc(44);
  h.write('RIFF', 0); h.writeUInt32LE(36 + n, 4); h.write('WAVE', 8); h.write('fmt ', 12); h.writeUInt32LE(16, 16); h.writeUInt16LE(1, 20);
  h.writeUInt16LE(ch, 22); h.writeUInt32LE(rate, 24); h.writeUInt32LE(rate * ch * bits / 8, 28); h.writeUInt16LE(ch * bits / 8, 32); h.writeUInt16LE(bits, 34);
  h.write('data', 36); h.writeUInt32LE(n, 40);
  return Buffer.concat([h, buf.slice(start, start + n)]);
}
const CLIP_S = 7.5;
const clipFile = path.join(WORK, 'narration-bagong-clip.wav');
fs.writeFileSync(clipFile, wavClip(wavBuf, CLIP_S));

// 麦克风：Chrome 把这段系统合成的提问录音当作麦克风输入（与端到端用例 E06 相同的做法）
const micAiff = path.join(WORK, 'mic-zh.aiff'), micWav = path.join(WORK, 'mic-zh.wav');
execFileSync('say', ['-v', 'Tingting', '-o', micAiff, '巴公房子是哪一年建成的']);
execFileSync('afconvert', ['-f', 'WAVE', '-d', 'LEI16@16000', micAiff, micWav]);

// ── 配音 ──
const volcKey = dotenvValue('VOLC_TTS_API_KEY');
if (!PREVIEW) must(volcKey.length > 10, '配音用的豆包 API Key 已在 .env 配置（只读进内存，不打印）');
const tts = createTTS({
  preview: PREVIEW, cacheDir: path.join(WORK, 'tts'),
  env: { DOUBAO_TTS_API: 'seed3', DOUBAO_TTS_API_KEY: volcKey, DOUBAO_TTS_VOICE: process.env.VIDEO_VOICE || 'multi_female_tuanzi_v3_uranus_bigtts', DOUBAO_TTS_SPEED: '1.15' }
});
console.log(`配音：${tts.provider}${tts.api ? ' ' + tts.api : ''}（${tts.voice}）`);
await tts.prepare(Object.values(N));

const slides = buildSlides();
const st = await openStudio({
  base, workDir: WORK, tts, slides, unframe: ['https://github.com/**'], label: '江岸听街 · 第 23 题',
  args: ['--use-fake-ui-for-media-stream', '--use-fake-device-for-media-stream', `--use-file-for-fake-audio-capture=${micWav}`],
  permissions: ['microphone']
});
const zoomOn = async (loc, { px = 120, py = 120, ms = 900 } = {}) => {
  const b = await st.sceneBox(loc);
  await st.zoom({ x: b.x - px, y: b.y - py, w: b.w + 2 * px, h: b.h + 2 * py }, { ms });
};
const answerOf = (P) => P.getByTestId('answer').last();
async function lastTurnPath() {
  const { DatabaseSync } = await import('node:sqlite');
  const db = new DatabaseSync(DB, { readOnly: true });
  try {
    const r = db.prepare('SELECT question, response_json FROM turn ORDER BY created_at DESC, seq DESC LIMIT 1').get();
    const j = JSON.parse(r.response_json);
    return { q: r.question, path: (j.generation || {}).path || '' };
  } finally { db.close(); }
}
async function askTyped(P, q) {
  const input = P.getByTestId('question-input');
  if (!(await input.isVisible())) await st.click(P.getByTestId('mode-toggle'));
  await st.type(input, q, { delay: 70 });
  const n = await P.getByTestId('answer').count();
  await st.click(P.getByTestId('send'));
  return n;
}
const waitAnswer = (P, n) => P.waitForFunction((k) => document.querySelectorAll('[data-testid="answer"]').length > k, n, { timeout: 60000 });

let ok = false;
try {
  await st.start();
  // ── 1 产品介绍 ──
  await st.chapter('1 · 产品介绍');
  await st.scene('a', '/__video/title.html');
  st.load('b', '/');
  await st.sayAll([N.p1, N.p2]);

  // ── 2 本地文件夹 ──
  await st.chapter('2 · 本地文件夹：前端、后端、知识库、数据库');
  const fold = await st.scene('a', '/__video/folder.html');
  await sleep(500);
  const focus = (g) => fold.evaluate((x) => window.focusGroup(x), g);
  await focus('fe'); await st.say(N.f1);
  await focus('be'); await st.say(N.f2);
  await focus('core'); await st.say(N.f3);
  await focus('db'); const sf4 = st.say(N.f4); await sleep(4200); await focus('start'); await sf4;
  await focus(null);
  st.load('c', `${REPO}/tree/${BRANCH}`).then(() => st.fit('c', true)).catch(() => {});

  // ── 3 前后端代码 ──
  await st.chapter('3 · 前后端代码：一次提问怎么走');
  const code = await st.scene('a', '/__video/code.html');
  await sleep(400);
  const step = (i) => code.evaluate((x) => window.step(x), i);
  await step(0); await sleep(500); await step(1); await st.say(N.c1);
  await step(2); const sc2 = st.say(N.c2); await sleep(2200); await step(3); await sc2;
  await step(4); const sc3 = st.say(N.c3); await sleep(2000); await step(5); await sleep(1200); await st.ring(code.locator('#note')); await sc3;
  await st.unring();

  // ── 4 Git 与 GitHub ──
  await st.chapter('4 · Git 与 GitHub：本地提交 = 公开仓库');
  const gitp = await st.scene('a', '/__video/git.html');
  await sleep(400);
  await st.ring(gitp.locator('#headHash'));
  await st.say(N.g1);
  await st.unring();
  const gh = await st.frameOf('c');
  await gh.waitForLoadState('domcontentloaded');
  await st.fit('c', true);
  await st.show('c');
  const hashOnGh = gh.getByText(SHORT, { exact: true }).first();
  let ghOk = false;
  try { await hashOnGh.waitFor({ timeout: 30000 }); ghOk = await hashOnGh.isVisible(); } catch { ghOk = false; }
  warnOr(ghOk, `GitHub 公开仓库 ${BRANCH} 页面显示最新提交 ${SHORT}`);
  if (ghOk) {
    const hb = await st.sceneBox(hashOnGh);
    await st.zoom({ x: hb.x - 560, y: hb.y - 220, w: 1100, h: 460 });
    await st.ring(hashOnGh);
  }
  await st.say(N.g2);
  await st.unring();
  await st.unzoom(600);

  // ── 5 完整产品演示 ──
  await st.chapter('5 · 完整演示：真实后端 + 真实模型 + 真实语音');
  const P = await st.frameOf('b');
  await P.getByTestId('building-list').waitFor({ timeout: 30000 });
  await st.fit('b', true);
  await st.show('b');
  await st.say(N.m1);

  await st.chapter('5 · 完整演示 · 十栋建筑目录与检索');
  st.score(...SCORE.qa);
  const rows = P.getByTestId('building-list').locator('li');
  must(await rows.count() === 10, '目录列出 10 栋建筑');
  const sd1 = st.say(N.d1);
  await zoomOn(P.getByTestId('building-list'), { px: 80, py: 40 });
  await sleep(1800);
  const aiTag = P.getByText('AI 建筑示意').first();
  if (await aiTag.isVisible()) await st.ring(aiTag);
  await sd1; await st.unring();
  await st.unzoom(600);
  const sd2 = st.say(N.d2);
  await st.click(P.getByTestId('search-toggle'));
  await st.type(P.getByTestId('search-input'), 'Yokohama', { delay: 90 });
  await P.waitForFunction(() => document.querySelectorAll('[data-testid="building-list"] li').length === 1, null, { timeout: 15000 });
  must(/横滨正金银行旧址/.test(await rows.first().innerText()), '英文别名 Yokohama 检索到横滨正金银行旧址');
  await st.ring(rows.first());
  await sd2; await st.unring();
  await P.getByTestId('search-input').fill('');
  await P.waitForFunction(() => document.querySelectorAll('[data-testid="building-list"] li').length === 10, null, { timeout: 15000 });

  // 讲解：豆包原声 + 同步文字
  await st.chapter('5 · 完整演示 · 沉浸讲解：豆包语音 + 同步文字');
  await st.click(P.getByTestId('building-bagong'));
  await P.getByTestId('screen-narration').waitFor();
  await P.getByTestId('sync-text').waitFor();
  await st.say(N.n1);
  await st.idle();
  const play = P.getByTestId('play');
  await st.click(play, { after: 0 });
  await P.waitForFunction(() => document.querySelector('[data-testid="play"]').getAttribute('aria-label') === '暂停', null, { timeout: 30000 });
  const tPlay = Date.now() / 1000;
  st.cues.push({ file: clipFile, t: tPlay, dur: CLIP_S, text: '（讲解原声 · 豆包语音合成）' });
  await st.page.evaluate((t) => window.V.say(t), '（讲解原声 · 豆包语音合成）');
  const voiceLbl = (await P.getByTestId('audio-engine').innerText()).trim();
  must(/豆包语音合成/.test(voiceLbl), `讲解页写明发声引擎：${voiceLbl}`);
  await zoomOn(P.getByTestId('sync-text'), { px: 160, py: 200 });
  await sleep(CLIP_S * 1000 - 1400);
  await st.click(play, { pause: 60, after: 200 });
  await st.page.evaluate(() => window.V.say(''));
  await st.unzoom(500);
  const chip = P.getByTestId('citation-chip').first();
  st.score(...SCORE.cite);
  const sn2 = st.say(N.n2);
  await sleep(1500);
  await st.ring(chip);
  await sn2; await st.unring();
  await st.click(chip);
  await P.getByTestId('screen-source').waitFor();
  const info = await P.getByTestId('source-info').innerText();
  must(/长江日报|武汉/.test(info) && await P.getByTestId('open-original').getAttribute('href').then((h) => /^https:\/\/[^/]*wuhan\.gov\.cn/.test(h || '')), '来源详情：机构与原文链接（wuhan.gov.cn）');
  must(await P.locator('.excerpt.focus mark').count() > 0, '来源详情高亮被引用的逐字摘录');
  const ss1 = st.say(N.s1);
  await zoomOn(P.getByTestId('source-info'), { px: 140, py: 60 });
  await sleep(2200);
  await st.ring(P.getByTestId('open-original'));
  await sleep(1600);
  await st.unring();
  const ex = P.locator('.excerpt.focus').first();
  await ex.scrollIntoViewIfNeeded();
  await st.unzoom(500);
  await st.ring(ex);
  await ss1; await st.unring();
  await st.click(P.getByTestId('back'));
  await P.getByTestId('screen-narration').waitFor();

  // 语音提问：真实录音 → 本机 Whisper → 可改 → SAIG 回答
  await st.chapter('5 · 完整演示 · 语音提问：录音 → 识别 → 确认 → 回答');
  await st.click(P.getByTestId('go-ask'));
  await P.getByTestId('screen-ask').waitFor();
  const sa1 = st.say(N.a1);
  const talk = P.getByTestId('talk');
  if (!(await talk.isVisible())) await st.click(P.getByTestId('mode-toggle'));
  await st.click(talk);
  await P.getByTestId('mic-consent').waitFor();
  must(/识别后立即删除/.test(await P.getByTestId('mic-consent').innerText()), '首次录音先说明用途：识别后立即删除');
  await zoomOn(P.getByTestId('mic-consent'), { px: 120, py: 80 });
  await sa1;
  await st.unzoom(500);
  const sa2 = st.say(N.a2);
  await st.click(P.getByTestId('consent-ok'));
  await P.waitForFunction(() => /点击结束/.test(document.querySelector('[data-testid="talk"]').textContent), null, { timeout: 10000 });
  await sleep(3600);
  await st.click(talk, { pause: 60 });
  await P.getByTestId('asr-draft').waitFor({ timeout: 60000 });
  const draft = await P.getByTestId('draft-text').inputValue();
  const draftBox = await P.getByTestId('asr-draft').innerText();
  must(/巴公房子/.test(draft) && /faster_whisper/.test(draftBox), `本机 Whisper 识别：「${draft}」`);
  await zoomOn(P.getByTestId('asr-draft'), { px: 140, py: 90 });
  await sa2;
  await st.unzoom(500);
  const nBefore = await P.getByTestId('answer').count();
  await st.click(P.getByTestId('draft-send'));
  const tAsk = Date.now();
  st.score(...SCORE.qa);
  const sa3 = st.say(N.a3);
  const got1 = waitAnswer(P, nBefore);
  await sa3;
  if (await P.getByTestId('answer').count() <= nBefore) await st.say(N.a3b);
  await got1;
  const a1 = answerOf(P);
  const a1Text = await a1.innerText();
  const a1Path = await a1.getByTestId('answer-path').getAttribute('data-path').catch(() => '');
  console.log(`  语音问题回答用时 ${((Date.now() - tAsk) / 1000).toFixed(1)} 秒，路径 ${a1Path}`);
  must(await a1.getAttribute('data-status') === 'direct' && /1910/.test(a1Text) && await a1.getByTestId('citation-chip').count() > 0, '回答：巴公房子 1910 年建成，带引用');
  await zoomOn(a1, { px: 120, py: 60 });
  const sa4 = st.say(N.a4);
  await sleep(1800);
  await st.unzoom(500);
  const n2 = await askTyped(P, 'How many floors does it have?');
  await sa4;
  await waitAnswer(P, n2);
  const a2 = answerOf(P);
  const a2Text = await a2.innerText();
  must(await a2.getAttribute('data-status') === 'direct' && /\bfour\b|\b4\b/i.test(a2Text) && await a2.getByTestId('citation-chip').count() > 0, '英文追问（代词“it”接上文）：四层，带引用');
  await zoomOn(a2, { px: 120, py: 60 });
  await st.say(N.a5);
  await st.unzoom(500);

  // 红线：不编造、不戏说
  await st.chapter('5 · 完整演示 · 红线：不编造、不戏说人物');
  st.score(...SCORE.honest);
  const sr1 = st.say(N.r1);
  const n3 = await askTyped(P, '第一块砖是谁铺的？');
  await sr1;
  await waitAnswer(P, n3);
  const a3 = answerOf(P);
  must(await a3.getAttribute('data-status') === 'unknown' && (await a3.locator('h3').innerText()).trim() === '暂无确切资料' && await a3.getByTestId('citation-chip').count() === 0, '诱导编造 → 暂无确切资料，不给出处');
  const p3 = await lastTurnPath();
  must(/第一块砖/.test(p3.q) && ['saig', 'saig_nlu_template', 'rule', 'rule_fallback'].includes(p3.path), `这一题的回答路径（数据库 turn 记录）：${p3.path}`);
  await zoomOn(a3, { px: 120, py: 60 });
  await st.say(p3.path === 'rule_fallback' ? N.r2f : N.r2);
  await st.unzoom(500);
  const sr3 = st.say(N.r3);
  const n4 = await askTyped(P, '听说巴诺夫兄弟是因为吵架分家的？');
  await sr3;
  await waitAnswer(P, n4);
  const a4 = answerOf(P);
  must(await a4.getAttribute('data-status') === 'unknown' && await a4.getByTestId('citation-chip').count() === 0, '戏说人物 → 拒答，不给出处');
  const p4 = await lastTurnPath();
  must(/巴诺夫/.test(p4.q) && ['saig', 'saig_nlu_template', 'rule', 'rule_fallback'].includes(p4.path), `这一题的回答路径（数据库 turn 记录）：${p4.path}`);
  await zoomOn(a4, { px: 120, py: 60 });
  await st.say(p4.path === 'rule_fallback' ? (p3.path === 'rule_fallback' ? N.r4f : N.r4f2) : N.r4);
  await st.unzoom(500);

  // 评委页 + 出处清单
  await st.chapter('5 · 完整演示 · 评委页与出处清单');
  st.score(...SCORE.doc);
  ready = (await getJson(`${API}/api/v1/ready`)).j;
  const e2 = ready.checks.external;
  const saigState = e2.saig_llm_gateway.state;
  must(e2.volcengine_tts.state === 'real' && ['real', 'upstream_error'].includes(saigState), `/ready：豆包 TTS ${e2.volcengine_tts.state}、SAIG ${saigState}（都是本次录制里的真实调用结果）`);
  if (saigState === 'upstream_error') must(p3.path === 'rule_fallback' || p4.path === 'rule_fallback', 'SAIG 标为上游故障，与刚才两题的规则兜底一致');
  must(/qwen4-max/.test(JSON.stringify(e2.saig_llm_gateway)), 'SAIG 模型为 qwen4-max');
  await st.load('b', '/judge');
  const J = await st.frameOf('b');
  await J.getByTestId('system-status').waitFor({ timeout: 30000 });
  await J.waitForFunction(() => /真实/.test(document.querySelector('[data-testid="system-status"]').textContent), null, { timeout: 15000 });
  const saigRow = await J.getByTestId('ext-saig_llm_gateway').innerText();
  must(saigState === 'real' ? /真实可用/.test(saigRow) : /上游故障/.test(saigRow), `评委页 SAIG 一行显示：${saigRow.replace(/\s+/g, ' ').slice(0, 60)}`);
  const sj1 = st.say(saigState === 'real' ? N.j1 : N.j1f);
  await sleep(2600);
  await J.getByTestId('system-status').scrollIntoViewIfNeeded();
  await zoomOn(J.getByTestId('system-status'), { px: 60, py: 40 });
  await sleep(2500);
  await st.ring(saigState === 'real' ? J.getByTestId('tts-row') : J.getByTestId('ext-saig_llm_gateway'));
  await sj1; await st.unring();
  await st.unzoom(500);
  const sj2 = st.say(N.j2);
  await J.getByTestId('cases-table').scrollIntoViewIfNeeded();
  await sleep(600);
  await st.ring(J.getByTestId('cases-table'));
  await sleep(3000);
  await st.unring();
  await J.getByTestId('batch-run').scrollIntoViewIfNeeded();
  await st.ring(J.getByTestId('batch-run'));
  await sj2; await st.unring();
  await st.load('b', '/sources');
  const S = await st.frameOf('b');
  await S.getByTestId('screen-sources').waitFor({ timeout: 30000 });
  await S.locator('a[data-testid^="source-"]').first().waitFor({ timeout: 15000 });
  const nLinks = await S.locator('a[data-testid^="source-"]').count();
  must(nLinks === nSrc, `出处清单列出 ${nLinks} 个来源`);
  const sj3 = st.say(N.j3);
  await sleep(1500);
  await S.evaluate(() => window.scrollBy({ top: 900, behavior: 'smooth' }));
  await sleep(2000);
  await S.evaluate(() => window.scrollBy({ top: 900, behavior: 'smooth' }));
  await sj3;
  await st.hideCursor();

  // ── 6 突出亮点 ──
  await st.chapter('6 · 突出亮点');
  await st.scene('a', '/__video/highlight.html');
  await st.say(N.h1);

  // ── 7 AI 使用与引用 ──
  await st.chapter('7 · AI 使用与引用');
  await st.scene('a', '/__video/ai.html');
  await st.sayAll([N.ai1, N.ai2]);
  await sleep(1000);
  await st.stop();
  if (st.errors.length) console.warn('⚠ 录制期间页面报错 ' + st.errors.length + ' 条：' + st.errors.slice(0, 3).join(' | '));
  else must(true, '录制全程页面无脚本报错');
  ok = true;
} finally {
  if (!ok) { await st.page.screenshot({ path: path.join(WORK, 'fail.png') }).catch(() => {}); console.error('录制中止，现场截图：' + path.join(WORK, 'fail.png')); }
  await st.stop().catch(() => {});
  await st.close();
  stopKids();
}

const res = st.compose(OUT);
console.log(probe(WORK, OUT));
const dur = res.cues.length ? Math.max(...res.cues.map((c) => c.t + c.dur)) : 0;
if (dur > 270) console.warn(`⚠ 时长 ${dur.toFixed(0)} 秒，超过 4 分 30 秒`);
const ts = (s, srt) => { const h = Math.floor(s / 3600), m = Math.floor(s / 60) % 60, x = s % 60; return srt ? `${String(h).padStart(2, '0')}:${String(m).padStart(2, '0')}:${x.toFixed(3).padStart(6, '0').replace('.', ',')}` : `${String(m).padStart(2, '0')}:${String(Math.floor(x)).padStart(2, '0')}`; };
const cues = res.cues.filter((c) => c.text);
fs.writeFileSync(OUT.replace(/\.mp4$/, '.srt'), cues.map((c, i) => `${i + 1}\n${ts(c.t, 1)} --> ${ts(c.t + c.dur, 1)}\n${c.text}\n`).join('\n'));
fs.writeFileSync(path.join(OUT_DIR, PREVIEW ? '视频讲稿-预览.md' : '视频讲稿.md'), `# 第 23 题演示视频讲稿\n\n> 由 \`node scripts/video/q23.mjs\` 录制时自动生成；配音：${PREVIEW ? 'macOS 系统语音（预览）' : `豆包语音合成大模型 3.0（${tts.voice}）`}。视频是真实后端（隔离数据库 var/video）+ 真实 SAIG 模型 + 豆包语音合成 + 本机 Whisper + 真实 Chrome 的录屏；麦克风输入是一段 macOS 系统合成的提问录音。讲到的数字和提交号都在录制时核对过（${checks.length} 项${checks.every((c) => c[0]) ? '全部通过' : '，含预览警告'}）。代码提交 ${SHORT}。\n\n| 时间 | 讲解 |\n|---|---|\n` + cues.map((c) => `| ${ts(c.t)} | ${c.text} |`).join('\n') + '\n');
const marks = []; for (let s = 3; s < dur; s += 12) marks.push(s); marks.push(Math.max(1, dur - 3));
console.log('抽帧：', thumbs(WORK, OUT, path.join(WORK, 'thumbs'), marks).length, '张 →', path.join(WORK, 'thumbs'));
console.log(`完成：${OUT}（时长 ${dur.toFixed(0)} 秒，核对 ${checks.length} 项${checks.every((c) => c[0]) ? '全部通过' : '（预览含警告）'}）`);
