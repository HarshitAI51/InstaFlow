import React, { useEffect, useState } from 'react';
import { Save, CheckCircle2, AlertTriangle } from 'lucide-react';
import { settingsApi } from '../services/api';
import { useApp } from '../context/AppContext';

export default function Settings() {
  const { fetchStats } = useApp();
  const [form, setForm] = useState({
    daily_limit: 2,
    first_post_time: '12:00',
    second_post_time: '19:00',
    timezone: 'Asia/Kolkata',
    retry_limit: 3,
  });
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [statusMsg, setStatusMsg] = useState(null);

  useEffect(() => {
    settingsApi
      .getSettings()
      .then((res) => {
        setForm({
          daily_limit: res.data.daily_limit,
          first_post_time: res.data.first_post_time,
          second_post_time: res.data.second_post_time,
          timezone: res.data.timezone,
          retry_limit: res.data.retry_limit,
        });
      })
      .catch((err) => {
        setStatusMsg({ type: 'error', text: err.response?.data?.detail || 'Failed to load settings' });
      })
      .finally(() => setLoading(false));
  }, []);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setSaving(true);
    setStatusMsg(null);
    try {
      await settingsApi.updateSettings({
        ...form,
        daily_limit: Number(form.daily_limit),
        retry_limit: Number(form.retry_limit),
      });
      await fetchStats();
      setStatusMsg({ type: 'success', text: 'Publishing settings saved to SQLite.' });
    } catch (err) {
      setStatusMsg({ type: 'error', text: err.response?.data?.detail || 'Failed to save settings.' });
    } finally {
      setSaving(false);
    }
  };

  if (loading) {
    return <div className="text-sm text-slate-400">Loading settings...</div>;
  }

  return (
    <div className="max-w-2xl space-y-6">
      <form onSubmit={handleSubmit} className="bg-dark-900 border border-slate-800/80 rounded-xl p-6 space-y-5">
        <div>
          <h2 className="text-base font-semibold text-white">Publishing Schedule & Limits</h2>
          <p className="text-xs text-slate-400 mt-1">
            Configure daily posting cadence and automated retry behavior.
          </p>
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
              Daily Publishing Limit
            </label>
            <input
              type="number"
              min="1"
              max="10"
              value={form.daily_limit}
              onChange={(e) => setForm({ ...form, daily_limit: e.target.value })}
              className="w-full bg-dark-850 border border-slate-700/80 rounded-lg px-3 py-2 text-sm text-white focus:outline-none focus:border-brand-500"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1.5">
              Timezone
            </label>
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
            <label className="block text-xs font-medium text-slate-300 mb-1.5">
              Retry Limit
            </label>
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
    </div>
  );
}
