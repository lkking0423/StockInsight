import { useEffect, useRef, useState } from 'react'
import { AreaSeries, CandlestickSeries, ColorType, CrosshairMode, HistogramSeries, LineSeries,
  createChart, createSeriesMarkers } from 'lightweight-charts'
import { Maximize, Minimize, RotateCcw, Loader2 } from 'lucide-react'
import { lots } from '../lib/market'

const up = '#ff6375'
const down = '#21c397'
const averages = [['ma5', '#ffbf66'], ['ma10', '#66b4ff'], ['ma20', '#c18bff']]
const hidden = { lastValueVisible: false, priceLineVisible: false }
const fmt = n => n == null ? '—' : n.toFixed(2)
const dateText = (t, minute) => new Date((t + (minute ? 28800 : 0)) * 1000).toISOString()
  .slice(minute ? 11 : 0, minute ? 16 : 10)

function Chart({ data, size, showMA, mark, rsi }) {
  const host = useRef(null)
  const minute = data.period === 'minute'
  const [hover, setHover] = useState(null)
  const [tops, setTops] = useState([0, 0, 0])
  const bar = hover || data.bars.at(-1)
  useEffect(() => {
    const element = host.current
    const rows = data.bars.map(b => ({ ...b, time: Date.parse(b.time) / 1000 }))
    const chart = createChart(element, {
      layout: {
        background: { type: ColorType.Solid, color: '#121721' },
        attributionLogo: false, textColor: '#8694aa', fontFamily: 'Arial, sans-serif', fontSize: 11,
        panes: { enableResize: false, separatorColor: '#28303d' },
      },
      grid: { vertLines: { color: '#1c2431' }, horzLines: { color: '#202836' } },
      crosshair: { mode: CrosshairMode.Normal,
        horzLine: { color: '#758399' }, vertLine: { color: '#758399' } },
      rightPriceScale: { borderVisible: false, minimumWidth: 60 },
      timeScale: { borderVisible: false, timeVisible: minute, secondsVisible: false,
        lockVisibleTimeRangeOnResize: true, minBarSpacing: 0.35, rightOffset: 2, fixLeftEdge: true,
        tickMarkFormatter: t => minute ? dateText(t, true) : dateText(t, false).slice(5) },
      localization: { locale: 'zh-CN', timeFormatter: t => dateText(t, minute) },
      handleScroll: { vertTouchDrag: false },
    })
    const line = (key, color, pane) => {
      const series = chart.addSeries(LineSeries, { ...hidden, color, lineWidth: 1,
        crosshairMarkerVisible: false }, pane)
      series.setData(rows.map(r => r[key] == null ? { time: r.time } : { time: r.time, value: r[key] }))
    }
    const histogram = (key, pane) => {
      const series = chart.addSeries(HistogramSeries, { ...hidden,
        priceFormat: key === 'volume' ? { type: 'custom', formatter: lots } : { type: 'price', precision: 2, minMove: 0.01 },
      }, pane)
      series.setData(rows.map((r, i) => {
        const base = minute ? rows[i - 1]?.close ?? data.prev_close : r.open
        const positive = key === 'volume' ? r.close >= base : r.macd >= 0
        return { time: r.time, value: r[key], color: (positive ? up : down) + 'c9' }
      }))
    }
    if (minute) {
      const area = chart.addSeries(AreaSeries, { lineColor: '#719eff', lineWidth: 2,
        topColor: '#427bfc52', bottomColor: '#427bfc02', priceLineVisible: false })
      area.setData(rows.map(r => ({ time: r.time, value: r.close })))
      if (data.prev_close) area.createPriceLine({ price: data.prev_close, color: '#71819d', lineWidth: 1,
        lineStyle: 2, title: '昨收', axisLabelVisible: true })
    } else {
      const candles = chart.addSeries(CandlestickSeries, { upColor: up, downColor: down,
        borderVisible: false, wickUpColor: up, wickDownColor: down, priceLineWidth: 1 })
      candles.setData(rows)
      if (showMA) averages.forEach(([key, color]) => line(key, color, 0))
      if (mark) createSeriesMarkers(candles, rows.filter(r => r.unusual && r.complete).map(r => ({
        time: r.time, position: 'aboveBar', color: '#ffbf66', shape: 'circle', size: 0.7,
      })))
    }
    histogram('volume', 1)
    if (!minute) {
      if (rsi) {
        line('rsi14', '#c18bff', 2)
      } else {
        histogram('macd', 2)
        line('dif', '#69acff', 2)
        line('dea', '#ffbf66', 2)
      }
    }
    const panes = chart.panes()
    panes.forEach((pane, i) => {
      pane.setStretchFactor([58, 19, 23][i])
      chart.priceScale('right', i).applyOptions({ scaleMargins: { top: i ? 0.32 : 0.12, bottom: i ? 0.08 : 0.09 } })
    })
    const lookup = new Map(rows.map((r, i) => [r.time, data.bars[i]]))
    chart.subscribeCrosshairMove(e => setHover(lookup.get(e.time) || null))
    const measure = () => {
      const y = element.getBoundingClientRect().top
      setTops(panes.map(p => (p.getHTMLElement()?.getBoundingClientRect().top ?? y) - y))
    }
    const resize = () => {
      chart.resize(element.clientWidth, element.clientHeight, true)
      measure()
    }
    const paneObserver = new ResizeObserver(measure)
    resize()
    const frame = requestAnimationFrame(() => {
      panes.forEach(p => {
        const node = p.getHTMLElement()
        if (node) paneObserver.observe(node)
      })
      measure()
    })
    const observer = new ResizeObserver(resize)
    observer.observe(element)
    chart.timeScale().setVisibleLogicalRange({
      from: Math.max(-0.5, rows.length - (minute ? rows.length : size) - 0.5),
      to: rows.length + 1.5,
    })
    setHover(null)
    return () => { cancelAnimationFrame(frame); observer.disconnect(); paneObserver.disconnect(); chart.remove() }
  }, [data, minute, size, showMA, mark, rsi])
  return <>
    <div className="readout">
      <b>{minute ? bar.time.slice(11, 16) : bar.time}</b>
      {minute ? <span>价格 {fmt(bar.close)}</span> : <>
        <span>开 {fmt(bar.open)}</span><span>高 {fmt(bar.high)}</span>
        <span>低 {fmt(bar.low)}</span><span>收 {fmt(bar.close)}</span>
        {showMA && <div>{averages.map(([key, color]) =>
          <span key={key} style={{ color }}>{key.toUpperCase()} {fmt(bar[key])}</span>)}</div>}
      </>}
    </div>
    <div className="plot">
      <div ref={host} className="canvas"/>
      <div className="overlay" style={{ top: tops[1] }}>成交量　{lots(bar.volume)} 手</div>
      {!minute && <div className="overlay" style={{ top: tops[2] }}>{rsi ?
        <span style={{ color: '#c18bff' }}>RSI (14)　{fmt(bar.rsi14)}</span> : <>MACD (12,26,9)
        <span style={{ color: '#69acff' }}>DIF {fmt(bar.dif)}</span>
        <span style={{ color: '#ffbf66' }}>DEA {fmt(bar.dea)}</span>
        <span style={{ color: bar.macd >= 0 ? up : down }}>柱 {fmt(bar.macd)}</span></>}
      </div>}
    </div>
  </>
}

export default function PriceChart({ daily, minute, period, setPeriod, size, setSize }) {
  const [showMA, setShowMA] = useState(true)
  const [rsi, setRsi] = useState(false)
  const [mark, setMark] = useState(true)
  const [wide, setWide] = useState(false)
  const [reset, setReset] = useState(0)
  const day = period === 'day'
  const data = day ? daily : minute.data
  useEffect(() => {
    function escape(e) { if (e.key === 'Escape') setWide(false) }
    if (wide) window.addEventListener('keydown', escape)
    return () => window.removeEventListener('keydown', escape)
  }, [wide])
  return <section className={'panel chart' + (wide ? ' wide' : '')}>
    <div className="toolbar">
      <div className="period">
        <button aria-pressed={!day} onClick={() => setPeriod('minute')}>分时</button>
        <button aria-pressed={day} onClick={() => setPeriod('day')}>日 K</button>
      </div>
      {day && <div className="ranges">{[[22, '1月'], [66, '3月'], [132, '6月'], [250, '1年']].map(([n, name]) =>
        <button key={n} aria-pressed={size === n} onClick={() => { setSize(n); setReset(r => r + 1) }}>{name}</button>)}</div>}
      <div className="tools">
        {day && <>
          <select value={rsi ? 'RSI' : 'MACD'} onChange={e => setRsi(e.target.value === 'RSI')} aria-label="副图指标">
            <option>MACD</option><option>RSI</option>
          </select>
          <button aria-pressed={showMA} onClick={() => setShowMA(!showMA)}>MA</button>
          <button aria-pressed={mark} title="金点标记已收盘且成交量达到前 20 日均量两倍的交易日" onClick={() => setMark(!mark)}>放量</button>
        </>}
        <button aria-label="重置缩放" title="重置缩放" onClick={() => setReset(r => r + 1)}><RotateCcw size={15}/></button>
        <button aria-label={wide ? '退出全屏' : '全屏图表'} onClick={() => setWide(!wide)}>{wide ? <Minimize size={16}/> : <Maximize size={16}/>}</button>
      </div>
    </div>
    {data ? <>
      <Chart key={reset} data={data} size={size} showMA={showMA} mark={mark} rsi={rsi}/>
      <div className="caption">
        <span>{data.data_source}　·　{day ? '不复权' : data.bars.at(-1).time.slice(0, 16).replace('T', ' ')}
          {data.status === 'stale' && <b className="gold">　源站不可用，展示历史缓存</b>}</span>
        {day && mark && <span><i/>成交量 ≥ 前 20 日均量的 2 倍</span>}
      </div>
    </> : <div className="notice">{minute.error || <><Loader2 size={16} className="spin"/>获取分时行情…</>}</div>}
  </section>
}
