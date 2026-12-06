import React, { useEffect, useState } from 'react';
import {
  ShieldCheck,
  ArrowRight,
  UploadCloud,
  Activity,
  Wrench,
  Award,
  FileSpreadsheet,
} from 'lucide-react';
import { Link } from 'react-router-dom';
import { apiService } from '../services/api';
import { DatasetSummary } from '../types/syntera';
import {
  getFriendlyStatus,
  getRecommendedRouteForDataset,
  getStatusBadgeClass,
  setActiveDatasetId,
} from '../utils/workflow';

export const DashboardPage: React.FC = () => {
  const [datasets, setDatasets] = useState<DatasetSummary[]>([]);

  useEffect(() => {
    apiService
      .listDatasets()
      .then(setDatasets)
      .catch(() => setDatasets([]));
  }, []);

  const latestDataset = datasets.length > 0 ? datasets[0] : null;

  const steps = [
    {
      num: 1,
      title: 'Upload',
      desc: 'Drop in your CSV or Parquet file.',
      icon: UploadCloud,
    },
    {
      num: 2,
      title: 'Check Health',
      desc: 'See missing values, duplicates, and score.',
      icon: Activity,
    },
    {
      num: 3,
      title: 'Review & Fix',
      desc: 'Approve suggested fixes before anything changes.',
      icon: Wrench,
    },
    {
      num: 4,
      title: 'Verify',
      desc: 'Confirm the repaired data is safe and accurate.',
      icon: ShieldCheck,
    },
    {
      num: 5,
      title: 'Download',
      desc: 'Export your clean, ML-ready file.',
      icon: Award,
    },
  ];

  return (
    <div className="space-y-8">
      {/* Clean Welcome Hero */}
      <div className="rounded-2xl bg-gradient-to-br from-slate-950 via-slate-900 to-cyan-950/60 border border-slate-800 p-7 sm:p-9 shadow-xl">
        <div className="max-w-2xl space-y-4">
          <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight text-white">
            Turn messy datasets into clean, ML-ready data
          </h1>
          <p className="text-sm text-slate-300 leading-relaxed">
            Upload a CSV or Parquet file. SYNTERA checks for quality problems, suggests safe fixes for your approval,
            verifies the result, and gives you a clean file ready to download.
          </p>

          <div className="pt-2 flex flex-wrap items-center gap-3">
            <Link
              to="/upload"
              className="inline-flex items-center gap-2 px-5 py-3 rounded-xl bg-cyan-600 hover:bg-cyan-500 text-white text-sm font-bold shadow-lg shadow-cyan-600/25 transition-all"
            >
              <UploadCloud className="w-4 h-4" />
              <span>Upload a Dataset</span>
              <ArrowRight className="w-4 h-4" />
            </Link>

            {latestDataset && (
              <Link
                to={getRecommendedRouteForDataset(latestDataset)}
                onClick={() => setActiveDatasetId(latestDataset.dataset_id)}
                className="inline-flex items-center gap-2 px-4 py-3 rounded-xl bg-slate-800/90 hover:bg-slate-700 text-slate-200 text-sm font-semibold border border-slate-700 transition-all"
              >
                <span>Continue {latestDataset.original_name}</span>
                <ArrowRight className="w-4 h-4 text-cyan-400" />
              </Link>
            )}
          </div>
        </div>
      </div>

      {/* Simple 5-Step Overview */}
      <div className="space-y-3">
        <h2 className="text-xs font-bold text-slate-400 uppercase tracking-wider">
          How it works
        </h2>
        <div className="grid grid-cols-1 sm:grid-cols-5 gap-3">
          {steps.map((step) => {
            const Icon = step.icon;
            return (
              <div
                key={step.num}
                className="p-4 rounded-xl bg-slate-950/80 border border-slate-800/80 space-y-2"
              >
                <div className="flex items-center justify-between">
                  <span className="text-[11px] font-bold text-cyan-400">Step {step.num}</span>
                  <Icon className="w-4 h-4 text-slate-400" />
                </div>
                <h3 className="text-sm font-bold text-white">{step.title}</h3>
                <p className="text-xs text-slate-400 leading-relaxed">{step.desc}</p>
              </div>
            );
          })}
        </div>
      </div>

      {/* Recent Files */}
      {datasets.length > 0 && (
        <div className="space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="text-xs font-bold text-slate-400 uppercase tracking-wider">
              Recent Datasets
            </h2>
            <Link to="/upload" className="text-xs text-cyan-400 hover:text-cyan-300 font-medium">
              View all / Upload new
            </Link>
          </div>

          <div className="rounded-2xl bg-slate-950 border border-slate-800 divide-y divide-slate-800/80 overflow-hidden">
            {datasets.slice(0, 5).map((ds) => {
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
                        {ds.row_count.toLocaleString()} rows · {ds.column_count} columns · Version {ds.current_version}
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

                    <Link
                      to={getRecommendedRouteForDataset(ds)}
                      onClick={() => setActiveDatasetId(ds.dataset_id)}
                      className="px-3.5 py-1.5 rounded-lg bg-cyan-600/20 hover:bg-cyan-600/30 text-cyan-300 text-xs font-semibold border border-cyan-500/30 transition-colors flex items-center gap-1"
                    >
                      <span>Open</span>
                      <ArrowRight className="w-3.5 h-3.5" />
                    </Link>
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
};
export default DashboardPage;
