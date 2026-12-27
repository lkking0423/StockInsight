const configuredBase = import.meta.env.VITE_API_BASE_URL ?? (import.meta.env.PROD ? '' : 'http://127.0.0.1:8000')

export const API_BASE_URL = configuredBase.replace(/\/+$/, '')

export class ApiError extends Error {
  constructor(message, { status = 0, payload = null, cause = null } = {}) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.payload = payload
    this.cause = cause
  }
}

function messageFromPayload(payload, status) {
  const detail = payload?.detail
  if (typeof detail === 'string') return detail
  if (detail?.message) return detail.message
  if (status === 404) return '未找到该股票代码，请检查后重试。'
  if (status >= 500) return '后端服务暂时不可用，请稍后重试。'
  return `请求失败（HTTP ${status}），请稍后重试。`
}

export async function getJson(path, { signal } = {}) {
  let response

  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      method: 'GET',
      headers: { Accept: 'application/json' },
      signal,
    })
  } catch (error) {
    if (error?.name === 'AbortError') throw error
    throw new ApiError(
      '无法连接后端服务，请检查网络后重试。',
      { status: 0, cause: error },
    )
  }

  let payload = null
  try {
    payload = await response.json()
  } catch (error) {
    if (error?.name === 'AbortError') throw error
    // A non-JSON gateway/proxy response is handled by the status branch below.
  }

  if (!response.ok) {
    throw new ApiError(messageFromPayload(payload, response.status), {
      status: response.status,
      payload,
    })
  }

  return { payload, status: response.status }
}

export async function fetchStock(code, options) {
  const { payload, status } = await getJson(`/api/stock/${encodeURIComponent(code)}`, options)
  if (!Array.isArray(payload?.history)) {
    throw new ApiError('后端返回的数据格式不完整，请检查 API 响应。', {
      status,
      payload,
    })
  }

  return payload
}

export async function fetchIntel(query, options) {
  const params = new URLSearchParams({ q: query })
  const { payload, status } = await getJson(`/api/v1/intel?${params}`, options)
  if (!Array.isArray(payload?.items)) {
    throw new ApiError('资讯响应格式不完整，请稍后重试。', { status, payload })
  }
  return payload
}

export async function fetchMarket(code, period, signal, limit = 300) {
  const { payload } = await getJson(
    `/api/v1/market/${encodeURIComponent(code)}?period=${period}&limit=${limit}`, { signal },
  )
  if (payload?.is_mock !== false || payload.code !== code || payload.period !== period || !payload.bars?.length) {
    throw new ApiError('行情数据不完整，请稍后重试。')
  }
  return payload
}
