import React, { useState } from 'react';
import {
  CheckCircle2,
  Clock,
  AlertCircle,
  CalendarClock,
  Sliders,
  Play,
  Pause,
  RotateCw,
  Activity,
  UploadCloud,
  Users,
  HardDrive,
  Trash2,
} from 'lucide-react';
import { Link } from 'react-router-dom';
import { useApp } from '../context/AppContext';
import { storageApi } from '../services/api';
import StatCard from '../components/common/StatCard';

export default function Dashboard() {
  const {
    accounts,
    selectedAccountId,
    setSelectedAccountId,
    stats,
    loading,
    actionLoading,
    error,
    fetchStats,
    setBanner,
    startAutomation,
    pauseAutomation,
    resumeAutomation,
    toggleAccountPause,
  } = useApp();

  const [cleaningR2, setCleaningR2] = useState(false);

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64 text-slate-400 text-sm">
        Loading InstaFlow dashboard...
      </div>
    );
  }

  if (error) {
    return (
      <div className="bg-rose-500/10 border border-rose-500/20 rounded-xl p-6 text-rose-300 text-sm">
        <p className="font-semibold mb-1">Backend Connection Error</p>
        <p className="text-rose-200/80">{error}</p>
      </div>
    );
  }

  const isRunning = stats?.automation_status?.is_running ?? false;
  const isPaused = stats?.automation_status?.is_paused ?? false;
  const nextReel = stats?.next_scheduled_reel;
  const recentActivity = stats?.recent_activity ?? [];
  const storage = stats?.storage_monitoring;

  const handleCleanupNow = async () => {
    setCleaningR2(true);
    try {
      const res = await storageApi.cleanup();
      const s = res.data.stats;
      setBanner({
        type: s.failed > 0 ? 'warning' : 'success',
        message: `R2 Cleanup finished: ${s.cleaned} cleaned, ${s.skipped} retained, ${s.failed} failed.`,
      });
      await fetchStats();
    } catch (err) {
      setBanner({ type: 'error', message: err.response?.data?.detail || 'Cleanup failed.' });
    } finally {
      setCleaningR2(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Top Stat Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
        <StatCard
          title="Connected Accounts"
          value={`${stats?.connected_accounts ?? 0} / ${stats?.total_accounts ?? 0}`}
          subtitle="Active IG profiles"
          icon={Users}
          accentClass="text-sky-400 bg-sky-500/10 border-sky-500/20"
        />
        <StatCard
          title="Scheduled Reels"
          value={stats?.pending_videos ?? 0}
          subtitle={selectedAccountId ? 'Selected account queue' : 'Total queued across accounts'}
          icon={Clock}
          accentClass="text-amber-400 bg-amber-500/10 border-amber-500/20"
        />
        <StatCard
          title="Published Reels"
          value={stats?.published_videos ?? 0}
          subtitle="Confirmed live on IG"
          icon={CheckCircle2}
          accentClass="text-emerald-400 bg-emerald-500/10 border-emerald-500/20"
        />
        <StatCard
          title="Failed / Uncertain"
          value={stats?.failed_videos ?? 0}
          subtitle="Needs review or verify"
          icon={AlertCircle}
          accentClass="text-rose-400 bg-rose-500/10 border-rose-500/20"
        />
        <StatCard
          title="Daily Capacity"
          value={`${stats?.daily_publishing_limit ?? 2} / day`}
          subtitle={selectedAccountId ? 'Account daily cap' : 'Combined account cap'}
          icon={Sliders}
          accentClass="text-indigo-400 bg-indigo-500/10 border-indigo-500/20"
        />
      </div>

      {/* Connected Accounts Strip */}
      <div className="bg-dark-900 border border-slate-800/80 rounded-xl p-6">
        <div className="flex items-center justify-between mb-4">
          <div className="flex items-center gap-2.5">
            <Users className="w-5 h-5 text-brand-400" />
            <h2 className="text-base font-semibold text-white">Instagram Accounts</h2>
          </div>
          <Link to="/integrations" className="text-xs text-brand-400 hover:text-brand-300 font-medium">
            + Connect Account
          </Link>
        </div>

        {accounts.length === 0 ? (
          <div className="bg-dark-850/60 border border-dashed border-slate-800 rounded-lg p-6 text-center">
            <p className="text-sm text-slate-300 font-medium">No Instagram Professional accounts connected yet</p>
            <p className="text-xs text-slate-400 mt-1">
              Connect one or more Instagram Business/Creator accounts in Integrations to create independent publishing queues.
            </p>
            <Link
              to="/integrations"
              className="inline-flex items-center gap-1.5 mt-3 px-4 py-2 rounded-lg text-xs font-medium bg-brand-600 hover:bg-brand-500 text-white"
            >
              Connect Instagram Account
            </Link>
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            {accounts.map((acc) => {
              const isSelected = selectedAccountId === acc.id;
              return (
                <div
                  key={acc.id}
                  className={`rounded-lg p-4 border transition-colors ${
                    isSelected
                      ? 'bg-brand-600/10 border-brand-500/40'
                      : 'bg-dark-850 border-slate-800/80 hover:border-slate-700'
                  }`}
                >
                  <div className="flex items-start justify-between gap-2">
                    <button
                      onClick={() => setSelectedAccountId(isSelected ? null : acc.id)}
                      className="text-left min-w-0"
                    >
                      <p className="text-sm font-semibold text-white truncate">@{acc.account_name}</p>
                      <p className="text-[11px] text-slate-400 font-mono truncate">
                        ID: {acc.instagram_user_id} • {acc.auth_provider}
                      </p>
                    </button>
                    <span
                      className={`px-2 py-0.5 rounded text-[10px] font-semibold uppercase ${
                        acc.connection_status === 'CONNECTED' && !acc.is_paused
                          ? 'bg-emerald-500/10 text-emerald-400'
                          : acc.is_paused
                          ? 'bg-amber-500/10 text-amber-400'
                          : 'bg-rose-500/10 text-rose-400'
                      }`}
                    >
                      {acc.is_paused ? 'PAUSED' : acc.connection_status}
                    </span>
                  </div>

                  <div className="grid grid-cols-3 gap-2 mt-3 pt-3 border-t border-slate-800/70 text-center text-xs">
                    <div>
                      <p className="text-slate-400 text-[10px]">Pending</p>
                      <p className="font-semibold text-white">{acc.stats?.pending ?? 0}</p>
                    </div>
                    <div>
                      <p className="text-slate-400 text-[10px]">Published</p>
                      <p className="font-semibold text-emerald-400">{acc.stats?.published ?? 0}</p>
                    </div>
                    <div>
                      <p className="text-slate-400 text-[10px]">Slots/Day</p>
                      <p className="font-semibold text-slate-200">{acc.settings?.daily_post_limit ?? 2}</p>
                    </div>
                  </div>

                  <div className="mt-3 flex items-center justify-between text-xs">
                    <span className="text-slate-400 font-mono">
                      {acc.settings?.first_post_time} & {acc.settings?.second_post_time}
                    </span>
                    <button
                      onClick={() => toggleAccountPause(acc)}
                      disabled={actionLoading}
                      className="px-2.5 py-1 rounded bg-slate-800 hover:bg-slate-700 text-slate-200 text-[11px]"
                    >
                      {acc.is_paused ? 'Resume' : 'Pause'}
                    </button>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>

      {/* Main Content Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 space-y-6">
          {/* Next Scheduled Reel Card */}
          <div className="bg-dark-900 border border-slate-800/80 rounded-xl p-6">
            <div className="flex items-center justify-between mb-4">
              <div className="flex items-center gap-2.5">
                <CalendarClock className="w-5 h-5 text-brand-400" />
                <h2 className="text-base font-semibold text-white">Next Scheduled Publication</h2>
              </div>
              <Link to="/queue" className="text-xs text-brand-400 hover:text-brand-300 font-medium">
                View Queue →
              </Link>
            </div>

            {nextReel ? (
              <div className="bg-dark-850 border border-slate-800 rounded-lg p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
                <div>
                  <div className="flex items-center gap-2">
                    <p className="text-sm font-medium text-white">{nextReel.filename}</p>
                    {nextReel.account_name && (
                      <span className="px-2 py-0.5 rounded bg-brand-500/15 text-brand-300 text-[11px]">
                        @{nextReel.account_name}
                      </span>
                    )}
                  </div>
                  <p className="text-xs text-slate-400 mt-1">{nextReel.caption}</p>
                </div>
                <div className="text-left sm:text-right shrink-0">
                  <span className="inline-block px-2.5 py-1 rounded-md text-xs font-mono bg-brand-500/10 text-brand-300 border border-brand-500/20">
                    {nextReel.scheduled_at ? new Date(nextReel.scheduled_at).toLocaleString() : 'Unscheduled'}
                  </span>
                </div>
              </div>
            ) : (
              <div className="bg-dark-850/60 border border-dashed border-slate-800 rounded-lg p-8 text-center">
                <UploadCloud className="w-8 h-8 text-slate-500 mx-auto mb-2" />
                <p className="text-sm font-medium text-slate-300">No upcoming Reels scheduled</p>
                <p className="text-xs text-slate-400 mt-1">
                  Import videos via CSV for a connected account to schedule your daily publishing slots.
                </p>
                <Link
                  to="/import"
                  className="inline-flex items-center gap-1.5 mt-4 px-4 py-2 rounded-lg text-xs font-medium bg-brand-600 hover:bg-brand-500 text-white transition-colors"
                >
                  Go to Bulk Import
                </Link>
              </div>
            )}
          </div>

          {/* Temporary R2 Storage Monitoring */}
          <div className="bg-dark-900 border border-slate-800/80 rounded-xl p-6">
            <div className="flex items-center justify-between mb-4">
              <div className="flex items-center gap-2.5">
                <HardDrive className="w-5 h-5 text-brand-400" />
                <h2 className="text-base font-semibold text-white">Temporary Cloudflare R2 Storage</h2>
              </div>
              <div className="flex items-center gap-2">
                <span
                  className={`px-2 py-0.5 rounded text-[11px] font-medium ${
                    storage?.configured
                      ? 'bg-emerald-500/10 text-emerald-400 border border-emerald-500/20'
                      : 'bg-amber-500/10 text-amber-400 border border-amber-500/20'
                  }`}
                >
                  {storage?.configured ? `Configured (${storage.bucket_name})` : 'Not Configured'}
                </span>
                <button
                  onClick={handleCleanupNow}
                  disabled={cleaningR2 || !storage?.configured}
                  className="inline-flex items-center gap-1 px-2.5 py-1 rounded text-xs bg-slate-800 hover:bg-slate-700 text-slate-200 disabled:opacity-50"
                >
                  <Trash2 className="w-3.5 h-3.5" />
                  {cleaningR2 ? 'Cleaning...' : 'Run Cleanup'}
                </button>
              </div>
            </div>

            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
              <div className="bg-dark-850 border border-slate-800/80 rounded-lg p-3">
                <p className="text-[11px] text-slate-400">Active Temp Objects</p>
                <p className="text-lg font-semibold text-white mt-0.5">{storage?.active_objects_count ?? 0}</p>
              </div>
              <div className="bg-dark-850 border border-slate-800/80 rounded-lg p-3">
                <p className="text-[11px] text-slate-400">Pending Cleanup</p>
                <p className="text-lg font-semibold text-amber-400 mt-0.5">{storage?.pending_cleanup_count ?? 0}</p>
              </div>
              <div className="bg-dark-850 border border-slate-800/80 rounded-lg p-3">
                <p className="text-[11px] text-slate-400">Failed Cleanups</p>
                <p className="text-lg font-semibold text-rose-400 mt-0.5">{storage?.failed_cleanup_count ?? 0}</p>
              </div>
              <div className="bg-dark-850 border border-slate-800/80 rounded-lg p-3">
                <p className="text-[11px] text-slate-400">Temp Storage Used</p>
                <p className="text-lg font-semibold text-white mt-0.5">{storage?.total_temporary_mb ?? 0} MB</p>
              </div>
            </div>

            {storage?.failed_cleanup_warnings?.length > 0 && (
              <div className="mt-4 bg-rose-500/10 border border-rose-500/20 rounded-lg p-3 text-xs text-rose-300">
                <p className="font-semibold mb-1">Failed R2 Cleanup Warnings</p>
                {storage.failed_cleanup_warnings.map((w) => (
                  <p key={w.id} className="font-mono truncate">
                    {w.object_key}: {w.last_error}
                  </p>
                ))}
              </div>
            )}

            <div className="flex flex-wrap items-center justify-between gap-3 mt-4 pt-4 border-t border-slate-800/80">
              <p className="text-xs text-slate-400">
                Original videos stay local. Only the active Reel is temporarily hosted on R2 and deleted after publish.
              </p>
              <div className="flex items-center gap-2">
                {!isRunning && (
                  <button
                    onClick={startAutomation}
                    disabled={actionLoading}
                    className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg text-xs font-medium bg-brand-600 hover:bg-brand-500 text-white"
                  >
                    <Play className="w-3.5 h-3.5" /> Start Global Automation
                  </button>
                )}
                {isRunning && !isPaused && (
                  <button
                    onClick={pauseAutomation}
                    disabled={actionLoading}
                    className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg text-xs font-medium bg-amber-600/20 text-amber-300 border border-amber-500/30"
                  >
                    <Pause className="w-3.5 h-3.5" /> Pause Global
                  </button>
                )}
                {isRunning && isPaused && (
                  <button
                    onClick={resumeAutomation}
                    disabled={actionLoading}
                    className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg text-xs font-medium bg-emerald-600 text-white"
                  >
                    <RotateCw className="w-3.5 h-3.5" /> Resume Global
                  </button>
                )}
              </div>
            </div>
          </div>
        </div>

        {/* Recent Publishing Activity */}
        <div className="bg-dark-900 border border-slate-800/80 rounded-xl p-6 flex flex-col">
          <div className="flex items-center justify-between mb-4">
            <div className="flex items-center gap-2.5">
              <Activity className="w-5 h-5 text-brand-400" />
              <h2 className="text-base font-semibold text-white">Recent Activity</h2>
            </div>
            <Link to="/history" className="text-xs text-slate-400 hover:text-slate-200 font-medium">
              All Logs
            </Link>
          </div>

          {recentActivity.length === 0 ? (
            <div className="flex-1 flex flex-col items-center justify-center text-center py-10 text-slate-500">
              <Activity className="w-8 h-8 mb-2 opacity-50" />
              <p className="text-sm text-slate-400">No activity recorded yet</p>
              <p className="text-xs text-slate-500 mt-1">
                Connect accounts, import CSVs, or start automation to see audit logs.
              </p>
            </div>
          ) : (
            <div className="space-y-3">
              {recentActivity.map((item) => (
                <div key={item.id} className="bg-dark-850 border border-slate-800/70 rounded-lg p-3 text-xs">
                  <div className="flex items-center justify-between mb-1">
                    <span className="font-mono font-semibold text-slate-200">
                      {item.action} {item.account_name ? `(@${item.account_name})` : ''}
                    </span>
                    <span
                      className={`px-1.5 py-0.5 rounded text-[10px] font-medium ${
                        item.result.includes('SUCCESS') || item.result.includes('PUBLISHED')
                          ? 'bg-emerald-500/10 text-emerald-400'
                          : item.result.includes('RETRY')
                          ? 'bg-amber-500/10 text-amber-400'
                          : 'bg-rose-500/10 text-rose-400'
                      }`}
                    >
                      {item.result}
                    </span>
                  </div>
                  {item.error_message && (
                    <p className="text-slate-400 mt-1 line-clamp-2">{item.error_message}</p>
                  )}
                  <p className="text-slate-500 mt-1">
                    {item.created_at ? new Date(item.created_at).toLocaleString() : ''}
                  </p>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
