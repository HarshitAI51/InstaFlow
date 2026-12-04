import React, { useEffect, useState } from 'react';
import { Calendar as CalendarIcon } from 'lucide-react';
import { useApp } from '../context/AppContext';
import { queueApi } from '../services/api';

export default function ContentCalendar() {
  const { selectedAccountId } = useApp();
  const [grouped, setGrouped] = useState({});
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    queueApi
      .getQueue(selectedAccountId, true)
      .then((res) => {
        const items = res.data.queue || [];
        const byDay = {};
        items.forEach((job) => {
          const dayKey = job.scheduled_at
            ? new Date(job.scheduled_at).toLocaleDateString(undefined, {
                weekday: 'short',
                year: 'numeric',
                month: 'short',
                day: 'numeric',
              })
            : 'Unscheduled';
          if (!byDay[dayKey]) byDay[dayKey] = [];
          byDay[dayKey].push(job);
        });
        setGrouped(byDay);
      })
      .finally(() => setLoading(false));
  }, [selectedAccountId]);

  if (loading) {
    return <div className="text-sm text-slate-400">Loading content calendar...</div>;
  }

  const days = Object.keys(grouped);
  if (days.length === 0) {
    return (
      <div className="bg-dark-900 border border-slate-800/80 rounded-xl p-10 text-center text-slate-400 text-sm">
        <CalendarIcon className="w-8 h-8 mx-auto mb-2 opacity-50" />
        No scheduled Reels on the calendar yet.
      </div>
    );
  }

  return (
    <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
      {days.map((day) => (
        <div key={day} className="bg-dark-900 border border-slate-800/80 rounded-xl p-5 space-y-3">
          <div className="flex items-center justify-between border-b border-slate-800/80 pb-2.5">
            <h3 className="text-sm font-semibold text-white">{day}</h3>
            <span className="text-xs text-slate-400">{grouped[day].length} slot(s)</span>
          </div>
          <div className="space-y-2.5">
            {grouped[day].map((job) => (
              <div key={job.id} className="bg-dark-850 border border-slate-800 rounded-lg p-3 text-xs">
                <div className="flex items-center justify-between">
                  <span className="font-mono text-brand-300">
                    {job.scheduled_at
                      ? new Date(job.scheduled_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
                      : '--:--'}
                  </span>
                  <span className="text-slate-400">@{job.account_name || 'account'}</span>
                </div>
                <p className="font-medium text-white mt-1 truncate">{job.filename}</p>
                <p className="text-slate-400 mt-0.5 line-clamp-1">{job.caption}</p>
              </div>
            ))}
          </div>
        </div>
      ))}
    </div>
  );
}
