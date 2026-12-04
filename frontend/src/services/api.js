import axios from 'axios';

const api = axios.create({
  baseURL: '/api',
  headers: {
    'Content-Type': 'application/json',
  },
});

export const dashboardApi = {
  getStats: (accountId) =>
    api.get('/dashboard/stats', { params: accountId ? { account_id: accountId } : {} }),
};

export const queueApi = {
  getQueue: (accountId, includeFailed = true) =>
    api.get('/queue', {
      params: {
        ...(accountId ? { account_id: accountId } : {}),
        include_failed: includeFailed,
      },
    }),
  start: () => api.post('/queue/start'),
  pause: () => api.post('/queue/pause'),
  resume: () => api.post('/queue/resume'),
  retry: (jobId) => api.post(`/queue/${jobId}/retry`),
  reschedule: (jobId, scheduled_at) => api.post(`/queue/${jobId}/reschedule`, { scheduled_at }),
  reorder: (account_id, ordered_job_ids) => api.post('/queue/reorder', { account_id, ordered_job_ids }),
};

export const settingsApi = {
  getSettings: (accountId) =>
    api.get('/settings', { params: accountId ? { account_id: accountId } : {} }),
  updateSettings: (data, accountId) =>
    api.patch('/settings', data, { params: accountId ? { account_id: accountId } : {} }),
};

export const videosApi = {
  list: (params) => api.get('/videos', { params }),
  scanFolder: (folder_path) => api.post('/videos/scan', { folder_path }),
  inspectFile: (file_path) => api.post('/videos/inspect', { file_path }),
  get: (id) => api.get(`/videos/${id}`),
  update: (id, data) => api.patch(`/videos/${id}`, data),
  delete: (id) => api.delete(`/videos/${id}`),
};

export const importsApi = {
  list: (accountId) =>
    api.get('/imports', { params: accountId ? { account_id: accountId } : {} }),
  get: (id) => api.get(`/imports/${id}`),
  generateTemplate: (folder_path) =>
    api.post('/imports/template', { folder_path }, { responseType: 'blob' }),
  previewCsv: (formData) =>
    api.post('/imports/preview', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    }),
  confirmCsv: (formData) =>
    api.post('/imports/csv', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    }),
};

export const historyApi = {
  list: (params) => api.get('/history', { params }),
  get: (id) => api.get(`/history/${id}`),
};

export const accountsApi = {
  getStatus: () => api.get('/accounts/status'),
  connect: (login_mode) => api.get('/accounts/connect', { params: login_mode ? { login_mode } : {} }),
  connectWithToken: (payload) => api.post('/accounts/connect-token', payload),
  pause: (id) => api.post(`/accounts/${id}/pause`),
  resume: (id) => api.post(`/accounts/${id}/resume`),
  refresh: (id) => api.post(`/accounts/${id}/refresh`),
  disconnect: (id) => api.delete(`/accounts/${id}`),
};

export const storageApi = {
  getStatus: () => api.get('/storage/status'),
  cleanup: () => api.post('/storage/cleanup'),
  testConnection: () => api.post('/storage/test'),
};

export default api;
