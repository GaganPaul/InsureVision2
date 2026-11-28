const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || '/api/v1').replace(/\/$/, '')
const TOKEN_KEY = 'iv-access-token'
let accessToken = null

export function getAccessToken() {
  if (accessToken) return accessToken
  try {
    accessToken = localStorage.getItem(TOKEN_KEY)
  } catch {
    accessToken = null
  }
  return accessToken
}

export function setAccessToken(token) {
  accessToken = token || null
  try {
    if (accessToken) localStorage.setItem(TOKEN_KEY, accessToken)
    else localStorage.removeItem(TOKEN_KEY)
  } catch {
    // The current page session can still use the in-memory token.
  }
}

async function request(path, options = {}) {
  const headers = new Headers(options.headers)
  headers.set('Accept', 'application/json')
  if (options.body !== undefined && !(options.body instanceof FormData)) {
    headers.set('Content-Type', 'application/json')
  }
  const token = getAccessToken()
  if (token) headers.set('Authorization', `Bearer ${token}`)

  const response = await fetch(`${API_BASE_URL}${path}`, { ...options, headers })
  const text = await response.text()
  let data
  try {
    data = text ? JSON.parse(text) : null
  } catch {
    data = text
  }

  if (!response.ok) {
    const detail = data?.detail
    const message = typeof detail === 'string'
      ? detail
      : Array.isArray(detail)
        ? detail.map(item => item.msg).join(', ')
        : `Request failed (${response.status})`
    const error = new Error(message)
    error.status = response.status
    throw error
  }
  return data
}

async function requestBlob(path) {
  const headers = new Headers()
  const token = getAccessToken()
  if (token) headers.set('Authorization', `Bearer ${token}`)
  const response = await fetch(`${API_BASE_URL}${path}`, { headers })
  if (!response.ok) {
    let message = `Request failed (${response.status})`
    try {
      const data = await response.json()
      if (typeof data.detail === 'string') message = data.detail
    } catch {
      // Keep the HTTP status as the surfaced error.
    }
    throw new Error(message)
  }
  return response.blob()
}

const json = body => JSON.stringify(body)
const idPath = id => encodeURIComponent(id)

export const api = {
  auth: {
    signup: body => request('/auth/signup', { method: 'POST', body: json(body) }),
    login: body => request('/auth/login', { method: 'POST', body: json(body) }),
    me: () => request('/auth/me'),
    logout: () => request('/auth/logout', { method: 'POST' }),
  },
  dashboard: () => request('/dashboard'),
  incidents: {
    list: () => request('/incidents?limit=50'),
    simulate: body => request('/incidents/simulate', { method: 'POST', body: json(body) }),
    analysis: id => request(`/analysis/${idPath(id)}`),
    report: id => request(`/reports/${idPath(id)}`),
    downloadReport: (id, format = 'pdf') => requestBlob(`/reports/${idPath(id)}/download?format=${encodeURIComponent(format)}`),
  },
  insurance: {
    list: () => request('/insurance'),
    create: body => request('/insurance', { method: 'POST', body: json(body) }),
    update: (id, body) => request(`/insurance/${idPath(id)}`, { method: 'PUT', body: json(body) }),
    delete: id => request(`/insurance/${idPath(id)}`, { method: 'DELETE' }),
  },
  contacts: {
    list: () => request('/contacts'),
    create: body => request('/contacts', { method: 'POST', body: json(body) }),
    update: (id, body) => request(`/contacts/${idPath(id)}`, { method: 'PUT', body: json(body) }),
    delete: id => request(`/contacts/${idPath(id)}`, { method: 'DELETE' }),
  },
  sos: {
    list: () => request('/sos'),
    create: body => request('/sos', { method: 'POST', body: json(body) }),
  },
  assistance: {
    list: () => request('/assistance'),
    create: body => request('/assistance', { method: 'POST', body: json(body) }),
    update: (id, status) => request(`/assistance/${idPath(id)}`, { method: 'PATCH', body: json({ status }) }),
  },
  services: () => request('/services'),
  chat: (message, incidentId) => request('/chat', {
    method: 'POST',
    body: json({ message, ...(incidentId ? { incident_id: incidentId } : {}) }),
  }),
  vision: {
    analyzeImages: (files, incidentId) => {
      const body = new FormData()
      files.forEach(file => body.append('files', file))
      if (incidentId) body.append('incident_id', incidentId)
      return request('/vision/analyze-images', { method: 'POST', body })
    },
    assessments: incidentId => request(
      `/vision?limit=50${incidentId ? `&incident_id=${idPath(incidentId)}` : ''}`,
    ),
    image: id => requestBlob(`/vision/${idPath(id)}/image`),
  },
}
