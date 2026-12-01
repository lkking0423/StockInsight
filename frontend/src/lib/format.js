const priceFormatter = new Intl.NumberFormat('zh-CN', {
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
})

const compactFormatter = new Intl.NumberFormat('zh-CN', {
  maximumFractionDigits: 2,
})

export function formatPrice(value) {
  const number = Number(value)
  return Number.isFinite(number) ? priceFormatter.format(number) : '--'
}

export function formatPercent(value) {
  const number = Number(value)
  if (!Number.isFinite(number)) return '--'
  return `${number > 0 ? '+' : ''}${number.toFixed(2)}%`
}

export function formatVolume(shares) {
  const number = Number(shares)
  if (!Number.isFinite(number)) return '--'
  if (number >= 100_000_000) return `${compactFormatter.format(number / 100_000_000)} 亿股`
  if (number >= 10_000) return `${compactFormatter.format(number / 10_000)} 万股`
  return `${compactFormatter.format(number)} 股`
}

export function formatMarketCap(value) {
  const number = Number(value)
  if (!Number.isFinite(number)) return '--'
  if (number >= 1_000_000_000_000) {
    return `${compactFormatter.format(number / 1_000_000_000_000)} 万亿`
  }
  if (number >= 100_000_000) return `${compactFormatter.format(number / 100_000_000)} 亿`
  return `${compactFormatter.format(number)}`
}

export function formatDateTick(dateString) {
  if (!dateString || !dateString.includes('-')) return dateString ?? ''
  const [, month, day] = dateString.split('-')
  return `${month}/${day}`
}

export function formatUpdateTime(isoString) {
  if (!isoString) return '--'
  const date = new Date(isoString)
  if (Number.isNaN(date.getTime())) return '--'
  return new Intl.DateTimeFormat('zh-CN', {
    timeZone: 'Asia/Shanghai',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
    hour12: false,
  }).format(date)
}

export function formatDateTimeFull(date = new Date()) {
  return new Intl.DateTimeFormat('zh-CN', {
    timeZone: 'Asia/Shanghai',
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
    hour12: false,
  })
    .format(date)
    .replaceAll('/', '.')
}

export function movementClass(value) {
  const number = Number(value)
  if (number > 0) return 'is-up'
  if (number < 0) return 'is-down'
  return 'is-flat'
}

export function getPeriodReturn(history) {
  if (!Array.isArray(history) || history.length < 2) return 0
  const first = Number(history[0]?.close)
  const last = Number(history[history.length - 1]?.close)
  if (!first || !Number.isFinite(first) || !Number.isFinite(last)) return 0
  return ((last - first) / first) * 100
}

export function sliceHistory(history, days) {
  if (!Array.isArray(history)) return []
  return history.slice(-Math.max(2, days))
}

export function normalizeCode(raw) {
  if (typeof raw !== 'string') return null
  const match = raw
    .trim()
    .toUpperCase()
    .match(/^(?:(?:SH|SZ|BJ))?(\d{6})(?:\.(?:SH|SZ|BJ))?$/)
  return match ? match[1] : null
}
