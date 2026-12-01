import { useMemo, useState } from 'react'
import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import {
  formatDateTick,
  formatPercent,
  formatPrice,
  getPeriodReturn,
  sliceHistory,
} from '../lib/format'

function ChartTooltip({ active, payload }) {
  if (!active || !payload?.length) return null
  const point = payload[0].payload
  return (
    <div className="chart-tooltip">
      <span className="chart-tooltip-date">{point.date}</span>
      <strong>¥ {formatPrice(point.close)}</strong>
      <span>模拟收盘价</span>
    </div>
  )
}

export default function PriceChart({ history }) {
  const [range, setRange] = useState(90)
  const data = useMemo(() => sliceHistory(history, range), [history, range])
  const periodReturn = getPeriodReturn(data)
  const lineColor = periodReturn >= 0 ? '#ff6478' : '#36e6a4'
  const gradientId = `price-fill-${range}`

  return (
    <section className="panel chart-panel" aria-labelledby="price-chart-title">
      <div className="panel-heading">
        <div>
          <span className="panel-kicker">PRICE ACTION / 模拟走势</span>
          <h3 id="price-chart-title">历史收盘价</h3>
        </div>
        <div className="range-toggle" role="group" aria-label="选择走势图时间范围">
          {[30, 90].map((days) => (
            <button
              key={days}
              type="button"
              className={range === days ? 'is-active' : ''}
              aria-pressed={range === days}
              onClick={() => setRange(days)}
            >
              {days === 30 ? '1M' : '3M'}
            </button>
          ))}
        </div>
      </div>

      <div className="chart-canvas">
        <ResponsiveContainer width="100%" height="100%">
          <AreaChart data={data} margin={{ top: 12, right: 4, left: 0, bottom: 0 }}>
            <defs>
              <linearGradient id={gradientId} x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor={lineColor} stopOpacity={0.24} />
                <stop offset="72%" stopColor={lineColor} stopOpacity={0.03} />
                <stop offset="100%" stopColor={lineColor} stopOpacity={0} />
              </linearGradient>
            </defs>
            <CartesianGrid
              stroke="rgba(148, 174, 195, 0.12)"
              strokeDasharray="2 7"
              vertical={false}
            />
            <XAxis
              dataKey="date"
              axisLine={false}
              tickLine={false}
              minTickGap={38}
              tick={{ fill: '#687b8b', fontSize: 10, fontFamily: 'Consolas, monospace' }}
              tickFormatter={formatDateTick}
              dy={8}
            />
            <YAxis
              orientation="right"
              axisLine={false}
              tickLine={false}
              width={52}
              tickCount={5}
              domain={['auto', 'auto']}
              tick={{ fill: '#687b8b', fontSize: 10, fontFamily: 'Consolas, monospace' }}
              tickFormatter={(value) => Number(value).toFixed(0)}
            />
            <Tooltip
              content={<ChartTooltip />}
              cursor={{ stroke: 'rgba(212, 230, 241, 0.28)', strokeDasharray: '3 4' }}
            />
            <Area
              type="monotone"
              dataKey="close"
              stroke={lineColor}
              strokeWidth={2.2}
              fill={`url(#${gradientId})`}
              dot={false}
              activeDot={{
                r: 4,
                fill: lineColor,
                stroke: '#071016',
                strokeWidth: 3,
              }}
              animationDuration={650}
            />
          </AreaChart>
        </ResponsiveContainer>
      </div>

      <div className="chart-legend">
        <span className="legend-key">
          <i style={{ background: lineColor }} />
          收盘价 · 模拟
        </span>
        <span className={periodReturn >= 0 ? 'is-up' : 'is-down'}>
          区间 {formatPercent(periodReturn)}
        </span>
      </div>
    </section>
  )
}
