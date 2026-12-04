import React from 'react';
import { Play, Pause, RotateCw, CheckCircle2, AlertTriangle, X, Users } from 'lucide-react';
import { useApp } from '../../context/AppContext';

export default function Header({ title, subtitle }) {
  const {
    accounts,
    selectedAccountId,
    setSelectedAccountId,
    stats,
    actionLoading,
    banner,
    setBanner,
    startAutomation,
    pauseAutomation,
    resumeAutomation,
  } = useApp();

  const isRunning = stats?.automation_status?.is_running ?? false;
  const isPaused = stats?.automation_status?.is_paused ?? false;

  const getStatusBadge = () => {
    if (!isRunning) {
      return (
        <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium bg-slate-800 text-slate-300 border border-slate-700">
          <span className="w-2 h-2 rounded-full bg-slate-400" />
          Stopped
        </span>
      );
    }
    if (isPaused) {
      return (
        <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium bg-amber-500/10 text-amber-400 border border-amber-500/20">
          <span className="w-2 h-2 rounded-full bg-amber-400" />
          Paused
        </span>
      );
    }
    return (
      <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium bg-emerald-500/10 text-emerald-400 border border-emerald-500/20">
        <span className="w-2 h-2 rounded-full bg-emerald-400 animate-pulse" />
        Running
      </span>
    );
  };

  return (
    <div className="shrink-0">
      <header className="h-16 px-8 border-b border-slate-800/80 bg-dark-900/60 backdrop-blur flex items-center justify-between gap-4">
        <div className="min-w-0">
          <h1 className="text-lg font-semibold text-white tracking-tight truncate">{title}</h1>
          {subtitle && <p className="text-xs text-slate-400 truncate">{subtitle}</p>}
        </div>

        <div className="flex items-center gap-3 shrink-0">
          {/* Multi-Account Selector */}
          <div className="flex items-center gap-2 bg-dark-850 border border-slate-700/80 rounded-lg px-2.5 py-1.5">
            <Users className="w-3.5 h-3.5 text-brand-400 shrink-0" />
            <select
              value={selectedAccountId ?? ''}
              onChange={(e) => setSelectedAccountId(e.target.value ? Number(e.target.value) : null)}
              className="bg-transparent text-xs text-slate-200 focus:outline-none cursor-pointer pr-2"
              aria-label="Select Instagram Account"
            >
              <option value="" className="bg-dark-900">
                All Accounts ({accounts.length})
              </option>
              {accounts.map((acc) => (
                <option key={acc.id} value={acc.id} className="bg-dark-900">
                  @{acc.account_name} ({acc.is_paused ? 'PAUSED' : acc.connection_status})
                </option>
              ))}
            </select>
          </div>

          {getStatusBadge()}

          <div className="flex items-center gap-2">
            {!isRunning && (
              <button
                onClick={startAutomation}
                disabled={actionLoading}
                className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg text-xs font-medium bg-brand-600 hover:bg-brand-500 text-white transition-colors disabled:opacity-50"
              >
                <Play className="w-3.5 h-3.5" />
                Start Automation
              </button>
            )}

            {isRunning && !isPaused && (
              <button
                onClick={pauseAutomation}
                disabled={actionLoading}
                className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg text-xs font-medium bg-amber-600/20 hover:bg-amber-600/30 text-amber-300 border border-amber-500/30 transition-colors disabled:opacity-50"
              >
                <Pause className="w-3.5 h-3.5" />
                Pause
              </button>
            )}

            {isRunning && isPaused && (
              <button
                onClick={resumeAutomation}
                disabled={actionLoading}
                className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg text-xs font-medium bg-emerald-600 hover:bg-emerald-500 text-white transition-colors disabled:opacity-50"
              >
                <RotateCw className="w-3.5 h-3.5" />
                Resume
              </button>
            )}
          </div>
        </div>
      </header>

      {banner && (
        <div
          className={`px-8 py-2.5 text-xs flex items-center justify-between border-b ${
            banner.type === 'success'
              ? 'bg-emerald-500/10 border-emerald-500/20 text-emerald-300'
              : banner.type === 'warning'
              ? 'bg-amber-500/10 border-amber-500/20 text-amber-300'
              : 'bg-rose-500/10 border-rose-500/20 text-rose-300'
          }`}
        >
          <div className="flex items-center gap-2">
            {banner.type === 'success' ? (
              <CheckCircle2 className="w-4 h-4 shrink-0" />
            ) : (
              <AlertTriangle className="w-4 h-4 shrink-0" />
            )}
            <span>{banner.message}</span>
          </div>
          <button
            onClick={() => setBanner(null)}
            className="p-0.5 hover:opacity-75"
            aria-label="Dismiss notification"
          >
            <X className="w-3.5 h-3.5" />
          </button>
        </div>
      )}
    </div>
  );
}
