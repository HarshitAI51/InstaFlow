import React, { createContext, useContext, useState, useEffect, useCallback } from 'react';
import { accountsApi, dashboardApi, queueApi } from '../services/api';

const AppContext = createContext(null);

export function AppProvider({ children }) {
  const [accounts, setAccounts] = useState([]);
  const [selectedAccountId, setSelectedAccountId] = useState(null);
  const [stats, setStats] = useState(null);
  const [loading, setLoading] = useState(true);
  const [actionLoading, setActionLoading] = useState(false);
  const [error, setError] = useState(null);
  const [banner, setBanner] = useState(null);

  const fetchAll = useCallback(async () => {
    try {
      const [statsRes, accRes] = await Promise.all([
        dashboardApi.getStats(selectedAccountId),
        accountsApi.getStatus(),
      ]);
      setStats(statsRes.data);
      setAccounts(accRes.data.accounts || []);
      setError(null);
    } catch (err) {
      console.error('Failed to fetch dashboard state:', err);
      setError('Could not connect to InstaFlow backend service.');
    } finally {
      setLoading(false);
    }
  }, [selectedAccountId]);

  useEffect(() => {
    fetchAll();
    const interval = setInterval(fetchAll, 10000);
    return () => clearInterval(interval);
  }, [fetchAll]);

  const startAutomation = async () => {
    setActionLoading(true);
    try {
      await queueApi.start();
      setBanner({ type: 'success', message: 'Global automation started. Independent account queues are active.' });
      await fetchAll();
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
      setBanner({ type: 'warning', message: 'Global automation paused. All scheduled publishing is on hold.' });
      await fetchAll();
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
      setBanner({ type: 'success', message: 'Global automation resumed.' });
      await fetchAll();
    } catch (err) {
      setBanner({ type: 'error', message: err.response?.data?.detail || 'Failed to resume automation.' });
    } finally {
      setActionLoading(false);
    }
  };

  const toggleAccountPause = async (account) => {
    setActionLoading(true);
    try {
      if (account.is_paused) {
        await accountsApi.resume(account.id);
        setBanner({ type: 'success', message: `Resumed publishing for @${account.account_name}.` });
      } else {
        await accountsApi.pause(account.id);
        setBanner({ type: 'warning', message: `Paused publishing for @${account.account_name}.` });
      }
      await fetchAll();
    } catch (err) {
      setBanner({ type: 'error', message: err.response?.data?.detail || 'Failed to toggle account state.' });
    } finally {
      setActionLoading(false);
    }
  };

  return (
    <AppContext.Provider
      value={{
        accounts,
        selectedAccountId,
        setSelectedAccountId,
        stats,
        loading,
        actionLoading,
        error,
        banner,
        setBanner,
        fetchStats: fetchAll,
        startAutomation,
        pauseAutomation,
        resumeAutomation,
        toggleAccountPause,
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
