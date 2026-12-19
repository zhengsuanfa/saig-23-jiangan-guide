// One audio element for the whole app: starting anything stops what was playing (no overlapping voices).
import { useEffect, useState } from 'react'

type Owner = string
interface State {
  owner: Owner | null
  playing: boolean
  loading: boolean
  current: number
  duration: number
  rate: number
  error: string | null
}

const el = typeof Audio !== 'undefined' ? new Audio() : (null as unknown as HTMLAudioElement)
let state: State = { owner: null, playing: false, loading: false, current: 0, duration: 0, rate: 1, error: null }
const subs = new Set<(s: State) => void>()
let objectUrl: string | null = null

function emit(patch: Partial<State>) {
  state = { ...state, ...patch }
  subs.forEach((f) => f(state))
}

if (el) {
  el.preload = 'auto'
  el.addEventListener('timeupdate', () => emit({ current: el.currentTime }))
  el.addEventListener('durationchange', () => emit({ duration: isFinite(el.duration) ? el.duration : 0 }))
  el.addEventListener('play', () => emit({ playing: true }))
  el.addEventListener('pause', () => emit({ playing: false }))
  el.addEventListener('ended', () => emit({ playing: false }))
  el.addEventListener('error', () => emit({ playing: false, error: 'audio playback error' }))
}

export const player = {
  get state() {
    return state
  },
  async load(owner: Owner, blob: Blob, autoplay = true) {
    this.stop()
    if (objectUrl) URL.revokeObjectURL(objectUrl)
    objectUrl = URL.createObjectURL(blob)
    el.src = objectUrl
    el.playbackRate = state.rate
    emit({ owner, current: 0, duration: 0, error: null, loading: false })
    if (autoplay) {
      try {
        await el.play()
      } catch (e) {
        emit({ playing: false, error: (e as Error).message })
      }
    }
  },
  setLoading(owner: Owner, loading: boolean) {
    if (loading) this.stop()
    emit({ owner, loading })
  },
  async play() {
    if (!el.src) return
    try {
      await el.play()
    } catch (e) {
      emit({ error: (e as Error).message })
    }
  },
  pause() {
    el.pause()
  },
  toggle() {
    if (el.paused) void this.play()
    else this.pause()
  },
  seek(sec: number) {
    if (!el.src) return
    el.currentTime = Math.max(0, Math.min(sec, el.duration || sec))
    emit({ current: el.currentTime })
  },
  skip(delta: number) {
    this.seek(el.currentTime + delta)
  },
  setRate(r: number) {
    el.playbackRate = r
    emit({ rate: r })
  },
  stop() {
    el.pause()
    if (el.src) el.currentTime = 0
    emit({ playing: false, current: 0 })
  },
  release(owner: Owner) {
    if (state.owner === owner) {
      this.stop()
      el.removeAttribute('src')
      el.load()
      emit({ owner: null, duration: 0, loading: false })
    }
  },
  element: el,
}

export function usePlayer(): State {
  const [s, set] = useState(state)
  useEffect(() => {
    subs.add(set)
    return () => {
      subs.delete(set)
    }
  }, [])
  return s
}

export const fmt = (sec: number) => {
  const s = Math.max(0, Math.floor(sec || 0))
  return `${String(Math.floor(s / 60)).padStart(2, '0')}:${String(s % 60).padStart(2, '0')}`
}
