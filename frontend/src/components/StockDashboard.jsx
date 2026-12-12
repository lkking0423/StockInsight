import { useEffect, useState } from 'react'
import { Star, RefreshCw, ArrowUpRight, TrendingUp, ListFilter, Loader2 } from 'lucide-react'
import { fetchMarket } from '../lib/api'
import { formatPercent, formatPrice, movementClass } from '../lib/format'
import { compare, defaults, lots, percent, symbols } from '../lib/market'
import PriceChart from './PriceChart'

function useMarket(code, period, tick, limit) {
  const [state, setState] = useState({})
  const key = code + period
  useEffect(() => {
    if (!code) return
    const controller = new AbortController()
    setState(old => ({ key, loading: true, data: key === old.key ? old.data : null }))
    fetchMarket(code, period, controller.signal, limit)
      .then(data => { if (!controller.signal.aborted) setState({ data, key }) })
      .catch(e => { if (!controller.signal.aborted) setState({ error: e.message, key }) })
    return () => controller.abort()
  }, [code, period, tick, limit, key])
  return state.key === key ? state : { loading: true }
}

function Lines({ values, benchmark, color }) {
  const all = values.concat(benchmark || [])
  const lo = Math.min(...all)
  const delta = Math.max(...all) - lo
  function points(series) {
    return series.map((v, i) => [100 * i / Math.max(series.length - 1, 1),
      delta ? 28 - 26 * (v - lo) / delta : 15].join(',')).join(' ')
  }
  return <svg aria-hidden="true" viewBox="0 0 100 30" preserveAspectRatio="none" fill="none" strokeLinejoin="round">
    {benchmark && <polyline points={points(benchmark)} stroke="#96a4bc" strokeWidth="1.5" vectorEffect="non-scaling-stroke"/>}
    <polyline points={points(values)} stroke={color} strokeWidth="1.7" vectorEffect="non-scaling-stroke"/>
  </svg>
}

const pct = n => n == null ? '—' : formatPercent(n)

function WatchRow({ code, active, select, tick }) {
  const { data, error } = useMarket(code, 'day', tick, 22)
  const change = data && percent(data)
  return <button className="watch-row" aria-current={active || undefined} onClick={() => select(code)}
    title={data ? data.bars.at(-1).time + ' · 近 22 个交易日' : error}>
    <span>{data?.name || symbols[code] || code}<small>{code}{data?.status === 'stale' && ' 缓存'}</small></span>
    <span className={movementClass(change)}>{data && <Lines values={data.bars.map(b => b.close)} color="currentColor"/>}</span>
    <b>{data ? formatPrice(data.bars.at(-1).close) : error ? '不可用' : '…'}</b>
    <strong className={movementClass(change)}>{pct(change)}</strong>
  </button>
}

function Relative({ data, tick, size }) {
  const index = useMarket('000300', 'day', tick)
  const pair = data && index.data && compare(data.bars.slice(-size), index.data.bars)
  return <section className="panel relative">
    <h2><TrendingUp size={17}/>区间表现 <small>近 {size} 个交易日</small></h2>
    {pair ? <>
      <div className="compare-labels">
        <span>{data.name} <b>{pct(pair.stock.at(-1))}</b></span>
        <span>沪深 300 <b>{pct(pair.index.at(-1))}</b></span>
      </div>
      <div className="compare-chart"><Lines values={pair.stock} benchmark={pair.index} color="#749fff"/></div>
      <div className="dates"><time>{pair.from}</time>{index.data.status === 'stale' && '指数缓存'}<time>{pair.to}</time></div>
    </> : <p>{index.error || (index.loading ? '正在对齐日期…' : '暂无共同收盘区间')}</p>}
  </section>
}

function Quote({ data, saved, toggle, refresh, busy }) {
  const bar = data.bars.at(-1)
  const change = percent(data)
  const diff = bar.close - data.prev_close
  const fields = [
    ['今开', formatPrice(bar.open)], ['最高', formatPrice(bar.high), 'is-up'],
    ['最低', formatPrice(bar.low), 'is-down'], ['昨收', data.prev_close ? formatPrice(data.prev_close) : '—'],
    ['成交量', lots(bar.volume) + '手'], ['相对前20日均量', bar.volume_ratio == null ? '—' : bar.volume_ratio.toFixed(2) + '×'],
  ]
  return <section className="quote">
    <div className="ticker">
      <div><h1>{data.name}</h1><span>{data.code}.{data.exchange}</span>
        <button className={saved ? 'gold' : ''} aria-label={saved ? '移出自选' : '加入自选'} title={saved ? '移出自选' : '加入自选'} onClick={toggle}>
          <Star size={18} fill={saved ? 'currentColor' : 'none'}/>
        </button>
      </div>
      <div className={'price ' + movementClass(change)}>
        <strong>{formatPrice(bar.close)}</strong>
        {change != null && <><span>{diff > 0 ? '+' : ''}{diff.toFixed(2)}</span><b>{pct(change)}</b></>}
      </div>
    </div>
    <dl className="stats">{fields.map(([label, value, color]) =>
      <div key={label}><dt>{label}</dt><dd className={color}>{value}</dd></div>)}</dl>
    <div className="source">
      <div title={'采集时间 ' + data.fetched_at}>
        <span className={data.status === 'stale' ? 'gold' : ''}>{data.status === 'stale' ? '历史缓存' : bar.complete ? '收盘' : '未收盘'}</span>
        {bar.time}
        <button aria-label="刷新行情" title="刷新行情 · 数据缓存 60 秒" onClick={refresh} disabled={busy}><RefreshCw size={14} className={busy ? 'spin' : ''}/></button>
      </div>
      <a href={'?q=' + data.code + '#intel'}>查看个股资讯 <ArrowUpRight size={14}/></a>
    </div>
  </section>
}

function readWatchlist() {
  try {
    const rows = JSON.parse(localStorage.getItem('watchlist'))
    if (Array.isArray(rows) && rows.every(k => /^\d{6}$/.test(k))) return rows.slice(0, 12)
  } catch { /* Storage disabled. */ }
  return defaults
}

export default function StockDashboard({ code, select }) {
  const [watch, setWatch] = useState(readWatchlist)
  const [tick, setTick] = useState(0)
  const [period, setPeriod] = useState('day')
  const [size, setSize] = useState(66)
  const { data, loading, error } = useMarket(code, 'day', tick)
  const minute = useMarket(period === 'minute' ? code : null, 'minute', tick)
  function toggle() {
    const next = watch.includes(code) ? watch.filter(k => k !== code) : [code, ...watch]
    if (next.length > 12) return window.alert('自选最多 12 只，请先移出一只再添加。')
    setWatch(next)
    try { localStorage.setItem('watchlist', JSON.stringify(next)) } catch { /* Session only. */ }
  }
  function refresh() { setTick(t => t + 1) }
  return <>
    {data ? <Quote data={data} saved={watch.includes(code)} toggle={toggle} refresh={refresh} busy={loading}/> :
      <div className="notice" role="status">{error ? <>{code}　{error}<button onClick={refresh}>重试</button></> :
        <><Loader2 size={18} className="spin"/>正在获取 {code} 行情…</>}</div>}
    <div className="workspace">
      <div>
        {data && <PriceChart daily={data} minute={minute} period={period} setPeriod={setPeriod} size={size} setSize={setSize}/>}
      </div>
      <aside>
        <section className="panel watch">
          <h2><ListFilter size={17}/>我的自选 <small>{watch.length} / 12</small></h2>
          <div className="watch-row columns"><span>股票</span><span>近月</span><span>最新价</span><span>涨跌幅</span></div>
          <div className="watch-list">{watch.map(k => <WatchRow key={k} code={k} active={code === k} select={select} tick={tick}/>)}</div>
          {!watch.length && <p>点击股名旁的星标添加自选</p>}
        </section>
        {data && code !== '000300' && <Relative data={data} size={size} tick={tick}/>}
      </aside>
    </div>
  </>
}
