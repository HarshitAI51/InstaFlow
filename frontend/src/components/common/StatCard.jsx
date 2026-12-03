import React from 'react';

export default function StatCard({ title, value, subtitle, icon: Icon, accentClass = 'text-brand-400 bg-brand-500/10 border-brand-500/20' }) {
  return (
    <div className="bg-dark-900 border border-slate-800/80 rounded-xl p-5 flex items-start justify-between hover:border-slate-700/80 transition-colors">
      <div>
        <p className="text-xs font-medium text-slate-400 uppercase tracking-wider">{title}</p>
        <p className="text-2xl font-bold text-white mt-2">{value}</p>
        {subtitle && <p className="text-xs text-slate-400 mt-1">{subtitle}</p>}
      </div>
      {Icon && (
        <div className={`p-2.5 rounded-lg border ${accentClass}`}>
          <Icon className="w-5 h-5" />
        </div>
      )}
    </div>
  );
}
