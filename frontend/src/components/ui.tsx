import { createContext, useContext, useEffect, useState } from 'react'
import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'
import type { Citation } from '../api'

// ---------------- language (UI chrome) ----------------
export type Lang = 'zh' | 'en'
const LangCtx = createContext<{ lang: Lang; setLang: (l: Lang) => void }>({ lang: 'zh', setLang: () => {} })
export function LangProvider({ children }: { children: ReactNode }) {
  const [lang, setLangState] = useState<Lang>(() => (localStorage.getItem('jg.lang') as Lang) || 'zh')
  const setLang = (l: Lang) => {
    localStorage.setItem('jg.lang', l)
    setLangState(l)
  }
  useEffect(() => {
    document.documentElement.lang = lang === 'zh' ? 'zh-CN' : 'en'
  }, [lang])
  return <LangCtx.Provider value={{ lang, setLang }}>{children}</LangCtx.Provider>
}
export const useLang = () => useContext(LangCtx)

export const T = {
  catalog: { zh: '建筑目录', en: 'Buildings' },
  count: { zh: '栋', en: 'buildings' },
  nowPlaying: { zh: '正在讲解', en: 'Now playing' },
  ai: { zh: 'AI 建筑示意', en: 'AI illustration' },
  aiLong: { zh: 'AI 建筑示意，非历史照片', en: 'AI illustration, not a historical photo' },
  list: { zh: '江岸区文物保护单位名录', en: "Jiang'an heritage list" },
  sync: { zh: '同步讲解', en: 'Synced narration' },
  voiceQa: { zh: '语音问答', en: 'Voice Q&A' },
  hold: { zh: '按住说话', en: 'Hold to talk' },
  release: { zh: '松开发送', en: 'Release to send' },
  youCanAsk: { zh: '你可以问', en: 'You can ask' },
  noInfo: { zh: '暂无确切资料', en: 'No reliable information' },
  sourceDetail: { zh: '出处详情', en: 'Source details' },
  viewOriginal: { zh: '查看原文', en: 'Open original' },
  copy: { zh: '复制', en: 'Copy' },
  copied: { zh: '已复制', en: 'Copied' },
  retry: { zh: '重试', en: 'Retry' },
  cancel: { zh: '取消', en: 'Cancel' },
  send: { zh: '发送', en: 'Send' },
  search: { zh: '搜索建筑（中文/英文/拼音）', en: 'Search (Chinese / English)' },
  loading: { zh: '加载中…', en: 'Loading…' },
  genAudio: { zh: '正在用本机语音合成讲解音频…', en: 'Synthesizing narration audio on this machine…' },
}
export const t = (k: keyof typeof T, l: Lang) => T[k][l]

export function LangToggle({ dark = true }: { dark?: boolean }) {
  const { lang, setLang } = useLang()
  return (
    <button
      className={`langtoggle ${dark ? 'on-dark' : ''}`}
      onClick={() => setLang(lang === 'zh' ? 'en' : 'zh')}
      aria-label={lang === 'zh' ? '切换到英文界面 Switch to English' : 'Switch to Chinese 切换到中文'}
      data-testid="lang-toggle"
    >
      <span className={lang === 'zh' ? 'cur' : ''}>中</span> / <span className={lang === 'en' ? 'cur' : ''}>EN</span>
    </button>
  )
}

// ---------------- icons ----------------
type IP = { size?: number; className?: string }
const S = ({ size = 22, className, children }: IP & { children: ReactNode }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={1.9} strokeLinecap="round" strokeLinejoin="round" className={className} aria-hidden="true">
    {children}
  </svg>
)
export const Icon = {
  back: (p: IP) => <S {...p}><path d="M19 12H5M11 18l-6-6 6-6" /></S>,
  chevron: (p: IP) => <S {...p}><path d="M9 6l6 6-6 6" /></S>,
  play: (p: IP) => <svg width={p.size || 22} height={p.size || 22} viewBox="0 0 24 24" aria-hidden="true" className={p.className}><path d="M8 5.5v13l11-6.5z" fill="currentColor" /></svg>,
  pause: (p: IP) => <svg width={p.size || 22} height={p.size || 22} viewBox="0 0 24 24" aria-hidden="true" className={p.className}><rect x="6.5" y="5" width="4" height="14" rx="1.3" fill="currentColor" /><rect x="13.5" y="5" width="4" height="14" rx="1.3" fill="currentColor" /></svg>,
  search: (p: IP) => <S {...p}><circle cx="11" cy="11" r="6.5" /><path d="M20 20l-4.2-4.2" /></S>,
  book: (p: IP) => <S {...p}><path d="M3 5.5c3-1 6-1 9 1 3-2 6-2 9-1v13c-3-1-6-1-9 1-3-2-6-2-9-1z" /><path d="M12 6.5v13" /></S>,
  mic: (p: IP) => <S {...p}><rect x="9" y="3" width="6" height="11" rx="3" /><path d="M5.5 11a6.5 6.5 0 0 0 13 0M12 17.5V21" /></S>,
  keyboard: (p: IP) => <S {...p}><rect x="3" y="6" width="18" height="12" rx="2" /><path d="M7 10h.01M10 10h.01M13 10h.01M16 10h.01M7 14h10" /></S>,
  history: (p: IP) => <S {...p}><path d="M3.5 12a8.5 8.5 0 1 0 2.5-6M3.5 4v4h4" /><path d="M12 8v4l3 2" /></S>,
  user: (p: IP) => <S {...p}><circle cx="12" cy="8.5" r="3.5" /><path d="M5 20c1.2-3.5 4-5 7-5s5.8 1.5 7 5" /></S>,
  bookmark: (p: IP) => <S {...p}><path d="M6 3.5h12v17l-6-4-6 4z" /></S>,
  share: (p: IP) => <S {...p}><path d="M12 3v12M7.5 7.5 12 3l4.5 4.5M5 12v8h14v-8" /></S>,
  link: (p: IP) => <S {...p}><path d="M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1-1" /></S>,
  copy: (p: IP) => <S {...p}><rect x="8" y="8" width="12" height="12" rx="2" /><path d="M16 8V5a1 1 0 0 0-1-1H5a1 1 0 0 0-1 1v10a1 1 0 0 0 1 1h3" /></S>,
  star: (p: IP) => <S {...p}><path d="m12 3.5 2.6 5.3 5.9.9-4.3 4.1 1 5.8L12 16.8l-5.2 2.8 1-5.8-4.3-4.1 5.9-.9z" /></S>,
  doc: (p: IP) => <S {...p}><rect x="4.5" y="3.5" width="15" height="17" rx="2" /><path d="M8 8h8M8 12h8M8 16h5" /></S>,
  monitor: (p: IP) => <S {...p}><rect x="3" y="4" width="18" height="12" rx="2" /><path d="M9 20h6M12 16v4" /></S>,
  calendar: (p: IP) => <S {...p}><rect x="3.5" y="5" width="17" height="15" rx="2" /><path d="M3.5 10h17M8 3v4M16 3v4" /></S>,
  check: (p: IP) => <S {...p}><path d="m5 12 4.5 4.5L19 7" /></S>,
  list: (p: IP) => <S {...p}><path d="M4 7h11M4 12h11M4 17h7M17 14l4 3-4 3z" /></S>,
  chat: (p: IP) => <S {...p}><path d="M4 5h16v11H9l-5 4z" /><path d="M8 10h.01M12 10h.01M16 10h.01" /></S>,
  external: (p: IP) => <S {...p}><path d="M14 4h6v6M20 4l-9 9M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5" /></S>,
  x: (p: IP) => <S {...p}><path d="M6 6l12 12M18 6 6 18" /></S>,
  rew: (p: IP) => (
    <svg width={p.size || 30} height={p.size || 30} viewBox="0 0 32 32" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="1.8">
      <path d="M9 9.5A10 10 0 1 1 6 17" strokeLinecap="round" /><path d="M9 4.5v5h5" strokeLinecap="round" strokeLinejoin="round" />
      <text x="16" y="21" textAnchor="middle" fontSize="9" fill="currentColor" stroke="none" fontWeight="600">15</text>
    </svg>
  ),
  fwd: (p: IP) => (
    <svg width={p.size || 30} height={p.size || 30} viewBox="0 0 32 32" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="1.8">
      <path d="M23 9.5A10 10 0 1 0 26 17" strokeLinecap="round" /><path d="M23 4.5v5h-5" strokeLinecap="round" strokeLinejoin="round" />
      <text x="16" y="21" textAnchor="middle" fontSize="9" fill="currentColor" stroke="none" fontWeight="600">15</text>
    </svg>
  ),
}

export function Logo({ light = true, compact = false }: { light?: boolean; compact?: boolean }) {
  return (
    <span className={`logo ${light ? 'light' : 'dark'}`} aria-label="江岸听街">
      <svg width={compact ? 30 : 36} height={compact ? 30 : 36} viewBox="0 0 36 36" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round">
        <path d="M5 31V17a13 13 0 0 1 26 0v14" />
        <path d="M12 25v-5M15.5 28v-11M19 26v-7M22.5 24v-3" />
      </svg>
      <b>江岸听街</b>
    </span>
  )
}

export function Bars({ n = 7, active = true, className = '' }: { n?: number; active?: boolean; className?: string }) {
  const hs = [6, 12, 18, 10, 20, 9, 14, 7, 16, 11]
  return (
    <span className={`bars ${active ? 'anim' : ''} ${className}`} aria-hidden="true">
      {Array.from({ length: n }, (_, i) => (
        <i key={i} style={{ height: hs[i % hs.length], animationDelay: `${(i % 5) * 0.12}s` }} />
      ))}
    </span>
  )
}

const demoQS = () => {
  const d = new URLSearchParams(location.search).get('demo')
  return d ? `&demo=${encodeURIComponent(d)}` : ''
}

export function CitationChip({ c, from, compact }: { c: Citation; from: string; compact?: boolean }) {
  return (
    <Link
      className={`citechip ${compact ? 'compact' : ''}`}
      to={`/sources/${encodeURIComponent(c.source_id)}?evidence=${encodeURIComponent(c.evidence_id)}&fact=${encodeURIComponent(c.fact_id)}&marker=${c.id}&from=${encodeURIComponent(from)}${demoQS()}`}
      data-testid="citation-chip"
    >
      <Icon.book size={18} />
      <span>[{c.id}] {c.title}</span>
      <Icon.chevron size={15} />
    </Link>
  )
}

export function Markers({ ids }: { ids: number[] }) {
  if (!ids.length) return null
  return <sup className="marker">{ids.map((i) => `[${i}]`).join('')}</sup>
}

export function ErrorCard({ message, onRetry, en }: { message: string; onRetry?: () => void; en: boolean }) {
  return (
    <div className="errorcard" role="alert" data-testid="error-card">
      <b>{en ? 'Something went wrong' : '出错了'}</b>
      <p>{message}</p>
      {onRetry && (
        <button className="btn ghost" onClick={onRetry} data-testid="retry">
          {en ? 'Retry' : '重试'}
        </button>
      )}
    </div>
  )
}

export function buildingName(b: { name_zh: string; name_en_short?: string; search_alias_en?: string } | null | undefined, lang: Lang) {
  if (!b) return ''
  return lang === 'zh' ? b.name_zh : b.name_en_short || b.search_alias_en || b.name_zh
}
