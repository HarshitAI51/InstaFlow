import axios from 'axios';

const api = axios.create({
  baseURL: '/api',
  headers: {
    'Content-Type': 'application/json',
  },
});

export const dashboardApi = {
  getStats: () => api.get('/dashboard/stats'),
};

export const queueApi = {
  getQueue: () => api.get('/queue'),
  start: () => api.post('/queue/start'),
  pause: () => api.post('/queue/pause'),
  resume: () => api.post('/queue/resume'),
};

export const settingsApi = {
  getSettings: () => api.get('/settings'),
  updateSettings: (data) => api.patch('/settings', data),
};

export const videosApi = {
  list: (params) => api.get('/videos', { params }),
  scanFolder: (folder_path) => api.post('/videos/scan', { folder_path }),
  get: (id) => api.get(`/videos/${id}`),
  update: (id, data) => api.patch(`/videos/${id}`, data),
  delete: (id) => api.delete(`/videos/${id}`),
};

export const importsApi = {
  list: () => api.get('/imports'),
  get: (id) => api.get(`/imports/${id}`),
};

export const historyApi = {
  list: (params) => api.get('/history', { params }),
  get: (id) => api.get(`/history/${id}`),
};

export const accountsApi = {
  getStatus: () => api.get('/accounts/status'),
  connect: () => api.get('/accounts/connect'),
  disconnect: (id) => api.delete(`/accounts/${id}`),
};

export default api;
