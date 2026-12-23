import { useCallback, useEffect, useRef, useState } from 'react'
import { useLocation, useNavigate, useParams, useSearchParams } from 'react-router-dom'
import { api, ApiError, errorText } from '../api'
import type { Answer, Transcript } from '../api'
import { player, usePlayer } from '../audio'
import { Bars, CitationChip, ErrorCard, Icon, LangToggle, Logo, Markers, buildingName, t, useLang } from '../components/ui'
import { Hero, useBuildings, useNarrationAudio, voiceSource } from '../components/shared'
import { useRecorder } from '../components/recorder'
import { STATIC_DEMO, staticIndex, type StaticAnswerEntry } from '../staticDemo'

interface Turn {
  key: string
  question: string
  inputMode: 'text' | 'voice'
  voiceMs?: number
  transcriptId?: string
  buildingId?: string
  focus?: string
  answer?: Answer
  error?: string
  pending?: boolean
}
type Conv = { id: string; token: string }

// conversations are kept per demo session (judge demos never mix with ordinary visitors)
const scope = () => {
  const d = new URLSearchParams(location.search).get('demo') || sessionStorage.getItem('jg.demo')
  return d ? `.${d}` : ''
}
const loadConv = (): Conv | null => JSON.parse(localStorage.getItem('jg.conv' + scope()) || 'null')
const saveConv = (c: Conv | null) => (c ? localStorage.setItem('jg.conv' + scope(), JSON.stringify(c)) : localStorage.removeItem('jg.conv' + scope()))
const loadTurns = (): Turn[] => JSON.parse(sessionStorage.getItem('jg.turns' + scope()) || '[]')

export default function AskPage() {
  const { id = 'bagong' } = useParams()
  const [sp, setSp] = useSearchParams()
  const loc = useLocation()
  const nav = useNavigate()
  const { lang } = useLang()
  const en = lang === 'en'
  const { items } = useBuildings()
  const b = items.find((x) => x.id === id)
  const [turns, setTurns] = useState<Turn[]>(loadTurns)
  const [mode, setMode] = useState<'voice' | 'keyboard'>(() => (STATIC_DEMO ? 'keyboard' : (localStorage.getItem('jg.input') as 'voice' | 'keyboard') || 'voice'))
  // online static demo only: the preset questions whose frozen real answers can be replayed for this building
  const [presets, setPresets] = useState<StaticAnswerEntry[]>([])
  useEffect(() => {
    if (!STATIC_DEMO) return
    staticIndex()
      .then((ix) => setPresets(ix.answers.filter((a) => a.buildingId === id)))
      .catch(() => setPresets([]))
  }, [id])
  const [text, setText] = useState('')
  const [draft, setDraft] = useState<(Transcript & { ms: number }) | null>(null)
  const [asrBusy, setAsrBusy] = useState(false)
  const [asrErr, setAsrErr] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)
  const [answerVoice, setAnswerVoice] = useState<Record<string, { text: string; warn: boolean }>>({})
  const [consent, setConsent] = useState(false)
  const [history, setHistory] = useState<null | { question: string; answer: string; status: string }[]>(null)
  const [toggleMode, setToggleMode] = useState(false)
  const asrCtrl = useRef<AbortController | null>(null)
  const pressAt = useRef(0)
  // a tap that stops a recording fires pointerdown (stop) and then pointerup: the pointerup must not stop it a second time
  const stopPress = useRef(false)
  const ending = useRef(false)
  const rec = useRecorder()
  const p = usePlayer()
  const narr = useNarrationAudio(id, lang)
  const narrMine = p.owner === narr.owner
  const listRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    sessionStorage.setItem('jg.turns' + scope(), JSON.stringify(turns.filter((x) => !x.pending).slice(-40)))
  }, [turns])
  // after a reload / in a new tab: restore the conversation from the server (owner token required)
  useEffect(() => {
    const c = loadConv()
    if (turns.length || !c) return
    api
      .conversation(c.id, c.token)
      .then((v) =>
        setTurns(
          v.turns.map((x) => ({
            key: x.id,
            question: x.question,
            inputMode: (x.inputMode === 'voice' ? 'voice' : 'text') as 'voice' | 'text',
            answer: { ...x, turnId: x.id, conversationId: c.id, suggestions: x.suggestions || [], clarifyOptions: x.clarifyOptions || [] } as Answer,
          })),
        ),
      )
      .catch(() => saveConv(null))
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])
  useEffect(() => localStorage.setItem('jg.input', mode), [mode])
  useEffect(() => {
    localStorage.setItem('jg.current', id)
    return () => player.release(`narration:${id}:${lang}`)
  }, [id, lang])
  useEffect(() => {
    if (rec.state === 'denied' || rec.state === 'unsupported') {
      setMode('keyboard')
      setNotice(
        rec.state === 'denied'
          ? en
            ? 'Microphone permission was denied, so keyboard input is on. You can re-enable the microphone in your browser settings.'
            : '麦克风权限被拒绝，已切换为键盘输入。可在浏览器设置中重新允许麦克风。'
          : en
            ? 'This browser has no usable microphone/recorder, so keyboard input is on.'
            : '当前浏览器没有可用的麦克风或录音能力，已切换为键盘输入。',
      )
    }
  }, [rec.state, en])
  // restore scroll position when returning from a source page (#turn-...)
  useEffect(() => {
    if (loc.hash) {
      const el = document.getElementById(loc.hash.slice(1))
      if (el) el.scrollIntoView({ block: 'center' })
    } else listRef.current?.lastElementChild?.scrollIntoView({ block: 'end' })
  }, [loc.hash, turns.length])

  const ask = useCallback(
    async (question: string, opts: { inputMode?: 'text' | 'voice'; transcriptId?: string; voiceMs?: number; focusBuildingId?: string; retryKey?: string } = {}) => {
      const q = question.trim()
      if (!q) return
      const key = opts.retryKey || crypto.randomUUID()
      const turn: Turn = { key, question: q, inputMode: opts.inputMode || 'text', voiceMs: opts.voiceMs, transcriptId: opts.transcriptId, focus: opts.focusBuildingId, pending: true }
      setTurns((ts) => (opts.retryKey ? ts.map((x) => (x.key === key ? turn : x)) : [...ts, turn]))
      const body = { question: q, lang, building_id: id, focus_building_id: opts.focusBuildingId, input_mode: turn.inputMode, transcript_id: opts.transcriptId }
      let conv = loadConv()
      try {
        let ans: Answer
        try {
          ans = await api.ask(body, conv)
        } catch (e) {
          if (conv && e instanceof ApiError && (e.status === 403 || e.status === 404 || e.status === 401)) {
            saveConv(null)
            conv = null
            ans = await api.ask(body, null)
          } else throw e
        }
        if (ans.conversationToken) saveConv({ id: ans.conversationId, token: ans.conversationToken })
        setTurns((ts) => ts.map((x) => (x.key === key ? { ...x, pending: false, answer: ans, buildingId: ans.building?.id } : x)))
        if (ans.building && ans.building.id !== id) nav(`/b/${ans.building.id}/ask${location.search}`, { replace: true })
      } catch (e) {
        setTurns((ts) => ts.map((x) => (x.key === key ? { ...x, pending: false, error: errorText(e, en) } : x)))
      }
    },
    [id, lang, en, nav],
  )

  // ?q= deep link from the judge page (one-shot)
  const asked = useRef(false)
  useEffect(() => {
    const q = sp.get('q')
    if (q && !asked.current) {
      asked.current = true
      sp.delete('q')
      setSp(sp, { replace: true })
      void ask(q)
    }
  }, [sp, setSp, ask])

  const playAnswer = async (a: Answer) => {
    const owner = `answer:${a.turnId}`
    if (p.owner === owner) {
      player.toggle()
      return
    }
    const conv = loadConv()
    try {
      player.setLoading(owner, true)
      const m = await api.synthesize({ kind: 'answer', turn_id: a.turnId, lang: a.language }, conv?.token)
      setAnswerVoice((v) => ({ ...v, [a.turnId]: { text: voiceSource(m, en), warn: !!m.fallbackFrom } }))
      const blob = await api.audioBlob(m.url)
      await player.load(owner, blob, true)
    } catch (e) {
      player.setLoading(owner, false)
      setNotice(errorText(e, en))
    }
  }

  // ---------------- voice: hold to talk (or tap to start / tap to stop) ----------------
  const beginRecord = async () => {
    if (!consent && !localStorage.getItem('jg.micConsent')) {
      setConsent(true)
      return
    }
    player.pause()
    setAsrErr(null)
    setDraft(null)
    pressAt.current = Date.now()
    await rec.start()
  }
  const endRecord = async () => {
    if (rec.state !== 'recording' || ending.current) return
    ending.current = true
    let ms = 0
    let blob: Blob | null = null
    try {
      ms = rec.durationMs()
      blob = await rec.stop()
    } finally {
      ending.current = false
    }
    setToggleMode(false)
    if (!blob || ms < 400) {
      setAsrErr(en ? 'Recording too short — hold the button while speaking.' : '录音太短，请按住按钮说话。')
      return
    }
    const c = new AbortController()
    asrCtrl.current = c
    setAsrBusy(true)
    try {
      const tr = await api.transcribe(blob, 'auto', c.signal)
      if (tr.empty) setAsrErr(en ? 'No speech recognised. Try again or use the keyboard.' : '没有识别到语音，请重试或改用键盘。')
      else setDraft({ ...tr, ms })
    } catch (e) {
      if (!(e instanceof ApiError && e.code === 'CANCELED')) setAsrErr(errorText(e, en))
    } finally {
      setAsrBusy(false)
    }
  }
  const onPointerDown = (e: React.PointerEvent) => {
    e.preventDefault()
    if (rec.state === 'recording') {
      stopPress.current = true
      void endRecord()
      return
    }
    stopPress.current = false
    void beginRecord()
  }
  const onPointerUp = () => {
    if (stopPress.current) {
      stopPress.current = false
      return
    }
    if (rec.state !== 'recording') return
    if (Date.now() - pressAt.current < 350) setToggleMode(true) // quick tap: keep recording until next tap
    else void endRecord()
  }
  const onKey = (e: React.KeyboardEvent) => {
    if (e.key === ' ' || e.key === 'Enter') {
      e.preventDefault()
      if (rec.state === 'recording') void endRecord()
      else {
        setToggleMode(true)
        void beginRecord()
      }
    }
  }

  const openHistory = async () => {
    const c = loadConv()
    if (!c) {
      setHistory([])
      return
    }
    try {
      const v = await api.conversation(c.id, c.token)
      setHistory(v.turns.map((x) => ({ question: x.question, answer: x.answer, status: x.status })))
    } catch (e) {
      setNotice(errorText(e, en))
    }
  }
  const clearHistory = async () => {
    const c = loadConv()
    if (c) {
      try {
        await api.deleteConversation(c.id, c.token)
      } catch {
        /* already gone */
      }
    }
    saveConv(null)
    setTurns([])
    setHistory(null)
  }

  const last = [...turns].reverse().find((x) => x.answer)?.answer
  const suggestions = (last && last.status !== 'unknown' && last.suggestions?.length ? last.suggestions : []).slice(0, 2)
  const from = (turnKey: string) => `/b/${id}/ask${location.search}#turn-${turnKey}`

  return (
    <div className="screen ask" data-testid="screen-ask">
      <Hero id={id} height={315}>
        <header className="topbar">
          <Logo />
          <LangToggle />
        </header>
        <div className="subbar">
          <button className="iconbtn light" onClick={() => nav(`/b/${id}${location.search}`)} aria-label={en ? 'Back to narration' : '返回讲解'} data-testid="back">
            <Icon.back size={26} />
          </button>
          <span className="subtitle">{t('voiceQa', lang)}</span>
          <span style={{ width: 40 }} />
        </div>
        <div className="hero-copy low">
          <h1 className="hero-title with-play">
            {buildingName(b, lang)}
            <button
              className="miniplay"
              onClick={() => (narrMine && !narr.loading ? player.toggle() : narr.start(true))}
              aria-label={narrMine && p.playing ? (en ? 'Pause narration' : '暂停讲解') : en ? 'Play narration' : '播放讲解'}
              data-testid="hero-play"
            >
              {narr.loading ? <span className="spinner sm" /> : narrMine && p.playing ? <Icon.pause size={20} /> : <Icon.play size={20} />}
            </button>
          </h1>
        </div>
      </Hero>
      <section className="sheet chat">
        {notice && (
          <div className="notice" role="status" data-testid="notice">
            {notice}
            <button className="linkbtn" onClick={() => setNotice(null)} aria-label={en ? 'Dismiss' : '关闭'}>
              <Icon.x size={14} />
            </button>
          </div>
        )}
        {turns.length === 0 && (
          <div className="chat-empty">
            <p>{en ? `Ask anything about ${buildingName(b, lang)} — every fact comes with a source.` : `关于${buildingName(b, lang)}，想问什么都可以——每条史实都附出处。`}</p>
          </div>
        )}
        <div className="turns" ref={listRef} data-testid="turns">
          {turns.map((tu) => (
            <div key={tu.key} id={`turn-${tu.key}`} className="turn">
              <div className="ububble-row">
                <div className="ububble" data-testid="user-bubble">
                  {tu.inputMode === 'voice' && (
                    <span className="vmeta">
                      <Bars n={5} active={false} />
                      <span>0:{String(Math.max(1, Math.round((tu.voiceMs || 1000) / 1000))).padStart(2, '0')}</span>
                    </span>
                  )}
                  <span className="qtext">{tu.question}</span>
                </div>
                <span className="avatar user" aria-hidden="true">
                  <Icon.user size={22} />
                </span>
              </div>
              {tu.pending && (
                <div className="arow">
                  <span className="avatar bot" aria-hidden="true"><Logo compact /></span>
                  <div className="acard loading" role="status">{en ? 'Looking up sources…' : '正在查找出处…'}</div>
                </div>
              )}
              {tu.error && (
                <div className="arow">
                  <span className="avatar bot" aria-hidden="true"><Logo compact /></span>
                  <ErrorCard en={en} message={tu.error} onRetry={() => ask(tu.question, { inputMode: tu.inputMode, transcriptId: tu.transcriptId, voiceMs: tu.voiceMs, focusBuildingId: tu.focus, retryKey: tu.key })} />
                </div>
              )}
              {tu.answer && <AnswerCard a={tu.answer} question={tu.question} en={en} from={from(tu.key)} onPlay={() => playAnswer(tu.answer!)} voice={answerVoice[tu.answer.turnId]} playing={p.owner === `answer:${tu.answer.turnId}` && p.playing} loading={p.owner === `answer:${tu.answer.turnId}` && p.loading} onAsk={(q, focus) => ask(q, { focusBuildingId: focus })} />}
            </div>
          ))}
        </div>
        {STATIC_DEMO && presets.length > 0 && !draft && (
          <div className="static-presets" data-testid="static-presets">
            <p>{en ? 'Online demo: tap a preset question to replay its frozen real answer (benchmark run). Free questions need the local backend.' : '演示版：点预置问题，回放它的真实冻结回答（基准实测）；自由提问需本地运行。'}</p>
            {presets.map((s) => (
              <button key={s.caseId} className="suggchip" onClick={() => ask(s.question)} data-testid="static-preset">
                <Icon.chat size={18} /> {s.question}
              </button>
            ))}
          </div>
        )}
        {suggestions.length > 0 && !draft && (
          <div className="sugg" data-testid="suggestions">
            {suggestions.map((s) => (
              <button key={s} className="suggchip" onClick={() => ask(s)}>
                <Icon.chat size={18} /> {s}
              </button>
            ))}
          </div>
        )}
        {draft && (
          <div className="draft" data-testid="asr-draft">
            <label htmlFor="draft">
              {en ? 'Recognised text (edit before sending)' : '识别结果（可修改后发送）'}
              <small>
                {' '}· {draft.engine} {draft.model} · {(draft.durationMs / 1000).toFixed(1)}s · {draft.latencyMs}ms ·{' '}
                {en ? 'raw audio deleted after recognition' : '原始录音识别后已删除'}
              </small>
            </label>
            <textarea id="draft" value={draft.text} onChange={(e) => setDraft({ ...draft, text: e.target.value })} rows={2} data-testid="draft-text" />
            <div className="row">
              <button className="btn primary" onClick={() => { const d = draft; setDraft(null); void ask(d.text, { inputMode: 'voice', transcriptId: d.transcriptId, voiceMs: d.ms }) }} data-testid="draft-send">
                {t('send', lang)}
              </button>
              <button className="btn ghost" onClick={() => { setDraft(null); void beginRecord() }}>{en ? 'Re-record' : '重录'}</button>
              <button className="btn ghost" onClick={() => setDraft(null)}>{t('cancel', lang)}</button>
            </div>
          </div>
        )}
        {asrBusy && (
          <div className="inline-note" role="status" data-testid="asr-busy">
            {en ? 'Recognising speech on this machine (Whisper)…' : '正在用本机 Whisper 识别语音…'}{' '}
            <button className="linkbtn" onClick={() => asrCtrl.current?.abort()}>{t('cancel', lang)}</button>
          </div>
        )}
        {asrErr && <div className="notice warn" role="alert" data-testid="asr-error">{asrErr}</div>}
        {rec.state === 'error' && <div className="notice warn" role="alert">{rec.errorMsg}</div>}
        {consent && (
          <div className="consent" role="dialog" aria-modal="false" aria-labelledby="consent-title" data-testid="mic-consent">
            <b id="consent-title">{en ? 'Voice input' : '语音输入说明'}</b>
            <p>
              {en
                ? 'Hold the button and speak (or tap once to start and again to stop). The recording is sent once to this guide’s own server for speech recognition (local Whisper model, no paid service) and deleted right after; only the text is kept. You can edit the text before sending.'
                : '按住按钮说话（或点一下开始、再点一下结束）。录音只发送到本导览自己的服务器做语音识别（本机 Whisper 模型，不调用付费服务），识别后立即删除，仅保留文字；发送前可修改识别结果。'}
            </p>
            <div className="row">
              <button className="btn primary" onClick={() => { localStorage.setItem('jg.micConsent', '1'); setConsent(false); setToggleMode(true); void beginRecord() }} data-testid="consent-ok">
                {en ? 'Allow microphone' : '允许麦克风并开始'}
              </button>
              <button className="btn ghost" onClick={() => { setConsent(false); setMode('keyboard') }} data-testid="consent-keyboard">
                {en ? 'Use keyboard' : '改用键盘'}
              </button>
            </div>
          </div>
        )}
        {history && (
          <div className="historyp" role="dialog" aria-label={en ? 'Conversation history' : '对话记录'} data-testid="history">
            <div className="row between">
              <b>{en ? 'Conversation history (server)' : '对话记录（服务器）'}</b>
              <button className="iconbtn" onClick={() => setHistory(null)} aria-label={en ? 'Close' : '关闭'}><Icon.x size={18} /></button>
            </div>
            {history.length === 0 ? <p className="muted">{en ? 'No conversation yet.' : '还没有对话。'}</p> : (
              <ol>{history.map((h, i) => <li key={i}><b>{h.question}</b><span className={`st ${h.status}`}>{h.status}</span><p>{h.answer}</p></li>)}</ol>
            )}
            <button className="btn ghost" onClick={clearHistory} data-testid="clear-history">{en ? 'Clear conversation' : '清除对话'}</button>
          </div>
        )}
        <div className="inputbar">
          <button className="round big" onClick={() => (STATIC_DEMO ? setNotice(en ? 'Not available in the online demo: recording and speech recognition need the local backend (see README).' : '演示版不可用：录音和语音识别需本地运行（见 README）。') : setMode(mode === 'voice' ? 'keyboard' : 'voice'))} aria-label={mode === 'voice' ? (en ? 'Switch to keyboard' : '切换到键盘输入') : en ? 'Switch to voice' : '切换到语音输入'} data-testid="mode-toggle">
            {mode === 'voice' ? <Icon.keyboard size={26} /> : <Icon.mic size={26} />}
          </button>
          {mode === 'voice' ? (
            <button
              className={`talk ${rec.state === 'recording' ? 'rec' : ''}`}
              onPointerDown={onPointerDown}
              onPointerUp={onPointerUp}
              onPointerCancel={() => rec.state === 'recording' && !toggleMode && rec.cancel()}
              onKeyDown={onKey}
              onContextMenu={(e) => e.preventDefault()}
              disabled={asrBusy}
              aria-label={rec.state === 'recording' ? (en ? `Recording ${Math.floor(rec.elapsed)} seconds, press to stop` : `正在录音 ${Math.floor(rec.elapsed)} 秒，按下结束`) : t('hold', lang)}
              data-testid="talk"
            >
              <Bars n={4} active={rec.state === 'recording'} className="light" />
              <Icon.mic size={26} />
              <span>
                {rec.state === 'recording'
                  ? `${toggleMode ? (en ? 'Tap to stop' : '点击结束') : t('release', lang)} · ${Math.floor(rec.elapsed)}s`
                  : rec.state === 'requesting'
                    ? en ? 'Waiting for permission…' : '等待授权…'
                    : t('hold', lang)}
              </span>
              <Bars n={4} active={rec.state === 'recording'} className="light" />
            </button>
          ) : (
            <form className="kbd" onSubmit={(e) => { e.preventDefault(); const q = text; setText(''); void ask(q) }}>
              <input value={text} onChange={(e) => setText(e.target.value)} placeholder={en ? 'Type a question in Chinese or English' : '输入问题（中文或英文）'} aria-label={en ? 'Question' : '问题'} maxLength={500} data-testid="question-input" />
              <button className="btn primary" type="submit" disabled={!text.trim()} data-testid="send">{t('send', lang)}</button>
            </form>
          )}
          <button className="round big" onClick={openHistory} aria-label={en ? 'Conversation history' : '对话记录'} data-testid="history-btn">
            <Icon.history size={26} />
          </button>
        </div>
        {rec.state === 'recording' && (
          <button className="linkbtn center" onClick={() => { rec.cancel(); setToggleMode(false) }} data-testid="rec-cancel">{en ? 'Cancel recording' : '取消录音'}</button>
        )}
      </section>
    </div>
  )
}

function AnswerCard({ a, question, en, from, onPlay, voice, playing, loading, onAsk }: { a: Answer; question: string; en: boolean; from: string; onPlay: () => void; voice?: { text: string; warn: boolean }; playing: boolean; loading: boolean; onAsk: (q: string, focus?: string) => void }) {
  const playBtn = (
    <button className="miniplay" onClick={onPlay} aria-label={playing ? (en ? 'Pause answer audio' : '暂停朗读') : en ? 'Read the answer aloud' : '朗读回答'} data-testid="answer-play">
      {loading ? <span className="spinner sm" /> : playing ? <Icon.pause size={18} /> : <Icon.play size={18} />}
    </button>
  )
  const voiceLine = voice ? (
    <p className={`voice-src ${voice.warn ? 'warn' : ''}`} data-testid="answer-voice">
      {voice.text}
    </p>
  ) : null
  const factClaims = a.claims
  if (a.status === 'unknown') {
    const [head, ...rest] = factClaims
    return (
      <div className="arow" data-testid="answer" data-status={a.status}>
        <span className="avatar bot" aria-hidden="true"><Logo compact /></span>
        <div className="acard unknown">
          <div className="unk-head">
            <h3>{head?.text.replace(/[。.]$/, '') || (en ? 'No reliable information' : '暂无确切资料')}</h3>
            {playBtn}
          </div>
          {voiceLine}
          <div className="unk-body">
            {rest.map((c) => (
              <p key={c.id} className={c.kind}>{c.text}<Markers ids={c.citationIds} /></p>
            ))}
          </div>
          <PathNote a={a} en={en} />
          {a.citations.length > 0 && (
            <div className="chips">{a.citations.map((c) => <CitationChip key={c.id} c={c} from={from} compact />)}</div>
          )}
          <figure className="unk-art">
            <img src="/art/no-record.png" alt={en ? 'AI illustration: an open book, a magnifier and bricks' : 'AI 示意插图：书本、放大镜与砖块'} />
            <figcaption>{en ? 'AI illustration' : 'AI 示意'}</figcaption>
          </figure>
          {a.suggestions.length > 0 && (
            <div className="youcan">
              <div className="youcan-h"><Icon.chat size={18} /> {en ? 'You can ask' : '你可以问'}</div>
              {a.suggestions.map((s) => (
                <button key={s} className="youcan-q" onClick={() => onAsk(s)} data-testid="youcan">
                  <span>{s}</span> <Icon.chevron size={18} />
                </button>
              ))}
            </div>
          )}
        </div>
      </div>
    )
  }
  return (
    <div className="arow" data-testid="answer" data-status={a.status}>
      <span className="avatar bot" aria-hidden="true"><Logo compact /></span>
      <div className="acard">
        {a.contextReset && a.building && (
          <p className="ctxnote" data-testid="context-reset">
            {en ? `Switched to ${a.building.search_alias_en}; earlier follow-up context was cleared.` : `已切换到${a.building.name_zh}，上一栋楼的追问上下文已清空。`}
          </p>
        )}
        <p className="atext" lang={a.language === 'zh' ? 'zh-CN' : 'en'}>
          {factClaims.map((c) => (
            <span key={c.id} className={c.kind}>
              {c.text}
              {c.citationIds.length > 0 && <span className="mk">{c.citationIds.map((i) => `[${i}]`).join('')}</span>}
              {a.language === 'en' ? ' ' : ''}
            </span>
          ))}
        </p>
        <PathNote a={a} en={en} />
        {a.status === 'clarify' && (
          <div className="clarify" data-testid="clarify">
            <ClarifyButtons a={a} question={question} onAsk={onAsk} />
          </div>
        )}
        {(a.citations.length > 0 || a.status === 'direct') && <div className="adiv" />}
        <div className="afoot">
          <div className="chips">{a.citations.map((c) => <CitationChip key={c.id} c={c} from={from} compact />)}</div>
          {a.status !== 'clarify' && playBtn}
        </div>
        {voiceLine}
      </div>
    </div>
  )
}

function PathNote({ a, en }: { a: Answer; en: boolean }) {
  const g = a.generation
  // online static copy: the card is a frozen answer from an older run, not produced now; say which commit it came from
  const [frozenFrom, setFrozenFrom] = useState<string | null>(null)
  useEffect(() => {
    if (!STATIC_DEMO) return
    staticIndex()
      .then((ix) => setFrozenFrom(/提交 (\w+)/.exec(ix.answersFrom)?.[1] || ix.git))
      .catch(() => setFrozenFrom(null))
  }, [])
  if (STATIC_DEMO) {
    return (
      <p className="pathnote frozen" data-testid="answer-path" data-path="frozen">
        {en ? `Frozen replay of an earlier real run (older version ${frozenFrom || '…'}) · not generated now` : `冻结回放（旧版 ${frozenFrom || '…'} 的真实回答）· 非现场生成`}
      </p>
    )
  }
  if (!g) return null
  const text: Record<string, [string, string]> = {
    saig: a.status === 'unknown'
      ? [`大模型${g.model ? `（${g.model}）` : ''}读题后判定资料不足 · 说明句已核对不含新史实`, `The model${g.model ? ` (${g.model})` : ''} found no reliable record · its note was checked to add no new facts`]
      : a.status === 'clarify'
        ? [`大模型${g.model ? `（${g.model}）` : ''}读题后请你确认是哪一栋`, `The model${g.model ? ` (${g.model})` : ''} asks which building you mean`]
        : [`大模型${g.model ? `（${g.model}）` : ''}理解问题并写出回答 · 每句已核对出处`, `Read and answered by the model${g.model ? ` (${g.model})` : ''} · every sentence checked against its sources`],
    saig_nlu_template: ['SAIG 理解问题 · 措辞为审定原句', 'Question read by SAIG · reviewed wording'],
    rule_fallback: ['模型暂不可用 · 已用规则检索回答', 'Model unavailable · answered by rule retrieval'],
    rule: ['规则检索 · 审定原句', 'Rule retrieval · reviewed wording'],
  }
  const t = text[g.path]
  if (!t) return null
  return <p className={`pathnote ${g.path}`} data-testid="answer-path" data-path={g.path}>{en ? t[1] : t[0]}</p>
}

function ClarifyButtons({ a, question, onAsk }: { a: Answer; question: string; onAsk: (q: string, focus?: string) => void }) {
  const q = question
  return (
    <>
      {a.clarifyOptions.map((o) => (
        <button key={o.building_id} className="suggchip" onClick={() => onAsk(q || o.name, o.building_id)} data-testid={`clarify-${o.building_id}`}>
          {o.name}
        </button>
      ))}
    </>
  )
}
