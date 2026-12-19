import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { errorText, request } from '../api'
import { ErrorCard, Icon, LangToggle, t, useLang } from '../components/ui'

interface Src {
  id: string
  title: string
  title_en: string
  org: string
  platform: string
  url: string
  published_at: string | null
  verified_at: string | null
  verify_ok: number | null
}

// 出处清单: every source the guide may cite, with the date it was last checked against the live page
export default function SourcesList() {
  const { lang } = useLang()
  const en = lang === 'en'
  const nav = useNavigate()
  const [items, setItems] = useState<Src[] | null>(null)
  const [kb, setKb] = useState('')
  const [err, setErr] = useState<string | null>(null)
  const load = () => {
    setErr(null)
    request<{ items: Src[]; kbVersion: string }>('/api/v1/sources')
      .then((r) => {
        setItems(r.items)
        setKb(r.kbVersion)
      })
      .catch((e) => setErr(errorText(e, en)))
  }
  useEffect(load, [])
  return (
    <div className="screen sources" data-testid="screen-sources">
      <header className="srchead">
        <button className="iconbtn" onClick={() => nav(-1)} aria-label={en ? 'Back' : '返回'}>
          <Icon.back size={26} />
        </button>
        <h1 className="pagetitle">{en ? 'Source list' : '出处清单'}</h1>
        <LangToggle dark={false} />
      </header>
      <p className="pad muted small">
        {en
          ? 'Public local records, heritage announcements and government pages only. Each excerpt was matched word-for-word against the live page.'
          : '仅使用公开地方志、文物保护公告与政府公开资料；每条短摘均与原网页逐字核对。'}{' '}
        KB {kb}
      </p>
      {err && <ErrorCard en={en} message={err} onRetry={load} />}
      {!items && !err && <p className="pad muted">{t('loading', lang)}</p>}
      <ol className="srclist">
        {items?.map((s) => (
          <li key={s.id}>
            <Link to={`/sources/${s.id}${location.search}`} data-testid={`source-${s.id}`}>
              <b>{en ? s.title_en : s.title}</b>
              <span>
                {s.org} · {s.platform} · {s.published_at || '—'}
              </span>
              <span className={s.verify_ok ? 'ok' : 'bad'}>
                {s.verify_ok ? (en ? 'verified ' : '已核验 ') : en ? 'not verified ' : '未核验 '}
                {s.verified_at?.slice(0, 10)}
              </span>
            </Link>
          </li>
        ))}
      </ol>
    </div>
  )
}
