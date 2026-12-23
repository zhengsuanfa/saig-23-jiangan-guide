// Single configurable API client. All business rules live on the server; this file only transports.
import { STATIC_DEMO, staticRequest } from './staticDemo'

const BASE: string = (import.meta.env.VITE_API_BASE as string | undefined) ?? ''

export class ApiError extends Error {
  status: number
  code: string
  requestId?: string
  details?: unknown
  network: boolean
  constructor(status: number, code: string, message: string, opts: { requestId?: string; details?: unknown; network?: boolean } = {}) {
    super(message)
    this.status = status
    this.code = code
    this.requestId = opts.requestId
    this.details = opts.details
    this.network = !!opts.network
  }
}

export interface ReqOpts {
  method?: string
  body?: unknown
  form?: FormData
  headers?: Record<string, string>
  timeoutMs?: number
  signal?: AbortSignal
  retries?: number
  /** return the response body as a Blob whatever its content type (file downloads) */
  blob?: boolean
}

const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms))

export function demoToken(): string | null {
  const id = new URLSearchParams(location.search).get('demo') || sessionStorage.getItem('jg.demo')
  if (!id) return null
  sessionStorage.setItem('jg.demo', id)
  return localStorage.getItem(`jg.demo.${id}`)
}

export async function request<T>(path: string, o: ReqOpts = {}): Promise<T> {
  // online static demo (VITE_STATIC_DEMO=1 only): replay exported snapshots, never reach a backend or a model
  if (STATIC_DEMO) return staticRequest<T>(path, o)
  const method = o.method || 'GET'
  const retries = o.retries ?? (method === 'GET' ? 2 : 0)
  let attempt = 0
  for (;;) {
    const ctrl = new AbortController()
    const timer = setTimeout(() => ctrl.abort('timeout'), o.timeoutMs ?? 20000)
    const onAbort = () => ctrl.abort('canceled')
    o.signal?.addEventListener('abort', onAbort)
    try {
      const headers: Record<string, string> = { Accept: 'application/json', ...(o.headers || {}) }
      const dt = demoToken()
      if (dt && !headers['X-Demo-Token']) headers['X-Demo-Token'] = dt
      let body: BodyInit | undefined
      if (o.form) body = o.form
      else if (o.body !== undefined) {
        headers['Content-Type'] = 'application/json'
        body = JSON.stringify(o.body)
      }
      const res = await fetch(BASE + path, { method, headers, body, signal: ctrl.signal })
      const ct = res.headers.get('content-type') || ''
      if (!res.ok) {
        let err: { code?: string; message?: string; requestId?: string; details?: unknown } = {}
        if (ct.includes('json')) err = ((await res.json()) as { error?: typeof err }).error || {}
        const e = new ApiError(res.status, err.code || 'HTTP_' + res.status, err.message || res.statusText, {
          requestId: err.requestId || res.headers.get('X-Request-Id') || undefined,
          details: err.details,
        })
        if ((res.status >= 500 || res.status === 429) && attempt < retries) {
          attempt++
          await sleep(400 * 2 ** attempt)
          continue
        }
        throw e
      }
      if (ct.includes('json') && !o.blob) return (await res.json()) as T
      return (await res.blob()) as unknown as T
    } catch (e) {
      if (e instanceof ApiError) throw e
      const reason = ctrl.signal.aborted ? String(ctrl.signal.reason) : ''
      if (reason === 'canceled') throw new ApiError(0, 'CANCELED', '已取消 / canceled', { network: false })
      const err =
        reason === 'timeout'
          ? new ApiError(0, 'TIMEOUT', '请求超时 / request timed out', { network: true })
          : new ApiError(0, 'NETWORK', '网络连接失败 / network error', { network: true })
      if (attempt < retries) {
        attempt++
        await sleep(400 * 2 ** attempt)
        continue
      }
      throw err
    } finally {
      clearTimeout(timer)
      o.signal?.removeEventListener('abort', onAbort)
    }
  }
}

// ---------- types (mirror of the OpenAPI schema) ----------
export interface BuildingSummary {
  id: string
  seq: number
  name_zh: string
  search_alias_en: string
  name_en_short: string
  directory_no: string
  cluster: string | null
  image: string
  image_note: string
  fact_count: number
  source_count: number
}
export interface Citation {
  id: number
  fact_id: string
  evidence_id: string
  source_id: string
  title: string
  org: string
  platform: string
  url: string
  published_at: string | null
  locator: string
  excerpt: string
  verified_at: string | null
  verify_ok: number | null
}
export interface Claim {
  id: string
  kind: 'fact' | 'connector' | 'generated' | 'note'
  text: string
  factId: string | null
  factIds?: string[]
  evidenceIds: string[]
  citationIds: number[]
}
export interface Answer {
  answer: string
  language: 'zh' | 'en'
  status: 'direct' | 'clarify' | 'unknown' | 'unavailable'
  claims: Claim[]
  citationIds: number[]
  citations: Citation[]
  sources: { id: string; title: string; org: string; url: string }[]
  building: { id: string; name_zh: string; search_alias_en: string } | null
  clarifyOptions: { building_id: string; name: string }[]
  suggestions: string[]
  turnId: string
  conversationId: string
  conversationToken?: string
  latencyMs: number
  contextReset: boolean
  inputMode: string
  retrieval: Record<string, unknown>
  requestId?: string
  generation?: {
    requested: string
    path: 'rule' | 'saig' | 'saig_nlu_template' | 'rule_fallback'
    model: string | null
    llmCalls: number
    llmLatencyMs: number
    nlu: { status: string } | null
    compose: { status: string; dropped: { text: string; reason: string }[] } | null
  }
}
export interface NarrationSeg {
  seq: number
  kind: 'guide' | 'fact'
  text: string
  factId: string | null
  citationIds: number[]
}
export interface Narration {
  buildingId: string
  language: 'zh' | 'en'
  segments: NarrationSeg[]
  citations: Citation[]
  // who wrote the script: the language model from the reviewed facts (each sentence checked), or the prewritten one
  generation?: { source: 'model' | 'prewritten'; model?: string; provider?: string; reason?: string; cached?: boolean }
}
export interface AudioMeta {
  audioId: string
  url: string
  mime: string
  bytes: number
  sha256: string
  durationMs: number
  segments: { index: number; startMs: number; endMs: number }[]
  engine: string
  voice: string
  cached: boolean
  mode?: string
  fallbackFrom?: string
  fallbackReason?: { category: string; status?: number | null }
}
export interface Transcript {
  transcriptId: string
  text: string
  language: 'zh' | 'en'
  durationMs: number
  engine: string
  model: string
  latencyMs: number
  empty: boolean
  audioPersisted: boolean
}

export const api = {
  buildings: (q?: string) => request<{ items: BuildingSummary[]; outOfScope?: string | null }>('/api/v1/buildings' + (q ? `?q=${encodeURIComponent(q)}` : '')),
  building: (id: string) => request<BuildingSummary & { facts: unknown[] }>(`/api/v1/buildings/${encodeURIComponent(id)}`),
  // the first request for a building and language may wait for the model to write the script (server budget 40 s)
  narration: (id: string, lang: string) => request<Narration>(`/api/v1/narrations?building_id=${encodeURIComponent(id)}&lang=${lang}`, { timeoutMs: 60000 }),
  source: (id: string) => request<Record<string, unknown>>(`/api/v1/sources/${encodeURIComponent(id)}`),
  ask: (body: Record<string, unknown>, conv: { id: string; token: string } | null, signal?: AbortSignal) =>
    request<Answer>('/api/v1/questions', {
      method: 'POST',
      body: { ...body, conversation_id: conv?.id },
      headers: { 'Idempotency-Key': crypto.randomUUID(), ...(conv ? { 'X-Conversation-Token': conv.token } : {}) },
      timeoutMs: 45000,   // the model path has a 30 s server-side budget before it falls back to the rule path
      retries: 1,
      signal,
    }),
  synthesize: (body: Record<string, unknown>, convToken?: string, signal?: AbortSignal) =>
    request<AudioMeta>('/api/v1/speech/synthesize', {
      method: 'POST',
      body,
      headers: convToken ? { 'X-Conversation-Token': convToken } : {},
      timeoutMs: 90000,
      signal,
    }),
  transcribe: (blob: Blob, lang: string, signal?: AbortSignal) => {
    const fd = new FormData()
    const ext = blob.type.includes('ogg') ? 'ogg' : blob.type.includes('mp4') ? 'm4a' : blob.type.includes('wav') ? 'wav' : 'webm'
    fd.append('file', blob, `recording.${ext}`)
    fd.append('lang', lang)
    return request<Transcript>('/api/v1/speech/transcribe', { method: 'POST', form: fd, timeoutMs: 60000, signal })
  },
  audioBlob: (url: string, signal?: AbortSignal) => request<Blob>(url, { timeoutMs: 30000, signal }),
  conversation: (id: string, token: string) =>
    request<{ turns: (Answer & { question: string; id: string })[] }>(`/api/v1/conversations/${id}`, { headers: { 'X-Conversation-Token': token } }),
  deleteConversation: (id: string, token: string) =>
    request<unknown>(`/api/v1/conversations/${id}`, { method: 'DELETE', headers: { 'X-Conversation-Token': token } }),
}

export function errorText(e: unknown, en: boolean): string {
  if (e instanceof ApiError) {
    if (e.code === 'STATIC_DEMO_UNAVAILABLE') return e.message.split(' / ')[en ? 1 : 0]
    if (e.code === 'NETWORK') return en ? 'Network error — the service could not be reached. This is not “no information”.' : '网络故障：无法连接服务（这不是“暂无确切资料”）。'
    if (e.code === 'TIMEOUT') return en ? 'The request timed out.' : '请求超时。'
    if (e.code === 'CANCELED') return en ? 'Canceled.' : '已取消。'
    if (e.code === 'RATE_LIMITED') return en ? 'Too many requests, please wait a moment.' : '请求太频繁，请稍候再试。'
    if (e.status === 503) return en ? 'Service temporarily unavailable — please retry.' : '服务暂不可用，请重试（不是“暂无确切资料”）。'
    return `${e.message}${e.requestId ? ` (requestId ${e.requestId})` : ''}`
  }
  return String(e)
}
