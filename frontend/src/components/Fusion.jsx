import { useEffect, useState } from 'react'
import { ArrowUpRight, Download, FileText, Activity, Newspaper, FlaskConical } from 'lucide-react'
import { API_BASE_URL, getJson } from '../lib/api'
import './Fusion.css'

const base = '/api/v1/fusion'
const fmt = (n, d = 2) => n.toFixed(d)
const pct = n => fmt(n * 100) + '%'
const signed = (n, d = 2) => (n > 0 ? '+' : '') + fmt(n, d)
const color = n => n > .0005 ? 'is-up' : n < -.0005 ? 'is-down' : ''
const groups = { market: '行情', text: '文本', kit: 'KiT', cross: '交互项' }
const sets = { market: '仅行情', text: '仅文本', kit: '仅 KiT', marketText: '行情 + 文本', marketKit: '行情 + KiT', full: '三者融合' }

function Scenario({ data }) {
  const { scenario: { n, bands, up }, bar, paths } = data
  const [day, setDay] = useState(5)
  const [low, mid, high] = bands[day]
  const values = n > 4 ? bands.flat() : [bar.close, ...paths.flat()]
  const min = Math.min(...values), max = Math.max(...values)
  const x = i => 56 + i * 86
  const y = v => 155 - 132 * (v - min) / (max - min || 1)
  const line = col => bands.map((r, i) => x(i) + ',' + y(r[col]))
  return <section className="panel f-fan">
    <h2><Activity size={17}/>KiT 情景路径<small>{up} / {n} 条末价上涨</small></h2>
    <svg viewBox="0 0 518 194" role="img" aria-label={'未来五个交易日 ' + n + ' 条模拟路径，价格单位元'}>
      {[max, (min + max) / 2, min].map((v, i) => <g key={i}>
        <text x="1" y={y(v) + 4}>{fmt(v)}</text>
        <path d={'M56 ' + y(v) + ' h430'} stroke="#2a3548" strokeDasharray="3 4"/>
      </g>)}
      <path d={'M56 ' + y(bar.close) + ' h430'} stroke="#8f9cb1" strokeDasharray="4 4"/>
      {n > 4 ? <polygon points={[...line(0), ...line(2).reverse()].join(' ')} fill="#568ffb" opacity=".22"/> :
        paths.map((path, i) => <polyline key={i} fill="none" stroke="#5c85cd" opacity=".7"
          points={[bar.close, ...path].map((v, j) => x(j) + ',' + y(v)).join(' ')}/>)}
      <polyline points={line(1).join(' ')} stroke="#9cbfff" strokeWidth="2.6" fill="none"/>
      <path d={'M' + x(day) + ' 14 V161'} stroke="#8facdf" strokeDasharray="2 4"/>
      {bands.map((v, i) => <g key={i}>
        <circle cx={x(i)} cy={y(v[1])} r={i === day ? 5 : 3} fill="#a1c5ff"/>
        <text x={x(i)} y="184" textAnchor="middle">{i ? 'T+' + i : '收盘'}</text>
        <rect x={x(i) - 40} y="0" width="80" height="194" fill="transparent"
          onMouseEnter={() => setDay(i)} onClick={() => setDay(i)}/>
      </g>)}
    </svg>
    <div className="f-legend"><label>查看
      <select value={day} onChange={e => setDay(Number(e.target.value))} aria-label="路径交易日">
        {bands.map((_, i) => <option key={i} value={i}>{i ? 'T+' + i : '收盘'}</option>)}
      </select></label>
      <span>中位价 <b>{fmt(mid)}</b></span>
      {n > 4 && <span>Q05–Q95　{fmt(low)} ~ {fmt(high)}</span>}
    </div>
    <small>{n > 4 ? '阴影来自独立的 64 条演示路径。模型输入统一使用 4 条。' : '细线为 4 条模拟路径，粗线为中位价。小样本分位数不稳定。'}模拟占比不能代表真实上涨概率。</small>
  </section>
}

function Evidence({ data: { items, x, n } }) {
  return <section className="panel">
    <h2><Newspaper size={17}/>文本证据<small>近七天 · {n} 条</small></h2>
    <div className="f-numbers">
      <div><small>加权情感</small><b className={color(x.sent)}>{n ? signed(x.sent, 3) : '缺失'}</b></div>
      <div><small>事件强度</small><b>{fmt(x.impact, 3)}</b></div>
      <div><small>情感分歧</small><b>{n ? fmt(x.conflict, 3) : '—'}</b></div>
    </div>
    {!n && <p>当前时间窗内没有合格文本。缺失标记已开启，模型仍可读取盘面与路径特征。</p>}
    {items.map((a, i) => <a className="f-article" key={a.url} href={a.url} target="_blank" rel="noreferrer">
      <div><small>证据 {i+1}　{a.time.slice(5, 16)}　{a.source === 'news' ? '新闻' : '公告'} · {a.event}</small>
        <div>{a.title} <ArrowUpRight size={13}/></div></div>
      <div><b className={Math.abs(a.score) > .25 ? color(a.score) : ''}>{Math.abs(a.score) < .0005 ? '0.000' : signed(a.score, 3)}</b>
        <small>权重 {fmt(a.weight, 2)}</small></div>
    </a>)}
    <details><summary>情感和权重如何计算？</summary>
      <p>按北京时间 15:00 截断，取此前 168 小时的东方财富标题，去除重复报道。金融 BERT 的正面概率减负面概率为情感分。超过 +0.25 或低于 −0.25 时标记方向。标题语气可能与事件的实际影响不同。</p>
      <p>事件权重随时间衰减，每 24 至 96 小时减半。情感和分歧分别为加权均值与标准差，强度为 1 − exp(−权重总和)。这里展示权重最高的四条，并补充缺少的正负面例证。</p>
    </details>
  </section>
}

function Evaluation({ study }) {
  const [model, setModel] = useState('tree')
  return <section className="panel f-study">
    <div className="f-flex">
      <h2><FlaskConical size={18}/>滚动验证</h2>
      <div className="period">{Object.entries({ tree:'LightGBM', logit:'逻辑回归' }).map(([key, title]) =>
        <button key={key} aria-pressed={key === model} onClick={() => setModel(key)}>{title}</button>)}</div>
    </div>
    <p>{study.stocks} 只深市股票 · {study.n.toLocaleString()} 个有标签样本 · {study.active.toLocaleString()} 个样本有近期文本 · {study.evaluated.toLocaleString()} 次样本外预测</p>
    <div className="f-scroll">
      <table><thead><tr><th>输入特征</th><th>AUC ↑</th><th>准确率 ↑</th><th>F1 ↑</th><th>Brier ↓</th><th>Rank IC ↑</th></tr></thead>
        <tbody>{Object.entries(sets).map(([k, label]) => {
          const row = study[model][k]
          return <tr key={k}><td>{label}</td><td>{fmt(row.auc, 4)}</td><td>{pct(row.accuracy)}</td>
            <td>{fmt(row.f1, 4)}</td><td>{fmt(row.brier, 4)}</td><td>{row.rankIC == null ? '—' : signed(row.rankIC, 4)}</td></tr>
        })}</tbody>
      </table>
    </div>
    <p>加上文本和交互项后，AUC 相对「行情 + KiT」变化 {signed(study[model].full.auc - study[model].marketKit.auc, 4)}。验证集上涨占比 {pct(study.positive)}。预测期重叠，单期结果不能证明长期优势。</p>
    <details><summary>时间切分与指标说明</summary>
      <p>目标为第 5 个交易日收盘价高于当日。训练日期从 {study.start} 开始，按日期整体切分，同一天的股票不会分入不同集合。只训练验证开始前已知结果的样本。</p>
      {study.folds.map((f,i) => <p key={f.start}>第 {i+1} 轮　训练至 {f.trainEnd}（{f.train} 条），标签截至 {f.labelEnd}。验证 {f.start} 至 {f.end}（{f.size} 条）。</p>)}
      <p>AUC 衡量正负样本排序，0.5 对应随机水平。准确率和 F1 使用 0.5 阈值。Brier 衡量评分与二元结果的均方误差。Rank IC 为每日评分与后五日实际收益的截面秩相关均值。</p>
    </details>
  </section>
}

function Findings({ data }) {
  const { report, score, masked, effects, x } = data
  const max = Math.max(...Object.values(effects).map(Math.abs), .001)
  return <section className="panel f-verdict">
    <h2>场内外综合研判<small>LightGBM · T+5</small></h2>
    <div className="f-numbers">
      <div><small>上涨评分</small><strong>{pct(score)}</strong></div>
      <div><small>屏蔽文本后</small><b>{pct(masked)}</b></div>
      <div><small>变化 / 百分点</small><b>{signed(100 * (score - masked))}</b></div>
    </div>
    <p>{report.lead}</p>
    <div className="f-comment"><span className="is-up">支持因素</span><div>{report.bull}</div></div>
    <div className="f-comment"><span className="is-down">风险因素</span><div>{report.bear}</div></div>
    <details open><summary>评分由哪些因素推动？</summary>
      {Object.entries(groups).map(([k,label]) => {
        const val = effects[k], w = 50 * Math.abs(val) / max
        return <div className="f-bar" key={k}><span>{label}</span>
          <div><i style={{ width:w+'%', left:(val >= 0 ? 50 : 50-w)+'%', background:val > 0 ? '#ff7788' : '#41cbb2' }}/></div>
          <span>{signed(val, 3)}</span></div>
      })}
      <small>各组贡献以对数几率计。加上基准值 {signed(data.bias,3)} 后经 sigmoid 得到评分。屏蔽实验单独把文本设为缺失，并将交互项清零。</small>
    </details>
    <small>{x.missing ? '该股缺少近期文本。' : ''}评分未经校准，仅用于课程实验。</small>
  </section>
}

export default function Fusion({ code }) {
  const [list, setList] = useState([])
  const [data, setData] = useState(null)
  const [error, setError] = useState('')
  useEffect(() => {
    const controller = new AbortController()
    const options = {signal:controller.signal}
    setError('')
    setData(null)
    async function load() {
      const { payload } = await getJson(base, options)
      if (controller.signal.aborted) return
      setList(payload)
      if (!payload.some(r => r.code === code)) throw new Error(code + ' 未纳入本次实验，请从列表选择样本。')
      const res = await getJson(base + '/' + encodeURIComponent(code), options)
      if (!controller.signal.aborted) setData(res.payload)
    }
    load().catch(e => { if (!controller.signal.aborted) setError(e.message) })
    return () => controller.abort()
  }, [code])
  const active = data?.x.code === code && data
  return <div className="fusion">
    <div className="f-head f-flex">
      <div className="f-title"><h1>智能研判</h1>
        <select aria-label="研判股票" value={code} onChange={e => { location.href = '?q=' + e.target.value + '#fusion' }}>
          {!active && !list.some(r => r.code === code) && <option value={code} disabled>选择样本</option>}
          {list.map(r => <option key={r.code} value={r.code}>{r.name}　{r.code}</option>)}
        </select>
        {active && <small>历史快照 · {data.x.day} 15:00 北京时间</small>}
      </div>
      {active && <div className="f-links">
        <a target="_blank" rel="noreferrer" href={API_BASE_URL + base + '/paper.pdf'}><FileText size={15}/>课程论文</a>
        <a href={API_BASE_URL + base + '/' + code + '/report'}><Download size={15}/>下载个股报告</a>
      </div>}
    </div>
    {error ? <div className="notice panel" role="alert">{error}<a href="?q=002594#fusion">查看比亚迪</a></div> :
      !active ? <div className="notice">读取研究快照…</div> :
      <div className="f-grid">
        <Findings data={data}/>
        <div className="f-stack">
          <Scenario data={data}/>
          <section className="panel"><h2>同期盘面<small>腾讯财经 · 前复权</small></h2>
            <p>{data.report.market}</p><small>{data.report.kit}</small>
          </section>
        </div>
        <Evidence data={data}/>
        <Evaluation study={data.study}/>
      </div>}
  </div>
}
