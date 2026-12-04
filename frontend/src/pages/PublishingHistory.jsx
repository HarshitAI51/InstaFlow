import React, { useEffect, useState } from 'react';
import { History } from 'lucide-react';
import { useApp } from '../context/AppContext';
import { historyApi } from '../services/api';

export default function PublishingHistory() {
  const { selectedAccountId } = useApp();
  const [logs, setLogs] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    historyApi
      .list(selectedAccountId ? { account_id: selectedAccountId } : {})
      .then((res) => setLogs(res.data.logs || []))
      .finally(() => setLoading(false));
  }, [selectedAccountId]);

  if (loading) return <div className="text-sm text-slate-400">Loading audit history...</div>;

  if (logs.length === 0) {
    return (
      <div className="bg-dark-900 border border-slate-800/80 rounded-xl p-10 text-center text-slate-400 text-sm">
        <History className="w-8 h-8 mx-auto mb-2 opacity-50" />
        No publishing audit logs recorded yet.
      </div>
    );
  }

  return (
    <div className="bg-dark-900 border border-slate-800/80 rounded-xl overflow-hidden">
      <div className="overflow-x-auto">
        <table className="w-full text-left text-xs">
          <thead className="bg-dark-850 text-slate-400 border-b border-slate-800">
            <tr>
              <th className="px-4 py-3">Timestamp</th>
              <th className="px-4 py-3">Account</th>
              <th className="px-4 py-3">Action</th>
              <th className="px-4 py-3">Result</th>
              <th className="px-4 py-3">File / Media ID</th>
              <th className="px-4 py-3">Details</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800/70">
            {logs.map((log) => (
              <tr key={log.id} className="hover:bg-dark-850/40">
                <td className="px-4 py-3 font-mono text-slate-400">
                  {log.created_at ? new Date(log.created_at).toLocaleString() : '-'}
                </td>
                <td className="px-4 py-3 text-brand-300">
                  {log.account_name ? `@${log.account_name}` : 'System'}
                </td>
                <td className="px-4 py-3 font-mono text-white">{log.action}</td>
                <td className="px-4 py-3">
                  <span
                    className={`px-2 py-0.5 rounded text-[10px] font-semibold ${
                      log.result.includes('SUCCESS') || log.result.includes('PUBLISHED')
                        ? 'bg-emerald-500/10 text-emerald-400'
                        : log.result.includes('RETRY')
                        ? 'bg-amber-500/10 text-amber-400'
                        : 'bg-rose-500/10 text-rose-400'
                    }`}
                  >
                    {log.result}
                  </span>
                </td>
                <td className="px-4 py-3 font-mono text-slate-300">
                  {log.filename || '-'}
                  {log.instagram_media_id && (
                    <span className="block text-[10px] text-emerald-400">IG: {log.instagram_media_id}</span>
                  )}
                </td>
                <td className="px-4 py-3 text-slate-400 max-w-md truncate" title={log.error_message || ''}>
                  {log.error_message || '-'}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
