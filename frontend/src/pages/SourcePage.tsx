import { useEffect, useMemo, useState } from 'react'
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom'
import { api, errorText } from '../api'
import { ErrorCard, Icon, LangToggle, Logo, t, useLang } from '../components/ui'

interface SrcFact {
  id: string
  building_id: string
  attribute: string
  value: string
  label_zh: string
  label_en: string
  statement_zh: string
  statement_en: string
}
interface SrcEvidence {
  id: string
  locator: string
  excerpt: string
  verified_at: string | null
  verify_ok: number | null
  excerpt_sha256: string
  facts: SrcFact[]
}
interface Source {
  id: string
  title: string
  title_en: string
  org: string
  platform: string
  url: string
  published_at: string | null
  published_note: string
  kind: string
  reuse_note: string
  verified_at: string | null
  verify_ok: number | null
  page_sha256: string | null
  evidence: SrcEvidence[]
  kbVersion: string
}

function highlight(text: string, values: string[]) {
  const vs = values.filter((v) => v && text.includes(v)).sort((a, b) => b.length - a.length)
  if (!vs.length) return [text]
  const re = new RegExp(`(${vs.map((v) => v.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join('|')})`, 'g')
  return text.split(re).map((part, i) => (vs.includes(part) ? <mark key={i}>{part}</mark> : part))
}

export default function SourcePage() {
  const { id = '' } = useParams()
  const [sp] = useSearchParams()
  const nav = useNavigate()
  const { lang } = useLang()
  const en = lang === 'en'
  const [src, setSrc] = useState<Source | null>(null)
  const [err, setErr] = useState<string | null>(null)
  const [copied, setCopied] = useState(false)
  const [showAll, setShowAll] = useState(false)
  const [starred, setStarred] = useState<boolean>(() => (JSON.parse(localStorage.getItem('jg.starredSources') || '[]') as string[]).includes(id))
  const focusEv = sp.get('evidence')
  const focusFact = sp.get('fact')
  const marker = sp.get('marker')
  const from = sp.get('from')
  const demo = sp.get('demo')

  const load = () => {
    setErr(null)
    api
      .source(id)
      .then((s) => setSrc(s as unknown as Source))
      .catch((e) => setErr(errorText(e, en)))
  }
  useEffect(load, [id])

  // focused evidence first, then the others (collapsed for long lists such as the district register)
  const ordered = useMemo(() => {
    if (!src) return []
    const ev = [...src.evidence]
    ev.sort((a, b) => (a.id === focusEv ? -1 : b.id === focusEv ? 1 : 0))
    return ev
  }, [src, focusEv])
  const visible = showAll ? ordered : ordered.slice(0, focusEv ? 2 : 4)
  const building = src?.evidence.find((e) => e.id === focusEv)?.facts[0]?.building_id || src?.evidence[0]?.facts[0]?.building_id
  const host = src ? new URL(src.url).host : ''

  const back = () => {
    if (from && from.startsWith('/') && !from.startsWith('//')) nav(from)
    else if (window.history.length > 1) nav(-1)
    else nav('/')
  }
  const copy = async () => {
    if (!src) return
    try {
      await navigator.clipboard.writeText(src.url)
    } catch {
      const ta = document.createElement('textarea')
      ta.value = src.url
      document.body.appendChild(ta)
      ta.select()
      document.execCommand('copy')
      ta.remove()
    }
    setCopied(true)
    setTimeout(() => setCopied(false), 1800)
  }
  const share = async () => {
    if (!src) return
    const text = `${src.title} — ${src.org}（${src.platform}）${src.published_at || ''} ${src.url}`
    if (navigator.share) {
      try {
        await navigator.share({ title: src.title, text, url: src.url })
      } catch {
        /* user dismissed */
      }
    } else void copy()
  }
  const toggleStar = () => {
    const list = new Set(JSON.parse(localStorage.getItem('jg.starredSources') || '[]') as string[])
    if (list.has(id)) list.delete(id)
    else list.add(id)
    localStorage.setItem('jg.starredSources', JSON.stringify([...list]))
    setStarred(list.has(id))
  }

  return (
    <div className="screen source" data-testid="screen-source">
      <header className="srchead">
        <button className="iconbtn" onClick={back} aria-label={from ? (en ? 'Back to where you asked' : '回到提问位置') : en ? 'Back' : '返回'} data-testid="back">
          <Icon.back size={26} />
        </button>
        <h1 className="pagetitle">{t('sourceDetail', lang)}</h1>
        <button className="iconbtn" onClick={share} aria-label={en ? 'Share source' : '分享出处'}>
          <Icon.share size={24} />
        </button>
      </header>
      <div className="srchero">
        <div className="srchero-copy">
          <div className="row gap">
            <Logo light={false} />
            <LangToggle dark={false} />
          </div>
          {marker && (
            <span className="refpill">
              <Icon.book size={18} /> {en ? 'Citation' : '引用'} [{marker}]
            </span>
          )}
          <h2 className="srctitle" data-testid="source-title">{src ? (en ? src.title_en : src.title) : ''}</h2>
          {src && en && <p className="srctitle-sub" lang="zh-CN">{src.title}</p>}
        </div>
        {building && (
          <figure className="srcart">
            <img src={building === 'bagong' ? '/art/bagong-watercolor.png' : `/buildings/${building}.png`} alt={t('aiLong', lang)} />
            <figcaption>{t('ai', lang)}</figcaption>
          </figure>
        )}
      </div>
      {err && <ErrorCard en={en} message={err} onRetry={load} />}
      {!src && !err && <p className="muted pad">{t('loading', lang)}</p>}
      {src && (
        <>
          <dl className="infocard" data-testid="source-info">
            <div>
              <Icon.doc />
              <dt>{en ? 'Source' : '来源'}</dt>
              <dd>{src.org}</dd>
            </div>
            <div>
              <Icon.monitor />
              <dt>{en ? 'Published on' : '发布平台'}</dt>
              <dd>{src.platform}</dd>
            </div>
            <div>
              <Icon.calendar />
              <dt>{en ? 'Date' : '发布日期'}</dt>
              <dd>
                {src.published_at || (en ? 'not shown' : '页面未标注')}
                {src.published_note && <small>{src.published_note}</small>}
              </dd>
            </div>
            <div>
              <Icon.check />
              <dt>{en ? 'Checked' : '核验'}</dt>
              <dd data-testid="verify-state">
                {src.verify_ok ? (en ? 'Excerpts matched the live page' : '短摘已与原网页逐字核对') : en ? 'Not verified' : '未通过核验'}
                <small>{src.verified_at ? src.verified_at.replace('T', ' ').slice(0, 16) + ' UTC' : ''} · KB {src.kbVersion}</small>
              </dd>
            </div>
          </dl>
          <section className="excerpts">
            <h3 className="sectitle">
              <span className="wavemark" aria-hidden="true"><i /><i /><i /><i /><i /></span>
              {en ? 'Excerpts from the original' : '原文摘录'}
              <small>{src.evidence.length}</small>
            </h3>
            {visible.map((e) => {
              const labels = [...new Set(e.facts.map((f) => (en ? f.label_en : f.label_zh)))].slice(0, 3)
              return (
                <blockquote key={e.id} id={e.id} className={`excerpt ${e.id === focusEv ? 'focus' : ''}`} data-testid="excerpt">
                  <span className="qmark" aria-hidden="true">“</span>
                  <div>
                    <div className="exlabel">{labels.join(en ? ' · ' : '、')}</div>
                    <p lang="zh-CN">“{highlight(e.excerpt, e.facts.filter((f) => !focusFact || e.id !== focusEv || f.id === focusFact).map((f) => f.value))}”</p>
                    <div className="exmeta">
                      {e.locator} · {e.id} {e.verify_ok ? '✓' : '✗'}
                    </div>
                    {e.facts.length > 0 && (
                      <ul className="exfacts">
                        {e.facts.slice(0, 4).map((f) => (
                          <li key={f.id}>
                            <Link to={`/b/${f.building_id}${demo ? `?demo=${demo}` : ''}`}>{en ? f.statement_en : f.statement_zh}</Link>
                          </li>
                        ))}
                      </ul>
                    )}
                  </div>
                </blockquote>
              )
            })}
            {ordered.length > visible.length && (
              <button className="btn ghost wide" onClick={() => setShowAll(true)} data-testid="show-all-excerpts">
                {en ? `Show all ${ordered.length} excerpts` : `展开全部 ${ordered.length} 条摘录`}
              </button>
            )}
            <p className="fineprint">{src.reuse_note}</p>
          </section>
          <div className="urlcard">
            <Icon.link />
            <span className="host" title={src.url}>{host}</span>
            <span className="div" />
            <button className="chip" onClick={copy} data-testid="copy-url">
              <Icon.copy size={18} /> {copied ? t('copied', lang) : t('copy', lang)}
            </button>
          </div>
          <div className="srcactions">
            <a className="btn primary big" href={src.url} target="_blank" rel="noopener noreferrer" data-testid="open-original">
              {t('viewOriginal', lang)} <Icon.external size={20} />
            </a>
            <button className={`round big ${starred ? 'saved' : ''}`} onClick={toggleStar} aria-pressed={starred} aria-label={en ? 'Save source' : '收藏出处'}>
              <Icon.star size={26} />
            </button>
          </div>
        </>
      )}
    </div>
  )
}
