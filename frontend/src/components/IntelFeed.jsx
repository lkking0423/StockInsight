import { useCallback, useEffect, useRef, useState } from 'react'
import { ArrowUpRight, Braces, Loader2, Search } from 'lucide-react'
import { fetchIntel } from '../lib/api'
import { formatDateTimeFull } from '../lib/format'
import './IntelFeed.css'

function IntelArticle({ article }) {
  const [showRaw, setShowRaw] = useState(false)
  const passageId = `intel-passage-${article.id}`
  const publishedAt = article.published_at

  return (
    <li className="intel-article">
      <div className="intel-article-meta">
        {article.media_name && <span>{article.media_name}</span>}
        {publishedAt ? (
          <time dateTime={publishedAt}>
            {formatDateTimeFull(new Date(publishedAt)).replaceAll('.', '-')}
          </time>
        ) : <span>发布时间未提供</span>}
      </div>
      <h3>{article.clean_title}</h3>
      <div className={`intel-text${showRaw ? ' is-comparing' : ''}`} id={passageId}>
        {showRaw && (
          <div className="intel-passage intel-passage-raw">
            <h4>原始片段</h4>
            <p>{article.raw_content}</p>
          </div>
        )}
        <div className={showRaw ? 'intel-passage intel-passage-clean' : undefined}>
          {showRaw && <h4>清洗后片段</h4>}
          <p>{article.clean_content}</p>
        </div>
      </div>
      <div className="intel-actions">
        <button
          type="button"
          aria-expanded={showRaw}
          aria-controls={passageId}
          onClick={() => setShowRaw(!showRaw)}
        >
          <Braces size={15} />
          {showRaw ? '收起对照' : '查看原始文本'}
        </button>
        <a href={article.url} target="_blank" rel="noreferrer">
          阅读原文 <ArrowUpRight size={15} />
        </a>
      </div>
    </li>
  )
}

export default function IntelFeed({ initialQuery }) {
  const [query, setQuery] = useState(initialQuery)
  const [result, setResult] = useState(null)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)
  const controllerRef = useRef(null)

  const search = useCallback(async (input) => {
    controllerRef.current?.abort()
    const keyword = input.trim()
    setResult(null)
    if (!keyword) {
      setLoading(false)
      setError('请输入股票代码或新闻关键词。')
      return
    }

    const controller = new AbortController()
    controllerRef.current = controller
    setLoading(true)
    setError('')
    setQuery(keyword)

    try {
      const payload = await fetchIntel(keyword, { signal: controller.signal })
      if (!controller.signal.aborted) setResult(payload)
    } catch (requestError) {
      if (!controller.signal.aborted) setError(requestError.message)
    } finally {
      if (!controller.signal.aborted) setLoading(false)
    }
  }, [])

  useEffect(() => {
    void search(initialQuery)
    return () => controllerRef.current?.abort()
  }, [initialQuery, search])

  function handleSubmit(event) {
    event.preventDefault()
    void search(query)
  }

  return (
    <section className="intel-page" aria-labelledby="intel-title">
      <div className="intel-header">
        <div>
          <h1 id="intel-title">场外资讯</h1>
          <p>按股票代码或关键词检索东方财富新闻</p>
        </div>
        <form className="search-form intel-search" role="search" onSubmit={handleSubmit}>
          <label className="sr-only" htmlFor="intel-query">股票代码或关键词</label>
          <div className="input-shell">
            <Search size={18} aria-hidden="true" />
            <input
              id="intel-query"
              type="search"
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              placeholder="如 600519 或 贵州茅台"
              maxLength={64}
              autoComplete="off"
            />
          </div>
          <button type="submit" className="search-button">
            {loading && <Loader2 size={17} className="spin" aria-hidden="true" />}
            搜索资讯
          </button>
        </form>
      </div>

      {loading && <p className="intel-notice" role="status">正在抓取并清洗资讯…</p>}
      {error && <p className="intel-notice intel-notice-error" role="alert">{error}</p>}
      {result && (
        <>
          <div className="intel-results-head" role="status">
            <div>
              <h2>{result.search_keyword}</h2>
              <span>{result.count} 条资讯</span>
            </div>
            <span>按发布时间排序 · 北京时间</span>
          </div>
          {result.status === 'cached' && (
            <p className="intel-notice intel-notice-cached" role="status">
              东方财富暂时不可用，当前展示已入库的资讯。
            </p>
          )}
          {result.items.length ? (
            <ul className="intel-list">
              {result.items.map((article) => <IntelArticle key={article.id} article={article} />)}
            </ul>
          ) : (
            <p className="intel-notice">暂无资讯，试试其他股票代码或关键词。</p>
          )}
        </>
      )}
    </section>
  )
}
