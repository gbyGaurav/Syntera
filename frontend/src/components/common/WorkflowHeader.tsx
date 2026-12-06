import React from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  UploadCloud,
  Activity,
  Wrench,
  ShieldCheck,
  Award,
  Check,
  RefreshCw,
  Plus,
} from 'lucide-react';
import { DatasetSummary } from '../../types/syntera';
import { setActiveDatasetId } from '../../utils/workflow';

interface WorkflowHeaderProps {
  currentStep: 1 | 2 | 3 | 4 | 5;
  title: string;
  subtitle: string;
  datasets?: DatasetSummary[];
  selectedDatasetId?: string;
  onDatasetChange?: (datasetId: string) => void;
  onRefresh?: () => void;
  loading?: boolean;
  hideDatasetPicker?: boolean;
}

const STEPS = [
  { num: 1 as const, label: 'Upload', baseRoute: '/upload', needsId: false, icon: UploadCloud },
  { num: 2 as const, label: 'Check Health', baseRoute: '/health', needsId: true, icon: Activity },
  { num: 3 as const, label: 'Review & Fix', baseRoute: '/review-fix', needsId: true, icon: Wrench },
  { num: 4 as const, label: 'Verify', baseRoute: '/verify', needsId: true, icon: ShieldCheck },
  { num: 5 as const, label: 'Download', baseRoute: '/trusted', needsId: true, icon: Award },
];

export const WorkflowHeader: React.FC<WorkflowHeaderProps> = ({
  currentStep,
  title,
  subtitle,
  datasets = [],
  selectedDatasetId = '',
  onDatasetChange,
  onRefresh,
  loading = false,
  hideDatasetPicker = false,
}) => {
  const navigate = useNavigate();

  const buildStepLink = (step: (typeof STEPS)[number]) => {
    if (!step.needsId) return step.baseRoute;
    return selectedDatasetId ? `${step.baseRoute}/${selectedDatasetId}` : step.baseRoute;
  };

  return (
    <div className="space-y-4">
      {/* Compact 5-Step Progress Bar */}
      <nav aria-label="Workflow Progress" className="bg-slate-950/70 border border-slate-800/80 rounded-2xl p-2.5 sm:px-4">
        <ol className="grid grid-cols-5 gap-1.5 sm:gap-2">
          {STEPS.map((step) => {
            const Icon = step.icon;
            const isCurrent = step.num === currentStep;
            const isDone = step.num < currentStep;
            const disabled = step.needsId && !selectedDatasetId && datasets.length === 0;

            return (
              <li key={step.num}>
                {disabled ? (
                  <div className="flex items-center justify-center sm:justify-start gap-2 px-2.5 py-2 rounded-xl text-xs text-slate-600 cursor-not-allowed">
                    <span className="w-5 h-5 rounded-full bg-slate-900 border border-slate-800 flex items-center justify-center text-[10px] font-bold shrink-0">
                      {step.num}
                    </span>
                    <span className="hidden md:inline truncate font-medium">{step.label}</span>
                  </div>
                ) : (
                  <Link
                    to={buildStepLink(step)}
                    className={`flex items-center justify-center sm:justify-start gap-2 px-2.5 py-2 rounded-xl text-xs transition-all ${
                      isCurrent
                        ? 'bg-cyan-600/20 text-cyan-200 border border-cyan-500/40 font-bold shadow-sm'
                        : isDone
                        ? 'bg-emerald-950/30 text-emerald-300 border border-emerald-800/40 hover:bg-emerald-950/50 font-medium'
                        : 'text-slate-400 hover:text-slate-200 hover:bg-slate-900/70 border border-transparent font-medium'
                    }`}
                  >
                    <span
                      className={`w-5 h-5 rounded-full flex items-center justify-center text-[10px] font-bold shrink-0 ${
                        isCurrent
                          ? 'bg-cyan-500 text-slate-950'
                          : isDone
                          ? 'bg-emerald-500/20 text-emerald-300 border border-emerald-600/50'
                          : 'bg-slate-900 text-slate-400 border border-slate-700'
                      }`}
                    >
                      {isDone ? <Check className="w-3 h-3" /> : step.num}
                    </span>
                    <Icon className="w-3.5 h-3.5 shrink-0 sm:hidden md:inline" />
                    <span className="hidden sm:inline truncate">{step.label}</span>
                  </Link>
                )}
              </li>
            );
          })}
        </ol>
      </nav>

      {/* Plain-English Title & Active Dataset Selector */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-slate-800/80 pb-4">
        <div>
          <div className="flex items-center gap-2.5">
            <span className="px-2 py-0.5 rounded-md text-[11px] font-bold bg-cyan-950/90 text-cyan-300 border border-cyan-800/70">
              Step {currentStep} of 5
            </span>
            <h1 className="text-xl sm:text-2xl font-bold text-white tracking-tight">{title}</h1>
          </div>
          <p className="text-xs sm:text-sm text-slate-400 mt-1">{subtitle}</p>
        </div>

        {!hideDatasetPicker && datasets.length > 0 && (
          <div className="flex items-center gap-2 shrink-0">
            <select
              aria-label="Select active dataset"
              value={selectedDatasetId}
              onChange={(e) => {
                const nextId = e.target.value;
                setActiveDatasetId(nextId);
                if (onDatasetChange) {
                  onDatasetChange(nextId);
                } else {
                  const step = STEPS.find((s) => s.num === currentStep);
                  if (step?.needsId) {
                    navigate(`${step.baseRoute}/${nextId}`);
                  }
                }
              }}
              className="px-3 py-2 rounded-xl bg-slate-950 border border-slate-800 text-xs text-white focus:outline-none focus:border-cyan-500 max-w-[230px]"
            >
              {datasets.map((d) => (
                <option key={d.dataset_id} value={d.dataset_id}>
                  {d.original_name}
                </option>
              ))}
            </select>

            {onRefresh && (
              <button
                onClick={onRefresh}
                disabled={loading}
                className="p-2 rounded-xl bg-slate-950 border border-slate-800 text-slate-400 hover:text-white transition-colors cursor-pointer"
                title="Refresh"
              >
                <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
              </button>
            )}

            <Link
              to="/upload"
              className="p-2 rounded-xl bg-slate-950 border border-slate-800 text-cyan-400 hover:text-cyan-300 hover:border-cyan-700 transition-colors"
              title="Upload new dataset"
            >
              <Plus className="w-4 h-4" />
            </Link>
          </div>
        )}
      </div>
    </div>
  );
};
