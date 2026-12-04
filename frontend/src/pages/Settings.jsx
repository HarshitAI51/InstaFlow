import React, { useEffect, useState } from 'react';
import { Save, CheckCircle2, AlertTriangle, HardDrive } from 'lucide-react';
import { settingsApi } from '../services/api';
import { useApp } from '../context/AppContext';

export default function Settings() {
  const { accounts, selectedAccountId, fetchStats } = useApp();
  const [targetAccountId, setTargetAccountId] = useState(selectedAccountId ?? '');
  const [form, setForm] = useState({
    daily_post_limit: 2,
    first_post_time: '12:00',
    second_post_time: '19:00',
    timezone: 'Asia/Kolkata',
    retry_limit: 3,
    enabled: true,
  });
  const [r2Status, setR2Status] = useState({ configured: false, bucket: null });
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [statusMsg, setStatusMsg] = useState(null);

  useEffect(() => {
    setTargetAccountId(selectedAccountId ?? '');
  }, [selectedAccountId]);

  useEffect(() => {
    setLoading(true);
    const accParam = targetAccountId ? Number(targetAccountId) : null;
    settingsApi
      .getSettings(accParam)
      .then((res) => {
        setForm({
          daily_post_limit: res.data.daily_post_limit ?? res.data.daily_limit ?? 2,
          first_post_time: res.data.first_post_time,
          second_post_time: res.data.second_post_time,
          timezone: res.data.timezone,
          retry_limit: res.data.retry_limit,
          enabled: res.data.enabled ?? true,
        });
        setR2Status({
          configured: Boolean(res.data.r2_configured),
          bucket: res.data.r2_bucket_name,
        });
      })
      .catch((err) => {
        setStatusMsg({ type: 'error', text: err.response?.data?.detail || 'Failed to load settings' });
      })
      .finally(() => setLoading(false));
  }, [targetAccountId]);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setSaving(true);
    setStatusMsg(null);
    const accParam = targetAccountId ? Number(targetAccountId) : null;
    try {
      const res = await settingsApi.updateSettings(
        {
          daily_post_limit: Number(form.daily_post_limit),
          first_post_time: form.first_post_time,
          second_post_time: form.second_post_time,
          timezone: form.timezone,
          retry_limit: Number(form.retry_limit),
          enabled: Boolean(form.enabled),
          reschedule_pending: true,
        },
        accParam
      );
      await fetchStats();
      setStatusMsg({
        type: 'success',
        text: accParam
          ? `Account settings saved. Rescheduled ${res.data.rescheduled_jobs} pending job(s).`
          : 'Global default settings saved.',
      });
    } catch (err) {
      setStatusMsg({ type: 'error', text: err.response?.data?.detail || 'Failed to save settings.' });
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="max-w-2xl space-y-6">
      <div className="bg-dark-900 border border-slate-800/80 rounded-xl p-5 flex items-center justify-between gap-4">
        <div>
          <p className="text-xs uppercase tracking-wider text-slate-400 font-medium">Configure Schedule For</p>
          <p className="text-xs text-slate-400 mt-0.5">
            Each Instagram account has its own independent daily publishing limits and time slots.
          </p>
        </div>
        <select
          value={targetAccountId}
          onChange={(e) => setTargetAccountId(e.target.value)}
          className="bg-dark-850 border border-slate-700/80 rounded-lg px-3 py-2 text-sm text-white focus:outline-none focus:border-brand-500"
        >
          <option value="">Global Defaults (New Accounts)</option>
          {accounts.map((acc) => (
            <option key={acc.id} value={acc.id}>
              @{acc.account_name}
            </option>
          ))}
        </select>
      </div>

      {loading ? (
        <div className="text-sm text-slate-400">Loading settings...</div>
      ) : (
        <form onSubmit={handleSubmit} className="bg-dark-900 border border-slate-800/80 rounded-xl p-6 space-y-5">
          <div className="flex items-center justify-between">
            <div>
              <h2 className="text-base font-semibold text-white">
                {targetAccountId ? 'Account Publishing Schedule' : 'Global Default Schedule'}
              </h2>
              <p className="text-xs text-slate-400 mt-1">
                Configure daily posting cadence, posting times, and retry behavior.
              </p>
            </div>
            {targetAccountId && (
              <label className="inline-flex items-center gap-2 text-xs text-slate-300 cursor-pointer">
                <input
                  type="checkbox"
                  checked={form.enabled}
                  onChange={(e) => setForm({ ...form, enabled: e.target.checked })}
                  className="rounded bg-dark-850 border-slate-700 text-brand-500"
                />
                Account Enabled
              </label>
            )}
          </div>

          {statusMsg && (
            <div
              className={`p-3 rounded-lg text-xs flex items-center gap-2 border ${
                statusMsg.type === 'success'
                  ? 'bg-emerald-500/10 border-emerald-500/20 text-emerald-300'
                  : 'bg-rose-500/10 border-rose-500/20 text-rose-300'
              }`}
            >
              {statusMsg.type === 'success' ? (
                <CheckCircle2 className="w-4 h-4 shrink-0" />
              ) : (
                <AlertTriangle className="w-4 h-4 shrink-0" />
              )}
              <span>{statusMsg.text}</span>
            </div>
          )}

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1.5">
                Daily Post Limit
              </label>
              <input
                type="number"
                min="1"
                max="25"
                value={form.daily_post_limit}
                onChange={(e) => setForm({ ...form, daily_post_limit: e.target.value })}
                className="w-full bg-dark-850 border border-slate-700/80 rounded-lg px-3 py-2 text-sm text-white focus:outline-none focus:border-brand-500"
              />
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1.5">Timezone</label>
              <input
                type="text"
                value={form.timezone}
                onChange={(e) => setForm({ ...form, timezone: e.target.value })}
                className="w-full bg-dark-850 border border-slate-700/80 rounded-lg px-3 py-2 text-sm text-white focus:outline-none focus:border-brand-500"
              />
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1.5">
                First Post Time (HH:MM)
              </label>
              <input
                type="time"
                value={form.first_post_time}
                onChange={(e) => setForm({ ...form, first_post_time: e.target.value })}
                className="w-full bg-dark-850 border border-slate-700/80 rounded-lg px-3 py-2 text-sm text-white focus:outline-none focus:border-brand-500"
              />
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1.5">
                Second Post Time (HH:MM)
              </label>
              <input
                type="time"
                value={form.second_post_time}
                onChange={(e) => setForm({ ...form, second_post_time: e.target.value })}
                className="w-full bg-dark-850 border border-slate-700/80 rounded-lg px-3 py-2 text-sm text-white focus:outline-none focus:border-brand-500"
              />
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1.5">Retry Limit</label>
              <input
                type="number"
                min="0"
                max="10"
                value={form.retry_limit}
                onChange={(e) => setForm({ ...form, retry_limit: e.target.value })}
                className="w-full bg-dark-850 border border-slate-700/80 rounded-lg px-3 py-2 text-sm text-white focus:outline-none focus:border-brand-500"
              />
            </div>
          </div>

          <div className="pt-4 border-t border-slate-800/80 flex justify-end">
            <button
              type="submit"
              disabled={saving}
              className="inline-flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-medium bg-brand-600 hover:bg-brand-500 text-white transition-colors disabled:opacity-50"
            >
              <Save className="w-4 h-4" />
              {saving ? 'Saving...' : 'Save Configuration'}
            </button>
          </div>
        </form>
      )}

      {/* R2 Config Status (Read-Only, Secrets Never Exposed) */}
      <div className="bg-dark-900 border border-slate-800/80 rounded-xl p-6 flex items-center justify-between">
        <div className="flex items-center gap-3">
          <HardDrive className="w-5 h-5 text-brand-400" />
          <div>
            <p className="text-sm font-semibold text-white">Cloudflare R2 Configuration</p>
            <p className="text-xs text-slate-400">
              Configured securely via local `.env` (`CLOUDFLARE_*` keys are never sent to the browser).
            </p>
          </div>
        </div>
        <span
          className={`px-2.5 py-1 rounded text-xs font-medium ${
            r2Status.configured
              ? 'bg-emerald-500/10 text-emerald-400 border border-emerald-500/20'
              : 'bg-amber-500/10 text-amber-400 border border-amber-500/20'
          }`}
        >
          {r2Status.configured ? `Ready (${r2Status.bucket})` : 'Unconfigured'}
        </span>
      </div>
    </div>
  );
}
