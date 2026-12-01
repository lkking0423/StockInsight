import {
  BarChart3,
  CircleDollarSign,
  Gauge,
  Info,
  Landmark,
  TrendingDown,
  TrendingUp,
} from 'lucide-react'
import {
  formatMarketCap,
  formatPercent,
  formatPrice,
  formatUpdateTime,
  formatVolume,
  movementClass,
} from '../lib/format'
import PriceChart from './PriceChart'

function MetricCard({ icon: Icon, label, value, meta }) {
  return (
    <article className="metric-card">
      <div className="metric-icon">
        <Icon size={16} strokeWidth={1.8} />
      </div>
      <div>
        <span className="metric-label">{label}</span>
        <strong className="metric-value">{value}</strong>
        {meta && <span className="metric-meta">{meta}</span>}
      </div>
    </article>
  )
}

export default function StockDashboard({ stock }) {
  const direction = movementClass(stock.change_percent)
  const DirectionIcon = stock.change_percent >= 0 ? TrendingUp : TrendingDown
  const amplitude = ((stock.high - stock.low) / stock.prev_close) * 100
  const isUp = stock.change_percent >= 0

  return (
    <section className="dashboard" aria-label={`${stock.name} 模拟行情详情`}>
      <div className="dashboard-topline">
        <span className="mock-badge">
          <span className="mock-dot" />
          SIMULATED · 模拟数据
        </span>
        <span className="updated-at">UPDATED {formatUpdateTime(stock.updated_at)}</span>
      </div>

      <header className="quote-head">
        <div className="stock-identity">
          <span className="exchange-tag">
            {stock.exchange} · A-SHARE
          </span>
          <div className="stock-title-row">
            <h2>{stock.name}</h2>
            <span className="stock-code">{stock.code}</span>
          </div>
          <p>后端 Mock 数据集 · 仅用于课程演示</p>
        </div>

        <div className="price-block">
          <span className="price-caption">LAST PRICE / 最新价</span>
          <div className={`price-row ${direction}`}>
            <span className="currency">¥</span>
            <strong>{formatPrice(stock.price)}</strong>
            <span className={`change-chip ${direction}`}>
              <DirectionIcon size={15} strokeWidth={2.2} />
              {formatPercent(stock.change_percent)}
            </span>
          </div>
          <span className="prev-close">昨收 ¥ {formatPrice(stock.prev_close)}</span>
        </div>
      </header>

      <div className="metrics-grid">
        <MetricCard
          icon={BarChart3}
          label="成交量 / VOLUME"
          value={formatVolume(stock.volume)}
          meta={`${stock.volume.toLocaleString('zh-CN')} 股`}
        />
        <MetricCard
          icon={Gauge}
          label="换手率 / TURNOVER"
          value={`${stock.turnover_rate.toFixed(2)}%`}
          meta="模拟换手水平"
        />
        <MetricCard
          icon={CircleDollarSign}
          label="总市值 / MARKET CAP"
          value={formatMarketCap(stock.market_cap)}
          meta="模拟总市值"
        />
        <MetricCard
          icon={Landmark}
          label="日内振幅 / RANGE"
          value={`${amplitude.toFixed(2)}%`}
          meta={`¥ ${formatPrice(stock.low)} — ${formatPrice(stock.high)}`}
        />
      </div>

      <div className="dashboard-body">
        <PriceChart history={stock.history} />

        <aside className="panel snapshot-panel" aria-labelledby="snapshot-title">
          <div className="panel-heading">
            <div>
              <span className="panel-kicker">MARKET SNAPSHOT</span>
              <h3 id="snapshot-title">行情快照</h3>
            </div>
            <span className={`direction-mark ${isUp ? 'is-up' : 'is-down'}`}>
              {isUp ? 'BULL' : 'BEAR'}
            </span>
          </div>

          <dl className="snapshot-list">
            <div>
              <dt>今开</dt>
              <dd>¥ {formatPrice(stock.open)}</dd>
            </div>
            <div>
              <dt>昨收</dt>
              <dd>¥ {formatPrice(stock.prev_close)}</dd>
            </div>
            <div>
              <dt>最高</dt>
              <dd className="is-up">¥ {formatPrice(stock.high)}</dd>
            </div>
            <div>
              <dt>最低</dt>
              <dd className="is-down">¥ {formatPrice(stock.low)}</dd>
            </div>
            <div>
              <dt>成交量</dt>
              <dd>{formatVolume(stock.volume)}</dd>
            </div>
            <div>
              <dt>涨跌额</dt>
              <dd className={direction}>
                {stock.price - stock.prev_close >= 0 ? '+' : ''}
                {formatPrice(stock.price - stock.prev_close)}
              </dd>
            </div>
          </dl>

          <div className="snapshot-foot">
            <span className="pulse-dot" />
            <span>API 响应正常 · HTTP 200</span>
          </div>
        </aside>
      </div>

      <div className="dashboard-disclaimer">
        <Info size={14} />
        <span>{stock.disclaimer}</span>
        <code>{stock.data_source}</code>
      </div>
    </section>
  )
}
