import React, { useState, useEffect } from 'react';
import { useParams, useNavigate, Link } from 'react-router-dom';
import {
  Cpu,
  CheckCircle2,
  AlertTriangle,
  XCircle,
  HelpCircle,
  ArrowRight,
  ShieldAlert,
  Loader2,
  RefreshCw,
  Layers,
  Activity,
  Sliders,
  Database,
  Hash,
  AlertOctagon,
} from 'lucide-react';
import { apiService } from '../services/api';
import {
  DatasetSummary,
  ReadinessReport,
  ReadinessStatus,
  ReadinessCheck,
  RiskLevel,
} from '../types/syntera';

export const ReadinessPage: React.FC = () => {
  const { datasetId } = useParams<{ datasetId: string }>();
  const navigate = useNavigate();

  const [datasets, setDatasets] = useState<DatasetSummary[]>([]);
  const [selectedDatasetId, setSelectedDatasetId] = useState<string>(datasetId || '');
  const [report, setReport] = useState<ReadinessReport | null>(null);
  const [loading, setLoading] = useState<boolean>(false);
  const [assessing, setAssessing] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);

  // Fetch datasets list on mount
  useEffect(() => {
    const fetchDatasets = async () => {
      try {
        const data = await apiService.listDatasets();
        setDatasets(data);
        if (!selectedDatasetId && data.length > 0) {
          setSelectedDatasetId(data[0].dataset_id);
          navigate(`/readiness/${data[0].dataset_id}`, { replace: true });
        }
      } catch (err: any) {
        console.error('Failed to load datasets:', err);
      }
    };
    fetchDatasets();
  }, []);

  // Update selectedDatasetId when URL param changes
  useEffect(() => {
    if (datasetId && datasetId !== selectedDatasetId) {
      setSelectedDatasetId(datasetId);
    }
  }, [datasetId]);

  // Load readiness report for selected dataset
  useEffect(() => {
    if (!selectedDatasetId) return;

    const loadReport = async () => {
      setLoading(true);
      setError(null);
      try {
        const res = await apiService.getReadinessReport(selectedDatasetId);
        setReport(res);
      } catch (err: any) {
        // Not assessed yet
        setReport(null);
      } finally {
        setLoading(false);
      }
    };

    loadReport();
  }, [selectedDatasetId]);

  const handleRunAssessment = async () => {
    if (!selectedDatasetId) return;
    setAssessing(true);
    setError(null);
    try {
      const res = await apiService.assessReadiness(selectedDatasetId);
      setReport(res);
    } catch (err: any) {
      setError(err?.response?.data?.detail || 'Failed to assess ML/DL readiness');
    } finally {
      setAssessing(false);
    }
  };

  const getStatusBadge = (status: ReadinessStatus) => {
    switch (status) {
      case 'READY':
        return {
          bg: 'bg-emerald-950/80 text-emerald-300 border-emerald-800',
          icon: CheckCircle2,
          label: 'READY FOR ML/DL',
        };
      case 'READY_WITH_WARNINGS':
        return {
          bg: 'bg-amber-950/80 text-amber-300 border-amber-800',
          icon: AlertTriangle,
          label: 'READY WITH WARNINGS',
        };
      case 'NOT_READY':
        return {
          bg: 'bg-rose-950/80 text-rose-300 border-rose-800',
          icon: XCircle,
          label: 'NOT READY (BLOCKING)',
        };
      case 'REVIEW_REQUIRED':
      default:
        return {
          bg: 'bg-indigo-950/80 text-indigo-300 border-indigo-800',
          icon: HelpCircle,
          label: 'REVIEW REQUIRED',
        };
    }
  };

  const getSeverityBadge = (severity: RiskLevel) => {
    switch (severity) {
      case 'CRITICAL':
        return 'bg-rose-950/90 text-rose-300 border-rose-800 font-bold';
      case 'HIGH':
        return 'bg-rose-950/50 text-rose-400 border-rose-900';
      case 'MEDIUM':
        return 'bg-amber-950/50 text-amber-400 border-amber-900';
      case 'LOW':
      default:
        return 'bg-slate-800 text-slate-300 border-slate-700';
    }
  };

  const getCheckStatusBadge = (checkStatus: 'PASS' | 'WARNING' | 'FAIL' | 'REVIEW_REQUIRED' | string) => {
    switch (checkStatus) {
      case 'PASS':
        return 'bg-emerald-950/70 text-emerald-400 border-emerald-800';
      case 'WARNING':
        return 'bg-amber-950/70 text-amber-400 border-amber-800';
      case 'FAIL':
        return 'bg-rose-950/70 text-rose-400 border-rose-800 font-semibold';
      case 'REVIEW_REQUIRED':
      default:
        return 'bg-indigo-950/70 text-indigo-400 border-indigo-800';
    }
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-slate-800 pb-4">
        <div>
          <div className="flex items-center gap-2">
            <span className="px-2 py-0.5 rounded text-[10px] font-mono uppercase bg-cyan-950 text-cyan-400 border border-cyan-800 font-bold">
              Stage 8 • Phase 6
            </span>
            <span className="text-xs text-slate-500 font-mono">
              Deterministic Mathematical Audit
            </span>
          </div>
          <h2 className="text-xl font-bold text-white mt-1">
            Stage 8 — ML/DL Readiness Assessment
          </h2>
          <p className="text-xs text-slate-400">
            Automated verification of tensor encodability, NaN/Inf bounds, target integrity, and leakage safety for downstream models.
          </p>
        </div>

        {/* Dataset selector & Run CTA */}
        <div className="flex items-center gap-3">
          <label className="text-xs text-slate-400 shrink-0 font-medium">Dataset:</label>
          <select
            value={selectedDatasetId}
            onChange={(e) => {
              setSelectedDatasetId(e.target.value);
              navigate(`/readiness/${e.target.value}`);
            }}
            className="bg-slate-950 border border-slate-800 rounded-lg px-3 py-1.5 text-xs text-white focus:outline-none focus:border-cyan-500 max-w-[200px] truncate"
          >
            {datasets.map((d) => (
              <option key={d.dataset_id} value={d.dataset_id}>
                {d.filename || d.original_name || d.dataset_id.slice(0, 8)}
              </option>
            ))}
          </select>

          <button
            onClick={handleRunAssessment}
            disabled={assessing || !selectedDatasetId}
            className="px-3 py-1.5 rounded-lg bg-cyan-600 hover:bg-cyan-500 disabled:opacity-50 text-white font-medium text-xs flex items-center gap-1.5 transition-colors shadow-sm"
          >
            {assessing ? (
              <>
                <Loader2 className="w-3.5 h-3.5 animate-spin" />
                <span>Auditing...</span>
              </>
            ) : (
              <>
                <RefreshCw className="w-3.5 h-3.5" />
                <span>Run Audit</span>
              </>
            )}
          </button>
        </div>
      </div>

      {error && (
        <div className="p-4 rounded-xl bg-rose-950/50 border border-rose-800/80 text-rose-300 text-xs flex items-start gap-2.5">
          <AlertOctagon className="w-4 h-4 text-rose-400 shrink-0 mt-0.5" />
          <div>
            <p className="font-semibold">Readiness Assessment Error</p>
            <p className="text-rose-400/90 mt-0.5">{error}</p>
          </div>
        </div>
      )}

      {loading ? (
        <div className="p-12 text-center text-slate-400 flex flex-col items-center justify-center space-y-3">
          <Loader2 className="w-8 h-8 animate-spin text-cyan-400" />
          <p className="text-xs">Evaluating mathematical and tensor readiness checks...</p>
        </div>
      ) : report ? (
        <div className="space-y-6">
          {/* Top Summary Banner */}
          {(() => {
            const badge = getStatusBadge(report.overall_status);
            const StatusIcon = badge.icon;
            return (
              <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
                {/* Score Card */}
                <div className="p-5 rounded-2xl bg-slate-950 border border-slate-800 flex flex-col justify-between">
                  <div className="flex items-center justify-between">
                    <span className="text-xs text-slate-400 font-medium">Readiness Score</span>
                    <Cpu className="w-4 h-4 text-cyan-400" />
                  </div>
                  <div className="my-3 flex items-baseline gap-2">
                    <span className="text-4xl font-extrabold text-white tracking-tight">
                      {report.readiness_score}
                    </span>
                    <span className="text-xs text-slate-500 font-mono">/ 100</span>
                  </div>
                  <div className="w-full bg-slate-900 rounded-full h-2 overflow-hidden border border-slate-800">
                    <div
                      className={`h-full rounded-full transition-all duration-500 ${
                        report.readiness_score >= 80
                          ? 'bg-emerald-500'
                          : report.readiness_score >= 60
                          ? 'bg-amber-500'
                          : 'bg-rose-500'
                      }`}
                      style={{ width: `${Math.max(0, Math.min(100, report.readiness_score))}%` }}
                    />
                  </div>
                </div>

                {/* Status Card */}
                <div className="p-5 rounded-2xl bg-slate-950 border border-slate-800 flex flex-col justify-between">
                  <div className="flex items-center justify-between">
                    <span className="text-xs text-slate-400 font-medium">Readiness Status</span>
                    <StatusIcon className="w-4 h-4 text-slate-400" />
                  </div>
                  <div className="my-2">
                    <span
                      className={`inline-flex items-center gap-1.5 px-3 py-1 rounded-lg text-xs font-bold border ${badge.bg}`}
                    >
                      <StatusIcon className="w-3.5 h-3.5" />
                      {badge.label}
                    </span>
                  </div>
                  <span className="text-[11px] text-slate-500">
                    Version: <strong className="text-slate-300 font-mono">{report.evaluated_version}</strong>
                  </span>
                </div>

                {/* Blocking Issues Count */}
                <div className="p-5 rounded-2xl bg-slate-950 border border-slate-800 flex flex-col justify-between">
                  <div className="flex items-center justify-between">
                    <span className="text-xs text-slate-400 font-medium">Blocking Deficiencies</span>
                    <ShieldAlert
                      className={`w-4 h-4 ${
                        report.blocking_issues.length > 0 ? 'text-rose-400' : 'text-emerald-400'
                      }`}
                    />
                  </div>
                  <div className="my-2">
                    <span
                      className={`text-3xl font-extrabold ${
                        report.blocking_issues.length > 0 ? 'text-rose-400' : 'text-emerald-400'
                      }`}
                    >
                      {report.blocking_issues.length}
                    </span>
                  </div>
                  <span className="text-[11px] text-slate-500">
                    {report.blocking_issues.length > 0
                      ? 'Action required before training'
                      : 'Zero hard blocks identified'}
                  </span>
                </div>

                {/* Dimensions Matrix */}
                <div className="p-5 rounded-2xl bg-slate-950 border border-slate-800 flex flex-col justify-between">
                  <div className="flex items-center justify-between">
                    <span className="text-xs text-slate-400 font-medium">Matrix Dimensions</span>
                    <Database className="w-4 h-4 text-cyan-400" />
                  </div>
                  <div className="my-2 space-y-1">
                    <div className="text-lg font-bold text-white">
                      {report.row_count?.toLocaleString() || 0}{' '}
                      <span className="text-xs text-slate-400 font-normal">rows</span>
                    </div>
                    <div className="text-sm font-semibold text-slate-300">
                      {report.feature_count || 0}{' '}
                      <span className="text-xs text-slate-400 font-normal">features</span>
                    </div>
                  </div>
                  <span className="text-[11px] text-slate-500">
                    Target: <strong className="text-cyan-400 font-mono">{report.target_information?.target_column || 'None designated'}</strong>
                  </span>
                </div>
              </div>
            );
          })()}

          {/* Blocking Issues Alert Banner */}
          {report.blocking_issues.length > 0 && (
            <div className="p-5 rounded-2xl bg-rose-950/40 border border-rose-800/80 space-y-3">
              <div className="flex items-center gap-2">
                <AlertOctagon className="w-5 h-5 text-rose-400" />
                <h3 className="font-bold text-white text-sm">
                  Blocking Deficiencies Detected ({report.blocking_issues.length})
                </h3>
              </div>
              <p className="text-xs text-rose-200 leading-relaxed">
                The dataset contains fatal conditions that will prevent stable model convergence, produce tensor conversion exceptions, or lead to target-feature data leakage. Human Gate 2 must review these carefully.
              </p>
              <ul className="space-y-1.5 pt-1">
                {report.blocking_issues.map((b, i) => (
                  <li
                    key={i}
                    className="text-xs font-mono text-rose-300 flex items-start gap-2 bg-rose-950/60 p-2 rounded-lg border border-rose-900/60"
                  >
                    <XCircle className="w-4 h-4 text-rose-400 shrink-0 mt-0.5" />
                    <span>{b}</span>
                  </li>
                ))}
              </ul>
            </div>
          )}

          {/* Component Scores Breakdown & Itemized Deductions */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            {/* Component Scores */}
            <div className="p-5 rounded-2xl bg-slate-950 border border-slate-800 space-y-4">
              <div className="flex items-center justify-between border-b border-slate-800/80 pb-3">
                <div className="flex items-center gap-2">
                  <Activity className="w-4 h-4 text-cyan-400" />
                  <h3 className="text-sm font-bold text-white">Component Breakdown</h3>
                </div>
                <span className="text-[10px] text-slate-500 font-mono">Weighted Scoring (0–100)</span>
              </div>

              <div className="space-y-3">
                {report.component_scores &&
                  Object.entries(report.component_scores).map(([comp, score]) => {
                    const scoreNum = Math.round(score);
                    const label = comp.replace(/_/g, ' ').toUpperCase();
                    return (
                      <div key={comp} className="space-y-1">
                        <div className="flex items-center justify-between text-xs">
                          <span className="text-slate-300 font-medium">{label}</span>
                          <span className="font-mono font-bold text-white">{scoreNum} / 100</span>
                        </div>
                        <div className="w-full bg-slate-900 rounded-full h-1.5 overflow-hidden">
                          <div
                            className={`h-full rounded-full transition-all duration-300 ${
                              scoreNum >= 80
                                ? 'bg-emerald-500'
                                : scoreNum >= 60
                                ? 'bg-amber-500'
                                : 'bg-rose-500'
                            }`}
                            style={{ width: `${Math.max(0, Math.min(100, scoreNum))}%` }}
                          />
                        </div>
                      </div>
                    );
                  })}
              </div>
            </div>

            {/* Itemized Deductions */}
            <div className="p-5 rounded-2xl bg-slate-950 border border-slate-800 space-y-4">
              <div className="flex items-center justify-between border-b border-slate-800/80 pb-3">
                <div className="flex items-center gap-2">
                  <Sliders className="w-4 h-4 text-cyan-400" />
                  <h3 className="text-sm font-bold text-white">Explainable Deductions</h3>
                </div>
                <span className="text-[10px] text-slate-500 font-mono">
                  {report.deductions?.length || 0} Deductions
                </span>
              </div>

              <div className="space-y-2 max-h-56 overflow-y-auto pr-1">
                {report.deductions && report.deductions.length > 0 ? (
                  report.deductions.map((d, i) => (
                    <div
                      key={i}
                      className="p-2.5 rounded-lg bg-slate-900/60 border border-slate-800 flex items-start justify-between gap-3 text-xs"
                    >
                      <div className="space-y-0.5">
                        <span className="text-[10px] font-mono text-cyan-400 uppercase">
                          {d.component.replace(/_/g, ' ')}
                        </span>
                        <p className="text-slate-300">{d.reason}</p>
                      </div>
                      <span className="font-mono font-bold text-rose-400 bg-rose-950/60 px-2 py-0.5 rounded border border-rose-900/60 shrink-0">
                        -{d.deduction} pts
                      </span>
                    </div>
                  ))
                ) : (
                  <div className="p-6 text-center text-slate-500 text-xs">
                    <CheckCircle2 className="w-5 h-5 text-emerald-400 mx-auto mb-1" />
                    No deductions applied. Clean mathematical baseline.
                  </div>
                )}
              </div>
            </div>
          </div>

          {/* Subsystems: Target, Encodings, Scaling, Leakage */}
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
            {/* Target Information */}
            <div className="p-4 rounded-xl bg-slate-950 border border-slate-800 space-y-2 text-xs">
              <div className="flex items-center justify-between text-slate-400">
                <span className="font-semibold text-slate-300">Target Info</span>
                <Hash className="w-4 h-4 text-cyan-400" />
              </div>
              <div className="space-y-1">
                <div>
                  <span className="text-slate-500">Column:</span>{' '}
                  <strong className="text-white font-mono">
                    {report.target_information?.target_column || 'None'}
                  </strong>
                </div>
                <div>
                  <span className="text-slate-500">Type:</span>{' '}
                  <span className="text-slate-300 font-mono">
                    {report.target_information?.target_type || 'N/A'}
                  </span>
                </div>
                <div>
                  <span className="text-slate-500">Target Status:</span>{' '}
                  <span
                    className={`font-semibold ${
                      report.target_information?.status === 'IDENTIFIED'
                        ? 'text-emerald-400'
                        : report.target_information?.status === 'TARGET_REVIEW_REQUIRED'
                        ? 'text-amber-400'
                        : 'text-slate-400'
                    }`}
                  >
                    {report.target_information?.status || 'NOT_SPECIFIED'}
                  </span>
                </div>
                {report.target_information?.class_imbalance_ratio !== null &&
                  report.target_information?.class_imbalance_ratio !== undefined && (
                    <div>
                      <span className="text-slate-500">Imbalance Ratio:</span>{' '}
                      <span className="text-slate-300 font-mono">
                        {report.target_information.class_imbalance_ratio.toFixed(2)}:1
                      </span>
                    </div>
                  )}
              </div>
            </div>

            {/* Categorical Encodings */}
            <div className="p-4 rounded-xl bg-slate-950 border border-slate-800 space-y-2 text-xs">
              <div className="flex items-center justify-between text-slate-400">
                <span className="font-semibold text-slate-300">Encoding Status</span>
                <Layers className="w-4 h-4 text-cyan-400" />
              </div>
              <div className="space-y-1">
                <div>
                  <span className="text-slate-500">Encoded Columns:</span>{' '}
                  <span className="text-emerald-400 font-semibold">
                    {report.encoding_summary?.encoded_columns?.length || 0}
                  </span>
                </div>
                <div>
                  <span className="text-slate-500">Unencoded Categoricals:</span>{' '}
                  <span
                    className={`font-semibold ${
                      (report.encoding_summary?.remaining_categorical_columns?.length || 0) > 0
                        ? 'text-rose-400'
                        : 'text-emerald-400'
                    }`}
                  >
                    {report.encoding_summary?.remaining_categorical_columns?.length || 0}
                  </span>
                </div>
                <div>
                  <span className="text-slate-500">High Cardinality:</span>{' '}
                  <span className="text-slate-300">
                    {report.encoding_summary?.excessive_cardinality_columns?.length || 0}
                  </span>
                </div>
                {report.encoding_summary?.remaining_categorical_columns &&
                  report.encoding_summary.remaining_categorical_columns.length > 0 && (
                    <div className="text-[10px] text-slate-500 truncate">
                      Cols: {report.encoding_summary.remaining_categorical_columns.join(', ')}
                    </div>
                  )}
              </div>
            </div>

            {/* Feature Scaling */}
            <div className="p-4 rounded-xl bg-slate-950 border border-slate-800 space-y-2 text-xs">
              <div className="flex items-center justify-between text-slate-400">
                <span className="font-semibold text-slate-300">Feature Scaling</span>
                <Sliders className="w-4 h-4 text-cyan-400" />
              </div>
              <div className="space-y-1">
                <div>
                  <span className="text-slate-500">Status:</span>{' '}
                  <span
                    className={`font-semibold ${
                      report.scaling_summary?.scaling_status === 'SCALED'
                        ? 'text-emerald-400'
                        : 'text-amber-400'
                    }`}
                  >
                    {report.scaling_summary?.scaling_status || 'UNKNOWN'}
                  </span>
                </div>
                <div>
                  <span className="text-slate-500">Needs Scaling:</span>{' '}
                  <span className="text-slate-300">
                    {report.scaling_summary?.features_needing_scaling?.length || 0} features
                  </span>
                </div>
                <p className="text-[10px] text-slate-500 line-clamp-2">
                  {report.scaling_summary?.evidence || 'No variance distortion detected'}
                </p>
              </div>
            </div>

            {/* Leakage Risks */}
            <div className="p-4 rounded-xl bg-slate-950 border border-slate-800 space-y-2 text-xs">
              <div className="flex items-center justify-between text-slate-400">
                <span className="font-semibold text-slate-300">Leakage Audit</span>
                <ShieldAlert className="w-4 h-4 text-cyan-400" />
              </div>
              <div className="space-y-1">
                <div>
                  <span className="text-slate-500">Flags:</span>{' '}
                  <span
                    className={`font-semibold ${
                      (report.leakage_risks?.length || 0) > 0
                        ? 'text-rose-400'
                        : 'text-emerald-400'
                    }`}
                  >
                    {report.leakage_risks?.length || 0} detected
                  </span>
                </div>
                {report.leakage_risks && report.leakage_risks.length > 0 ? (
                  report.leakage_risks.map((lr, idx) => (
                    <div key={idx} className="text-[10px] text-rose-300 truncate">
                      • {lr.risk_type}: {lr.affected_columns.join(', ')}
                    </div>
                  ))
                ) : (
                  <p className="text-[10px] text-emerald-400">
                    Zero target-feature correlation leakage detected.
                  </p>
                )}
              </div>
            </div>
          </div>

          {/* Granular Deterministic Checks Table */}
          <div className="p-5 rounded-2xl bg-slate-950 border border-slate-800 space-y-4">
            <div className="flex items-center justify-between border-b border-slate-800/80 pb-3">
              <div className="flex items-center gap-2">
                <CheckCircle2 className="w-4 h-4 text-cyan-400" />
                <h3 className="text-sm font-bold text-white">
                  Deterministic Mathematical Checks ({Array.isArray(report.checks) ? report.checks.length : 0})
                </h3>
              </div>
              <span className="text-[10px] text-slate-500 font-mono">
                Zero LLM compute • Deterministic Verification
              </span>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-slate-800 text-slate-400 font-medium">
                    <th className="pb-2 pl-2">Check Name</th>
                    <th className="pb-2">Impact</th>
                    <th className="pb-2">Status</th>
                    <th className="pb-2">Severity</th>
                    <th className="pb-2">Affected Columns</th>
                    <th className="pb-2">Recommendation</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/60">
                  {Array.isArray(report.checks) &&
                    report.checks.map((c: ReadinessCheck) => (
                      <tr key={c.check_id} className="hover:bg-slate-900/40">
                        <td className="py-2.5 pl-2 font-medium text-white">
                          <div className="flex flex-col">
                            <span>{c.check_name}</span>
                            <span className="text-[10px] text-slate-500 font-mono">{c.check_id}</span>
                          </div>
                        </td>
                        <td className="py-2.5 font-mono text-[11px]">
                          <span
                            className={
                              c.is_blocking
                                ? 'text-rose-400 font-bold bg-rose-950/40 px-1.5 py-0.5 rounded border border-rose-900/50'
                                : 'text-slate-400'
                            }
                          >
                            {c.is_blocking ? 'BLOCKING' : 'ADVISORY'}
                          </span>
                        </td>
                        <td className="py-2.5">
                          <span
                            className={`px-2 py-0.5 rounded text-[10px] border font-mono ${getCheckStatusBadge(
                              c.status
                            )}`}
                          >
                            {c.status}
                          </span>
                        </td>
                        <td className="py-2.5">
                          <span
                            className={`px-2 py-0.5 rounded text-[10px] border font-mono ${getSeverityBadge(
                              c.severity
                            )}`}
                          >
                            {c.severity}
                          </span>
                        </td>
                        <td className="py-2.5 text-slate-400 max-w-[200px] truncate">
                          {c.affected_columns && c.affected_columns.length > 0
                            ? c.affected_columns.join(', ')
                            : '—'}
                        </td>
                        <td className="py-2.5 text-slate-300 max-w-[280px]">
                          <div className="space-y-0.5">
                            <p className="line-clamp-2">{c.recommendation || c.description}</p>
                            {c.evidence && (
                              <p className="text-[10px] text-slate-500 font-mono truncate">
                                {c.evidence}
                              </p>
                            )}
                          </div>
                        </td>
                      </tr>
                    ))}
                </tbody>
              </table>
            </div>
          </div>

          {/* Bottom Action Footer */}
          <div className="flex flex-col sm:flex-row items-center justify-between gap-4 p-5 rounded-2xl bg-gradient-to-r from-slate-950 via-slate-900 to-cyan-950/40 border border-slate-800">
            <div>
              <h4 className="text-sm font-bold text-white">Next Step: Human Gate 2 Governance</h4>
              <p className="text-xs text-slate-400 mt-0.5">
                Review complete dataset provenance, approve immutable <code className="text-cyan-400 font-mono">vFinal</code> commitment, or request adjustments.
              </p>
            </div>
            <Link
              to={`/gate2/${selectedDatasetId}`}
              className="px-5 py-2.5 rounded-xl bg-cyan-600 hover:bg-cyan-500 text-white font-bold text-xs flex items-center gap-2 shadow-lg shadow-cyan-950/50 transition-all shrink-0"
            >
              <span>Proceed to Human Gate 2</span>
              <ArrowRight className="w-4 h-4" />
            </Link>
          </div>
        </div>
      ) : (
        <div className="p-12 rounded-2xl bg-slate-950 border border-slate-800 text-center space-y-4">
          <div className="w-12 h-12 mx-auto rounded-xl bg-cyan-950/60 border border-cyan-800/60 flex items-center justify-center text-cyan-400">
            <Cpu className="w-6 h-6" />
          </div>
          <div className="space-y-1">
            <h3 className="font-semibold text-white text-base">No ML Readiness Audit Found</h3>
            <p className="text-xs text-slate-400 max-w-md mx-auto">
              Execute deterministic tensor encodability, NaN bound, and class balance checks on the validated candidate version.
            </p>
          </div>
          <button
            onClick={handleRunAssessment}
            disabled={assessing || !selectedDatasetId}
            className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-cyan-600 hover:bg-cyan-500 disabled:opacity-50 text-white font-bold text-xs shadow-lg shadow-cyan-950/50 transition-all"
          >
            {assessing ? (
              <>
                <Loader2 className="w-4 h-4 animate-spin" />
                <span>Auditing ML Readiness...</span>
              </>
            ) : (
              <>
                <Cpu className="w-4 h-4" />
                <span>Run ML/DL Readiness Assessment</span>
              </>
            )}
          </button>
        </div>
      )}
    </div>
  );
};

export default ReadinessPage;
