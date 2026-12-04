import React, { useState, useEffect } from 'react';
import { UploadCloud, FolderSearch, Download, CheckCircle2, AlertTriangle, FileSpreadsheet } from 'lucide-react';
import { useApp } from '../context/AppContext';
import { importsApi, videosApi } from '../services/api';

export default function BulkImport() {
  const { accounts, selectedAccountId, fetchStats, setBanner } = useApp();
  const [accountId, setAccountId] = useState(selectedAccountId || (accounts[0]?.id ?? ''));
  const [folderPath, setFolderPath] = useState('');
  const [scanResult, setScanResult] = useState(null);
  const [csvFile, setCsvFile] = useState(null);
  const [preview, setPreview] = useState(null);
  const [loading, setLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState(null);

  useEffect(() => {
    if (selectedAccountId) {
      setAccountId(selectedAccountId);
    } else if (!accountId && accounts.length > 0) {
      setAccountId(accounts[0].id);
    }
  }, [selectedAccountId, accounts, accountId]);

  const handleScanFolder = async () => {
    if (!folderPath.trim()) return;
    setErrorMsg(null);
    setLoading(true);
    try {
      const res = await videosApi.scanFolder(folderPath.trim());
      setScanResult(res.data);
    } catch (err) {
      setErrorMsg(err.response?.data?.error || err.response?.data?.detail || 'Failed to scan folder');
    } finally {
      setLoading(false);
    }
  };

  const handleDownloadTemplate = async () => {
    if (!folderPath.trim()) return;
    setErrorMsg(null);
    try {
      const res = await importsApi.generateTemplate(folderPath.trim());
      const blob = new Blob([res.data], { type: 'text/csv;charset=utf-8;' });
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = 'instaflow_template.csv';
      a.click();
      window.URL.revokeObjectURL(url);
    } catch (err) {
      setErrorMsg(err.response?.data?.error || 'Could not generate template from folder.');
    }
  };

  const handlePreviewCsv = async () => {
    if (!csvFile || !accountId) {
      setErrorMsg('Please select a target Instagram account and a CSV file.');
      return;
    }
    setErrorMsg(null);
    setLoading(true);
    try {
      const formData = new FormData();
      formData.append('file', csvFile);
      formData.append('account_id', String(accountId));
      if (folderPath.trim()) formData.append('local_folder', folderPath.trim());
      const res = await importsApi.previewCsv(formData);
      setPreview(res.data);
    } catch (err) {
      setErrorMsg(err.response?.data?.error || err.response?.data?.detail || 'CSV validation failed.');
    } finally {
      setLoading(false);
    }
  };

  const handleConfirmImport = async () => {
    if (!csvFile || !accountId) return;
    setLoading(true);
    setErrorMsg(null);
    try {
      const formData = new FormData();
      formData.append('file', csvFile);
      formData.append('account_id', String(accountId));
      if (folderPath.trim()) formData.append('local_folder', folderPath.trim());
      const res = await importsApi.confirmCsv(formData);
      setBanner({
        type: 'success',
        message: `Imported ${res.data.successful_rows} videos and scheduled ${res.data.scheduled_count} daily slots.`,
      });
      setPreview(null);
      setCsvFile(null);
      await fetchStats();
    } catch (err) {
      setErrorMsg(err.response?.data?.error || err.response?.data?.detail || 'Import failed.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-6 max-w-5xl">
      {errorMsg && (
        <div className="p-3.5 rounded-lg bg-rose-500/10 border border-rose-500/20 text-rose-300 text-xs flex items-center gap-2">
          <AlertTriangle className="w-4 h-4 shrink-0" />
          <span>{errorMsg}</span>
        </div>
      )}

      {/* Step 1: Account & Local Folder */}
      <div className="bg-dark-900 border border-slate-800/80 rounded-xl p-6 space-y-4">
        <h2 className="text-base font-semibold text-white">1. Target Account & Local Video Folder</h2>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1.5">Instagram Account</label>
            <select
              value={accountId}
              onChange={(e) => setAccountId(e.target.value)}
              className="w-full bg-dark-850 border border-slate-700/80 rounded-lg px-3 py-2 text-sm text-white focus:outline-none focus:border-brand-500"
            >
              <option value="">-- Select Account --</option>
              {accounts.map((acc) => (
                <option key={acc.id} value={acc.id}>
                  @{acc.account_name}
                </option>
              ))}
            </select>
          </div>
          <div className="md:col-span-2">
            <label className="block text-xs font-medium text-slate-300 mb-1.5">
              Local Windows Folder Path (Originals stay on disk)
            </label>
            <div className="flex gap-2">
              <input
                type="text"
                placeholder="e.g. C:\Users\hp\Videos\ReelsAccountA"
                value={folderPath}
                onChange={(e) => setFolderPath(e.target.value)}
                className="flex-1 bg-dark-850 border border-slate-700/80 rounded-lg px-3 py-2 text-sm text-white focus:outline-none focus:border-brand-500"
              />
              <button
                type="button"
                onClick={handleScanFolder}
                disabled={loading || !folderPath.trim()}
                className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg text-xs font-medium bg-slate-800 hover:bg-slate-700 text-white disabled:opacity-50"
              >
                <FolderSearch className="w-4 h-4" /> Scan
              </button>
              <button
                type="button"
                onClick={handleDownloadTemplate}
                disabled={!folderPath.trim()}
                className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg text-xs font-medium bg-brand-600/20 hover:bg-brand-600/30 text-brand-300 border border-brand-500/30 disabled:opacity-50"
              >
                <Download className="w-4 h-4" /> CSV Template
              </button>
            </div>
          </div>
        </div>

        {scanResult && (
          <div className="bg-dark-850 border border-slate-800 rounded-lg p-3 text-xs text-slate-300 flex items-center justify-between">
            <span>
              Found <strong className="text-white">{scanResult.total_found}</strong> video file(s) in{' '}
              <span className="font-mono text-slate-400">{scanResult.folder_path}</span>
            </span>
            <span className={scanResult.ffprobe_available ? 'text-emerald-400' : 'text-amber-400'}>
              {scanResult.ffprobe_available ? 'FFprobe Ready' : 'FFprobe not on PATH'}
            </span>
          </div>
        )}
      </div>

      {/* Step 2: CSV Upload */}
      <div className="bg-dark-900 border border-slate-800/80 rounded-xl p-6 space-y-4">
        <h2 className="text-base font-semibold text-white">2. Upload & Validate CSV Manifest</h2>
        <p className="text-xs text-slate-400">
          Required columns: <code className="text-slate-200">filename,source,caption,hashtags</code>
        </p>

        <div className="flex flex-col sm:flex-row items-center gap-4">
          <label className="flex-1 w-full border border-dashed border-slate-700 hover:border-brand-500 rounded-xl p-5 text-center cursor-pointer bg-dark-850/50 transition-colors">
            <FileSpreadsheet className="w-7 h-7 text-brand-400 mx-auto mb-2" />
            <p className="text-sm text-slate-200 font-medium">
              {csvFile ? csvFile.name : 'Choose CSV file'}
            </p>
            <p className="text-xs text-slate-500 mt-1">UTF-8 CSV matching filenames in the selected local folder</p>
            <input
              type="file"
              accept=".csv,text/csv"
              className="hidden"
              onChange={(e) => {
                setCsvFile(e.target.files?.[0] || null);
                setPreview(null);
              }}
            />
          </label>

          <button
            type="button"
            onClick={handlePreviewCsv}
            disabled={loading || !csvFile || !accountId}
            className="inline-flex items-center gap-2 px-5 py-3 rounded-lg text-sm font-medium bg-brand-600 hover:bg-brand-500 text-white disabled:opacity-50 shrink-0"
          >
            <UploadCloud className="w-4 h-4" />
            {loading ? 'Validating...' : 'Validate & Preview'}
          </button>
        </div>
      </div>

      {/* Step 3: Preview Table */}
      {preview && (
        <div className="bg-dark-900 border border-slate-800/80 rounded-xl p-6 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div>
              <h2 className="text-base font-semibold text-white">
                3. Import Validation Report (@{preview.account_name})
              </h2>
              <p className="text-xs text-slate-400 mt-1">
                Total: {preview.total_rows} • Valid:{' '}
                <span className="text-emerald-400 font-semibold">{preview.valid_count}</span> • Errors:{' '}
                <span className="text-rose-400 font-semibold">{preview.error_count}</span>
              </p>
            </div>
            <button
              type="button"
              onClick={handleConfirmImport}
              disabled={loading || preview.valid_count === 0}
              className="inline-flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-medium bg-emerald-600 hover:bg-emerald-500 text-white disabled:opacity-50"
            >
              <CheckCircle2 className="w-4 h-4" />
              Confirm & Schedule {preview.valid_count} Reel(s)
            </button>
          </div>

          <div className="overflow-x-auto border border-slate-800 rounded-lg">
            <table className="w-full text-left text-xs">
              <thead className="bg-dark-850 text-slate-400 border-b border-slate-800">
                <tr>
                  <th className="px-3 py-2.5">Row</th>
                  <th className="px-3 py-2.5">Seq</th>
                  <th className="px-3 py-2.5">Filename</th>
                  <th className="px-3 py-2.5">Size</th>
                  <th className="px-3 py-2.5">Caption</th>
                  <th className="px-3 py-2.5">Validation</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70">
                {preview.preview.map((row) => (
                  <tr key={row.row_number} className="hover:bg-dark-850/40">
                    <td className="px-3 py-2.5 font-mono text-slate-400">{row.row_number}</td>
                    <td className="px-3 py-2.5 font-mono">{row.sequence_number ?? '-'}</td>
                    <td className="px-3 py-2.5 font-medium text-white">{row.filename || '(missing)'}</td>
                    <td className="px-3 py-2.5 text-slate-400">{row.size_mb ? `${row.size_mb} MB` : '-'}</td>
                    <td className="px-3 py-2.5 text-slate-300 max-w-xs truncate">{row.caption}</td>
                    <td className="px-3 py-2.5">
                      {row.valid ? (
                        <span className="text-emerald-400 font-medium">Ready</span>
                      ) : (
                        <span className="text-rose-400">{row.errors.join('; ')}</span>
                      )}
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
