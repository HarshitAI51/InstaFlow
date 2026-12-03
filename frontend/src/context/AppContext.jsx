import React, { createContext, useContext, useState, useEffect, useCallback } from 'react';
import { dashboardApi, queueApi } from '../services/api';

const AppContext = createContext(null);

export function AppProvider({ children }) {
  const [stats, setStats] = useState(null);
  const [loading, setLoading] = useState(true);
  const [actionLoading, setActionLoading] = useState(false);
  const [error, setError] = useState(null);
  const [banner, setBanner] = useState(null);

  const fetchStats = useCallback(async () => {
    try {
      const response = await dashboardApi.getStats();
      setStats(response.data);
      setError(null);
    } catch (err) {
      console.error('Failed to fetch dashboard stats:', err);
      setError('Could not connect to InstaFlow backend service.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchStats();
    const interval = setInterval(fetchStats, 10000); // 10s live polling
    return () => clearInterval(interval);
  }, [fetchStats]);

  const startAutomation = async () => {
    setActionLoading(true);
    try {
      await queueApi.start();
      setBanner({ type: 'success', message: 'Automation started successfully. Ready jobs will be published on schedule.' });
      await fetchStats();
    } catch (err) {
      setBanner({ type: 'error', message: err.response?.data?.detail || 'Failed to start automation.' });
    } finally {
      setActionLoading(false);
    }
  };

  const pauseAutomation = async () => {
    setActionLoading(true);
    try {
      await queueApi.pause();
      setBanner({ type: 'warning', message: 'Automation paused. Scheduled jobs are on hold.' });
      await fetchStats();
    } catch (err) {
      setBanner({ type: 'error', message: err.response?.data?.detail || 'Failed to pause automation.' });
    } finally {
      setActionLoading(false);
    }
  };

  const resumeAutomation = async () => {
    setActionLoading(true);
    try {
      await queueApi.resume();
      setBanner({ type: 'success', message: 'Automation resumed. Active scheduling in progress.' });
      await fetchStats();
    } catch (err) {
      setBanner({ type: 'error', message: err.response?.data?.detail || 'Failed to resume automation.' });
    } finally {
      setActionLoading(false);
    }
  };

  return (
    <AppContext.Provider
      value={{
        stats,
        loading,
        actionLoading,
        error,
        banner,
        setBanner,
        fetchStats,
        startAutomation,
        pauseAutomation,
        resumeAutomation,
      }}
    >
      {children}
    </AppContext.Provider>
  );
}

export function useApp() {
  const context = useContext(AppContext);
  if (!context) {
    throw new Error('useApp must be used within an AppProvider');
  }
  return context;
}
