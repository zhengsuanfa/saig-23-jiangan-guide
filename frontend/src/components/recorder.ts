// Real microphone capture with MediaRecorder. The recording is sent once to the server for ASR and never stored
// in the browser beyond this call.
import { useCallback, useEffect, useRef, useState } from 'react'

export type RecState = 'idle' | 'requesting' | 'recording' | 'denied' | 'unsupported' | 'error'

function pickMime(): string {
  const MR = (window as unknown as { MediaRecorder?: typeof MediaRecorder }).MediaRecorder
  if (!MR) return ''
  for (const m of ['audio/webm;codecs=opus', 'audio/webm', 'audio/ogg;codecs=opus', 'audio/mp4']) {
    if (MR.isTypeSupported?.(m)) return m
  }
  return ''
}

export function useRecorder(maxSeconds = 55) {
  const [state, setState] = useState<RecState>(() =>
    typeof navigator !== 'undefined' && !!navigator.mediaDevices && typeof navigator.mediaDevices.getUserMedia === 'function' && 'MediaRecorder' in window ? 'idle' : 'unsupported',
  )
  const [elapsed, setElapsed] = useState(0)
  const [errorMsg, setErrorMsg] = useState<string | null>(null)
  const rec = useRef<MediaRecorder | null>(null)
  const stream = useRef<MediaStream | null>(null)
  const chunks = useRef<Blob[]>([])
  const started = useRef(0)
  const timer = useRef<number | null>(null)
  const resolver = useRef<((b: Blob | null) => void) | null>(null)

  const cleanup = () => {
    if (timer.current) window.clearInterval(timer.current)
    timer.current = null
    stream.current?.getTracks().forEach((t) => t.stop())
    stream.current = null
    rec.current = null
  }
  useEffect(() => () => cleanup(), [])

  const start = useCallback(async (): Promise<boolean> => {
    if (state === 'unsupported') return false
    setErrorMsg(null)
    setState('requesting')
    try {
      const s = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } })
      stream.current = s
      const mime = pickMime()
      const r = mime ? new MediaRecorder(s, { mimeType: mime }) : new MediaRecorder(s)
      chunks.current = []
      r.ondataavailable = (e) => e.data.size && chunks.current.push(e.data)
      r.onstop = () => {
        const blob = chunks.current.length ? new Blob(chunks.current, { type: r.mimeType || mime || 'audio/webm' }) : null
        chunks.current = []
        cleanup()
        resolver.current?.(blob)
        resolver.current = null
      }
      rec.current = r
      r.start(250)
      started.current = Date.now()
      setElapsed(0)
      timer.current = window.setInterval(() => {
        const sec = (Date.now() - started.current) / 1000
        setElapsed(sec)
        if (sec >= maxSeconds) void stop()
      }, 200)
      setState('recording')
      return true
    } catch (e) {
      cleanup()
      const name = (e as Error).name
      if (name === 'NotAllowedError' || name === 'SecurityError') setState('denied')
      else if (name === 'NotFoundError' || name === 'NotSupportedError') setState('unsupported')
      else {
        setState('error')
        setErrorMsg((e as Error).message)
      }
      return false
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [state, maxSeconds])

  const stop = useCallback((): Promise<Blob | null> => {
    return new Promise((resolve) => {
      const r = rec.current
      if (!r || r.state === 'inactive') {
        resolve(null)
        return
      }
      resolver.current = (b) => {
        setState('idle')
        resolve(b)
      }
      r.stop()
    })
  }, [])

  const cancel = useCallback(() => {
    resolver.current = () => setState('idle')
    const r = rec.current
    if (r && r.state !== 'inactive') r.stop()
    else {
      cleanup()
      setState('idle')
    }
    chunks.current = []
  }, [])

  return { state, setState, elapsed, errorMsg, start, stop, cancel, durationMs: () => Date.now() - started.current }
}
