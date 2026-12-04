import React, { useEffect, useState } from 'react';
import { Instagram, HardDrive, Trash2, RefreshCw, Link2, CheckCircle2, AlertTriangle, KeyRound } from 'lucide-react';
import { useApp } from '../context/AppContext';
import { accountsApi, storageApi } from '../services/api';

export default function Integrations() {
  const { accounts, fetchStats, setBanner, toggleAccountPause } = useApp();
  const [accountMeta, setAccountMeta] = useState({ has_credentials: false, login_mode: 'instagram' });
  const [storageStatus, setStorageStatus] = useState(null);
  const [tokenForm, setTokenForm] = useState({
    access_token: '',
    auth_provider: 'instagram',
    instagram_user_id: '',
  });
  const [busy, setBusy] = useState(false);

  const loadIntegrations = async () => {
    const [accRes, r2Res] = await Promise.all([accountsApi.getStatus(), storageApi.getStatus()]);
    setAccountMeta({
      has_credentials: accRes.data.has_credentials,
      login_mode: accRes.data.login_mode,
    });
    setStorageStatus(r2Res.data);
  };

  useEffect(() => {
    loadIntegrations();
  }, []);

  const handleOAuthConnect = async (mode) => {
    try {
      const res = await accountsApi.connect(mode);
      if (res.data.auth_url) {
        window.location.href = res.data.auth_url;
      } else {
        setBanner({ type: 'warning', message: res.data.message || 'Configure INSTAGRAM_APP_ID in .env first.' });
      }
    } catch (err) {
      setBanner({ type: 'error', message: err.response?.data?.detail || 'OAuth initialization failed.' });
    }
  };

  const handleTokenConnect = async (e) => {
    e.preventDefault();
    setBusy(true);
    try {
      const res = await accountsApi.connectWithToken({
        access_token: tokenForm.access_token,
        auth_provider: tokenForm.auth_provider,
        instagram_user_id: tokenForm.instagram_user_id || null,
      });
      setBanner({ type: 'success', message: res.data.message });
      setTokenForm({ ...tokenForm, access_token: '', instagram_user_id: '' });
      await Promise.all([fetchStats(), loadIntegrations()]);
    } catch (err) {
      setBanner({
        type: 'error',
        message: err.response?.data?.error || err.response?.data?.detail || 'Meta rejected the token.',
      });
    } finally {
      setBusy(false);
    }
  };

  const handleRefresh = async (id) => {
    setBusy(true);
    try {
      const res = await accountsApi.refresh(id);
      setBanner({ type: 'success', message: res.data.message });
      await fetchStats();
    } catch (err) {
      setBanner({
        type: 'error',
        message: err.response?.data?.error || err.response?.data?.detail || 'Token refresh failed.',
      });
    } finally {
      setBusy(false);
    }
  };

  const handleDisconnect = async (id, name) => {
    await accountsApi.disconnect(id);
    setBanner({ type: 'warning', message: `Disconnected @${name}.` });
    await Promise.all([fetchStats(), loadIntegrations()]);
  };

  const handleTestR2 = async () => {
    setBusy(true);
    try {
      const res = await storageApi.testConnection();
      setBanner({
        type: res.data.ok ? 'success' : 'warning',
        message: res.data.message,
      });
    } catch (err) {
      setBanner({
        type: 'error',
        message: err.response?.data?.error || err.response?.data?.detail || 'R2 connection test failed.',
      });
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-6 max-w-5xl">
      {/* Connect Instagram Professional Accounts */}
      <div className="bg-dark-900 border border-slate-800/80 rounded-xl p-6 space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <Instagram className="w-6 h-6 text-pink-400" />
            <div>
              <h2 className="text-base font-semibold text-white">Instagram Professional Accounts</h2>
              <p className="text-xs text-slate-400">
                Connect unlimited Business/Creator accounts via official Meta OAuth (no passwords collected).
              </p>
            </div>
          </div>

          <div className="flex flex-wrap gap-2">
            <button
              onClick={() => handleOAuthConnect('instagram')}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg text-xs font-medium bg-brand-600 hover:bg-brand-500 text-white"
            >
              <Link2 className="w-3.5 h-3.5" />
              OAuth (Instagram Login)
            </button>
            <button
              onClick={() => handleOAuthConnect('facebook')}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg text-xs font-medium bg-slate-800 hover:bg-slate-700 text-white"
            >
              <Link2 className="w-3.5 h-3.5" />
              OAuth (Facebook Page Login)
            </button>
          </div>
        </div>

        {!accountMeta.has_credentials && (
          <div className="bg-amber-500/10 border border-amber-500/20 rounded-lg p-3 text-xs text-amber-300 flex items-center gap-2">
            <AlertTriangle className="w-4 h-4 shrink-0" />
            <span>
              Set <code>INSTAGRAM_APP_ID</code> and <code>INSTAGRAM_APP_SECRET</code> in <code>.env</code> for browser OAuth, or verify &amp; attach a Meta Graph API token below.
            </span>
          </div>
        )}

        {/* Connected Accounts List */}
        <div className="space-y-2.5">
          {accounts.map((acc) => (
            <div
              key={acc.id}
              className="bg-dark-850 border border-slate-800 rounded-lg p-4 flex flex-wrap items-center justify-between gap-4"
            >
              <div>
                <div className="flex items-center gap-2">
                  <span className="text-sm font-semibold text-white">@{acc.account_name}</span>
                  <span className="text-[10px] px-2 py-0.5 rounded bg-slate-800 text-slate-300 font-mono">
                    {acc.auth_provider}
                  </span>
                  <span
                    className={`text-[10px] px-2 py-0.5 rounded font-semibold ${
                      acc.connection_status === 'CONNECTED'
                        ? 'bg-emerald-500/10 text-emerald-400'
                        : 'bg-rose-500/10 text-rose-400'
                    }`}
                  >
                    {acc.connection_status}
                  </span>
                </div>
                <p className="text-xs text-slate-400 font-mono mt-1">
                  IG User ID: {acc.instagram_user_id} • Pending: {acc.stats?.pending ?? 0} • Published:{' '}
                  {acc.stats?.published ?? 0}
                </p>
                {acc.last_error && <p className="text-xs text-rose-400 mt-1">{acc.last_error}</p>}
              </div>

              <div className="flex items-center gap-2">
                <button
                  onClick={() => toggleAccountPause(acc)}
                  className="px-3 py-1.5 rounded text-xs bg-slate-800 hover:bg-slate-700 text-slate-200"
                >
                  {acc.is_paused ? 'Resume' : 'Pause'}
                </button>
                <button
                  onClick={() => handleRefresh(acc.id)}
                  disabled={busy}
                  className="inline-flex items-center gap-1 px-3 py-1.5 rounded text-xs bg-slate-800 hover:bg-slate-700 text-slate-200"
                >
                  <RefreshCw className="w-3.5 h-3.5" /> Verify/Refresh
                </button>
                <button
                  onClick={() => handleDisconnect(acc.id, acc.account_name)}
                  className="inline-flex items-center gap-1 px-3 py-1.5 rounded text-xs bg-rose-600/20 hover:bg-rose-600/30 text-rose-300"
                >
                  <Trash2 className="w-3.5 h-3.5" /> Disconnect
                </button>
              </div>
            </div>
          ))}
        </div>

        {/* Connect via Verified Meta Token */}
        <form onSubmit={handleTokenConnect} className="pt-4 border-t border-slate-800/80 space-y-3">
          <div className="flex items-center gap-2 text-xs font-semibold text-slate-300">
            <KeyRound className="w-4 h-4 text-brand-400" />
            Connect Using Verified Meta Graph API Token
          </div>
          <div className="grid grid-cols-1 md:grid-cols-4 gap-3">
            <select
              value={tokenForm.auth_provider}
              onChange={(e) => setTokenForm({ ...tokenForm, auth_provider: e.target.value })}
              className="bg-dark-850 border border-slate-700/80 rounded-lg px-3 py-2 text-xs text-white"
            >
              <option value="instagram">Instagram Login Token</option>
              <option value="facebook">Facebook Page Login Token</option>
            </select>
            <input
              type="password"
              required
              placeholder="Paste Meta User Access Token"
              value={tokenForm.access_token}
              onChange={(e) => setTokenForm({ ...tokenForm, access_token: e.target.value })}
              className="md:col-span-2 bg-dark-850 border border-slate-700/80 rounded-lg px-3 py-2 text-xs text-white"
            />
            <button
              type="submit"
              disabled={busy}
              className="px-4 py-2 rounded-lg text-xs font-medium bg-emerald-600 hover:bg-emerald-500 text-white disabled:opacity-50"
            >
              Verify &amp; Connect
            </button>
          </div>
        </form>
      </div>

      {/* Cloudflare R2 Temporary Storage */}
      <div className="bg-dark-900 border border-slate-800/80 rounded-xl p-6 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <HardDrive className="w-6 h-6 text-brand-400" />
            <div>
              <h2 className="text-base font-semibold text-white">Cloudflare R2 (Temporary Media Storage)</h2>
              <p className="text-xs text-slate-400">
                Credentials live strictly in <code>.env</code>. Videos are uploaded just-in-time and deleted after publishing.
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <button
              onClick={handleTestR2}
              disabled={busy}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg text-xs font-medium bg-slate-800 hover:bg-slate-700 text-white"
            >
              <CheckCircle2 className="w-3.5 h-3.5" /> Test R2 Bucket
            </button>
          </div>
        </div>

        {storageStatus && (
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
            <div className="bg-dark-850 border border-slate-800 rounded-lg p-3">
              <p className="text-slate-400">Status</p>
              <p className={`font-semibold mt-1 ${storageStatus.configured ? 'text-emerald-400' : 'text-amber-400'}`}>
                {storageStatus.configured ? 'Configured' : 'Missing .env keys'}
              </p>
            </div>
            <div className="bg-dark-850 border border-slate-800 rounded-lg p-3">
              <p className="text-slate-400">Bucket</p>
              <p className="font-mono text-white mt-1 truncate">{storageStatus.bucket_name || '-'}</p>
            </div>
            <div className="bg-dark-850 border border-slate-800 rounded-lg p-3">
              <p className="text-slate-400">Failed Retention</p>
              <p className="font-semibold text-white mt-1">{storageStatus.failed_retention_hours} hrs</p>
            </div>
            <div className="bg-dark-850 border border-slate-800 rounded-lg p-3">
              <p className="text-slate-400">Uncertain Retention</p>
              <p className="font-semibold text-white mt-1">{storageStatus.uncertain_retention_hours} hrs</p>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
