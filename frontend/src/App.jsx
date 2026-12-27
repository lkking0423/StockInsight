import { useEffect, useState } from 'react'
import { ArrowRight, ArrowUpRight, Clock3, Search } from 'lucide-react'
import { API_BASE_URL } from './lib/api'
import { resolveCode, symbols } from './lib/market'
import Lab from './components/Lab'
import Fusion from './components/Fusion'
import IntelFeed from './components/IntelFeed'
import StockDashboard from './components/StockDashboard'
import TerminalClock from './components/TerminalClock'

function Lookup({ select }) {
  const [query, setQuery] = useState('')
  const [error, setError] = useState(false)
  useEffect(() => {
    function focus(e) {
      if (e.key === '/' && !e.target.matches('input, textarea')) {
        e.preventDefault()
        document.getElementById('stock-code')?.focus()
      }
    }
    window.addEventListener('keydown', focus)
    return () => window.removeEventListener('keydown', focus)
  }, [])
  function submit(e) {
    e.preventDefault()
    const code = resolveCode(query)
    if (!code) return setError(true)
    setQuery('')
    setError(false)
    select(code)
    document.activeElement.blur()
  }
  return <form className="lookup input-shell" role="search" onSubmit={submit}>
    <Search size={16}/>
    <input id="stock-code" aria-label="股票代码或常用股名称" maxLength={16} autoComplete="off"
      value={query} placeholder="输入股票代码或常用股名称" list="symbols"
      onChange={e => { setQuery(e.target.value); setError(false) }}/>
    <datalist id="symbols">{Object.entries(symbols).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</datalist>
    {query ? <button aria-label="查询行情"><ArrowRight size={17}/></button> : <kbd>/</kbd>}
    {error && <small role="alert">请输入沪深 6 位代码或列表中的名称</small>}
  </form>
}

function route() {
  const q = new URLSearchParams(location.search).get('q')?.trim().slice(0, 64)
  return { lab: location.hash === '#backtest', fusion: location.hash === '#fusion', intel: location.hash === '#intel', code: resolveCode(q || '') || '002594', q }
}

export default function App() {
  const [{ lab, fusion, intel, code, q }, setRoute] = useState(route)
  useEffect(() => {
    function navigate() { setRoute(route()); window.scrollTo(0, 0) }
    window.addEventListener('popstate', navigate)
    window.addEventListener('hashchange', navigate)
    return () => {
      window.removeEventListener('popstate', navigate)
      window.removeEventListener('hashchange', navigate)
    }
  }, [])
  function select(next) {
    history.pushState({}, '', '?q=' + next + '#quote')
    setRoute(route())
    window.scrollTo(0, 0)
  }
  return <>
    <header><div className="wrap topbar">
      <a className="brand" href="./"><img src="/favicon.svg" width="32" alt=""/>StockInsight</a>
      <nav>
        <a href="#quote" aria-current={!lab && !intel && !fusion ? 'page' : undefined}>行情看板</a>
        <a href="#intel" aria-current={intel ? 'page' : undefined}>场外资讯</a>
        <a href="#fusion" aria-current={fusion ? 'page' : undefined}>智能研判</a>
        <a href="#backtest" aria-current={lab ? 'page' : undefined}>策略回测</a>
        <a href="/research.html#521">选股实验</a>
      </nav>
      {!lab && !intel && !fusion && <Lookup select={select}/>}
      <div className="clock"><Clock3 size={14}/><TerminalClock/></div>
    </div></header>
    <main className="wrap">
      {lab ? <Lab code={code}/> : fusion ? <Fusion code={code}/> : intel ? <IntelFeed initialQuery={q || code} openInitialComparison={Boolean(q)}/>
        : <StockDashboard code={code} select={select}/>}
    </main>
    <footer className="wrap">
      <span>StockInsight　·　仅供教学研究，行情可能延迟</span>
      <a href="https://www.tradingview.com/" target="_blank" rel="noreferrer">TradingView Lightweight Charts™　Copyright (с) 2025 TradingView, Inc.</a>
      <a href={API_BASE_URL + '/docs'} target="_blank" rel="noreferrer">API 文档 <ArrowUpRight size={12}/></a>
    </footer>
  </>
}
