import axios from 'axios'

const BASE = ''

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
}
