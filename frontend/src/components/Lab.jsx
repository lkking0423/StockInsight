import { useState, useEffect } from 'react'
import {
  ChevronLeft,
  ChevronRight,
  Pause,
  Play,
  Download,
  RotateCcw,
  SlidersHorizontal,
  FileText,
  BookOpen,
} from 'lucide-react'
import { API_BASE_URL, getJson } from '../lib/api'
import study from '../lib/study.json'
import './Lab.css'

const pct = (x, n = 2) => (x * 100).toFixed(n) + '%'
const sign = (x) => (x > 0 ? '+' : '') + pct(x)
const num = (x) => x.toLocaleString('zh-CN', { maximumFractionDigits: 2 })
const labels = { BUY: '买入', SELL: '卖出', HOLD: '观望' }
const modes = { full: '完整策略', review: '投票 + 终审', swarm: '固定投票', kit: '仅 KiT' }
const lines = [
  ['nav', '策略', '#54dbbc'],
  ['hold', '买入持有', '#ecac5a'],
  ['index', '沪深 300', '#87a5ff'],
]
const base = '/api/v1/backtest'
const formFields = [
  ['threshold', '共识门槛', 5, 80, 5],
  ['cap', '开仓上限', 10, 100, 5],
  ['loss', '止损', 1, 30, 1],
  ['profit', '止盈', 1, 50, 1],
  ['slip', '单边滑点', 0, 50, 1],
]

function Curve({ rows, at, setAt }) {
  const [water, setWater] = useState(false)
  const data = rows.map((r) => ({ ...r }))
  for (const [k] of lines) {
    let peak = 1
    for (const r of data) {
      peak = Math.max(peak, r[k])
      r[k] = r[k] / (water ? peak : 1) - 1
    }
  }
  const values = data.flatMap((r) => lines.map(([k]) => r[k]))
  const lo = Math.min(...values, -0.005),
    hi = Math.max(...values, 0.005)
  const x = (i) => 64 + (768 * i) / (rows.length - 1),
    y = (v) => 28 + (214 * (hi - v)) / (hi - lo)
  const path = (k) => data.map((r, i) => (i ? 'L' : 'M') + x(i) + ' ' + y(r[k])).join(' ')
  const ticks = Math.min(rows.length, 6)
  const select = (e) => {
    const rect = e.currentTarget.getBoundingClientRect()
    const idx = Math.round(((((e.clientX - rect.left) * 858) / rect.width - 64) / 768) * (rows.length - 1))
    setAt(Math.max(0, Math.min(rows.length - 1, idx)))
  }
  return (
    <div className="panel labChart">
      <div className="labRow">
        <h2>
          {water ? '水下回撤' : '累计收益'}
          <small>{rows[at].day}</small>
        </h2>
        <div className="labTabs">
          {['收益', '回撤'].map((s, i) => (
            <button key={s} aria-pressed={water === !!i} onClick={() => setWater(!!i)}>
              {s}
            </button>
          ))}
        </div>
      </div>
      <div className="labLegend">
        {lines.map(([k, s, c]) => (
          <span key={k}>
            <i style={{ background: c }} />
            {s} <b style={{ color: c }}>{sign(data[at][k])}</b>
          </span>
        ))}
      </div>
      <svg
        viewBox="0 0 858 282"
        aria-label="点击日期查看决策和成交"
        role="img"
        onClick={select}
        onPointerMove={(e) => {
          if (e.buttons === 1) select(e)
        }}
      >
        {[0, 1, 2, 3, 4].map((i) => {
          const v = lo + ((hi - lo) * i) / 4
          return (
            <g key={i}>
              <path d={'M64 ' + y(v) + ' H832'} stroke="#273344" />
              <text x="54" y={y(v) + 5} textAnchor="end">
                {pct(v, 1)}
              </text>
            </g>
          )
        })}
        <path d={'M64 ' + y(0) + ' H832'} stroke="#58667c" strokeDasharray="4 5" />
        {Array.from({ length: ticks }, (_, j) => Math.round(((rows.length - 1) * j) / (ticks - 1))).map(
          (i) => (
            <text key={i} x={x(i)} y="273" textAnchor="middle">
              {rows[i].day.slice(5)}
            </text>
          ),
        )}
        {[...lines].reverse().map(([k, , c]) => (
          <path
            key={k}
            d={path(k)}
            fill="none"
            stroke={c}
            strokeWidth={k === 'nav' ? 3 : 2}
            strokeLinejoin="round"
          />
        ))}
        <path d={'M' + x(at) + ' 8 V248'} stroke="#9facc0" strokeDasharray="3 3" />
        {lines.map(([k, , c]) => (
          <circle key={k} cx={x(at)} cy={y(data[at][k])} r="5" fill={c} stroke="#101621" strokeWidth="2" />
        ))}
        {data.map(
          (p, i) =>
            p.tx &&
            !p.tx.blocked && (
              <g
                key={i}
                transform={'translate(' + x(i) + ' ' + (y(p.nav) + (p.tx.side === 'BUY' ? -15 : 15)) + ')'}
              >
                <circle r="10" fill={p.tx.side === 'BUY' ? '#ec6171' : '#427cd8'} />
                <text textAnchor="middle" y="4" style={{ fill: 'white', fontSize: 12 }}>
                  {p.tx.side[0]}
                </text>
              </g>
            ),
        )}
      </svg>
      <input
        aria-label="交易日"
        type="range"
        min="0"
        max={rows.length - 1}
        value={at}
        onChange={(e) => setAt(+e.target.value)}
      />
    </div>
  )
}

function Stats({ m }) {
  return (
    <div className="labStats panel">
      {[
        ['策略收益', sign(m.nav.ret)],
        ['买入持有', sign(m.hold.ret)],
        ['沪深 300', sign(m.index.ret)],
        ['最大回撤', pct(m.nav.dd)],
        ['胜率 · ' + m.wins + '/' + m.closed, m.closed ? pct(m.wins / m.closed, 1) : '—'],
        ['平均仓位', pct(m.exposure, 1)],
      ].map(([s, n]) => (
        <div key={s}>
          <small>{s}</small>
          <strong>{n}</strong>
        </div>
      ))}
    </div>
  )
}

function Basket() {
  const [at, setAt] = useState(study.curve.length - 1)
  const m = study.results.full
  return (
    <>
      <Stats m={m} />
      <div className="labGrid">
        <Curve rows={study.curve} at={at} setAt={setAt} />
        <div className="panel labPad">
          <h2>27 股组合复盘</h2>
          <p>2026 年 7 月 20 日至 12 月 11 日，每股独立投入 100 万元，等初始本金合并净值。固定默认参数。</p>
          <table>
            <thead>
              <tr>
                <th>策略</th>
                <th>收益</th>
                <th>回撤</th>
                <th>平仓</th>
              </tr>
            </thead>
            <tbody>
              {['kit', 'swarm', 'review', 'full', 'free'].map((k) => {
                const v = study.results[k]
                return (
                  <tr key={k}>
                    <td>{modes[k] || '完整 · 零成本'}</td>
                    <td>{sign(v.nav.ret)}</td>
                    <td>{pct(v.nav.dd)}</td>
                    <td>{v.closed}</td>
                  </tr>
                )
              })}
            </tbody>
          </table>
          <p>
            {m.positive} 只盈利，{m.beat} 只跑赢持有。最大回撤从 {m.nav.peak} 延续到 {m.nav.bottom}
            。低仓位减轻了下跌损失，账户仍未盈利。
          </p>
        </div>
      </div>
    </>
  )
}

function Ticket({ p, next }) {
  const o = p.order
  return (
    <section className="panel labPad labTicket">
      <div className="labRow">
        <h2>收盘决策</h2>
        <small>{p.day}　15:00</small>
      </div>
      <div className="labRow labSignal">
        <strong className={o.action}>
          {labels[o.action]} <small>{o.action}</small>
        </strong>
        <span>
          目标仓位　<b>{pct(o.target, 1)}</b>
        </span>
      </div>
      <div className="labReason">{o.reason}</div>
      <div className="labRow">
        <b>24 票加权分布</b>
        <span>净共识 {o.mu.toFixed(3)}</span>
      </div>
      <div className="labBar">
        {['buy', 'hold', 'sell'].map((k) => (
          <i key={k} style={{ width: pct(o[k]) }} />
        ))}
      </div>
      <div className="labRow labVotes">
        <span>买入 {pct(o.buy, 1)}</span>
        <span>观望 {pct(o.hold, 1)}</span>
        <span>卖出 {pct(o.sell, 1)}</span>
      </div>
      <div className="labRow">
        <small>意见熵　{o.entropy.toFixed(3)}</small>
        <small>极化度　{o.polar.toFixed(3)}</small>
      </div>
      <div className="labExec">
        {!next
          ? '区间已结束，末日指令不成交'
          : next.tx
            ? next.day +
              '　' +
              (next.tx.blocked ||
                labels[next.tx.side] + ' ' + num(next.tx.qty) + ' 股 · ' + next.tx.price.toFixed(3) + ' 元')
            : '次日无新委托 · ' + (p.qty ? '持有 ' + num(p.qty) + ' 股' : '现金等待')}
      </div>
    </section>
  )
}

function Evidence({ p, mode }) {
  const { row: r, news, memory, votes, weights, labelEnd } = p.evidence
  return (
    <div className="labGrid labMore">
      <section className="panel labPad">
        <h2>
          决策依据 <small>{p.day} 收盘前可见</small>
        </h2>
        <div className="labFields">
          {[
            ['近五日涨跌', sign(r.r5)],
            ['新闻情绪', r.missing ? '缺失' : r.sent.toFixed(3)],
            ['KiT 上涨占比', pct(r.kup, 0)],
            ['4.1 模型评分', pct(r.score)],
          ].map(([t, v]) => (
            <div key={t}>
              <small>{t}</small>
              <b>{v}</b>
            </div>
          ))}
        </div>
        <div className="labRow">
          <b>近七日检索</b>
          <small>{['kit', 'swarm'].includes(mode) ? '仅供对照，未参与终审' : '先按时间过滤，再排序'}</small>
        </div>
        {news.map((n) => (
          <a className="labNews" href={n.url} key={n.id} target="_blank" rel="noreferrer" title={n.id}>
            <small>
              {n.time.slice(5, 16)} · {n.event} · {['负向', '中性', '正向'][n.dir + 1]}
            </small>
            <span>{n.title} ↗</span>
          </a>
        ))}
        {!news.length && <p>本窗口没有可用的精确时点标题。</p>}
        <div className="labFoot">
          CN-SIM-01　收盘决策 · 次日开盘 · T+1 · 不卖空
          <br />
          评分训练标签截止 {labelEnd}，KiT 使用 4 条模拟路径。
        </div>
      </section>
      <section className="panel labPad">
        <h2>
          相似情景 <small>月初冻结</small>
        </h2>
        <table>
          <thead>
            <tr>
              <th>历史锚点</th>
              <th>结果可见</th>
              <th>五日收益</th>
            </tr>
          </thead>
          <tbody>
            {memory.map((m) => (
              <tr key={m.day}>
                <td>{m.day}</td>
                <td>{m.mature}</td>
                <td>{sign(m.ret)}</td>
              </tr>
            ))}
          </tbody>
        </table>
        {!memory.length && <p>{mode === 'full' ? '月初尚无成熟案例。' : '当前对照组不使用历史反馈。'}</p>}
        <p>按波动、动量、情绪与模型评分找邻近案例。完整策略下，三例皆跌时暂停开仓。</p>
        <details>
          <summary>展开 24 个角色的逐票记录</summary>
          <table>
            <thead>
              <tr>
                <th>角色</th>
                <th>信号</th>
                <th>置信</th>
                <th>信誉</th>
              </tr>
            </thead>
            <tbody>
              {votes.map((v, i) => (
                <tr key={v.role}>
                  <td>{v.role}</td>
                  <td>{['卖', '观望', '买'][v.action + 1]}</td>
                  <td>{pct(v.confidence, 0)}</td>
                  <td>{weights[i].toFixed(2)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </details>
      </section>
    </div>
  )
}

export default function Lab({ code }) {
  const [pool, setPool] = useState(null),
    [error, setError] = useState(''),
    [cfg, config] = useState(null)
  const [run, setRun] = useState(null),
    [at, seek] = useState(0),
    [play, setPlay] = useState(false)
  const [basket, showBasket] = useState(false),
    [edit, setEdit] = useState(false)
  useEffect(() => {
    getJson(base)
      .then(({ payload: d }) => {
        setPool(d)
        config({
          ...d.defaults,
          mode: 'full',
          code: d.stocks[code] ? code : '002594',
          start: d.days[0],
          end: d.days.at(-1),
        })
      })
      .catch((e) => setError(e.message))
  }, [code])
  useEffect(() => {
    if (!cfg) return
    const c = new AbortController()
    setPlay(false)
    setError('')
    setRun(null)
    const { code, ...opts } = cfg
    getJson(base + '/' + code + '?' + new URLSearchParams(opts), { signal: c.signal })
      .then(({ payload: d }) => {
        if (!c.signal.aborted) {
          seek(d.path.length - 1)
          setRun(d)
        }
      })
      .catch((e) => {
        if (!c.signal.aborted) setError(e.message)
      })
    return () => c.abort()
  }, [cfg])
  useEffect(() => {
    if (!play || !run) return
    if (at === run.path.length - 1) {
      setPlay(false)
      return
    }
    const t = setTimeout(() => seek(at + 1), 460)
    return () => clearTimeout(t)
  }, [play, at, run])
  const setAt = (i) => {
    setPlay(false)
    seek(i)
  }
  const set = (key, val) => config({ ...cfg, [key]: val })
  if (!cfg) return <p>{error || '正在读取研究快照…'}</p>
  const rows = run?.path,
    m = run?.metrics,
    p = rows?.[at]
  const download = () => {
    const url = URL.createObjectURL(new Blob([JSON.stringify(run)], { type: 'application/json' }))
    const a = document.createElement('a')
    a.href = url
    a.download = 'audit-' + cfg.code + '.json'
    a.click()
    setTimeout(() => URL.revokeObjectURL(url), 1000)
  }
  return (
    <div className="lab">
      <div className="labRow labTitle">
        <div>
          <small>STOCKINSIGHT　/　05　　历史模拟</small>
          <h1>策略回测</h1>
        </div>
        <div className="labTabs">
          {['个股推演', '27 股组合'].map((v, i) => (
            <button
              key={v}
              aria-pressed={basket === !!i}
              onClick={() => {
                showBasket(!!i)
                setPlay(false)
              }}
            >
              {v}
            </button>
          ))}
        </div>
        <div className="labLinks">
          <a href="/research.html#521">5.1–5.2.1 实验 →</a>
          <a href={API_BASE_URL + '/StockInsight_Report_5.pdf'}>
            <FileText size={15} />
            论文
          </a>
          <a href={API_BASE_URL + '/Review_5.pdf'}>
            <BookOpen size={15} />
            复盘
          </a>
        </div>
      </div>
      {basket ? (
        <Basket />
      ) : (
        <>
          <div className="labTools">
            <select aria-label="股票" value={cfg.code} onChange={(e) => set('code', e.target.value)}>
              {Object.entries(pool.stocks)
                .sort()
                .map(([c, n]) => (
                  <option key={c} value={c}>
                    {n}　{c}
                  </option>
                ))}
            </select>
            <select aria-label="策略" value={cfg.mode} onChange={(e) => set('mode', e.target.value)}>
              {Object.entries(modes).map(([k, v]) => (
                <option key={k} value={k}>
                  {v}
                </option>
              ))}
            </select>
            {['start', 'end'].map((k) => (
              <select key={k} aria-label={k} value={cfg[k]} onChange={(e) => set(k, e.target.value)}>
                {pool.days.map((d) => (
                  <option key={d} disabled={k === 'start' ? d >= cfg.end : d <= cfg.start}>
                    {d}
                  </option>
                ))}
              </select>
            ))}
            <button onClick={() => setEdit(!edit)} aria-expanded={edit}>
              <SlidersHorizontal size={15} />
              参数设置
            </button>
            <button onClick={download} disabled={!run}>
              <Download size={15} />
              导出记录
            </button>
          </div>
          {edit && (
            <div className="panel labParams">
              {formFields.map(([k, t, min, max, step]) => {
                const scale = k === 'slip' ? 1 : 100
                return (
                  <label key={k}>
                    {t}{' '}
                    <b>
                      {Math.round(cfg[k] * scale)}
                      {scale === 1 ? ' bp' : '%'}
                    </b>
                    <input
                      type="range"
                      min={min}
                      max={max}
                      step={step}
                      value={Math.round(cfg[k] * scale)}
                      onChange={(e) => set(k, +e.target.value / scale)}
                    />
                  </label>
                )
              })}
              <button onClick={() => config({ ...cfg, ...pool.defaults, mode: 'full' })}>
                <RotateCcw size={15} />
                默认值
              </button>
            </div>
          )}
          {error && <p role="alert">{error}</p>}
          {run && p && (
            <>
              <Stats m={m} />
              <div className="labGrid">
                <Curve rows={rows} at={at} setAt={setAt} />
                <Ticket p={p} next={rows[at + 1]} />
              </div>
              <div className="labRow labPlayer">
                <button onClick={() => setAt(Math.max(0, at - 1))}>
                  <ChevronLeft size={16} />
                  前一天
                </button>
                <button
                  onClick={() => {
                    if (at === rows.length - 1) seek(0)
                    setPlay(!play)
                  }}
                >
                  {play ? <Pause size={15} /> : <Play size={15} />}
                  {play ? '暂停' : '逐日回放'}
                </button>
                <button onClick={() => setAt(Math.min(rows.length - 1, at + 1))}>
                  后一天
                  <ChevronRight size={16} />
                </button>
                <span>
                  {at + 1} / {rows.length}　·　点击曲线查看当日信号，B / S 标记实际成交
                </span>
                <small>{cfg.mode === 'kit' ? '仅 KiT 决策，投票供对照' : '红色买入 · 蓝色卖出'}</small>
              </div>
              <Evidence p={p} mode={cfg.mode} />
              <div className="panel labPad labTrades">
                <h2>
                  委托与成交{' '}
                  <small>
                    费用 ¥{num(m.fees)}　滑点 ¥{num(m.impact)}
                  </small>
                </h2>
                <div>
                  <table>
                    <thead>
                      <tr>
                        {['信号日', '执行日', '方向', '价格', '股数', '费用', '平仓损益', '触发原因'].map(
                          (v) => (
                            <th key={v}>{v}</th>
                          ),
                        )}
                      </tr>
                    </thead>
                    <tbody>
                      {rows.map(
                        (v, i) =>
                          v.tx && (
                            <tr
                              key={i}
                              onClick={() => {
                                setAt(i - 1)
                                document.querySelector('.labChart').scrollIntoView({ block: 'center' })
                              }}
                            >
                              <td>
                                <button>{v.tx.signal}</button>
                              </td>
                              <td>{v.day}</td>
                              <td className={v.tx.side}>{labels[v.tx.side]}</td>
                              <td>{v.tx.price?.toFixed(3) || '—'}</td>
                              <td>{v.tx.qty || '—'}</td>
                              <td>{v.tx.fee?.toFixed(2) || '—'}</td>
                              <td>{v.tx.pnl == null ? '—' : num(v.tx.pnl)}</td>
                              <td>{v.tx.blocked || v.tx.reason}</td>
                            </tr>
                          ),
                      )}
                    </tbody>
                  </table>
                </div>
                {!rows.some((r) => r.tx) && <p>区间内无委托，未平仓胜率不计。</p>}
              </div>
              <p>
                本金 100 万元 · 前复权价近似撮合 · 100 股整数手 · 双边佣金 2.5 bp（最低 5 元）与过户费 0.1 bp
                · 卖出印花税 5 bp · 滑点 {cfg.slip} bp / 边。区间结束按收盘估值。调参仅供探索。
              </p>
            </>
          )}
        </>
      )}
    </div>
  )
}
