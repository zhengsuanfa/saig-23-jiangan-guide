import { useEffect, useMemo, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { api, errorText } from '../api'
import type { Narration } from '../api'
import { fmt, player, usePlayer } from '../audio'
import SoundField from '../components/SoundField'
import { CitationChip, ErrorCard, Icon, LangToggle, Logo, Markers, buildingName, t, useLang } from '../components/ui'
import { Hero, useBuildings, useNarrationAudio, voiceSource } from '../components/shared'

const RATES = [0.75, 1, 1.25, 1.5]

export default function NarrationPage() {
  const { id = 'bagong' } = useParams()
  const { lang } = useLang()
  const en = lang === 'en'
  const nav = useNavigate()
  const { items } = useBuildings()
  const b = items.find((x) => x.id === id)
  const [script, setScript] = useState<Narration | null>(null)
  const [err, setErr] = useState<string | null>(null)
  const [showAll, setShowAll] = useState(false)
  const [motion, setMotion] = useState<boolean>(() => localStorage.getItem('jg.motion') !== 'off')
  const [saved, setSaved] = useState<boolean>(() => (JSON.parse(localStorage.getItem('jg.saved') || '[]') as string[]).includes(id))
  const narr = useNarrationAudio(id, lang)
  const p = usePlayer()
  const mine = p.owner === narr.owner

  const loadScript = () => {
    setErr(null)
    api
      .narration(id, lang)
      .then(setScript)
      .catch((e) => setErr(errorText(e, en)))
  }
  useEffect(loadScript, [id, lang])
  useEffect(() => {
    localStorage.setItem('jg.current', id)
    // switching building stops the previous narration (no overlap)
    return () => player.release(`narration:${id}:${lang}`)
  }, [id, lang])

  const segIndex = useMemo(() => {
    if (!mine || !narr.meta) return 0
    const ms = p.current * 1000
    let idx = 0
    narr.meta.segments.forEach((s, i) => {
      if (ms >= s.startMs - 50) idx = i
    })
    return idx
  }, [mine, narr.meta, p.current])

  const seg = script?.segments[segIndex]
  const prevGuide = script && segIndex > 0 && script.segments[segIndex - 1]?.kind === 'guide' ? script.segments[segIndex - 1] : null
  const factSeg = seg?.kind === 'fact' ? seg : script?.segments.find((s, i) => i > segIndex && s.kind === 'fact') || script?.segments.find((s) => s.kind === 'fact')
  const shownGuide = seg?.kind === 'guide' ? seg : prevGuide
  const cites = script ? script.citations.filter((c) => factSeg?.citationIds.includes(c.id)) : []
  const from = `/b/${id}${location.search}`
  const idx = items.findIndex((x) => x.id === id)
  const next = items.length ? items[(idx + 1) % items.length] : null

  const toggle = () => {
    if (mine && !narr.loading) player.toggle()
    else void narr.start(true)
  }
  const toggleSave = () => {
    const list = new Set(JSON.parse(localStorage.getItem('jg.saved') || '[]') as string[])
    if (list.has(id)) list.delete(id)
    else list.add(id)
    localStorage.setItem('jg.saved', JSON.stringify([...list]))
    setSaved(list.has(id))
  }
  const toggleMotion = () => {
    localStorage.setItem('jg.motion', motion ? 'off' : 'on')
    setMotion(!motion)
  }
  const pct = mine && p.duration ? (p.current / p.duration) * 100 : 0
  const bars = 56

  return (
    <div className="screen narration" data-testid="screen-narration">
      <Hero id={id} height={468}>
        <SoundField playing={mine && p.playing} progress={pct / 100} enabled={motion} />
        <header className="topbar three">
          <button className="iconbtn light" onClick={() => nav(`/${location.search}`)} aria-label={en ? 'Back to list' : '返回目录'} data-testid="back">
            <Icon.back size={26} />
          </button>
          <Logo />
          <LangToggle />
        </header>
        <div className="hero-copy low">
          <div className="np">
            <span className="num">{b ? `${String(b.seq).padStart(2, '0')} / ${items.length}` : ''}</span>
          </div>
          <h1 className="hero-title">{buildingName(b, lang)}</h1>
        </div>
      </Hero>
      <section className="sheet">
        <div className="sheet-head">
          <span className="label">
            <span className="wavemark" aria-hidden="true">
              <i /><i /><i /><i /><i />
            </span>
            {t('sync', lang)}
          </span>
          <div className="sheet-actions">
          <button className={`motionbtn ${motion ? 'on' : ''}`} onClick={toggleMotion} aria-pressed={motion}
            aria-label={en ? 'Sound-field animation while playing' : '播放时的声场动效'} data-testid="motion-toggle">
            {en ? (motion ? 'Motion on' : 'Motion off') : motion ? '动效 开' : '动效 关'}
          </button>
          <button className={`iconbtn ${saved ? 'saved' : ''}`} onClick={toggleSave} aria-pressed={saved} aria-label={en ? 'Bookmark this building' : '收藏这栋楼'} data-testid="bookmark">
            <Icon.bookmark size={24} />
          </button>
          </div>
        </div>
        {err && <ErrorCard en={en} message={err} onRetry={loadScript} />}
        {!script && !err && <p className="muted">{t('loading', lang)}</p>}
        {script?.generation && (
          <p className={`voice-src ${script.generation.source === 'model' ? '' : 'warn'}`} data-testid="script-source">
            {script.generation.source === 'model'
              ? en
                ? `Script written by the model (${script.generation.model}) from the reviewed facts · every sentence checked against its sources`
                : `大模型（${script.generation.model}）依据已核验事实写的讲稿 · 每句已核对出处`
              : en
                ? 'Prewritten script (reviewed statements in a fixed order): the model was not available'
                : '预写讲稿（审定陈述按固定顺序）：大模型未能生成'}
          </p>
        )}
        {script && (
          <div className="synctext" aria-live="polite" data-testid="sync-text">
            {shownGuide && <p className="guide">{shownGuide.text}</p>}
            {factSeg && (
              <p className="fact">
                {factSeg.text}
                <Markers ids={factSeg.citationIds} />
              </p>
            )}
            <div className="chips">
              {cites.slice(0, 2).map((c) => (
                <CitationChip key={c.id} c={c} from={from} />
              ))}
            </div>
          </div>
        )}
        <div className="scrub">
          <div className="wavebar" aria-hidden="true">
            {Array.from({ length: bars }, (_, i) => (
              <i key={i} className={i / bars * 100 <= pct ? 'done' : ''} style={{ height: 8 + ((i * 37) % 23) }} />
            ))}
          </div>
          <input
            type="range"
            min={0}
            max={Math.max(1, Math.floor(mine ? p.duration : 0))}
            step={1}
            value={Math.floor(mine ? p.current : 0)}
            onChange={(e) => player.seek(Number(e.target.value))}
            aria-label={en ? 'Playback position' : '播放进度'}
            disabled={!mine}
            data-testid="seek"
          />
          <div className="times">
            <span data-testid="time-current">{fmt(mine ? p.current : 0)}</span>
            <span data-testid="time-total">{mine ? fmt(p.duration) : '--:--'}</span>
          </div>
        </div>
        <div className="controls">
          <button
            className="chip"
            onClick={() => player.setRate(RATES[(RATES.indexOf(p.rate) + 1) % RATES.length])}
            aria-label={en ? `Playback speed ${p.rate}x` : `语速 ${p.rate} 倍`}
            data-testid="rate"
          >
            {p.rate.toFixed(p.rate % 1 ? 2 : 1).replace(/0$/, '')}×
          </button>
          <button className="iconbtn" onClick={() => player.skip(-15)} disabled={!mine} aria-label={en ? 'Back 15 seconds' : '后退 15 秒'} data-testid="rew">
            <Icon.rew />
          </button>
          <button className="bigplay" onClick={toggle} aria-label={mine && p.playing ? (en ? 'Pause' : '暂停') : en ? 'Play' : '播放'} data-testid="play">
            {narr.loading ? <span className="spinner" /> : mine && p.playing ? <Icon.pause size={34} /> : <Icon.play size={34} />}
          </button>
          <button className="iconbtn" onClick={() => player.skip(15)} disabled={!mine} aria-label={en ? 'Forward 15 seconds' : '快进 15 秒'} data-testid="fwd">
            <Icon.fwd />
          </button>
          <button className="chip icon" onClick={() => setShowAll((v) => !v)} aria-expanded={showAll} aria-label={en ? 'Full transcript' : '讲解全文'} data-testid="transcript-toggle">
            <Icon.list size={22} />
          </button>
        </div>
        {narr.loading && (
          <div className="inline-note" role="status">
            {t('genAudio', lang)}{' '}
            <button className="linkbtn" onClick={narr.cancel} data-testid="cancel-audio">
              {t('cancel', lang)}
            </button>
          </div>
        )}
        {narr.meta && !narr.loading && (
          <p className={`voice-src ${narr.meta.fallbackFrom ? 'warn' : ''}`} data-testid="audio-engine">
            {voiceSource(narr.meta, en)}
          </p>
        )}
        {narr.error && <ErrorCard en={en} message={narr.error} onRetry={() => narr.start(true)} />}
        {p.error && mine && <ErrorCard en={en} message={(en ? 'Audio could not play: ' : '音频无法播放：') + p.error} />}
        {showAll && script && (
          <ol className="transcript" data-testid="transcript">
            {script.segments.map((s, i) => (
              <li key={s.seq} className={`${s.kind} ${i === segIndex && mine ? 'cur' : ''}`}>
                <button
                  className="linkbtn plain"
                  onClick={() => narr.meta && player.seek((narr.meta.segments[i]?.startMs || 0) / 1000)}
                  disabled={!narr.meta}
                  aria-label={en ? 'Jump here' : '跳到此句'}
                >
                  {s.text}
                </button>
                <Markers ids={s.citationIds} />
              </li>
            ))}
          </ol>
        )}
        {next && (
          <p className="nextup">
            {en ? 'Next: ' : '下一栋：'}
            <Link to={`/b/${next.id}${location.search}`} data-testid="next-building">
              {buildingName(next, lang)}
            </Link>
          </p>
        )}
        <Link className="askbar" to={`/b/${id}/ask${location.search}`} data-testid="go-ask">
          <img src={b?.image || `/buildings/${id}.png`} alt="" />
          <span className="div" />
          <span className="askbar-label">{t('voiceQa', lang)}</span>
          <span className="micbtn">
            <Icon.mic size={26} />
          </span>
        </Link>
      </section>
    </div>
  )
}
