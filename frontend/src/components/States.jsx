import { AlertTriangle, ArrowUpRight, Loader2, SearchX } from 'lucide-react'

export function LoadingState() {
  return (
    <section className="loading-panel" aria-live="polite" aria-busy="true">
      <div className="loading-head">
        <Loader2 size={18} className="spin" />
        <span>CONNECTING TO MOCK FEED…</span>
      </div>
      <div className="skeleton skeleton-title" />
      <div className="skeleton skeleton-price" />
      <div className="skeleton-grid">
        {[0, 1, 2, 3].map((item) => (
          <div className="skeleton skeleton-metric" key={item} />
        ))}
      </div>
      <div className="skeleton skeleton-chart" />
    </section>
  )
}

export function ErrorPanel({ message, suggestions = [], onRetry }) {
  return (
    <section className="error-panel" role="alert">
      <div className="error-icon">
        <SearchX size={26} strokeWidth={1.6} />
      </div>
      <div className="error-copy">
        <span className="panel-kicker">QUERY FAILED / 查询失败</span>
        <h2>没有找到可展示的行情</h2>
        <p>{message}</p>
        {suggestions.length > 0 && (
          <div className="error-actions">
            <span>试试这些演示代码：</span>
            {suggestions.map((code) => (
              <button key={code} type="button" onClick={() => onRetry(code)}>
                {code}
                <ArrowUpRight size={13} />
              </button>
            ))}
          </div>
        )}
      </div>
      <AlertTriangle className="error-watermark" size={132} strokeWidth={0.7} />
    </section>
  )
}
