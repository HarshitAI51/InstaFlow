import React from 'react';
import { Layers } from 'lucide-react';

export default function PlaceholderPage({ title, phase, description }) {
  return (
    <div className="bg-dark-900 border border-slate-800/80 rounded-xl p-10 text-center max-w-xl mx-auto mt-8">
      <div className="w-12 h-12 rounded-xl bg-brand-500/10 border border-brand-500/20 flex items-center justify-center mx-auto mb-4">
        <Layers className="w-6 h-6 text-brand-400" />
      </div>
      <span className="inline-block px-2.5 py-0.5 rounded-full text-[11px] font-semibold uppercase tracking-wider bg-slate-800 text-slate-300 border border-slate-700 mb-3">
        {phase}
      </span>
      <h2 className="text-lg font-semibold text-white">{title}</h2>
      <p className="text-sm text-slate-400 mt-2 leading-relaxed">{description}</p>
    </div>
  );
}
