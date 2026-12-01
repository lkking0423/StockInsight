import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError, fetchStock } from './api'
import {
  formatMarketCap,
  formatPercent,
  formatVolume,
  getPeriodReturn,
  movementClass,
  normalizeCode,
  sliceHistory,
} from './format'

const validPayload = {
  code: '600519',
  name: '贵州茅台',
  price: 1588,
  change_percent: 1.63,
  volume: 2_845_600,
  history: [
    { date: '2026-11-28', close: 1560 },
    { date: '2026-11-29', close: 1588 },
  ],
}

describe('fetchStock', () => {
  beforeEach(() => {
    vi.stubGlobal('fetch', vi.fn())
  })

  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('requests the correct endpoint and returns JSON', async () => {
    fetch.mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => validPayload,
    })

    const result = await fetchStock('600519')

    expect(fetch).toHaveBeenCalledTimes(1)
    expect(fetch.mock.calls[0][0]).toContain('/api/stock/600519')
    expect(result.name).toBe('贵州茅台')
  })

  it('surfaces the backend 404 message', async () => {
    fetch.mockResolvedValue({
      ok: false,
      status: 404,
      json: async () => ({
        detail: {
          error: 'stock_not_found',
          message: '未找到股票代码“999999”。',
        },
      }),
    })

    await expect(fetchStock('999999')).rejects.toMatchObject({
      name: 'ApiError',
      status: 404,
      message: '未找到股票代码“999999”。',
    })
  })

  it('turns a network failure into a friendly ApiError', async () => {
    fetch.mockRejectedValue(new TypeError('Failed to fetch'))

    await expect(fetchStock('600519')).rejects.toBeInstanceOf(ApiError)
    await expect(fetchStock('600519')).rejects.toThrow('无法连接后端服务')
  })
})

describe('format helpers', () => {
  it('normalizes common A-share code forms', () => {
    expect(normalizeCode('600519')).toBe('600519')
    expect(normalizeCode('600519.SH')).toBe('600519')
    expect(normalizeCode('sh600519')).toBe('600519')
    expect(normalizeCode('12345')).toBeNull()
    expect(normalizeCode('')).toBeNull()
  })

  it('formats quote values for a Chinese terminal UI', () => {
    expect(formatVolume(2_845_600)).toBe('284.56 万股')
    expect(formatMarketCap(1_990_000_000_000)).toBe('1.99 万亿')
    expect(formatPercent(1.234)).toBe('+1.23%')
    expect(formatPercent(-0.5)).toBe('-0.50%')
    expect(movementClass(0)).toBe('is-flat')
  })

  it('slices history without mutating the source and computes return', () => {
    const history = Array.from({ length: 90 }, (_, index) => ({
      date: `day-${index}`,
      close: 100 + index,
    }))
    expect(sliceHistory(history, 30)).toHaveLength(30)
    expect(history).toHaveLength(90)
    expect(getPeriodReturn(validPayload.history)).toBeCloseTo(1.7949, 3)
  })
})
