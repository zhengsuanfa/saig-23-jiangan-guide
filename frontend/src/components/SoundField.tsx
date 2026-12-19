import { useEffect, useRef, useState } from 'react'

/* A quiet “sound field” over the narration hero: warm dust particles that drift outward in rings while the narration
 * plays. It is decoration only (aria-hidden, pointer-events: none, never focusable) and is driven by the play state and
 * progress, not by tapping the audio, so playback and recording are untouched.
 *
 * Power and fallbacks:
 *  - three.js is loaded with a dynamic import, only when this component mounts on the narration page;
 *  - frames are drawn only while the narration plays, the tab is visible and the visitor has motion on; otherwise
 *    the loop stops (no idle GPU work), capped at ~30 fps and a device-pixel-ratio of 1.5;
 *  - prefers-reduced-motion, no WebGL, a failed import or a lost context all give the static SVG instead;
 *  - unmount cancels the loop and disposes geometry, material and renderer (context released). */

type Mode = 'loading' | 'webgl' | 'static'
type Reason = 'reduced-motion' | 'no-webgl' | 'load-failed' | 'context-lost' | 'motion-off' | null

const COUNT = 640

function webglAvailable(): boolean {
  try {
    const c = document.createElement('canvas')
    return !!(c.getContext('webgl2') || c.getContext('webgl'))
  } catch {
    return false
  }
}

export default function SoundField({ playing, progress, enabled }: { playing: boolean; progress: number; enabled: boolean }) {
  const host = useRef<HTMLDivElement>(null)
  const [mode, setMode] = useState<Mode>('loading')
  const [reason, setReason] = useState<Reason>(null)
  const [running, setRunning] = useState(false)
  const live = useRef({ playing, progress, enabled })
  live.current = { playing, progress, enabled }
  const kick = useRef<() => void>(() => {})

  useEffect(() => {
    const reduced = window.matchMedia?.('(prefers-reduced-motion: reduce)')
    if (reduced?.matches) {
      setMode('static')
      setReason('reduced-motion')
      return
    }
    if (!webglAvailable()) {
      setMode('static')
      setReason('no-webgl')
      return
    }
    let disposed = false
    let cleanup = () => {}
    import('./three-lite')
      .then((THREE) => {
        if (disposed || !host.current) return
        const el = host.current
        let renderer: import('./three-lite').WebGLRenderer
        try {
          renderer = new THREE.WebGLRenderer({ antialias: false, alpha: true, powerPreference: 'low-power' })
        } catch {
          setMode('static')
          setReason('no-webgl')
          return
        }
        renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.5))
        renderer.setClearColor(0x000000, 0)
        const canvas = renderer.domElement
        canvas.setAttribute('aria-hidden', 'true')
        canvas.tabIndex = -1
        canvas.className = 'soundfield-canvas'
        el.appendChild(canvas)

        const scene = new THREE.Scene()
        const camera = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 10)
        camera.position.z = 2
        const seeds = new Float32Array(COUNT * 3)
        const pos = new Float32Array(COUNT * 3)
        for (let i = 0; i < COUNT; i++) {
          seeds[i * 3] = Math.random()                 // ring phase
          seeds[i * 3 + 1] = Math.random() * Math.PI * 2 // angle
          seeds[i * 3 + 2] = 0.4 + Math.random() * 0.6   // size / brightness
        }
        const geo = new THREE.BufferGeometry()
        geo.setAttribute('position', new THREE.BufferAttribute(pos, 3))
        geo.setAttribute('seed', new THREE.BufferAttribute(seeds, 3))
        const mat = new THREE.ShaderMaterial({
          transparent: true,
          depthWrite: false,
          blending: THREE.AdditiveBlending,
          uniforms: {
            uTime: { value: 0 },
            uEnergy: { value: 0 },
            uProgress: { value: 0 },
            uAspect: { value: 1 },
            uScale: { value: 1 },
            uColorA: { value: new THREE.Color('#ffe8cf') },
            uColorB: { value: new THREE.Color('#e07a52') },
          },
          vertexShader: `
            attribute vec3 seed;
            uniform float uTime, uEnergy, uProgress, uAspect, uScale;
            varying float vAlpha;
            varying float vMix;
            void main() {
              float t = fract(seed.x + uTime * 0.06);              // each grain drifts outward, then starts again
              float r = 0.08 + t * 0.95;
              float wob = sin(seed.y * 5.0 + uTime * 0.9) * 0.025 * uEnergy;
              vec2 p = vec2(cos(seed.y), sin(seed.y) * 0.55) * (r + wob);
              p.x /= uAspect;
              p += vec2(-0.05, -0.62);                             // centred low in the hero, behind the title area
              gl_Position = vec4(p, 0.0, 1.0);
              float ring = 0.45 + 0.55 * pow(0.5 + 0.5 * sin(t * 14.0 - uTime * 2.4), 2.0);
              vAlpha = uEnergy * (1.0 - t) * ring * seed.z;
              vMix = clamp(t + uProgress * 0.4, 0.0, 1.0);
              gl_PointSize = (3.0 + seed.z * 5.0) * uScale;
            }`,
          fragmentShader: `
            uniform vec3 uColorA, uColorB;
            varying float vAlpha;
            varying float vMix;
            void main() {
              vec2 c = gl_PointCoord - 0.5;
              float d = dot(c, c);
              if (d > 0.25) discard;
              float soft = smoothstep(0.25, 0.0, d);
              gl_FragColor = vec4(mix(uColorA, uColorB, vMix), min(1.0, vAlpha * soft * 1.35));
            }`,
        })
        const points = new THREE.Points(geo, mat)
        scene.add(points)

        const size = () => {
          const w = el.clientWidth || 1
          const h = el.clientHeight || 1
          renderer.setSize(w, h, false)
          mat.uniforms.uAspect.value = w / h
          mat.uniforms.uScale.value = Math.min(window.devicePixelRatio || 1, 1.5)
        }
        size()
        const ro = new ResizeObserver(size)
        ro.observe(el)

        let raf = 0
        let last = 0
        let energy = 0
        const t0 = performance.now()
        const shouldRun = () => live.current.playing && live.current.enabled && document.visibilityState === 'visible'
        const frame = (now: number) => {
          raf = 0
          const want = shouldRun()
          energy += ((want ? 1 : 0) - energy) * 0.08
          if (now - last >= 33) {                       // ~30 fps is plenty for drifting dust
            last = now
            mat.uniforms.uTime.value = (now - t0) / 1000
            mat.uniforms.uEnergy.value = energy
            mat.uniforms.uProgress.value = live.current.progress
            renderer.render(scene, camera)
          }
          if (want || energy > 0.02) {
            raf = requestAnimationFrame(frame)
          } else {
            energy = 0
            mat.uniforms.uEnergy.value = 0
            renderer.render(scene, camera)              // leave a clean, empty frame
            setRunning(false)
          }
        }
        const start = () => {
          if (disposed) return
          setRunning(shouldRun())
          if (!raf) raf = requestAnimationFrame(frame)
        }
        kick.current = start
        const onVis = () => start()
        document.addEventListener('visibilitychange', onVis)
        const onLost = (e: Event) => {
          e.preventDefault()
          if (raf) cancelAnimationFrame(raf)
          raf = 0
          setMode('static')
          setReason('context-lost')
        }
        canvas.addEventListener('webglcontextlost', onLost)
        setMode('webgl')
        start()

        cleanup = () => {
          if (raf) cancelAnimationFrame(raf)
          raf = 0
          kick.current = () => {}
          document.removeEventListener('visibilitychange', onVis)
          canvas.removeEventListener('webglcontextlost', onLost)
          ro.disconnect()
          scene.remove(points)
          geo.dispose()
          mat.dispose()
          renderer.dispose()
          renderer.forceContextLoss()
          canvas.remove()
        }
      })
      .catch(() => {
        if (!disposed) {
          setMode('static')
          setReason('load-failed')
        }
      })
    return () => {
      disposed = true
      cleanup()
    }
  }, [])

  // play / pause / motion toggle: wake the loop; it stops by itself when it should not run
  useEffect(() => {
    kick.current()
  }, [playing, enabled])

  const shownReason: Reason = mode === 'webgl' && !enabled ? 'motion-off' : reason
  return (
    <div
      ref={host}
      className={`soundfield ${mode}`}
      aria-hidden="true"
      data-testid="sound-field"
      data-mode={mode}
      data-reason={shownReason || ''}
      data-running={mode === 'webgl' && running && playing && enabled ? 'true' : 'false'}
    >
      {mode === 'static' && (
        <svg className="soundfield-static" viewBox="0 0 200 80" preserveAspectRatio="xMidYMax meet" aria-hidden="true" focusable="false">
          {[18, 34, 50, 66].map((r, i) => (
            <ellipse key={r} cx="100" cy="78" rx={r * 1.5} ry={r * 0.55} fill="none" stroke="#f4d9bf" strokeOpacity={0.5 - i * 0.1} strokeWidth="1.2" />
          ))}
        </svg>
      )}
    </div>
  )
}
