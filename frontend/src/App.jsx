import React from 'react';
import { Routes, Route, useLocation } from 'react-router-dom';
import Sidebar from './components/layout/Sidebar';
import Header from './components/layout/Header';
import Dashboard from './pages/Dashboard';
import BulkImport from './pages/BulkImport';
import VideoLibrary from './pages/VideoLibrary';
import PublishingQueue from './pages/PublishingQueue';
import ContentCalendar from './pages/ContentCalendar';
import PublishingHistory from './pages/PublishingHistory';
import Integrations from './pages/Integrations';
import Settings from './pages/Settings';

const routeMeta = {
  '/': { title: 'Dashboard', subtitle: 'Multi-account Reel automation and R2 storage monitoring' },
  '/import': { title: 'Bulk Import', subtitle: 'Import CSV manifests and match local Windows folders' },
  '/videos': { title: 'Video Library', subtitle: 'Manage queued, published, and failed Reels per account' },
  '/queue': { title: 'Publishing Queue', subtitle: 'Inspect, reschedule, verify, and retry upcoming Reels' },
  '/calendar': { title: 'Content Calendar', subtitle: 'Daily publishing timeline across connected accounts' },
  '/history': { title: 'Publishing History', subtitle: 'Audit logs, Instagram media IDs, and error history' },
  '/integrations': { title: 'Integrations', subtitle: 'Connect Instagram Business accounts and monitor Cloudflare R2' },
  '/settings': { title: 'Settings', subtitle: 'Independent per-account schedule limits, times, and timezones' },
};

export default function App() {
  const location = useLocation();
  const currentMeta = routeMeta[location.pathname] || routeMeta['/'];

  return (
    <div className="min-h-screen bg-dark-950 text-slate-100 flex">
      <Sidebar />
      <div className="flex-1 flex flex-col min-w-0">
        <Header title={currentMeta.title} subtitle={currentMeta.subtitle} />
        <main className="flex-1 p-8 overflow-y-auto">
          <Routes>
            <Route path="/" element={<Dashboard />} />
            <Route path="/import" element={<BulkImport />} />
            <Route path="/videos" element={<VideoLibrary />} />
            <Route path="/queue" element={<PublishingQueue />} />
            <Route path="/calendar" element={<ContentCalendar />} />
            <Route path="/history" element={<PublishingHistory />} />
            <Route path="/integrations" element={<Integrations />} />
            <Route path="/settings" element={<Settings />} />
          </Routes>
        </main>
      </div>
    </div>
  );
}
