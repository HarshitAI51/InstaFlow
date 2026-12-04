import React, { useEffect, useState, useCallback } from 'react';
import { Film, Trash2, Edit3, Check, X } from 'lucide-react';
import { useApp } from '../context/AppContext';
import { videosApi } from '../services/api';

export default function VideoLibrary() {
  const { selectedAccountId, setBanner, fetchStats } = useApp();
  const [videos, setVideos] = useState([]);
  const [statusFilter, setStatusFilter] = useState('');
  const [loading, setLoading] = useState(true);
  const [editingId, setEditingId] = useState(null);
  const [editForm, setEditForm] = useState({ caption: '', hashtags: '' });

  const loadVideos = useCallback(async () => {
    setLoading(true);
    try {
      const res = await videosApi.list({
        ...(selectedAccountId ? { account_id: selectedAccountId } : {}),
        ...(statusFilter ? { status: statusFilter } : {}),
      });
      setVideos(res.data.items || []);
    } finally {
      setLoading(false);
    }
  }, [selectedAccountId, statusFilter]);

  useEffect(() => {
    loadVideos();
  }, [loadVideos]);

  const startEdit = (v) => {
    setEditingId(v.id);
    setEditForm({ caption: v.caption || '', hashtags: v.hashtags || '' });
  };

  const saveEdit = async (id) => {
    await videosApi.update(id, editForm);
    setEditingId(null);
    setBanner({ type: 'success', message: 'Updated video caption & hashtags.' });
    await loadVideos();
  };

  const removeJob = async (id) => {
    await videosApi.delete(id);
    setBanner({ type: 'warning', message: 'Removed job from InstaFlow (local file untouched).' });
    await Promise.all([loadVideos(), fetchStats()]);
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          {['', 'PENDING', 'PUBLISHED', 'FAILED', 'UNCERTAIN'].map((st) => (
            <button
              key={st || 'ALL'}
              onClick={() => setStatusFilter(st)}
              className={`px-3 py-1.5 rounded-lg text-xs font-medium border transition-colors ${
                statusFilter === st
                  ? 'bg-brand-600/20 border-brand-500/40 text-brand-300'
                  : 'bg-dark-900 border-slate-800 text-slate-400 hover:text-white'
              }`}
            >
              {st || 'All Statuses'}
            </button>
          ))}
        </div>
        <span className="text-xs text-slate-400">{videos.length} video job(s)</span>
      </div>

      {loading ? (
        <div className="text-sm text-slate-400">Loading video library...</div>
      ) : videos.length === 0 ? (
        <div className="bg-dark-900 border border-slate-800/80 rounded-xl p-10 text-center text-slate-400 text-sm">
          <Film className="w-8 h-8 mx-auto mb-2 opacity-50" />
          No video jobs found for this filter.
        </div>
      ) : (
        <div className="bg-dark-900 border border-slate-800/80 rounded-xl overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-dark-850 text-slate-400 border-b border-slate-800">
                <tr>
                  <th className="px-4 py-3">Account</th>
                  <th className="px-4 py-3">Filename</th>
                  <th className="px-4 py-3">Caption & Hashtags</th>
                  <th className="px-4 py-3">Scheduled</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70">
                {videos.map((v) => (
                  <tr key={v.id} className="hover:bg-dark-850/40">
                    <td className="px-4 py-3 font-medium text-brand-300">
                      {v.account_name ? `@${v.account_name}` : '-'}
                    </td>
                    <td className="px-4 py-3">
                      <p className="font-medium text-white">{v.filename}</p>
                      <p className="text-[11px] text-slate-500 font-mono truncate max-w-xs">{v.source_reference}</p>
                    </td>
                    <td className="px-4 py-3 max-w-sm">
                      {editingId === v.id ? (
                        <div className="space-y-1.5">
                          <input
                            value={editForm.caption}
                            onChange={(e) => setEditForm({ ...editForm, caption: e.target.value })}
                            className="w-full bg-dark-850 border border-slate-700 rounded px-2 py-1 text-white"
                          />
                          <input
                            value={editForm.hashtags}
                            onChange={(e) => setEditForm({ ...editForm, hashtags: e.target.value })}
                            className="w-full bg-dark-850 border border-slate-700 rounded px-2 py-1 text-slate-300"
                          />
                        </div>
                      ) : (
                        <>
                          <p className="text-slate-200 line-clamp-2">{v.caption}</p>
                          {v.hashtags && <p className="text-slate-500 mt-0.5 truncate">{v.hashtags}</p>}
                        </>
                      )}
                    </td>
                    <td className="px-4 py-3 font-mono text-slate-300">
                      {v.scheduled_at ? new Date(v.scheduled_at).toLocaleString() : 'Unscheduled'}
                    </td>
                    <td className="px-4 py-3">
                      <span
                        className={`px-2 py-0.5 rounded text-[10px] font-semibold ${
                          v.status === 'PUBLISHED'
                            ? 'bg-emerald-500/10 text-emerald-400'
                            : v.status === 'FAILED' || v.status === 'UNCERTAIN'
                            ? 'bg-rose-500/10 text-rose-400'
                            : 'bg-amber-500/10 text-amber-400'
                        }`}
                      >
                        {v.status}
                      </span>
                      {v.last_error && (
                        <p className="text-[10px] text-rose-400 mt-1 max-w-[180px] truncate" title={v.last_error}>
                          {v.last_error}
                        </p>
                      )}
                    </td>
                    <td className="px-4 py-3 text-right">
                      <div className="inline-flex items-center gap-1.5">
                        {editingId === v.id ? (
                          <>
                            <button onClick={() => saveEdit(v.id)} className="p-1 text-emerald-400 hover:bg-slate-800 rounded">
                              <Check className="w-4 h-4" />
                            </button>
                            <button onClick={() => setEditingId(null)} className="p-1 text-slate-400 hover:bg-slate-800 rounded">
                              <X className="w-4 h-4" />
                            </button>
                          </>
                        ) : (
                          <button onClick={() => startEdit(v)} className="p-1 text-slate-400 hover:text-white hover:bg-slate-800 rounded">
                            <Edit3 className="w-4 h-4" />
                          </button>
                        )}
                        <button onClick={() => removeJob(v.id)} className="p-1 text-slate-400 hover:text-rose-400 hover:bg-slate-800 rounded">
                          <Trash2 className="w-4 h-4" />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
