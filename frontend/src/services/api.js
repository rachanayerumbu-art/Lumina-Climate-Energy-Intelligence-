import axios from 'axios'

const BASE = ''
const SELECTED_BUSINESS_KEY = 'wattwise.selectedBusinessId'
const LATEST_OPTIMIZATION_KEY = 'wattwise.latestOptimization'

export function getSelectedBusinessId() {
  return window.localStorage.getItem(SELECTED_BUSINESS_KEY) || ''
}

export function setSelectedBusinessId(businessId) {
  window.localStorage.setItem(SELECTED_BUSINESS_KEY, businessId)
  window.dispatchEvent(new CustomEvent('wattwise:selected-business-changed', {
    detail: businessId,
  }))
}

export function saveLatestOptimization(snapshot) {
  window.localStorage.setItem(LATEST_OPTIMIZATION_KEY, JSON.stringify(snapshot))
  window.dispatchEvent(new CustomEvent('wattwise:optimization-updated'))
}

export function getLatestOptimization() {
  const saved = window.localStorage.getItem(LATEST_OPTIMIZATION_KEY)
  return saved ? JSON.parse(saved) : null
}

export const api = {
  upload: (file, readingType) => {
    const fd = new FormData()
    fd.append('file', file)
    return axios.post(`${BASE}/api/meter/upload?reading_type=${encodeURIComponent(readingType)}`, fd)
  },
  uploads: () => axios.get(`${BASE}/api/meter/uploads`),
  getUpload: (uploadId) => axios.get(`${BASE}/api/meter/upload/${uploadId}`),
  analyze: (payload) => axios.post(`${BASE}/api/meter/analyze`, payload),
  summary: (uploadId) => axios.get(`${BASE}/api/meter/summary`, { params: uploadId ? { upload_id: uploadId } : {} }),
  patterns: (uploadId) => axios.get(`${BASE}/api/meter/patterns`, { params: uploadId ? { upload_id: uploadId } : {} }),
  detect: (params) => axios.post(`${BASE}/api/waste/detect`, null, { params }),
  findings: (uploadId) => axios.get(`${BASE}/api/waste/findings`, { params: uploadId ? { upload_id: uploadId } : {} }),
  report: (uploadId, format = 'json') =>
    axios.get(`${BASE}/api/waste/report`, { params: { ...(uploadId ? { upload_id: uploadId } : {}), format } }),
  health: () => axios.get(`${BASE}/api/health`),
  businessEnergySummary: (payload) => axios.post(`${BASE}/energy/summary`, payload),
  saveBusiness: (payload) => axios.post(`${BASE}/business`, payload),
  getBusiness: (businessId) => axios.get(`${BASE}/business/${businessId}`),
  simulateOptimization: (payload) => axios.post(`${BASE}/optimization/simulate`, payload),
  optimizationRecommendations: (payload) => axios.post(`${BASE}/optimization/recommendations`, payload),
  askAdvisor: (payload) => axios.post(`${BASE}/advisor/ask`, payload),
  askRecommendationAdvisor: (payload) => axios.post(`${BASE}/advisor/recommendations`, payload),
  getBillDetectiveTariff: (businessId) =>
    axios.get(`${BASE}/tariff/configure`, { params: { business_id: businessId } }),
  saveBillDetectiveTariff: (payload) => axios.post(`${BASE}/tariff/configure`, payload),
  analyzeBill: (payload) => axios.post(`${BASE}/bill/analyze`, payload),
  billHistory: (businessId, limit = 20) =>
    axios.get(`${BASE}/bill/history`, { params: { business_id: businessId, limit } }),
}
