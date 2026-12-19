import { useEffect } from 'react'
import { Route, Routes, useLocation } from 'react-router-dom'
import Catalog from './pages/Catalog'
import NarrationPage from './pages/NarrationPage'
import AskPage from './pages/AskPage'
import SourcePage from './pages/SourcePage'
import SourcesList from './pages/SourcesList'
import JudgePage from './pages/JudgePage'
import { BuildingsProvider } from './components/shared'
import { LangProvider } from './components/ui'
import { player } from './audio'
import { README_URL, STATIC_DEMO } from './staticDemo'

function StaticBanner() {
  return (
    <div className="static-banner" role="note" data-testid="static-banner">
      线上为静态演示版：数据为预置演示数据，不调用模型，完整功能需本地运行（
      <a href={README_URL} target="_blank" rel="noreferrer">
        见 README
      </a>
      ）
    </div>
  )
}

function NotFound() {
  return (
    <div className="screen pad">
      <h1>404</h1>
      <p>页面不存在 / Page not found</p>
      <a href="/">返回目录 / Back to the list</a>
    </div>
  )
}

export default function App() {
  const loc = useLocation()
  const isJudge = loc.pathname.startsWith('/judge')
  // leaving the product for the judge page stops any voice that is playing
  useEffect(() => {
    if (isJudge) player.stop()
  }, [isJudge])
  return (
    <LangProvider>
      <BuildingsProvider>
        <div className={`${isJudge ? 'judge-root' : 'app-root'}${STATIC_DEMO ? ' static-demo' : ''}`}>
          {STATIC_DEMO && <StaticBanner />}
          <main className={isJudge ? '' : 'phone'}>
            <Routes>
              <Route path="/" element={<Catalog />} />
              <Route path="/b/:id" element={<NarrationPage />} />
              <Route path="/b/:id/ask" element={<AskPage />} />
              <Route path="/sources" element={<SourcesList />} />
              <Route path="/sources/:id" element={<SourcePage />} />
              <Route path="/judge" element={<JudgePage />} />
              <Route path="*" element={<NotFound />} />
            </Routes>
          </main>
        </div>
      </BuildingsProvider>
    </LangProvider>
  )
}
