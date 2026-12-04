import React, { useEffect, useState, useCallback } from 'react';
import { ListOrdered, RotateCw, ShieldCheck, Trash2, Calendar } from 'lucide-react';
import { useApp } from '../context/AppContext';
import { queueApi, videosApi } from '../services/api';

export default function PublishingQueue() {
  const { selectedAccountId, setBanner, fetchStats } = useApp();
  const [queue, setQueue] = useState([]);
  const [loading, setLoading] = useState(true);
  const [rescheduleId, setRescheduleId] = useState(null);
  const [newTime, setNewTime] = useState('');

  const loadQueue = useCallback(async () => {
    setLoading(true);
    try {
      const res = await queueApi.getQueue(selectedAccountId, true);
      setQueue(res.data.queue || []);
    } finally {
      setLoading(false);
    }
  }, [selectedAccountId]);

  useEffect(() => {
    loadQueue();
  }, [loadQueue]);

  const handleRetryOrVerify = async (job) => {
    try {
      const res = await queueApi.retry(job.id);
      setBanner({ type: 'success', message: res.data.message });
      await Promise.all([loadQueue(), fetchStats()]);
    } catch (err) {
      setBanner({ type: 'error', message: err.response?.data?.detail || 'Retry failed' });
    }
  };

  const handleReschedule = async (jobId) => {
    if (!newTime) return;
    try {
      await queueApi.reschedule(jobId, new Date(newTime).toISOString());
      setRescheduleId(null);
      setNewTime('');
      setBanner({ type: 'success', message: 'Job rescheduled.' });
      await Promise.all([loadQueue(), fetchStats()]);
    } catch (err) {
      setBanner({ type: 'error', message: err.response?.data?.detail || 'Reschedule failed' });
    }
  };

  const handleDelete = async (jobId) => {
    await videosApi.delete(jobId);
    setBanner({ type: 'warning', message: 'Removed job from queue.' });
    await Promise.all([loadQueue(), fetchStats()]);
  };

  return (
    <div className="space-y-4">
      {loading ? (
        <div className="text-sm text-slate-400">Loading publishing queue...</div>
      ) : queue.length === 0 ? (
        <div className="bg-dark-900 border border-slate-800/80 rounded-xl p-10 text-center text-slate-400 text-sm">
          <ListOrdered className="w-8 h-8 mx-auto mb-2 opacity-50" />
          Publishing queue is currently empty.
        </div>
      ) : (
        <div className="bg-dark-900 border border-slate-800/80 rounded-xl overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-dark-850 text-slate-400 border-b border-slate-800">
                <tr>
                  <th className="px-4 py-3">Seq</th>
                  <th className="px-4 py-3">Account</th>
                  <th className="px-4 py-3">Filename</th>
                  <th className="px-4 py-3">Caption</th>
                  <th className="px-4 py-3">Scheduled Slot</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70">
                {queue.map((job) => (
                  <tr key={job.id} className="hover:bg-dark-850/40">
                    <td className="px-4 py-3 font-mono text-slate-400">#{job.sequence_number}</td>
                    <td className="px-4 py-3 font-medium text-brand-300">
                      {job.account_name ? `@${job.account_name}` : '-'}
                    </td>
                    <td className="px-4 py-3 font-medium text-white">{job.filename}</td>
                    <td className="px-4 py-3 text-slate-300 max-w-xs truncate">{job.caption}</td>
                    <td className="px-4 py-3 font-mono text-slate-300">
                      {rescheduleId === job.id ? (
                        <div className="flex items-center gap-1.5">
                          <input
                            type="datetime-local"
                            value={newTime}
                            onChange={(e) => setNewTime(e.target.value)}
                            className="bg-dark-850 border border-slate-700 rounded px-2 py-1 text-white"
                          />
                          <button
                            onClick={() => handleReschedule(job.id)}
                            className="px-2 py-1 rounded bg-brand-600 text-white"
                          >
                            Save
                          </button>
                        </div>
                      ) : job.scheduled_at ? (
                        new Date(job.scheduled_at).toLocaleString()
                      ) : (
                        'Unscheduled'
                      )}
                    </td>
                    <td className="px-4 py-3">
                      <span
                        className={`px-2 py-0.5 rounded text-[10px] font-semibold ${
                          job.status === 'FAILED'
                            ? 'bg-rose-500/10 text-rose-400'
                            : job.status === 'UNCERTAIN'
                            ? 'bg-purple-500/10 text-purple-300'
                            : 'bg-amber-500/10 text-amber-400'
                        }`}
                      >
                        {job.status}
                      </span>
                      {job.last_error && (
                        <p className="text-[10px] text-rose-400 mt-1 max-w-[200px] truncate" title={job.last_error}>
                          {job.last_error}
                        </p>
                      )}
                    </td>
                    <td className="px-4 py-3 text-right">
                      <div className="inline-flex items-center gap-1.5">
                        {(job.status === 'FAILED' || job.status === 'UNCERTAIN') && (
                          <button
                            onClick={() => handleRetryOrVerify(job)}
                            className="inline-flex items-center gap-1 px-2.5 py-1 rounded bg-brand-600/20 text-brand-300 hover:bg-brand-600/30"
                          >
                            {job.status === 'UNCERTAIN' ? (
                              <>
                                <ShieldCheck className="w-3.5 h-3.5" /> Verify
                              </>
                            ) : (
                              <>
                                <RotateCw className="w-3.5 h-3.5" /> Retry
                              </>
                            )}
                          </button>
                        )}
                        {job.status === 'PENDING' && (
                          <button
                            onClick={() => setRescheduleId(rescheduleId === job.id ? null : job.id)}
                            className="p-1 text-slate-400 hover:text-white hover:bg-slate-800 rounded"
                            title="Reschedule"
                          >
                            <Calendar className="w-4 h-4" />
                          </button>
                        )}
                        <button
                          onClick={() => handleDelete(job.id)}
                          className="p-1 text-slate-400 hover:text-rose-400 hover:bg-slate-800 rounded"
                          title="Remove from queue"
                        >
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
