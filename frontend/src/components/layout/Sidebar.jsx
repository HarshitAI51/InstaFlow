import React from 'react';
import { NavLink } from 'react-router-dom';
import {
  LayoutDashboard,
  UploadCloud,
  Film,
  ListOrdered,
  Calendar,
  History,
  Share2,
  Settings,
  Flame,
  Radio
} from 'lucide-react';

const navItems = [
  { name: 'Dashboard', path: '/', icon: LayoutDashboard },
  { name: 'Bulk Import', path: '/import', icon: UploadCloud },
  { name: 'Video Library', path: '/videos', icon: Film },
  { name: 'Publishing Queue', path: '/queue', icon: ListOrdered },
  { name: 'Content Calendar', path: '/calendar', icon: Calendar },
  { name: 'Publishing History', path: '/history', icon: History },
  { name: 'Integrations', path: '/integrations', icon: Share2 },
  { name: 'Settings', path: '/settings', icon: Settings },
];

export default function Sidebar() {
  return (
    <aside className="w-64 bg-dark-900 border-r border-slate-800/80 flex flex-col justify-between shrink-0 select-none">
      {/* Brand Logo & Name */}
      <div>
        <div className="h-16 px-6 flex items-center gap-3 border-b border-slate-800/80">
          <div className="w-9 h-9 rounded-xl bg-gradient-to-tr from-brand-600 to-indigo-400 flex items-center justify-center shadow-lg shadow-brand-500/20">
            <Flame className="w-5 h-5 text-white" />
          </div>
          <div>
            <span className="font-bold text-lg tracking-tight text-white flex items-center gap-1.5">
              InstaFlow
              <span className="text-[10px] uppercase font-semibold tracking-wider px-1.5 py-0.5 rounded bg-brand-500/10 text-brand-400 border border-brand-500/20">v0.1</span>
            </span>
            <p className="text-xs text-slate-400">Reel Bulk Publisher</p>
          </div>
        </div>

        {/* Navigation Links */}
        <nav className="p-3 space-y-1">
          {navItems.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.path}
                to={item.path}
                className={({ isActive }) =>
                  `flex items-center gap-3 px-3.5 py-2.5 rounded-lg text-sm font-medium transition-colors ${
                    isActive
                      ? 'bg-brand-600/15 text-indigo-400 border border-brand-500/20 shadow-sm'
                      : 'text-slate-400 hover:text-slate-200 hover:bg-slate-800/50'
                  }`
                }
              >
                <Icon className="w-4 h-4 shrink-0" />
                <span>{item.name}</span>
              </NavLink>
            );
          })}
        </nav>
      </div>

      {/* Footer System Status */}
      <div className="p-4 border-t border-slate-800/80 m-3 bg-dark-850/60 rounded-xl border border-slate-800/40">
        <div className="flex items-center justify-between text-xs mb-1.5">
          <span className="text-slate-400">Engine Status</span>
          <span className="inline-flex items-center gap-1 text-emerald-400 font-medium">
            <Radio className="w-3 h-3 animate-pulse" /> Live
          </span>
        </div>
        <div className="text-[11px] text-slate-400 space-y-0.5 font-mono">
          <p>DB: SQLite (WAL)</p>
          <p>Host: 127.0.0.1:8000</p>
        </div>
      </div>
    </aside>
  );
}
