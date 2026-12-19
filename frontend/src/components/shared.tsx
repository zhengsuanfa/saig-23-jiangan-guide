import { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import { api, ApiError, errorText } from '../api'
import { STATIC_DEMO } from '../staticDemo'
import type { AudioMeta, BuildingSummary } from '../api'
import { player } from '../audio'
import { t, useLang } from './ui'

// ---------- building list cache ----------
const BCtx = createContext<{ items: BuildingSummary[]; error: string | null; reload: () => void }>({ items: [], error: null, reload: () => {} })
export function BuildingsProvider({ children }: { children: ReactNode }) {
  const [items, setItems] = useState<BuildingSummary[]>([])
  const [error, setError] = useState<string | null>(null)
  const { lang } = useLang()
  const load = useCallback(() => {
    setError(null)
    api
      .buildings()
      .then((r) => setItems(r.items))
      .catch((e) => setError(errorText(e, lang === 'en')))
  }, [lang])
  useEffect(load, [load])
  return <BCtx.Provider value={{ items, error, reload: load }}>{children}</BCtx.Provider>
}
export const useBuildings = () => useContext(BCtx)

export function heroImage(id: string): { src: string; photo: boolean } {
  return id === 'bagong' ? { src: '/art/bagong-hero.jpg', photo: true } : { src: `/buildings/${id}.png`, photo: false }
}

export function Hero({ id, height, children }: { id: string; height: number; children?: ReactNode }) {
  const { lang } = useLang()
  const img = heroImage(id)
  return (
    <div className={`hero ${img.photo ? 'photo' : 'illus'}`} style={{ height }}>
      {img.photo ? (
        <img className="hero-img" src={img.src} alt={t('aiLong', lang)} />
      ) : (
        <div className="hero-illus">
          <img src={img.src} alt={t('aiLong', lang)} />
        </div>
      )}
      <div className="hero-shade" />
      <span className="ai-tag" title={t('aiLong', lang)}>
        {t('ai', lang)}
      </span>
      {children}
    </div>
  )
}

// ---------- narration audio (shared by catalog + player page) ----------
export function useNarrationAudio(buildingId: string | null, lang: 'zh' | 'en') {
  const [meta, setMeta] = useState<AudioMeta | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const ctrl = useRef<AbortController | null>(null)
  const owner = buildingId ? `narration:${buildingId}:${lang}` : ''

  const start = useCallback(
    async (autoplay = true) => {
      if (!buildingId) return
      ctrl.current?.abort()
      const c = new AbortController()
      ctrl.current = c
      setError(null)
      setLoading(true)
      player.setLoading(owner, true)
      try {
        const m = await api.synthesize({ kind: 'narration', building_id: buildingId, lang }, undefined, c.signal)
        const blob = await api.audioBlob(m.url, c.signal)
        setMeta(m)
        await player.load(owner, blob, autoplay)
      } catch (e) {
        if (!(e instanceof ApiError && e.code === 'CANCELED')) setError(errorText(e, lang === 'en'))
      } finally {
        if (ctrl.current === c) {
          setLoading(false)
          player.setLoading(owner, false)
        }
      }
    },
    [buildingId, lang, owner],
  )
  const cancel = useCallback(() => {
    ctrl.current?.abort()
    setLoading(false)
    player.setLoading(owner, false)
  }, [owner])
  useEffect(() => {
    setMeta(null)
    setError(null)
    return () => {
      ctrl.current?.abort()
    }
  }, [owner])
  return { meta, loading, error, start, cancel, owner }
}

// ---------- which voice spoke (Doubao cloud TTS, or the local voice, and why when Doubao was not used) ----------
const FALLBACK_REASON: Record<string, [string, string]> = {
  auth: ['鉴权失败', 'authentication failed'], forbidden: ['无权限', 'not permitted'], rate_limited: ['服务限流', 'rate limited'],
  rate_limited_local: ['本服务限流', 'local rate limit'], busy: ['请求繁忙', 'busy'], timeout: ['超时', 'timed out'],
  network: ['网络故障', 'network error'], upstream: ['上游故障', 'upstream error'], bad_request: ['请求被拒', 'request rejected'],
  bad_response: ['返回异常', 'bad response'],
}
export function voiceSource(m: AudioMeta, en: boolean): string {
  // online static demo: the file was synthesised beforehand by the local backend, nothing is called while it plays
  if (STATIC_DEMO) return en ? `Voice: AI speech synthesis (${m.engine === 'doubao' ? 'Doubao' : m.engine}), pre-generated audio` : `语音：AI 合成语音（${m.engine === 'doubao' ? '豆包' : m.engine}，预先生成的音频）`
  if (m.engine === 'doubao') return en ? 'Voice: Doubao TTS (cloud)' : '语音：豆包语音合成（云端）'
  if (m.fallbackFrom === 'doubao') {
    const r = FALLBACK_REASON[m.fallbackReason?.category || ''] || ['未知原因', 'unknown reason']
    return en ? `Voice: on-device (Doubao TTS unavailable: ${r[1]})` : `语音：本机语音（豆包语音暂不可用：${r[0]}）`
  }
  return en ? 'Voice: on-device TTS' : '语音：本机语音合成'
}
