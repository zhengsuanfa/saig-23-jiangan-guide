// Static demo build (VITE_STATIC_DEMO=1) for the public, backend-less copy of the product.
// It never calls a model or a backend: it replays snapshots that scripts/static_demo/export.mjs exported from a real
// local run into /demo/ (answers are the frozen benchmark results, never generated here). Anything that would need the
// backend (free questions, speech recognition, answer read-aloud, judge runs) fails with STATIC_DEMO_UNAVAILABLE and a
// message that says to run it locally. The default build does not set the flag and never reaches this file's logic.
import { ApiError, type ReqOpts } from './api'

export const STATIC_DEMO = import.meta.env.VITE_STATIC_DEMO === '1'
export const README_URL = 'https://github.com/zhengsuanfa/saig-23-jiangan-guide/tree/feat/saig-23#readme'

export interface StaticAnswerEntry {
  caseId: string
  buildingId: string | null
  lang: string
  question: string
  status: string
  file: string
}
export interface StaticIndex {
  exportedAt: string
  git: string
  kbVersion: string
  answersFrom: string
  searches: Record<string, string>
  answers: StaticAnswerEntry[]
  audio: Record<string, string>
}

let indexP: Promise<StaticIndex> | null = null
export function staticIndex(): Promise<StaticIndex> {
  if (!indexP) indexP = fetchJson<StaticIndex>('/demo/index.json')
  return indexP
}

export function unavailable(zh: string, en: string): ApiError {
  return new ApiError(0, 'STATIC_DEMO_UNAVAILABLE', `演示版不可用：${zh}，请本地运行（见 README）。 / Not available in the online demo: ${en} — run it locally (see README).`)
}

async function fetchJson<T>(url: string): Promise<T> {
  let res: Response
  try {
    res = await fetch(url, { headers: { Accept: 'application/json' } })
  } catch {
    throw new ApiError(0, 'NETWORK', '网络连接失败 / network error', { network: true })
  }
  if (res.status === 404) throw new ApiError(404, 'NOT_FOUND', '演示数据里没有这一项 / not in the demo data')
  if (!res.ok) throw new ApiError(res.status, 'HTTP_' + res.status, res.statusText)
  return (await res.json()) as T
}

const norm = (s: string) => s.trim().toLowerCase().replace(/[\s?？。.!！,，]+/g, '')
const safe = (s: string) => /^[A-Za-z0-9_.-]+$/.test(s)

export async function staticRequest<T>(path: string, o: ReqOpts): Promise<T> {
  const method = (o.method || 'GET').toUpperCase()
  const u = new URL(path, location.origin)
  const p = u.pathname
  // pre-exported static files (audio) are served as they are
  if (p.startsWith('/demo/')) {
    const res = await fetch(p)
    if (!res.ok) throw new ApiError(res.status, 'HTTP_' + res.status, res.statusText)
    return (o.blob || !(res.headers.get('content-type') || '').includes('json') ? await res.blob() : await res.json()) as T
  }
  const seg = p.replace(/^\/api\/v1\//, '').split('/').filter(Boolean)
  if (method === 'GET') {
    if (p === '/api/v1/buildings') {
      const q = u.searchParams.get('q')
      if (!q) return fetchJson<T>('/demo/buildings.json')
      const idx = await staticIndex()
      const hit = Object.entries(idx.searches).find(([k]) => norm(k) === norm(q))
      if (hit) return fetchJson<T>('/demo/' + hit[1])
      const words = Object.keys(idx.searches).join('、')
      throw unavailable(`检索只支持预置词（${words}）`, `search only works for the preset words (${words})`)
    }
    if (seg[0] === 'buildings' && seg.length === 2 && safe(seg[1])) return fetchJson<T>(`/demo/buildings/${seg[1]}.json`)
    if (p === '/api/v1/narrations') {
      const id = u.searchParams.get('building_id') || ''
      const lang = u.searchParams.get('lang') === 'en' ? 'en' : 'zh'
      if (safe(id)) return fetchJson<T>(`/demo/narrations/${id}.${lang}.json`)
    }
    if (p === '/api/v1/sources') return fetchJson<T>('/demo/sources.json')
    if (seg[0] === 'sources' && seg.length === 2 && safe(seg[1])) return fetchJson<T>(`/demo/sources/${seg[1]}.json`)
    if (p === '/api/v1/judge/overview') return fetchJson<T>('/demo/judge/overview.json')
    if (p === '/api/v1/judge/cases') return fetchJson<T>('/demo/judge/cases.json')
    // public judge materials (questions, answer key, cases, sources, kit) exported as files
    if (seg[0] === 'judge' && seg[1] === 'materials' && seg.length === 3 && safe(seg[2])) {
      const res = await fetch(`/demo/judge/materials/${seg[2]}`)
      if (!res.ok) throw new ApiError(res.status, 'HTTP_' + res.status, '演示数据里没有这份材料 / not in the demo data')
      return (await res.blob()) as T
    }
    if (seg[0] === 'conversations') throw unavailable('对话记录只保存在本地后端', 'conversation history lives in the local backend')
  }
  if (method === 'POST' && p === '/api/v1/questions') {
    const body = (o.body || {}) as { question?: string; building_id?: string }
    const idx = await staticIndex()
    const q = norm(body.question || '')
    const hit = idx.answers.find((a) => norm(a.question) === q && (!a.buildingId || !body.building_id || a.buildingId === body.building_id))
    if (!hit) throw unavailable('线上只回放预置问题的真实冻结回答，不能自由提问', 'the online copy only replays the frozen real answers to the preset questions')
    return fetchJson<T>('/demo/' + hit.file)
  }
  if (method === 'POST' && p === '/api/v1/speech/synthesize') {
    const body = (o.body || {}) as { kind?: string; building_id?: string; lang?: string }
    if (body.kind === 'narration') {
      const idx = await staticIndex()
      const key = `${body.building_id}.${body.lang === 'en' ? 'en' : 'zh'}`
      if (idx.audio[key]) return fetchJson<T>('/demo/' + idx.audio[key])
      throw unavailable('线上只放了少量代表讲解音频（巴公房子），其他讲解的语音需本地合成', 'only a few sample narrations (Bagong House) have audio online')
    }
    throw unavailable('朗读回答需要本地语音合成', 'reading answers aloud needs local speech synthesis')
  }
  if (method === 'POST' && p === '/api/v1/speech/transcribe') throw unavailable('录音和语音识别需本地运行', 'recording and speech recognition')
  if (method === 'DELETE' && seg[0] === 'conversations') return {} as T // the online copy keeps no conversation on any server
  if (seg[0] === 'judge' || seg[0] === 'llm') throw unavailable('评委页的演示会话、批量实测、模型探测和导入都要本地后端', 'judge sessions, batch runs, model probes and imports need the local backend')
  throw unavailable('这个接口只在本地后端提供', 'this endpoint is only served by the local backend')
}
