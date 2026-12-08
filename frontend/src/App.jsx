import { useCallback, useEffect, useRef, useState } from 'react'
import {
  Activity,
  ArrowUpRight,
  Loader2,
  Search,
  Server,
  ShieldCheck,
} from 'lucide-react'
import { API_BASE_URL, fetchStock } from './lib/api'
import { normalizeCode } from './lib/format'
import IntelFeed from './components/IntelFeed'
import StockDashboard from './components/StockDashboard'
import { ErrorPanel, LoadingState } from './components/States'
import TerminalClock from './components/TerminalClock'

const DEFAULT_CODE = '600519'
const QUICK_CODES = [
  { code: '600519', name: '贵州茅台' },
  { code: '300750', name: '宁德时代' },
  { code: '000001', name: '平安银行' },
]

const FALLBACK_SUGGESTIONS = QUICK_CODES.map((item) => item.code)

export default function App() {
  const [isIntel, setIsIntel] = useState(() => window.location.hash === '#intel')
  const linkedIntelQuery = new URLSearchParams(window.location.search).get('q')?.trim().slice(0, 64)
  const [query, setQuery] = useState(DEFAULT_CODE)
  const [stock, setStock] = useState(null)
  const [status, setStatus] = useState('loading')
  const [error, setError] = useState({ message: '', suggestions: [] })
  const controllerRef = useRef(null)
  const sequenceRef = useRef(0)

  const search = useCallback(async (rawCode) => {
    const normalized = normalizeCode(rawCode)
    if (!normalized) {
      controllerRef.current?.abort()
      sequenceRef.current += 1
      setStock(null)
      setStatus('error')
      setError({
        message: '请输入 6 位 A 股代码，例如 600519、300750 或 000001。',
        suggestions: FALLBACK_SUGGESTIONS,
      })
      return
    }

    controllerRef.current?.abort()
    const controller = new AbortController()
    controllerRef.current = controller
    const sequence = sequenceRef.current + 1
    sequenceRef.current = sequence

    setQuery(normalized)
    setStock(null)
    setError({ message: '', suggestions: [] })
    setStatus('loading')

    try {
      const payload = await fetchStock(normalized, { signal: controller.signal })
      if (sequence !== sequenceRef.current) return
      setStock(payload)
      setStatus('success')
    } catch (requestError) {
      if (requestError?.name === 'AbortError') return
      if (sequence !== sequenceRef.current) return
      setStock(null)
      setStatus('error')
      setError({
        message:
          requestError?.message ||
          '请求失败，请确认后端已启动并检查浏览器 Network 面板。',
        suggestions:
          requestError?.payload?.detail?.suggestions ?? FALLBACK_SUGGESTIONS,
      })
    }
  }, [])

  useEffect(() => {
    void search(DEFAULT_CODE)
    return () => controllerRef.current?.abort()
  }, [search])

  useEffect(() => {
    function syncView() {
      setIsIntel(window.location.hash === '#intel')
      window.scrollTo({ top: 0, behavior: 'instant' })
    }
    window.addEventListener('hashchange', syncView)
    return () => window.removeEventListener('hashchange', syncView)
  }, [])

  function handleSubmit(event) {
    event.preventDefault()
    void search(query)
  }

  function handleQuickSearch(code) {
    setQuery(code)
    void search(code)
  }

  const apiState =
    status === 'success' ? 'is-online' : status === 'error' ? 'is-offline' : 'is-pending'

  return (
    <div className="app-shell">
      <header className="topbar">
        <div className="brand" aria-label="StockInsight">
          <span className="brand-glyph">
            <Activity size={20} strokeWidth={2.2} />
          </span>
          <span className="brand-copy">
            <span className="brand-name">
              STOCK<span>//</span>INSIGHT
            </span>
            <span className="brand-sub">A-SHARE TERMINAL · V1.0</span>
          </span>
        </div>

        <div className="topbar-meta">
          <nav className="view-nav" aria-label="页面">
            <a href="#quote" aria-current={isIntel ? undefined : 'page'}>行情</a>
            <a href="#intel" aria-current={isIntel ? 'page' : undefined}>场外资讯</a>
          </nav>
          <TerminalClock />
          <a
            className="docs-link"
            href={`${API_BASE_URL}/docs`}
            target="_blank"
            rel="noreferrer"
          >
            API DOCS
            <ArrowUpRight size={13} />
          </a>
        </div>
      </header>

      {isIntel ? (
        <main>
          <IntelFeed
            initialQuery={linkedIntelQuery || stock?.code || normalizeCode(query) || DEFAULT_CODE}
            openInitialComparison={Boolean(linkedIntelQuery)}
          />
        </main>
      ) : (
      <main className="quote-page">
        <section className="hero">
          <div className="hero-copy">
            <span className="eyebrow">
              <i />
              COURSE PROJECT · SIMULATED MARKET DATA
            </span>
            <h1>
              读懂盘面，
              <span>从一行代码开始。</span>
            </h1>
            <p>
              StockInsight 是一个前后端分离的 A 股行情查询终端。输入代码，FastAPI
              返回模拟行情，React 将价格、涨跌幅与历史走势实时呈现。
            </p>
            <div className="hero-stats" aria-label="演示数据说明">
              <div>
                <strong>10</strong>
                <span>演示标的</span>
              </div>
              <div>
                <strong>90</strong>
                <span>交易日走势</span>
              </div>
              <div>
                <strong>0</strong>
                <span>真实行情</span>
              </div>
              <div>
                <strong>红涨绿跌</strong>
                <span>A 股配色</span>
              </div>
            </div>
          </div>

          <div className="search-card">
            <div className="search-card-head">
              <span className="panel-kicker">QUOTE LOOKUP / 行情查询</span>
              <span className={`api-indicator ${apiState}`}>
                <i />
                API {status === 'success' ? 'CONNECTED' : status === 'error' ? 'FAILED' : 'CHECKING'}
              </span>
            </div>

            <form className="search-form" onSubmit={handleSubmit}>
              <label className="sr-only" htmlFor="stock-code">
                A 股股票代码
              </label>
              <div className="input-shell">
                <Search size={18} strokeWidth={1.8} />
                <input
                  id="stock-code"
                  name="stock-code"
                  type="text"
                  value={query}
                  onChange={(event) => setQuery(event.target.value)}
                  placeholder="输入股票代码，如 600519"
                  maxLength={12}
                  autoComplete="off"
                  spellCheck="false"
                  aria-describedby="code-help"
                />
                <span className="input-tag">A-SHARE</span>
              </div>
              <button className="search-button" type="submit" disabled={status === 'loading'}>
                {status === 'loading' ? (
                  <>
                    <Loader2 size={17} className="spin" />
                    查询中
                  </>
                ) : (
                  <>
                    查询行情
                    <ArrowUpRight size={17} />
                  </>
                )}
              </button>
            </form>

            <div className="quick-row">
              <span className="quick-label">QUICK</span>
              {QUICK_CODES.map((item) => (
                <button
                  key={item.code}
                  type="button"
                  className={query === item.code ? 'is-active' : ''}
                  onClick={() => handleQuickSearch(item.code)}
                >
                  {item.name}
                  <code>{item.code}</code>
                </button>
              ))}
            </div>

            <p className="search-help" id="code-help">
              <ShieldCheck size={13} />
              支持 600519 / 600519.SH；数据为教学用模拟数据，不连接真实交易所。
            </p>
          </div>
        </section>

        <div className="result-zone" aria-live="polite">
          {status === 'loading' && <LoadingState />}
          {status === 'error' && (
            <ErrorPanel
              message={error.message}
              suggestions={error.suggestions}
              onRetry={handleQuickSearch}
            />
          )}
          {status === 'success' && stock && <StockDashboard stock={stock} />}
        </div>

        <section className="workflow-strip" aria-label="请求链路">
          <div className="workflow-node">
            <span>01</span>
            <div>
              <strong>React + Vite</strong>
              <small>用户输入 · 状态管理</small>
            </div>
          </div>
          <i className="workflow-line" />
          <div className="workflow-node">
            <span>02</span>
            <div>
              <strong>GET /api/stock/:code</strong>
              <small>环境变量配置 API 地址</small>
            </div>
          </div>
          <i className="workflow-line" />
          <div className="workflow-node">
            <span>03</span>
            <div>
              <strong>FastAPI + Mock</strong>
              <small>JSON 响应 · 404 错误契约</small>
            </div>
          </div>
          <i className="workflow-line" />
          <div className="workflow-node">
            <span>04</span>
            <div>
              <strong>Recharts</strong>
              <small>折线图 · 数据卡片</small>
            </div>
          </div>
        </section>
      </main>
      )}

      <footer>
        <div>
          <span className="footer-mark">STOCK//INSIGHT</span>
          <span>教学演示项目 · 行情为模拟数据 · 资讯来自公开新闻</span>
        </div>
        <a href={`${API_BASE_URL}/api/health`} target="_blank" rel="noreferrer">
          <Server size={13} />
          HEALTH CHECK
          <ArrowUpRight size={12} />
        </a>
      </footer>
    </div>
  )
}
