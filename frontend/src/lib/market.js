import { normalizeCode } from './format'

export const symbols = {
  '002594': '比亚迪', '600519': '贵州茅台', '300750': '宁德时代',
  '601318': '中国平安', '000001': '平安银行', '000858': '五粮液',
  '600036': '招商银行', '688981': '中芯国际', '601899': '紫金矿业',
  '000651': '格力电器', '000300': '沪深300',
}
export const defaults = ['002594', '600519', '300750', '601318', '000001']

export function resolveCode(query) {
  const code = normalizeCode(query)
  if (code) {
    const exchange = code === '000300' || code.startsWith('6') ? 'SH' : 'SZ'
    return [...query.toUpperCase().matchAll(/SH|SZ|BJ/g)].every(m => m[0] === exchange) ? code : null
  }
  return Object.keys(symbols).find(k => symbols[k] === query.trim())
}

export function percent(data) {
  return data.prev_close ? 100 * (data.bars.at(-1).close / data.prev_close - 1) : null
}

export function compare(asset, index) {
  const lookup = new Map(index.filter(b => b.complete).map(b => [b.time, b.close]))
  const pairs = asset.filter(b => b.complete && lookup.has(b.time))
  if (pairs.length < 2) return null
  const first = pairs[0]
  return {
    from: first.time, to: pairs.at(-1).time,
    stock: pairs.map(b => 100 * (b.close / first.close - 1)),
    index: pairs.map(b => 100 * (lookup.get(b.time) / lookup.get(first.time) - 1)),
  }
}

export function lots(n) {
  if (n >= 1e8) return (n / 1e8).toFixed(2) + '亿'
  if (n >= 1e4) return (n / 1e4).toFixed(2) + '万'
  return n.toLocaleString('zh-CN')
}
