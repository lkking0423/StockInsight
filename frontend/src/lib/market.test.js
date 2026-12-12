import { describe, expect, it, vi } from 'vitest'
import { compare, resolveCode, percent, lots } from './market'
import { fetchMarket } from './api'

describe('market', () => {
  it('matches common names and rejects mismatched exchange suffixes', () => {
    expect(resolveCode('比亚迪')).toBe('002594')
    expect(resolveCode('sh600519')).toBe('600519')
    expect(resolveCode('002594.SH')).toBeNull()
    expect(resolveCode('000300.SH')).toBe('000300')
  })
  it('uses only common closed dates and normalizes to the first', () => {
    const series = values => values.map((close, time) => ({ time, close, complete: time !== 4 }))
    const a = series([5, 10, 9, 12, 13])
    const b = series([10, 20, 23, 25, 30]).filter(d => d.time !== 0 && d.time !== 2)
    const result = compare(a, b)
    expect(result.stock).toHaveLength(2)
    expect(result.stock[1]).toBeCloseTo(20)
    expect(result.index).toEqual([0, 25])
    expect(compare(a, [])).toBeNull()
  })
  it('keeps lots and previous close separate from historic prices', () => {
    expect(lots(332167)).toBe('33.22万')
    expect(percent({ bars: [{ close: 73.36 }], prev_close: 72.69 })).toBeCloseTo(0.92)
  })
  it('refuses simulated quotes on the market screen', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => ({ ok: true, json: async () =>
      ({ code: '002594', period: 'day', bars: [{}], is_mock: true }) })))
    try {
      await expect(fetchMarket('002594', 'day')).rejects.toThrow('行情数据不完整')
    } finally { vi.unstubAllGlobals() }
  })
})
