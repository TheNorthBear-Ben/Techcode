import axios from 'axios'

const api = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || 'http://localhost:5001',
  timeout: 300000,
  headers: { 'Content-Type': 'application/json' }
})

api.interceptors.request.use(
  config => config,
  error => {
    console.error('[Beemint API] Request error:', error)
    return Promise.reject(error)
  }
)

api.interceptors.response.use(
  response => {
    const data = response.data
    if (data && data.success === false) {
      return Promise.reject(new Error(data.error || 'API error'))
    }
    return data
  },
  error => {
    if (error.code === 'ECONNABORTED') {
      return Promise.reject(new Error('Request timeout — the hive is busy, please try again.'))
    }
    if (error.message === 'Network Error') {
      return Promise.reject(new Error('Network error — cannot reach the Beemint server.'))
    }
    const msg = error.response?.data?.error || error.message
    return Promise.reject(new Error(msg))
  }
)

export async function requestWithRetry(fn, retries = 3, delay = 1000) {
  for (let i = 0; i < retries; i++) {
    try {
      return await fn()
    } catch (err) {
      if (i === retries - 1) throw err
      await new Promise(r => setTimeout(r, delay * Math.pow(2, i)))
    }
  }
}

// ── Graph / Project ──────────────────────────────────────────────────────────
export const graphApi = {
  generateOntology: (formData) =>
    api.post('/api/graph/ontology/generate', formData, {
      headers: { 'Content-Type': 'multipart/form-data' }
    }),
  buildGraph: (data) => api.post('/api/graph/build', data),
  getTaskStatus: (taskId) => api.get(`/api/graph/task/${taskId}`),
  getProject: (projectId) => api.get(`/api/graph/project/${projectId}`),
  listProjects: () => api.get('/api/graph/projects'),
  deleteProject: (projectId) => api.delete(`/api/graph/project/${projectId}`),
  getGraphData: (graphId) => api.get(`/api/graph/data/${graphId}`)
}

// ── Simulation ───────────────────────────────────────────────────────────────
export const simulationApi = {
  create: (data) => api.post('/api/simulation/create', data),
  prepare: (data) => api.post('/api/simulation/prepare', data),
  getPrepareStatus: (data) => api.post('/api/simulation/prepare/status', data),
  get: (simulationId) => api.get(`/api/simulation/${simulationId}`),
  list: () => api.get('/api/simulation/list'),
  history: () => api.get('/api/simulation/history'),
  getProfiles: (simulationId) => api.get(`/api/simulation/${simulationId}/profiles`),
  getProfilesRealtime: (simulationId) => api.get(`/api/simulation/${simulationId}/profiles/realtime`),
  getConfig: (simulationId) => api.get(`/api/simulation/${simulationId}/config`),
  getConfigRealtime: (simulationId) => api.get(`/api/simulation/${simulationId}/config/realtime`),
  start: (data) => api.post('/api/simulation/start', data),
  stop: (data) => api.post('/api/simulation/stop', data),
  getRunStatus: (simulationId) => api.get(`/api/simulation/${simulationId}/run-status`),
  getRunStatusDetail: (simulationId) => api.get(`/api/simulation/${simulationId}/run-status/detail`),
  getActions: (simulationId, params) => api.get(`/api/simulation/${simulationId}/actions`, { params }),
  getTimeline: (simulationId) => api.get(`/api/simulation/${simulationId}/timeline`),
  getAgentStats: (simulationId) => api.get(`/api/simulation/${simulationId}/agent-stats`),
  getPosts: (simulationId, params) => api.get(`/api/simulation/${simulationId}/posts`, { params }),
  getComments: (simulationId, params) => api.get(`/api/simulation/${simulationId}/comments`, { params }),
  interview: (data) => api.post('/api/simulation/interview', data),
  interviewBatch: (data) => api.post('/api/simulation/interview/batch', data),
  interviewAll: (data) => api.post('/api/simulation/interview/all', data),
  interviewHistory: (data) => api.post('/api/simulation/interview/history', data),
  envStatus: (data) => api.post('/api/simulation/env-status', data),
  closeEnv: (data) => api.post('/api/simulation/close-env', data),
  getEntities: (graphId) => api.get(`/api/simulation/entities/${graphId}`),
  generateProfiles: (data) => api.post('/api/simulation/generate-profiles', data)
}

// ── Report ───────────────────────────────────────────────────────────────────
export const reportApi = {
  generate: (data) => api.post('/api/report/generate', data),
  getGenerateStatus: (data) => api.post('/api/report/generate/status', data),
  get: (reportId) => api.get(`/api/report/${reportId}`),
  bySimulation: (simulationId) => api.get(`/api/report/by-simulation/${simulationId}`),
  list: (params) => api.get('/api/report/list', { params }),
  download: (reportId) => api.get(`/api/report/${reportId}/download`),
  delete: (reportId) => api.delete(`/api/report/${reportId}`),
  chat: (data) => api.post('/api/report/chat', data),
  getProgress: (reportId) => api.get(`/api/report/${reportId}/progress`),
  getSections: (reportId) => api.get(`/api/report/${reportId}/sections`),
  getSection: (reportId, index) => api.get(`/api/report/${reportId}/section/${index}`),
  check: (simulationId) => api.get(`/api/report/check/${simulationId}`),
  getAgentLog: (reportId) => api.get(`/api/report/${reportId}/agent-log`),
  getConsoleLog: (reportId) => api.get(`/api/report/${reportId}/console-log`)
}

export default api
