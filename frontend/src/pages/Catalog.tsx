import { useEffect, useMemo, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { api, errorText } from '../api'
import { fmt, player, usePlayer } from '../audio'
import { Bars, ErrorCard, Icon, LangToggle, Logo, buildingName, t, useLang } from '../components/ui'
import { Hero, useBuildings, useNarrationAudio } from '../components/shared'

export default function Catalog() {
  const { lang } = useLang()
  const en = lang === 'en'
  const { items, error, reload } = useBuildings()
  const nav = useNavigate()
  const [current, setCurrent] = useState<string>(() => localStorage.getItem('jg.current') || 'bagong')
  const [query, setQuery] = useState('')
  const [searchOpen, setSearchOpen] = useState(false)
  const [found, setFound] = useState<string[] | null>(null)
  const [outOfScope, setOutOfScope] = useState<string | null>(null)
  const [searchErr, setSearchErr] = useState<string | null>(null)
  const p = usePlayer()
  const narr = useNarrationAudio(current, lang)
  const cur = items.find((b) => b.id === current) || items[0]
  const isMine = p.owner === narr.owner

  useEffect(() => {
    localStorage.setItem('jg.current', current)
  }, [current])

  useEffect(() => {
    if (!query.trim()) {
      setFound(null)
      setOutOfScope(null)
      return
    }
    const h = setTimeout(() => {
      api
        .buildings(query.trim())
        .then((r) => {
          setFound(r.items.map((b) => b.id))
          setOutOfScope(r.outOfScope || null)
          setSearchErr(null)
        })
        .catch((e) => setSearchErr(errorText(e, en)))
    }, 250)
    return () => clearTimeout(h)
  }, [query, en])

  const shown = useMemo(() => (found ? items.filter((b) => found.includes(b.id)) : items), [items, found])

  const playRow = (id: string) => {
    if (id === current && isMine) {
      player.toggle()
      return
    }
    setCurrent(id)
  }
  // when the selected building changes via the row button, start its narration
  const [pendingPlay, setPendingPlay] = useState(false)
  useEffect(() => {
    if (pendingPlay) {
      setPendingPlay(false)
      void narr.start(true)
    }
  }, [pendingPlay, narr])

  const heroToggle = () => {
    if (isMine && !p.loading) player.toggle()
    else void narr.start(true)
  }

  return (
    <div className="screen catalog" data-testid="screen-catalog">
      {cur && (
        <Hero id={cur.id} height={325}>
          <header className="topbar">
            <Logo />
            <LangToggle />
          </header>
          <div className="hero-copy">
            <div className="np">
              <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true"><path d="M4 15v-3a8 8 0 0 1 16 0v3" /><rect x="3" y="14" width="4" height="6" rx="1.5" /><rect x="17" y="14" width="4" height="6" rx="1.5" /></svg>
              <span>{t('nowPlaying', lang)}</span>
              <span className="num">{String(cur.seq).padStart(2, '0')} / {items.length || 10}</span>
            </div>
            <h1 className="hero-title">{buildingName(cur, lang)}</h1>
            <div className="hero-wave">
              <Bars n={14} active={isMine && p.playing} className="light" />
              <span className="sep" />
              <span className="time" data-testid="hero-time">
                {isMine ? `${fmt(p.current)} / ${fmt(p.duration)}` : narr.loading ? t('loading', lang) : '00:00 / --:--'}
              </span>
            </div>
          </div>
          <button
            className="fab"
            onClick={heroToggle}
            aria-label={isMine && p.playing ? (en ? 'Pause narration' : '暂停讲解') : en ? 'Play narration' : '播放讲解'}
            data-testid="hero-play"
          >
            {narr.loading ? <span className="spinner" /> : isMine && p.playing ? <Icon.pause size={30} /> : <Icon.play size={30} />}
          </button>
        </Hero>
      )}
      <section className="sheet">
        <div className="sheet-head">
          <h2>
            {t('catalog', lang)} <small>{items.length || 10} {t('count', lang)}</small>
          </h2>
          <button className="round" onClick={() => setSearchOpen((v) => !v)} aria-label={en ? 'Search buildings' : '搜索建筑'} aria-expanded={searchOpen} data-testid="search-toggle">
            <Icon.search />
          </button>
        </div>
        {searchOpen && (
          <div className="searchbox">
            <input
              autoFocus
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder={t('search', lang)}
              aria-label={t('search', lang)}
              data-testid="search-input"
            />
            {query && (
              <button className="round sm" onClick={() => setQuery('')} aria-label={en ? 'Clear' : '清除'}>
                <Icon.x size={16} />
              </button>
            )}
          </div>
        )}
        {(narr.error || error || searchErr) && <ErrorCard en={en} message={narr.error || error || searchErr || ''} onRetry={error ? reload : narr.error ? () => narr.start(true) : undefined} />}
        {narr.loading && (
          <div className="inline-note" role="status">
            {t('genAudio', lang)}{' '}
            <button className="linkbtn" onClick={narr.cancel}>
              {t('cancel', lang)}
            </button>
          </div>
        )}
        {found && shown.length === 0 && (
          <p className="empty" data-testid="search-empty">
            {outOfScope
              ? en
                ? `“${outOfScope}” is not among the 10 buildings covered by this guide.`
                : `“${outOfScope}”不在本导览收录的 10 栋建筑中。`
              : en
                ? 'No building matches. Try a Chinese name, English alias or pinyin.'
                : '没有匹配的建筑，试试中文名、英文别名或拼音。'}
          </p>
        )}
        <ol className="blist" data-testid="building-list">
          {shown.map((b) => {
            const active = b.id === current
            const playing = active && isMine && p.playing
            return (
              <li key={b.id} className={active ? 'active' : ''}>
                <Link to={`/b/${b.id}${location.search}`} className="brow" data-testid={`building-${b.id}`} onClick={() => setCurrent(b.id)}>
                  <span className="bno">{String(b.seq).padStart(2, '0')}</span>
                  <img src={b.image} alt="" className="bthumb" loading="lazy" />
                  <span className="bname">
                    {buildingName(b, lang)}
                    {en && <small className="alias-note">search alias</small>}
                  </span>
                  {playing && <Bars n={6} className="rowbars" />}
                </Link>
                <button
                  className={`rowplay ${active && isMine ? 'on' : ''}`}
                  aria-label={(playing ? (en ? 'Pause ' : '暂停 ') : en ? 'Play ' : '播放 ') + buildingName(b, lang)}
                  onClick={() => {
                    if (active && isMine) player.toggle()
                    else {
                      playRow(b.id)
                      setPendingPlay(true)
                    }
                  }}
                  data-testid={`play-${b.id}`}
                >
                  {playing ? <Icon.pause size={20} /> : <Icon.play size={18} />}
                </button>
              </li>
            )
          })}
        </ol>
        <footer className="catfoot">
          <Link to="/sources/S-JA-LIST" className="footlink" data-testid="list-link">
            <Icon.book size={20} /> {t('list', lang)} <Icon.chevron size={14} />
          </Link>
          <span className="muted">{t('ai', lang)}</span>
        </footer>
        <p className="fineprint">
          {en
            ? 'English names are search aliases, not official translations. Building pictures are AI illustrations, not historical photos.'
            : '英文名称为检索别名，非官方译名；建筑图片为 AI 示意，非历史照片。'}{' '}
          <button className="linkbtn" onClick={() => nav('/sources')}>
            {en ? 'All sources' : '出处清单'}
          </button>
        </p>
      </section>
    </div>
  )
}
