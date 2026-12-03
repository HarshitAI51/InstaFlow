import React from 'react';
import {
  Film,
  CheckCircle2,
  Clock,
  AlertCircle,
  CalendarClock,
  Sliders,
  Play,
  Pause,
  RotateCw,
  Activity,
  UploadCloud
} from 'lucide-react';
import { Link } from 'react-router-dom';
import { useApp } from '../context/AppContext';
import StatCard from '../components/common/StatCard';

export default function Dashboard() {
  const {
    stats,
    loading,
    actionLoading,
    error,
    startAutomation,
    pauseAutomation,
    resumeAutomation,
  } = useApp();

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

  return (
    <div className="space-y-6">
      {/* Top Stat Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard
          title="Total Imported"
          value={stats?.total_videos ?? 0}
          subtitle="All tracked reels"
          icon={Film}
          accentClass="text-indigo-400 bg-indigo-500/10 border-indigo-500/20"
        />
        <StatCard
          title="Published"
          value={stats?.published_videos ?? 0}
          subtitle="Live on Instagram"
          icon={CheckCircle2}
          accentClass="text-emerald-400 bg-emerald-500/10 border-emerald-500/20"
        />
        <StatCard
          title="Pending Queue"
          value={stats?.pending_videos ?? 0}
          subtitle="Waiting for scheduled slot"
          icon={Clock}
          accentClass="text-amber-400 bg-amber-500/10 border-amber-500/20"
        />
        <StatCard
          title="Failed"
          value={stats?.failed_videos ?? 0}
          subtitle="Needs review or retry"
          icon={AlertCircle}
          accentClass="text-rose-400 bg-rose-500/10 border-rose-500/20"
        />
      </div>

      {/* Main Content Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Automation & Schedule Overview */}
        <div className="lg:col-span-2 space-y-6">
          {/* Next Scheduled Reel Card */}
          <div className="bg-dark-900 border border-slate-800/80 rounded-xl p-6">
            <div className="flex items-center justify-between mb-4">
              <div className="flex items-center gap-2.5">
                <CalendarClock className="w-5 h-5 text-brand-400" />
                <h2 className="text-base font-semibold text-white">Next Scheduled Reel</h2>
              </div>
              <Link
                to="/queue"
                className="text-xs text-brand-400 hover:text-brand-300 font-medium"
              >
                View Queue →
              </Link>
            </div>

            {nextReel ? (
              <div className="bg-dark-850 border border-slate-800 rounded-lg p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
                <div>
                  <p className="text-sm font-medium text-white">{nextReel.filename}</p>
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
                  Import videos via CSV or scan a local folder to build your publishing queue.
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

          {/* Automation Engine & Schedule Rules */}
          <div className="bg-dark-900 border border-slate-800/80 rounded-xl p-6">
            <div className="flex items-center justify-between mb-4">
              <div className="flex items-center gap-2.5">
                <Sliders className="w-5 h-5 text-brand-400" />
                <h2 className="text-base font-semibold text-white">Automation & Schedule Policy</h2>
              </div>
              <Link
                to="/settings"
                className="text-xs text-slate-400 hover:text-slate-200 font-medium"
              >
                Configure
              </Link>
            </div>

            <div className="grid grid-cols-2 sm:grid-cols-4 gap-4 mb-6">
              <div className="bg-dark-850 border border-slate-800/80 rounded-lg p-3.5">
                <p className="text-[11px] uppercase tracking-wider text-slate-400">Daily Limit</p>
                <p className="text-lg font-semibold text-white mt-1">
                  {stats?.daily_publishing_limit ?? 2} Reels / day
                </p>
              </div>
              <div className="bg-dark-850 border border-slate-800/80 rounded-lg p-3.5">
                <p className="text-[11px] uppercase tracking-wider text-slate-400">Slot 1</p>
                <p className="text-lg font-semibold text-white mt-1 font-mono">
                  {stats?.first_post_time ?? '12:00'}
                </p>
              </div>
              <div className="bg-dark-850 border border-slate-800/80 rounded-lg p-3.5">
                <p className="text-[11px] uppercase tracking-wider text-slate-400">Slot 2</p>
                <p className="text-lg font-semibold text-white mt-1 font-mono">
                  {stats?.second_post_time ?? '19:00'}
                </p>
              </div>
              <div className="bg-dark-850 border border-slate-800/80 rounded-lg p-3.5">
                <p className="text-[11px] uppercase tracking-wider text-slate-400">Timezone</p>
                <p className="text-sm font-semibold text-white mt-2 truncate">
                  {stats?.timezone ?? 'Asia/Kolkata'}
                </p>
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-3 pt-4 border-t border-slate-800/80">
              {!isRunning && (
                <button
                  onClick={startAutomation}
                  disabled={actionLoading}
                  className="inline-flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-medium bg-brand-600 hover:bg-brand-500 text-white transition-colors disabled:opacity-50"
                >
                  <Play className="w-4 h-4" />
                  Start Automation
                </button>
              )}

              {isRunning && !isPaused && (
                <button
                  onClick={pauseAutomation}
                  disabled={actionLoading}
                  className="inline-flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-medium bg-amber-600/20 hover:bg-amber-600/30 text-amber-300 border border-amber-500/30 transition-colors disabled:opacity-50"
                >
                  <Pause className="w-4 h-4" />
                  Pause Automation
                </button>
              )}

              {isRunning && isPaused && (
                <button
                  onClick={resumeAutomation}
                  disabled={actionLoading}
                  className="inline-flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-medium bg-emerald-600 hover:bg-emerald-500 text-white transition-colors disabled:opacity-50"
                >
                  <RotateCw className="w-4 h-4" />
                  Resume Automation
                </button>
              )}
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
            <Link
              to="/history"
              className="text-xs text-slate-400 hover:text-slate-200 font-medium"
            >
              All Logs
            </Link>
          </div>

          {recentActivity.length === 0 ? (
            <div className="flex-1 flex flex-col items-center justify-center text-center py-10 text-slate-500">
              <Activity className="w-8 h-8 mb-2 opacity-50" />
              <p className="text-sm text-slate-400">No activity recorded yet</p>
              <p className="text-xs text-slate-500 mt-1">
                Start automation or import videos to see audit logs.
              </p>
            </div>
          ) : (
            <div className="space-y-3">
              {recentActivity.map((item) => (
                <div
                  key={item.id}
                  className="bg-dark-850 border border-slate-800/70 rounded-lg p-3 text-xs"
                >
                  <div className="flex items-center justify-between mb-1">
                    <span className="font-mono font-semibold text-slate-200">
                      {item.action}
                    </span>
                    <span
                      className={`px-1.5 py-0.5 rounded text-[10px] font-medium ${
                        item.result === 'SUCCESS'
                          ? 'bg-emerald-500/10 text-emerald-400'
                          : 'bg-rose-500/10 text-rose-400'
                      }`}
                    >
                      {item.result}
                    </span>
                  </div>
                  {item.error_message && (
                    <p className="text-rose-400 mt-1 truncate">{item.error_message}</p>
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
