import React from 'react';
import { Routes, Route, useLocation } from 'react-router-dom';
import Sidebar from './components/layout/Sidebar';
import Header from './components/layout/Header';
import Dashboard from './pages/Dashboard';
import Settings from './pages/Settings';
import PlaceholderPage from './pages/PlaceholderPage';

const routeMeta = {
  '/': { title: 'Dashboard', subtitle: 'Overview of your Reel automation pipeline' },
  '/import': { title: 'Bulk Import', subtitle: 'Import CSV manifests and match video files' },
  '/videos': { title: 'Video Library', subtitle: 'Manage scanned local and Drive videos' },
  '/queue': { title: 'Publishing Queue', subtitle: 'Inspect and reorder upcoming scheduled Reels' },
  '/calendar': { title: 'Content Calendar', subtitle: 'Daily and weekly publishing timeline' },
  '/history': { title: 'Publishing History', subtitle: 'Audit logs, Instagram media IDs, and retries' },
  '/integrations': { title: 'Integrations', subtitle: 'Connect Instagram Business, Google Drive, and R2 storage' },
  '/settings': { title: 'Settings', subtitle: 'Schedule slots, timezone, and retry defaults' },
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
            <Route
              path="/import"
              element={
                <PlaceholderPage
                  title="Bulk CSV Import"
                  phase="Phase 3"
                  description="Upload CSV manifests, auto-generate CSV templates from local folders, validate metadata, and preview matched videos before queuing."
                />
              }
            />
            <Route
              path="/videos"
              element={
                <PlaceholderPage
                  title="Video Library & Local Scanner"
                  phase="Phase 2"
                  description="Select local directories, inspect video metadata via FFprobe, preview Reels, and edit captions or hashtags."
                />
              }
            />
            <Route
              path="/queue"
              element={
                <PlaceholderPage
                  title="Publishing Queue"
                  phase="Phase 4"
                  description="Manage upcoming APScheduler database-backed jobs, reorder sequence numbers, and adjust scheduled dates."
                />
              }
            />
            <Route
              path="/calendar"
              element={
                <PlaceholderPage
                  title="Content Calendar"
                  phase="Phase 4"
                  description="Visualize your scheduled 12:00 PM and 7:00 PM daily publishing slots in daily and weekly views."
                />
              }
            />
            <Route
              path="/history"
              element={
                <PlaceholderPage
                  title="Publishing History"
                  phase="Phase 8"
                  description="Review published Instagram Reel IDs, error diagnostics, and safe retry actions."
                />
              }
            />
            <Route
              path="/integrations"
              element={
                <PlaceholderPage
                  title="Integrations"
                  phase="Phases 5–7"
                  description="Connect Google Drive OAuth 2.0, Cloudflare R2 temporary storage, and Meta Instagram Graph API."
                />
              }
            />
            <Route path="/settings" element={<Settings />} />
          </Routes>
        </main>
      </div>
    </div>
  );
}
