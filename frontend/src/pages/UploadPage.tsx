import React, { useState, useEffect, useRef } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  UploadCloud,
  CheckCircle2,
  AlertCircle,
  ArrowRight,
  FileSpreadsheet,
  Loader2,
} from 'lucide-react';
import { apiService } from '../services/api';
import { DatasetSummary, DatasetUploadResponse } from '../types/syntera';
import { WorkflowHeader } from '../components/common/WorkflowHeader';
import {
  getFriendlyStatus,
  getRecommendedRouteForDataset,
  getStatusBadgeClass,
  setActiveDatasetId,
} from '../utils/workflow';

export const UploadPage: React.FC = () => {
  const navigate = useNavigate();
  const fileInputRef = useRef<HTMLInputElement>(null);

  const [isDragging, setIsDragging] = useState(false);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [isUploading, setIsUploading] = useState(false);
  const [uploadError, setUploadError] = useState<string | null>(null);
  const [uploadResult, setUploadResult] = useState<DatasetUploadResponse | null>(null);

  const [datasets, setDatasets] = useState<DatasetSummary[]>([]);
  const [loadingDatasets, setLoadingDatasets] = useState(true);

  const fetchDatasets = async () => {
    try {
      setLoadingDatasets(true);
      const data = await apiService.listDatasets();
      setDatasets(data);
    } catch (err: any) {
      console.error('Failed to load datasets:', err);
    } finally {
      setLoadingDatasets(false);
    }
  };

  useEffect(() => {
    fetchDatasets();
  }, []);

  const handleFileSelect = (file: File) => {
    setUploadError(null);
    setUploadResult(null);

    const ext = file.name.split('.').pop()?.toLowerCase();
    if (ext !== 'csv' && ext !== 'parquet') {
      setUploadError('Please choose a .csv or .parquet file.');
      return;
    }

    if (file.size > 100 * 1024 * 1024) {
      setUploadError('File is larger than the 100 MB limit.');
      return;
    }

    setSelectedFile(file);
  };

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    setIsDragging(false);
    if (e.dataTransfer.files && e.dataTransfer.files.length > 0) {
      handleFileSelect(e.dataTransfer.files[0]);
    }
  };

  const handleUpload = async () => {
    if (!selectedFile) return;

    setIsUploading(true);
    setUploadError(null);

    try {
      const result = await apiService.uploadDataset(selectedFile);
      setUploadResult(result);
      setActiveDatasetId(result.dataset_id);
      setSelectedFile(null);
      await fetchDatasets();
    } catch (err: any) {
      const status = err?.response?.status;
      const msg =
        status === 404 || !err?.response
          ? 'Could not reach the SYNTERA backend API on port 8000. Please ensure the SYNTERA backend server is running.'
          : err.response?.data?.detail || err.message || 'Upload failed. Please try again.';
      setUploadError(msg);
    } finally {
      setIsUploading(false);
    }
  };

  return (
    <div className="space-y-6">
      <WorkflowHeader
        currentStep={1}
        title="Upload Your Dataset"
        subtitle="Select a CSV or Parquet file. Your original file stays untouched at all times."
        hideDatasetPicker
      />

      {/* Upload Dropzone */}
      <div
        onDrop={handleDrop}
        onDragOver={(e) => {
          e.preventDefault();
          setIsDragging(true);
        }}
        onDragLeave={() => setIsDragging(false)}
        className={`border-2 border-dashed rounded-2xl p-10 text-center transition-all ${
          isDragging
            ? 'border-cyan-400 bg-cyan-950/20'
            : 'border-slate-800 hover:border-slate-700 bg-slate-950/60'
        }`}
      >
        <input
          ref={fileInputRef}
          type="file"
          accept=".csv,.parquet"
          className="hidden"
          onChange={(e) => {
            if (e.target.files && e.target.files.length > 0) {
              handleFileSelect(e.target.files[0]);
            }
          }}
        />

        <div className="w-14 h-14 mx-auto rounded-2xl bg-slate-900 border border-slate-800 flex items-center justify-center text-cyan-400 mb-4">
          <UploadCloud className="w-7 h-7" />
        </div>

        <h3 className="text-base font-bold text-white">
          {selectedFile ? selectedFile.name : 'Drop your file here, or browse'}
        </h3>
        <p className="text-xs text-slate-400 mt-1 max-w-sm mx-auto">
          {selectedFile
            ? `${(selectedFile.size / (1024 * 1024)).toFixed(2)} MB — Ready to upload`
            : 'Supports .csv and .parquet files up to 100 MB.'}
        </p>

        {uploadError && (
          <div className="mt-4 p-3 rounded-xl bg-rose-950/50 border border-rose-800 text-xs text-rose-300 max-w-md mx-auto flex items-center gap-2 text-left">
            <AlertCircle className="w-4 h-4 shrink-0 text-rose-400" />
            <span>{uploadError}</span>
          </div>
        )}

        <div className="mt-6 flex flex-wrap items-center justify-center gap-3">
          <button
            type="button"
            onClick={() => fileInputRef.current?.click()}
            disabled={isUploading}
            className="px-4 py-2.5 rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-200 text-xs font-semibold transition-colors cursor-pointer"
          >
            {selectedFile ? 'Choose Another File' : 'Select File'}
          </button>

          {selectedFile && (
            <button
              type="button"
              onClick={handleUpload}
              disabled={isUploading}
              className="px-5 py-2.5 rounded-xl bg-cyan-600 hover:bg-cyan-500 text-white text-xs font-bold shadow-lg shadow-cyan-600/20 flex items-center gap-2 transition-all disabled:opacity-50 cursor-pointer"
            >
              {isUploading ? (
                <>
                  <Loader2 className="w-4 h-4 animate-spin" />
                  <span>Uploading &amp; Checking...</span>
                </>
              ) : (
                <>
                  <span>Upload &amp; Check Data</span>
                  <ArrowRight className="w-4 h-4" />
                </>
              )}
            </button>
          )}
        </div>
      </div>

      {/* Upload Success Card */}
      {uploadResult && (
        <div className="p-6 rounded-2xl bg-emerald-950/20 border border-emerald-800/70 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div className="flex items-start gap-3">
            <div className="w-10 h-10 rounded-xl bg-emerald-500/20 border border-emerald-500/40 flex items-center justify-center text-emerald-400 shrink-0">
              <CheckCircle2 className="w-5 h-5" />
            </div>
            <div>
              <h3 className="text-sm font-bold text-white">File uploaded and analyzed!</h3>
              <p className="text-xs text-slate-300 mt-0.5">
                {uploadResult.rows.toLocaleString()} rows × {uploadResult.columns} columns ({uploadResult.file_type.toUpperCase()})
              </p>
            </div>
          </div>

          <button
            onClick={() => navigate(`/health/${uploadResult.dataset_id}`)}
            className="px-5 py-2.5 rounded-xl bg-cyan-600 hover:bg-cyan-500 text-white text-xs font-bold flex items-center justify-center gap-2 shadow-lg shadow-cyan-600/25 transition-all cursor-pointer shrink-0"
          >
            <span>Next: Check Data Health</span>
            <ArrowRight className="w-4 h-4" />
          </button>
        </div>
      )}

      {/* Existing Uploaded Datasets */}
      <div className="space-y-3">
        <div className="flex items-center justify-between">
          <h2 className="text-xs font-bold text-slate-400 uppercase tracking-wider">
            Your Datasets ({datasets.length})
          </h2>
        </div>

        {loadingDatasets ? (
          <div className="p-8 text-center text-xs text-slate-500 flex items-center justify-center gap-2 bg-slate-950 border border-slate-800 rounded-2xl">
            <Loader2 className="w-4 h-4 animate-spin text-cyan-400" />
            <span>Loading your datasets...</span>
          </div>
        ) : datasets.length === 0 ? (
          <div className="p-8 text-center text-xs text-slate-400 bg-slate-950 border border-slate-800 rounded-2xl">
            No files uploaded yet. Select a file above to begin.
          </div>
        ) : (
          <div className="rounded-2xl bg-slate-950 border border-slate-800 divide-y divide-slate-800/80 overflow-hidden">
            {datasets.slice(0, 15).map((ds) => {
              const statusMeta = getFriendlyStatus(ds.status);
              return (
                <div
                  key={ds.dataset_id}
                  className="p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3 hover:bg-slate-900/40 transition-colors"
                >
                  <div className="flex items-center gap-3 min-w-0">
                    <div className="w-9 h-9 rounded-lg bg-slate-900 border border-slate-800 flex items-center justify-center text-cyan-400 shrink-0">
                      <FileSpreadsheet className="w-4 h-4" />
                    </div>
                    <div className="min-w-0">
                      <p className="text-sm font-semibold text-white truncate">{ds.original_name}</p>
                      <p className="text-xs text-slate-400">
                        {ds.row_count.toLocaleString()} rows · {ds.column_count} cols ·{' '}
                        {new Date(ds.created_at).toLocaleDateString()}
                      </p>
                    </div>
                  </div>

                  <div className="flex items-center gap-3 shrink-0">
                    <span
                      className={`px-2.5 py-1 rounded-full text-[11px] font-semibold ${getStatusBadgeClass(
                        statusMeta.tone
                      )}`}
                    >
                      {statusMeta.label}
                    </span>

                    <button
                      onClick={() => {
                        setActiveDatasetId(ds.dataset_id);
                        navigate(getRecommendedRouteForDataset(ds));
                      }}
                      className="px-3.5 py-1.5 rounded-lg bg-cyan-600/20 hover:bg-cyan-600/30 text-cyan-300 text-xs font-semibold border border-cyan-500/30 transition-colors flex items-center gap-1 cursor-pointer"
                    >
                      <span>Continue</span>
                      <ArrowRight className="w-3.5 h-3.5" />
                    </button>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
};
export default UploadPage;
