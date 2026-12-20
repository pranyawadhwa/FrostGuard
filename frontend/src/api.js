const BASE = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/$/, '')

export async function request(path, options = {}) {
  const response = await fetch(`${BASE}${path}`, {
    ...options,
    headers: { ...(options.body ? { 'Content-Type': 'application/json' } : {}), ...options.headers },
  })
  if (!response.ok) {
    let detail = `Request failed (${response.status})`
    try { const data = await response.json(); detail = typeof data.detail === 'string' ? data.detail : JSON.stringify(data.detail || data) } catch { /* use status message */ }
    throw new Error(detail)
  }
  return response.status === 204 ? null : response.json()
}
export const api = {
  config: () => request('/api/config'), villages: () => request('/api/villages'),
  options: () => request('/api/options'), status: () => request('/api/status'),
  weather: () => request('/api/weather'),
  weatherFor: id => request(`/api/weather/${id}`),
  farmers: () => request('/api/farmers'), alerts: () => request('/api/alerts'),
  assessments: () => request('/api/assessments'),
  register: body => request('/api/farmers', { method: 'POST', body: JSON.stringify(body) }),
  assess: body => request('/api/assessments', { method: 'POST', body: JSON.stringify(body) }),
  voice: body => request('/api/voice', { method: 'POST', body: JSON.stringify(body) }),
  sms: (alertId, farmerId) => request(`/api/alerts/${alertId}/sms`, { method: 'POST', body: JSON.stringify({ farmer_id: farmerId }) }),
  feedback: body => request('/api/feedback', { method: 'POST', body: JSON.stringify(body) }),
}
