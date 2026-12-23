import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { ApiError, api, errorText, request } from '../api'
import { Icon, Logo } from '../components/ui'
import { useRecorder } from '../components/recorder'
import { STATIC_DEMO } from '../staticDemo'

// ---------- types ----------
interface Overview {
  case: string
  title: string
  brand: string
  client: string
  track: string
  difficulty: string
  pain: string
  must_answer: string[]
  deliverables: string[]
  rubric: [string, number][]
  redlines: string[]
  scope_done: string[]
  not_done: string[]
  script: { minute: string; screen: string; action: string; path: string }[]
  status: { status: string; env: string; version: string; git: string; checks: Record<string, Record<string, unknown>> }
  materials: string[]
}
interface CaseRow {
  id: string
  language: 'zh' | 'en'
  tag: string
  building_id: string | null
  type: string
  input: string
  expected: string
  source: string
  url: string
  automatable: boolean
}
interface Check {
  check: string
  ok: boolean | null
  manual?: boolean
  detail: string
}
interface Verdict {
  verdict: 'pass' | 'fail' | 'needs_review' | 'blocked'
  checks: Check[]
  note: string | null
  createdAt: string
}
interface RunItem {
  caseId: string
  language: string
  question: string
  httpStatus: number | null
  latencyMs: number | null
  error: string | null
  startedAt: string | null
  executedAt: string | null
  response: null | {
    status: string
    answer: string
    citations: { id: number; title: string; url: string; evidence_id: string; excerpt: string; verify_ok: number | null; locator: string }[]
    requestId?: string
  }
  verdicts: { auto?: Verdict; human?: Verdict }
  expected?: { expected?: string; url?: string; key_points?: string } | null
}
interface RunView {
  id: string
  suite: string
  status: string
  createdAt: string
  frozenAt: string | null
  env: Record<string, string>
  job: { status: string; progress: number; total: number; error: string | null } | null
  items: RunItem[]
  summary: Record<string, number | null>
}
interface Demo {
  id: string
  label: string
  createdAt: string
  expiresAt: string
  conversations: number
  turns: number
  transcripts: number
  runs: number
  materials: number
}

const TYPES: Record<string, string> = { year: '建成年份', address: '地址', level: '保护级别', floors: '层数', refusal: '拒答（证据不足）', other: '其他' }
const VLABEL: Record<string, string> = { pass: '通过', fail: '失败', needs_review: '待人工', blocked: '阻塞', untested: '未测' }

const demoHeaders = (token: string | null): Record<string, string> => (token ? { 'X-Demo-Token': token } : {})

async function download(url: string, filename: string, token: string | null) {
  const blob = await request<Blob>(url, { headers: { ...demoHeaders(token), Accept: '*/*' }, blob: true })
  const a = document.createElement('a')
  a.href = URL.createObjectURL(blob)
  a.download = filename
  document.body.appendChild(a)
  a.click()
  a.remove()
  setTimeout(() => URL.revokeObjectURL(a.href), 2000)
}

function StatusPill({ state }: { state: string }) {
  const cls = ['ok', 'ready', 'real', 'saig', 'model', 'template', 'alive'].includes(state) ? 'ok' : ['not_configured', 'disabled', 'configured_unused'].includes(state) ? 'off'
    : ['degraded', 'stale', 'configured_unchecked'].includes(state) ? 'warn' : 'bad'
  const label: Record<string, string> = {
    ok: '正常', ready: '就绪', not_configured: '未配置', degraded: '降级', stale: '心跳超时', down: '不可用', missing: '缺失', error: '错误',
    alive: '运行中', not_running: '未运行', real: '真实可用', upstream_error: '上游故障', configured_unchecked: '已配置·未调用', disabled: '已配置·本环境停用', configured_unused: '已配置·未接入', saig: 'SAIG', model: '大模型', template: '规则模板',
  }
  return <span className={`pill ${cls}`}>{label[state] || state}</span>
}

const EXT_NAME: Record<string, string> = { saig_llm_gateway: 'SAIG 大模型', volcengine_tts: '豆包 TTS', volcengine_asr: '豆包 ASR' }
const EXT_NOTE: Record<string, string> = { volcengine_tts: '失败时回落本机语音并在播放处标明' }

function ttsText(t: Record<string, unknown> | undefined): string {
  if (!t) return ''
  const fb = t.fallback as { state?: string } | undefined
  if (t.engine === 'doubao') return `豆包语音合成（云端，${String(t.model || '')}）· ${String(t.doubaoLabel || '')} · 回落：本机 say ${fb?.state === 'ready' ? '就绪' : '不可用'}`
  const why = t.doubao as { label?: string; detail?: string } | undefined
  return `本机 say · ${String(t.mode || '')}` + (why ? ` · 豆包${why.label || ''}${why.detail ? `（${why.detail}）` : ''}` : '')
}

type ExtState = { state: string; label?: string; detail?: string; model?: string; providerName?: string; last_error?: string | null; calls_since_start?: number }
type ProbeOut = { ok: boolean; reply?: string; model?: string; latencyMs?: number; requestId?: string; upstreamId?: string | null; error?: string }

export default function JudgePage() {
  const [sp, setSp] = useSearchParams()
  const [ov, setOv] = useState<Overview | null>(null)
  const [ovErr, setOvErr] = useState<string | null>(null)
  const [cases, setCases] = useState<CaseRow[]>([])
  // building names come from the API (the knowledge base), never from a list in this page
  const [bnames, setBnames] = useState<Record<string, string>>({})
  useEffect(() => {
    api.buildings().then((r) => setBnames(Object.fromEntries(r.items.map((b) => [b.id, b.name_zh])))).catch(() => setBnames({}))
  }, [])
  const [demoId, setDemoId] = useState<string | null>(() => sp.get('demo') || sessionStorage.getItem('jg.demo'))
  const token = demoId ? localStorage.getItem(`jg.demo.${demoId}`) : null
  const [demo, setDemo] = useState<Demo | null>(null)
  const [demoErr, setDemoErr] = useState<string | null>(null)
  const [busy, setBusy] = useState<string | null>(null)
  const [msg, setMsg] = useState<string | null>(null)
  const [fb, setFb] = useState({ building: '', language: '', type: '' })
  const [runs, setRuns] = useState<{ id: string; suite: string; status: string; createdAt: string; progress: number; total: number }[]>([])
  const [run, setRun] = useState<RunView | null>(null)
  const [single, setSingle] = useState<Record<string, RunView>>({})
  const [materials, setMaterials] = useState<{ id: string; filename: string; sha256: string; cases: { case_id: string; question: string; language: string }[] }[]>([])
  const [voiceCase, setVoiceCase] = useState<string | null>(null)
  const [voiceText, setVoiceText] = useState<{ caseId: string; text: string; transcriptId: string; latencyMs: number } | null>(null)
  const [confirmReset, setConfirmReset] = useState(false)
  const rec = useRecorder(30)
  const fileRef = useRef<HTMLInputElement>(null)
  const [probe, setProbe] = useState<ProbeOut | null>(null)

  const probeSaig = async () => {
    if (!token) return
    setBusy('probe')
    setProbe(null)
    try {
      const r = await request<ProbeOut>('/api/v1/llm/probe', { method: 'POST', body: { prompt: '只回复 SAIG OK' }, headers: demoHeaders(token) })
      setProbe(r)
    } catch (e) {
      setProbe({ ok: false, error: errorText(e, false) })
    } finally {
      setBusy(null)
      loadOverview()
    }
  }

  const loadOverview = useCallback(() => {
    setOvErr(null)
    request<Overview>('/api/v1/judge/overview')
      .then(setOv)
      .catch((e) => setOvErr(errorText(e, false)))
    request<{ items: CaseRow[] }>('/api/v1/judge/cases')
      .then((r) => setCases(r.items))
      .catch((e) => setOvErr(errorText(e, false)))
  }, [])
  useEffect(loadOverview, [loadOverview])

  const loadDemo = useCallback(async () => {
    if (!demoId || !token) {
      setDemo(null)
      return
    }
    try {
      const d = await request<Demo>(`/api/v1/judge/demos/${demoId}`, { headers: demoHeaders(token) })
      setDemo(d)
      setDemoErr(null)
      const r = await request<{ items: typeof runs }>(`/api/v1/judge/runs`, { headers: demoHeaders(token) })
      setRuns(r.items)
    } catch (e) {
      if (e instanceof ApiError && (e.status === 401 || e.status === 403)) {
        setDemoErr('演示会话已失效或不属于本浏览器，请重新开始演示。')
        setDemo(null)
      } else setDemoErr(errorText(e, false))
    }
  }, [demoId, token])
  useEffect(() => {
    void loadDemo()
  }, [loadDemo])

  const startDemo = async () => {
    setBusy('demo')
    setMsg(null)
    try {
      const d = await request<{ id: string; token: string }>('/api/v1/judge/demos', { method: 'POST', body: { label: '现场演示' } })
      localStorage.setItem(`jg.demo.${d.id}`, d.token)
      sessionStorage.setItem('jg.demo', d.id)
      sp.set('demo', d.id)
      setSp(sp, { replace: true })
      setDemoId(d.id)
      setRun(null)
      setSingle({})
      setMaterials([])
      setMsg(`已创建隔离演示会话 ${d.id}（12 小时有效）。下面 5 个入口都会携带此演示 ID。`)
    } catch (e) {
      setMsg(errorText(e, false))
    } finally {
      setBusy(null)
    }
  }

  // one-click sample load: three real questions asked inside this demo session (zh, en, refusal)
  const loadSamples = async () => {
    if (!demoId || !token) return
    setBusy('samples')
    try {
      const samples = [
        { question: '巴公房子是哪一年建成的？', building_id: 'bagong' },
        { question: 'How many floors does Bagong House have?', building_id: 'bagong' },
        { question: '第一块砖是谁铺的？', building_id: 'bagong' },
      ]
      let conv: { id: string; token: string } | null = null
      for (const s of samples) {
        const a: { conversationId: string; conversationToken?: string } = await request<{ conversationId: string; conversationToken?: string }>('/api/v1/questions', {
          method: 'POST',
          body: { ...s, lang: 'auto', conversation_id: conv?.id },
          headers: { ...demoHeaders(token), 'Idempotency-Key': crypto.randomUUID(), ...(conv ? { 'X-Conversation-Token': conv.token } : {}) },
        })
        if (a.conversationToken) conv = { id: a.conversationId, token: a.conversationToken }
      }
      if (conv) localStorage.setItem(`jg.conv.${demoId}`, JSON.stringify(conv))
      sessionStorage.removeItem('jg.turns')
      setMsg('已在本演示会话中真实提问 3 题（中文、英文、拒答），进入“问答”页即可看到。')
      await loadDemo()
    } catch (e) {
      setMsg(errorText(e, false))
    } finally {
      setBusy(null)
    }
  }

  const doReset = async () => {
    if (!demoId || !token) return
    setBusy('reset')
    try {
      const r = await request<{ deleted: Record<string, number> }>(`/api/v1/judge/demos/${demoId}?confirm=RESET`, { method: 'DELETE', headers: demoHeaders(token) })
      localStorage.removeItem(`jg.conv.${demoId}`)
      sessionStorage.removeItem('jg.turns')
      setRun(null)
      setSingle({})
      setMaterials([])
      setMsg(`已清除本次演示数据：${Object.entries(r.deleted).map(([k, v]) => `${k} ${v}`).join('，')}。其他会话与知识库不受影响。`)
      await loadDemo()
    } catch (e) {
      setMsg(errorText(e, false))
    } finally {
      setBusy(null)
      setConfirmReset(false)
    }
  }

  // ---------- runs ----------
  const pollRun = useCallback(
    async (runId: string, onUpdate: (v: RunView) => void): Promise<RunView> => {
      for (let i = 0; i < 600; i++) {
        const v = await request<RunView>(`/api/v1/judge/runs/${runId}`, { headers: demoHeaders(token) })
        onUpdate(v)
        if (v.frozenAt || ['failed', 'canceled'].includes(v.status)) return v
        await new Promise((r) => setTimeout(r, 700))
      }
      throw new Error('timeout waiting for run')
    },
    [token],
  )

  const startRun = async (body: Record<string, unknown>, target: 'batch' | string) => {
    if (!token) {
      setMsg('请先点击“开始 5 分钟演示”创建演示会话（批量与单题实测都在隔离会话内执行）。')
      return
    }
    setBusy(target === 'batch' ? 'batch' : `case:${target}`)
    setMsg(null)
    try {
      const r = await request<{ runId: string }>('/api/v1/judge/runs', {
        method: 'POST',
        body,
        headers: { ...demoHeaders(token), 'Idempotency-Key': crypto.randomUUID() },
      })
      const upd = (v: RunView) => (target === 'batch' ? setRun(v) : setSingle((s) => ({ ...s, [target]: v })))
      const v = await pollRun(r.runId, upd)
      if (v.frozenAt) {
        // scoring is a separate step that only starts after the answers are frozen
        const scored = await request<RunView>(`/api/v1/judge/runs/${r.runId}/score`, { method: 'POST', headers: demoHeaders(token) })
        upd(scored)
      }
      await loadDemo()
    } catch (e) {
      setMsg(errorText(e, false))
    } finally {
      setBusy(null)
    }
  }

  const openRun = async (id: string) => {
    try {
      setRun(await request<RunView>(`/api/v1/judge/runs/${id}`, { headers: demoHeaders(token) }))
    } catch (e) {
      setMsg(errorText(e, false))
    }
  }
  const scoreRun = async (id: string) => {
    try {
      setRun(await request<RunView>(`/api/v1/judge/runs/${id}/score`, { method: 'POST', headers: demoHeaders(token) }))
    } catch (e) {
      setMsg(errorText(e, false))
    }
  }
  const reviewCase = async (runId: string, caseId: string, verdict: string, note: string, target: 'batch' | string) => {
    try {
      const v = await request<RunView>(`/api/v1/judge/runs/${runId}/reviews`, {
        method: 'POST',
        body: { case_id: caseId, verdict, note },
        headers: demoHeaders(token),
      })
      if (target === 'batch') setRun(v)
      else setSingle((s) => ({ ...s, [target]: v }))
    } catch (e) {
      setMsg(errorText(e, false))
    }
  }

  const importMaterial = async (f: File) => {
    if (!token) {
      setMsg('请先开始演示会话再导入材料。')
      return
    }
    const fd = new FormData()
    fd.append('file', f, f.name)
    setBusy('import')
    try {
      const m = await request<(typeof materials)[number]>('/api/v1/judge/materials', { method: 'POST', form: fd, headers: demoHeaders(token) })
      setMaterials((ms) => [m, ...ms])
      setMsg(`已导入 ${m.filename}：${m.cases.length} 题（sha256 ${m.sha256.slice(0, 12)}…）。新材料没有参考答案，执行后需人工判定。`)
    } catch (e) {
      setMsg(errorText(e, false))
    } finally {
      setBusy(null)
      if (fileRef.current) fileRef.current.value = ''
    }
  }

  // voice single test: real microphone -> server ASR -> judge confirms text -> adhoc run
  const voiceStart = async (caseId: string) => {
    setVoiceCase(caseId)
    setVoiceText(null)
    await rec.start()
  }
  const voiceStop = async () => {
    const blob = await rec.stop()
    if (!blob || !voiceCase) return
    setBusy(`voice:${voiceCase}`)
    try {
      const fd = new FormData()
      fd.append('file', blob, 'recording.webm')
      fd.append('lang', 'auto')
      const tr = await request<{ text: string; transcriptId: string; latencyMs: number; empty: boolean }>('/api/v1/speech/transcribe', {
        method: 'POST',
        form: fd,
        headers: demoHeaders(token),
        timeoutMs: 60000,
      })
      if (tr.empty) setMsg('没有识别到语音，请重试。')
      else setVoiceText({ caseId: voiceCase, text: tr.text, transcriptId: tr.transcriptId, latencyMs: tr.latencyMs })
    } catch (e) {
      setMsg(errorText(e, false))
    } finally {
      setBusy(null)
    }
  }

  const filtered = useMemo(
    () =>
      cases.filter(
        (c) => (!fb.building || c.building_id === fb.building) && (!fb.language || c.language === fb.language) && (!fb.type || c.type === fb.type),
      ),
    [cases, fb],
  )
  const q = demoId ? `?demo=${demoId}` : ''
  const withDemo = (path: string) => (demoId ? path + (path.includes('?') ? '&' : '?') + `demo=${demoId}` : path)
  const checks = ov?.status.checks || {}

  return (
    <div className="judge" data-testid="screen-judge">
      <header className="jhead">
        <div className="jbrand">
          <Logo light={false} />
          <span className="jsep" />
          <span className="jtag">评委专页 · 与游客产品分开</span>
        </div>
        <nav className="jnav" aria-label="评委页导航">
          <a href="#overview">题目</a>
          <a href="#demo">5 分钟演示</a>
          <a href="#cases">用例与实测</a>
          <a href="#report">报告导出</a>
        </nav>
      </header>
      {ovErr && (
        <div className="jalert bad" role="alert">
          {ovErr} <button className="btn ghost" onClick={loadOverview}>重试</button>
        </div>
      )}
      {msg && (
        <div className="jalert" role="status" data-testid="judge-msg">
          {msg} <button className="linkbtn" onClick={() => setMsg(null)} aria-label="关闭"><Icon.x size={14} /></button>
        </div>
      )}

      <section id="overview" className="jhero">
        <div className="jhero-main">
          <div className="jcase">
            <span className="caseno">{ov?.case || '#23'}</span>
            <span>{ov?.track}</span>
            <span>难度 {ov?.difficulty}</span>
            <span>发单方 {ov?.client}</span>
          </div>
          <h1>{ov?.title || '江岸老街故事讲解智能体'}</h1>
          <p className="jpain">{ov?.pain}</p>
          <div className="jactions">
            <Link className="btn primary big" to={`/${q}`} data-testid="enter-product">进入产品</Link>
            <button className="btn primary big alt" onClick={startDemo} disabled={busy === 'demo'} data-testid="start-demo">
              {busy === 'demo' ? '创建中…' : demoId ? '重新开始 5 分钟演示' : '开始 5 分钟演示'}
            </button>
            <button className="btn ghost big" onClick={() => download('/api/v1/judge/materials/kit.zip', 'saig-23-judge-kit.zip', null).catch((e) => setMsg(errorText(e, false)))} data-testid="download-kit">
              下载测试材料
            </button>
          </div>
          <div className="jmaterials">
            {(ov?.materials || []).filter((m) => m !== 'kit.zip').concat(['sources-list.md']).map((m) => (
              <button key={m} className="linkbtn" onClick={() => download(`/api/v1/judge/materials/${m}`, m, null).catch((e) => setMsg(errorText(e, false)))}>
                {m}
              </button>
            ))}
            <a className="linkbtn" href={STATIC_DEMO ? 'https://github.com/zhengsuanfa/saig-23-jiangan-guide/blob/feat/saig-23/docs/API.md' : '/api/v1/docs'} target="_blank" rel="noreferrer">OpenAPI 文档</a>
          </div>
        </div>
        <div className="jgrid">
          <div className="jcard">
            <h3>需回答的问题</h3>
            <ul>{ov?.must_answer.map((x) => <li key={x}>{x}</li>)}</ul>
            <h3>交付物</h3>
            <ul>{ov?.deliverables.map((x) => <li key={x}>{x}</li>)}</ul>
          </div>
          <div className="jcard">
            <h3>评分表（合计 100）</h3>
            <table className="rubric">
              <tbody>
                {ov?.rubric.map(([k, v]) => (
                  <tr key={k}><td>{k}</td><td className="num">{v}</td></tr>
                ))}
              </tbody>
            </table>
            <h3 className="red">红线</h3>
            <ul className="red">{ov?.redlines.map((x) => <li key={x}>{x}（碰了记 0 分）</li>)}</ul>
          </div>
          <div className="jcard">
            <h3>已完成范围</h3>
            <ul className="done">{ov?.scope_done.map((x) => <li key={x}>{x}</li>)}</ul>
            <h3>未做 / 说明</h3>
            <ul className="todo">{ov?.not_done.map((x) => <li key={x}>{x}</li>)}</ul>
          </div>
          <div className="jcard" data-testid="system-status">
            {STATIC_DEMO && (
              <p className="warn" data-testid="static-status-note">
                线上静态演示版：下面的状态是从本地开发栈导出时的快照{ov && (ov as { exportedAt?: string }).exportedAt ? `（${(ov as { exportedAt?: string }).exportedAt}）` : ''}，不是实时状态；线上不调用模型、不连数据库。单题实测、批量重测、演示会话和导入都需本地运行。
              </p>
            )}
            <h3>当前系统状态 <StatusPill state={ov?.status.status || 'down'} /></h3>
            <table className="status">
              <tbody>
                <tr><td>API</td><td>{ov ? `${ov.status.env} · v${ov.status.version} · ${ov.status.git}` : '—'}</td></tr>
                <tr><td>数据库</td><td><StatusPill state={String(checks.database?.state || 'down')} /> {String(checks.database?.engine || '')} · {String(checks.database?.schema || '')}</td></tr>
                <tr><td>知识库</td><td><StatusPill state={String(checks.knowledge?.state || 'down')} /> {String(checks.knowledge?.buildings ?? '')} 栋 · {String(checks.knowledge?.facts ?? '')} 条事实 · {String(checks.knowledge?.sources ?? '')} 个来源 · 在线核验 {String(checks.knowledge?.evidence_verified_online ?? '')}/{String(checks.knowledge?.evidence ?? '')}</td></tr>
                <tr><td>语音识别</td><td><StatusPill state={String(checks.asr?.state || 'down')} /> {String(checks.asr?.engine || '')} · {String(checks.asr?.model || '')} · {String(checks.asr?.mode || '')}</td></tr>
                <tr data-testid="tts-row"><td>语音合成</td><td><StatusPill state={String(checks.tts?.state || 'down')} /> {ttsText(checks.tts as Record<string, unknown> | undefined)}</td></tr>
                <tr><td>回答生成</td><td><StatusPill state={String(checks.generation?.state || 'ok')} /> {String(checks.generation?.mode || '')} {String(checks.generation?.detail || '')}</td></tr>
                <tr><td>后台任务</td><td><StatusPill state={String(checks.worker?.state || 'down')} /> {String(checks.worker?.detail || checks.worker?.last_heartbeat || '')}</td></tr>
                {Object.entries((checks.external as Record<string, ExtState> | undefined) || {}).map(([k, v]) => (
                  <tr key={k} data-testid={`ext-${k}`}>
                    <td>{k === 'saig_llm_gateway' ? `大模型 · ${v.providerName || 'SAIG 网关'}` : EXT_NAME[k] || k}</td>
                    <td>
                      <StatusPill state={v.state} /> {[v.model, v.detail, EXT_NOTE[k]].filter(Boolean).join(' · ')}
                      {v.last_error ? ` · 最近错误：${v.last_error}` : ''}
                      {typeof v.calls_since_start === 'number' ? ` · 本次启动调用 ${v.calls_since_start} 次` : ''}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
            <div className="probe" data-testid="saig-probe">
              <button className="btn ghost" onClick={probeSaig} disabled={!token || busy === 'probe'} data-testid="saig-probe-run">
                {busy === 'probe' ? '调用中…' : '实测大模型连通（1 次付费调用）'}
              </button>
              <span className="muted">{token ? '经本后端发送固定语句“只回复 SAIG OK”，返回真实回复、模型、请求 ID 与耗时。' : '需先创建演示会话；限每分钟 3 次。'}</span>
              {probe && (
                <div className={`jalert ${probe.ok ? 'ok' : 'bad'}`} data-testid="saig-probe-result">
                  {probe.ok
                    ? `回复：“${probe.reply}” · ${probe.model} · ${probe.latencyMs} ms · requestId ${probe.requestId} · upstream ${probe.upstreamId || '—'}`
                    : `失败：${probe.error}`}
                </div>
              )}
            </div>
          </div>
        </div>
      </section>

      <section id="demo" className="jsec">
        <div className="jsec-head">
          <h2>5 分钟演示剧本</h2>
          <div className="row gap wrap">
            {demo ? (
              <span className="pill ok" data-testid="demo-id">演示 {demo.id} · 对话 {demo.conversations} · 问答 {demo.turns} · 评测 {demo.runs}</span>
            ) : (
              <span className="pill off">尚未创建演示会话（公开材料仍可查看）</span>
            )}
            <button className="btn ghost" onClick={loadSamples} disabled={!demo || busy === 'samples'} data-testid="load-samples">
              {busy === 'samples' ? '加载中…' : '一键加载演示样本'}
            </button>
            <button className="btn ghost danger" onClick={() => setConfirmReset(true)} disabled={!demo} data-testid="reset-demo">一键重置本演示</button>
          </div>
        </div>
        {demoErr && <div className="jalert bad">{demoErr}</div>}
        {confirmReset && (
          <div className="jconfirm" role="alertdialog" aria-labelledby="rst" data-testid="reset-confirm">
            <b id="rst">确认重置演示 {demoId}？</b>
            <p>只删除本次演示产生的对话、转写、导入材料与评测记录，不影响知识库、其他演示和任何真实用户数据。此操作不可撤销。</p>
            <div className="row gap wrap">
              <button className="btn primary danger" onClick={doReset} disabled={busy === 'reset'} data-testid="reset-confirm-ok">确认重置</button>
              <button className="btn ghost" onClick={() => setConfirmReset(false)}>取消</button>
            </div>
          </div>
        )}
        <ol className="script">
          {(ov?.script || []).map((s, i) => (
            <li key={s.path}>
              <span className="min">{s.minute}</span>
              <span className="scr">{s.screen}</span>
              <span className="act">{s.action}</span>
              <Link className="btn ghost" to={withDemo(s.path)} data-testid={`script-${i + 1}`}>直达 <Icon.chevron size={14} /></Link>
            </li>
          ))}
        </ol>
        <details className="fallback">
          <summary>现场失败备用方案（不冒充实时执行）</summary>
          <ul>
            <li>网络/服务故障：产品会显示“网络故障/服务暂不可用 + 重试”，不会显示“暂无确切资料”；可点击评委页“系统状态”说明原因。</li>
            <li>麦克风不可用或被拒：问答页自动降级为键盘输入；仍可用评委页“语音单测”在另一台设备演示。</li>
            <li>语音合成慢：首次合成约 5–15 秒，可先点击一次讲解预热；仍失败时展示讲解全文与引用。</li>
            <li>备用证据：仓库 evidence/ 下的截图与报告是此前真实执行的留档，演示时须口头说明它们不是现场结果。</li>
          </ul>
        </details>
      </section>

      <section id="cases" className="jsec">
        <div className="jsec-head">
          <h2>评委用例（cases.json · {cases.length} 题）</h2>
          <div className="row gap wrap">
            <select value={fb.building} onChange={(e) => setFb({ ...fb, building: e.target.value })} aria-label="按楼筛选" data-testid="filter-building">
              <option value="">全部建筑</option>
              {Object.entries(bnames).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
            </select>
            <select value={fb.language} onChange={(e) => setFb({ ...fb, language: e.target.value })} aria-label="按语言筛选" data-testid="filter-language">
              <option value="">全部语言</option>
              <option value="zh">中文</option>
              <option value="en">英文</option>
            </select>
            <select value={fb.type} onChange={(e) => setFb({ ...fb, type: e.target.value })} aria-label="按题型筛选" data-testid="filter-type">
              <option value="">全部题型</option>
              {Object.entries(TYPES).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
            </select>
            <button
              className="btn primary"
              onClick={() => startRun({ suite: 'benchmark', case_ids: filtered.length < cases.length ? filtered.map((c) => c.id) : undefined }, 'batch')}
              disabled={busy === 'batch'}
              data-testid="batch-run"
            >
              {busy === 'batch' ? `盲测执行中… ${run?.job ? `${run.job.progress}/${run.job.total}` : ''}` : `批量盲测（${filtered.length} 题）`}
            </button>
            <label className="btn ghost filebtn">
              导入评委新材料（CSV）
              <input ref={fileRef} type="file" accept=".csv,text/csv" onChange={(e) => e.target.files?.[0] && importMaterial(e.target.files[0])} data-testid="import-material" />
            </label>
          </div>
        </div>
        <p className="jnote">
          执行流程：问题文本（仅 questions.csv 的 id/语言/问题）→ 后台任务经真实 HTTP 调用问答接口 → <b>冻结</b>原始回答与检索证据 → 独立评测程序读取 answer-key.csv 打分 → 人工复核。
          答案表从不传给检索/问答服务。批量与单题实测都会真实调用本机服务，无额外费用。
        </p>
        {rec.state === 'denied' && <div className="jalert bad">麦克风权限被拒绝：语音单测不可用，请使用文字单测。</div>}
        <div className="tablewrap">
          <table className="cases" data-testid="cases-table">
            <thead>
              <tr>
                <th>编号</th>
                <th>输入</th>
                <th>原始结果（冻结后）</th>
                <th>预期（评委材料）</th>
                <th>判定</th>
                <th>操作</th>
              </tr>
            </thead>
            <tbody>
              {filtered.map((c) => {
                const sv = single[c.id]
                const it = sv?.items[0] || run?.items.find((x) => x.caseId === c.id)
                const src = sv || run
                return (
                  <tr key={c.id} data-testid={`case-${c.id}`}>
                    <td className="nowrap">
                      <b>{c.id}</b>
                      <div className="muted small">{c.language === 'zh' ? '中文' : '英文'} · {c.building_id ? bnames[c.building_id] || c.building_id : '—'} · {TYPES[c.type]}</div>
                      <div className="muted small">{c.tag}</div>
                    </td>
                    <td className="q">
                      {c.input}
                      {voiceText?.caseId === c.id && (
                        <div className="voicebox">
                          <label>识别文本（可修改，{voiceText.latencyMs}ms）
                            <input value={voiceText.text} onChange={(e) => setVoiceText({ ...voiceText, text: e.target.value })} />
                          </label>
                          <button className="btn primary sm" onClick={() => { const v = voiceText; setVoiceText(null); void startRun({ suite: 'adhoc', questions: [{ case_id: c.id, question: v.text, input_mode: 'voice', transcript_id: v.transcriptId }] }, c.id) }}>
                            用识别文本实测
                          </button>
                        </div>
                      )}
                    </td>
                    <td className="res">{it ? <ResultCell it={it} /> : <span className="muted">未执行</span>}</td>
                    <td className="exp">
                      {c.expected}
                      <div className="small"><a href={c.url} target="_blank" rel="noreferrer">{c.source}</a></div>
                    </td>
                    <td className="ver">{it && src ? <VerdictCell it={it} frozen={!!src.frozenAt} onReview={(v, n) => reviewCase(src.id, it.caseId, v, n, sv ? c.id : 'batch')} /> : <span className="vpill untested">未测</span>}</td>
                    <td className="ops">
                      <button className="btn ghost sm" onClick={() => navigator.clipboard?.writeText(c.input)} aria-label={`复制 ${c.id} 问题`}>复制</button>
                      <button className="btn ghost sm" onClick={() => startRun({ suite: 'benchmark', case_ids: [c.id] }, c.id)} disabled={busy === `case:${c.id}`} data-testid={`run-${c.id}`}>
                        {busy === `case:${c.id}` ? '执行中…' : sv ? '重测' : '文字单测'}
                      </button>
                      {rec.state === 'recording' && voiceCase === c.id ? (
                        <button className="btn primary sm" onClick={voiceStop}>停止录音 {Math.floor(rec.elapsed)}s</button>
                      ) : (
                        <button className="btn ghost sm" onClick={() => voiceStart(c.id)} disabled={rec.state === 'unsupported' || rec.state === 'denied' || busy === `voice:${c.id}`} title="真实录音→服务端 Whisper 识别→确认文本→实测；语音单测没有参考答案自动比对，需人工判定">
                          {busy === `voice:${c.id}` ? '识别中…' : '语音单测'}
                        </button>
                      )}
                      <Link className="btn ghost sm" to={withDemo(`/b/${c.building_id || 'bagong'}/ask?q=${encodeURIComponent(c.input)}`)}>在产品中问</Link>
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
        {materials.length > 0 && (
          <div className="jcard">
            <h3>本演示导入的新材料</h3>
            {materials.map((m) => (
              <div key={m.id} className="matrow">
                <b>{m.filename}</b> · {m.cases.length} 题 · sha256 {m.sha256.slice(0, 16)}…
                <button className="btn primary sm" onClick={() => startRun({ suite: `material:${m.id}` }, 'batch')} disabled={busy === 'batch'}>执行这批新材料</button>
                <ol className="small">{m.cases.slice(0, 8).map((c) => <li key={c.case_id}>{c.case_id}：{c.question}</li>)}</ol>
              </div>
            ))}
          </div>
        )}
      </section>

      <section id="report" className="jsec">
        <div className="jsec-head">
          <h2>批量结果与报告</h2>
          {runs.length > 0 && (
            <select onChange={(e) => e.target.value && openRun(e.target.value)} value={run?.id || ''} aria-label="选择评测批次" data-testid="run-select">
              <option value="">选择批次…</option>
              {runs.map((r) => <option key={r.id} value={r.id}>{r.createdAt.slice(11, 19)} · {r.suite} · {r.status} · {r.progress}/{r.total}</option>)}
            </select>
          )}
        </div>
        <p className="jnote warn">表头说明：示例分不是老师打分。自动判定只核对客观项（状态、要点片段、出处网址、引用完整、在线核验与语言），语义是否正确以人工复核为准；人工复核前不视为最终通过。</p>
        {!run && <p className="muted">还没有批量结果。点击“批量盲测”执行，或在上方选择已有批次。</p>}
        {run && (
          <>
            <div className="summary" data-testid="run-summary">
              <div><b>{run.summary.total}</b><span>用例</span></div>
              <div><b>{run.summary.executed}</b><span>已执行</span></div>
              <div className="ok"><b>{run.summary.pass}</b><span>通过</span></div>
              <div className="bad"><b>{run.summary.fail}</b><span>失败</span></div>
              <div><b>{run.summary.blocked}</b><span>阻塞</span></div>
              <div><b>{run.summary.needs_review}</b><span>待人工</span></div>
              <div><b>{run.summary.untested}</b><span>未测</span></div>
              <div><b>{run.summary.unknown_answers}</b><span>拒答数</span></div>
              <div><b>{run.summary.wrong_refusals}</b><span>错误拒答</span></div>
              <div><b>{run.summary.human_reviewed}</b><span>已人工复核</span></div>
              <div><b>{run.summary.avg_latency_ms ?? '—'}</b><span>平均延迟 ms</span></div>
            </div>
            <p className="small muted">
              批次 {run.id} · {run.suite} · 状态 {run.status} · 冻结于 {run.frozenAt || '未冻结'} · 环境 {Object.values(run.env).join(' · ')}
            </p>
            <div className="row gap wrap">
              {run.frozenAt && run.status !== 'scored' && <button className="btn ghost" onClick={() => scoreRun(run.id)}>独立评分</button>}
              <button className="btn ghost" onClick={() => download(`/api/v1/judge/runs/${run.id}/report?format=json`, `saig23-${run.id}.json`, token).catch((e) => setMsg(errorText(e, false)))} data-testid="export-json">导出 JSON</button>
              <button className="btn ghost" onClick={() => download(`/api/v1/judge/runs/${run.id}/report?format=csv`, `saig23-${run.id}.csv`, token).catch((e) => setMsg(errorText(e, false)))} data-testid="export-csv">导出 CSV</button>
              <button
                className="btn ghost"
                onClick={async () => {
                  try {
                    const blob = await request<Blob>(`/api/v1/judge/runs/${run.id}/report?format=html`, { headers: { ...demoHeaders(token), Accept: 'text/html' } })
                    const w = window.open(URL.createObjectURL(blob), '_blank')
                    if (!w) setMsg('浏览器拦截了新窗口，请允许弹出窗口或改用导出 JSON/CSV。')
                  } catch (e) {
                    setMsg(errorText(e, false))
                  }
                }}
                data-testid="export-html"
              >
                可打印报告
              </button>
            </div>
          </>
        )}
      </section>
      <footer className="jfoot">
        <span>本页数据来自真实运行中的本机服务；演示会话互相隔离，只能清除本次演示。</span>
        <Link to="/">返回游客产品</Link>
      </footer>
    </div>
  )
}

function ResultCell({ it }: { it: RunItem }) {
  if (!it.executedAt) return <span className="muted">执行中…</span>
  if (it.error || !it.response) return <span className="bad">HTTP {it.httpStatus} · {it.error}</span>
  const r = it.response
  return (
    <div>
      <span className={`st ${r.status}`}>{r.status}</span>
      <span className="muted small"> · {it.latencyMs}ms · {it.executedAt.slice(11, 19)}</span>
      <p className="ans">{r.answer}</p>
      <ul className="cites">
        {r.citations.map((c) => (
          <li key={c.id}>
            [{c.id}] <a href={c.url} target="_blank" rel="noreferrer">{c.title}</a> · {c.evidence_id} {c.verify_ok ? '✓已核验' : '✗未核验'}
          </li>
        ))}
      </ul>
    </div>
  )
}

function VerdictCell({ it, frozen, onReview }: { it: RunItem; frozen: boolean; onReview: (v: string, note: string) => void }) {
  const [note, setNote] = useState('')
  const auto = it.verdicts.auto
  const human = it.verdicts.human
  return (
    <div>
      {!frozen && <span className="vpill untested">未冻结</span>}
      {auto && (
        <div>
          <span className={`vpill ${auto.verdict}`}>自动：{VLABEL[auto.verdict]}</span>
          <details>
            <summary className="small">判定依据</summary>
            <ul className="small checks">
              {auto.checks.map((c, i) => <li key={i} className={c.manual ? 'manual' : c.ok ? 'ok' : 'bad'}>{c.manual ? '◻' : c.ok ? '✓' : '✗'} {c.check}：{c.detail}</li>)}
            </ul>
          </details>
        </div>
      )}
      {human ? (
        <span className={`vpill ${human.verdict}`}>人工：{VLABEL[human.verdict]}{human.note ? `（${human.note}）` : ''}</span>
      ) : (
        frozen && <span className="small muted">待人工复核</span>
      )}
      {frozen && (
        <div className="review">
          <input placeholder="复核备注" value={note} onChange={(e) => setNote(e.target.value)} aria-label="复核备注" />
          <button className="btn ghost sm" onClick={() => onReview('pass', note)}>人工通过</button>
          <button className="btn ghost sm" onClick={() => onReview('fail', note)}>人工不通过</button>
        </div>
      )}
    </div>
  )
}
