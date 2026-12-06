import React, { useState, useEffect } from 'react';
import { useParams, useNavigate, Link } from 'react-router-dom';
import {
  ShieldCheck,
  ShieldAlert,
  AlertTriangle,
  CheckCircle2,
  XCircle,
  Database,
  Layers,
  BarChart3,
  Code2,
  TrendingUp,
  TrendingDown,
  Loader2,
  Sliders,
  Scale,
} from 'lucide-react';
import { apiService } from '../services/api';
import {
  DatasetSummary,
  ValidationReport,
  CriticReport,
} from '../types/syntera';

export const ValidationPage: React.FC = () => {
  const { datasetId } = useParams<{ datasetId: string }>();
  const navigate = useNavigate();

  const [datasets, setDatasets] = useState<DatasetSummary[]>([]);
  const [selectedDatasetId, setSelectedDatasetId] = useState<string>(datasetId || '');
  const [valReport, setValReport] = useState<ValidationReport | null>(null);
  const [criticReport, setCriticReport] = useState<CriticReport | null>(null);
  const [loading, setLoading] = useState<boolean>(false);
  const [validating, setValidating] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);
  const [activeTab, setActiveTab] = useState<'dimensions' | 'shape_dist' | 'encodings' | 'critic'>('dimensions');

  // Load datasets list
  useEffect(() => {
    const fetchDatasets = async () => {
      try {
        const data = await apiService.listDatasets();
        setDatasets(data);
        if (!selectedDatasetId && data.length > 0) {
          setSelectedDatasetId(data[0].dataset_id);
          navigate(`/validation/${data[0].dataset_id}`, { replace: true });
        }
      } catch (err: any) {
        console.error('Failed to load datasets:', err);
      }
    };
    fetchDatasets();
  }, []);

  // Update selected dataset from URL param
  useEffect(() => {
    if (datasetId && datasetId !== selectedDatasetId) {
      setSelectedDatasetId(datasetId);
    }
  }, [datasetId]);

  // Load existing reports
  useEffect(() => {
    if (!selectedDatasetId) return;

    const loadReports = async () => {
      setLoading(true);
      setError(null);
      try {
        const [val, crit] = await Promise.allSettled([
          apiService.getValidationReport(selectedDatasetId),
          apiService.getCriticReport(selectedDatasetId),
        ]);

        if (val.status === 'fulfilled') {
          setValReport(val.value);
        } else {
          setValReport(null);
        }

        if (crit.status === 'fulfilled') {
          setCriticReport(crit.value);
        } else {
          setCriticReport(null);
        }
      } catch (err: any) {
        console.error('Error fetching reports:', err);
      } finally {
        setLoading(false);
      }
    };

    loadReports();
  }, [selectedDatasetId]);

  const handleRunValidation = async () => {
    if (!selectedDatasetId) return;
    setValidating(true);
    setError(null);
    try {
      const res = await apiService.validateDataset(selectedDatasetId);
      setValReport(res.validation_report);
      setCriticReport(res.critic_report);
    } catch (err: any) {
      const msg = err.response?.data?.detail || err.message || 'Validation execution failed';
      setError(msg);
    } finally {
      setValidating(false);
    }
  };

  const getSeverityBadge = (severity: string) => {
    switch (severity) {
      case 'CRITICAL':
        return 'bg-rose-950/80 text-rose-300 border-rose-800';
      case 'HIGH':
        return 'bg-rose-950/40 text-rose-400 border-rose-900';
      case 'MEDIUM':
        return 'bg-amber-950/40 text-amber-400 border-amber-900';
      case 'LOW':
      default:
        return 'bg-slate-800 text-slate-300 border-slate-700';
    }
  };

  const getVerdictBadge = (verdict: string) => {
    switch (verdict) {
      case 'PASS':
        return {
          bg: 'bg-emerald-950/50 text-emerald-300 border-emerald-800',
          icon: <ShieldCheck className="w-4 h-4 text-emerald-400" />,
        };
      case 'WARNING':
        return {
          bg: 'bg-amber-950/50 text-amber-300 border-amber-800',
          icon: <AlertTriangle className="w-4 h-4 text-amber-400" />,
        };
      case 'FAIL':
      default:
        return {
          bg: 'bg-rose-950/50 text-rose-300 border-rose-800',
          icon: <ShieldAlert className="w-4 h-4 text-rose-400" />,
        };
    }
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-slate-800 pb-4">
        <div>
          <div className="flex items-center gap-2">
            <span className="px-2 py-0.5 rounded text-[10px] font-mono uppercase bg-cyan-950 text-cyan-400 border border-cyan-800">
              Stage 6 & 7 • Phase 5
            </span>
            <span className="text-xs text-slate-500 font-mono">
              Deterministic Verification & Adversarial Audit
            </span>
          </div>
          <h2 className="text-xl font-bold text-white mt-1">
            Empirical Differential Validation & Adversarial Critic
          </h2>
          <p className="text-xs text-slate-400">
            Empirical before-vs-after quality metrics across the 6 canonical dimensions with an adversarial defect guard.
          </p>
        </div>

        {/* Dataset selector */}
        <div className="flex items-center gap-3">
          <label className="text-xs text-slate-400 shrink-0 font-medium">Dataset:</label>
          <select
            value={selectedDatasetId}
            onChange={(e) => {
              const id = e.target.value;
              setSelectedDatasetId(id);
              navigate(`/validation/${id}`);
            }}
            className="px-3 py-1.5 rounded-lg bg-slate-900 border border-slate-800 text-xs text-white focus:outline-none focus:border-cyan-500 font-mono"
          >
            {datasets.map((d) => (
              <option key={d.dataset_id} value={d.dataset_id}>
                {d.original_name} ({d.dataset_id})
              </option>
            ))}
          </select>
        </div>
      </div>

      {/* Error alert */}
      {error && (
        <div className="p-4 rounded-xl bg-rose-950/40 border border-rose-800 text-rose-300 text-xs flex items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <AlertTriangle className="w-4 h-4 shrink-0" />
            <span>{error}</span>
          </div>
          <button
            onClick={() => setError(null)}
            className="text-rose-400 hover:text-rose-200 text-xs font-bold"
          >
            Dismiss
          </button>
        </div>
      )}

      {/* Main KPI Summary Card */}
      {loading ? (
        <div className="flex items-center justify-center p-12 text-slate-400 gap-2 font-mono text-xs">
          <Loader2 className="w-5 h-5 animate-spin text-cyan-400" />
          <span>Loading validation metrics...</span>
        </div>
      ) : valReport && criticReport ? (
        <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
          {/* Pre vs Post Quality Score */}
          <div className="p-4 rounded-xl bg-slate-950 border border-slate-800 space-y-2">
            <span className="text-[11px] font-semibold text-slate-400 uppercase tracking-wider">Quality Score Delta</span>
            <div className="flex items-baseline gap-2">
              <span className="text-2xl font-bold text-white font-mono">{valReport.post_repair_score.toFixed(1)}</span>
              <span className="text-xs text-slate-500 font-mono">from {valReport.pre_repair_score.toFixed(1)}</span>
              <span
                className={`text-xs font-bold font-mono px-1.5 py-0.5 rounded flex items-center gap-0.5 ${
                  valReport.score_delta >= 0
                    ? 'bg-emerald-950 text-emerald-400 border border-emerald-800'
                    : 'bg-rose-950 text-rose-400 border border-rose-800'
                }`}
              >
                {valReport.score_delta >= 0 ? <TrendingUp className="w-3 h-3" /> : <TrendingDown className="w-3 h-3" />}
                {valReport.score_delta >= 0 ? `+${valReport.score_delta.toFixed(1)}` : valReport.score_delta.toFixed(1)}
              </span>
            </div>
            <div className="text-[11px] text-slate-400">
              Comparing snapshot <code className="text-cyan-400">{valReport.source_version}</code> → <code className="text-emerald-400">{valReport.repaired_version}</code>
            </div>
          </div>

          {/* Validation Status */}
          <div className="p-4 rounded-xl bg-slate-950 border border-slate-800 space-y-2">
            <span className="text-[11px] font-semibold text-slate-400 uppercase tracking-wider">Validation Status</span>
            <div className="flex items-center gap-2">
              <span
                className={`px-2.5 py-1 rounded text-xs font-bold font-mono border ${
                  valReport.overall_status === 'PASS'
                    ? 'bg-emerald-950/60 text-emerald-300 border-emerald-700'
                    : valReport.overall_status === 'PASS_WITH_WARNINGS'
                    ? 'bg-amber-950/60 text-amber-300 border-amber-700'
                    : 'bg-rose-950/60 text-rose-300 border-rose-700'
                }`}
              >
                {valReport.overall_status}
              </span>
            </div>
            <div className="text-[11px] text-slate-400">
              {valReport.failures.length > 0
                ? `${valReport.failures.length} regression failure(s)`
                : `${valReport.warnings.length} advisory warning(s)`}
            </div>
          </div>

          {/* Critic Verdict */}
          <div className="p-4 rounded-xl bg-slate-950 border border-slate-800 space-y-2">
            <span className="text-[11px] font-semibold text-slate-400 uppercase tracking-wider">Adversarial Critic Verdict</span>
            <div className="flex items-center gap-2">
              <div
                className={`px-2.5 py-1 rounded text-xs font-bold font-mono border flex items-center gap-1.5 ${
                  getVerdictBadge(criticReport.verdict).bg
                }`}
              >
                {getVerdictBadge(criticReport.verdict).icon}
                <span>VERDICT: {criticReport.verdict}</span>
              </div>
            </div>
            <div className="text-[11px] text-slate-400">
              Iteration {criticReport.iteration}/3 • Severity: <strong className="text-slate-200">{criticReport.severity}</strong>
            </div>
          </div>

          {/* Risk Score */}
          <div className="p-4 rounded-xl bg-slate-950 border border-slate-800 space-y-2">
            <span className="text-[11px] font-semibold text-slate-400 uppercase tracking-wider">Composite Risk Score</span>
            <div className="flex items-baseline gap-2">
              <span
                className={`text-2xl font-bold font-mono ${
                  criticReport.risk_score > 50
                    ? 'text-rose-400'
                    : criticReport.risk_score > 20
                    ? 'text-amber-400'
                    : 'text-emerald-400'
                }`}
              >
                {criticReport.risk_score.toFixed(1)}
              </span>
              <span className="text-xs text-slate-500">/ 100</span>
              <span className="text-[10px] text-slate-400 ml-auto font-mono">
                {criticReport.findings.length} finding(s)
              </span>
            </div>
            <div className="text-[11px] text-slate-400 truncate">
              {criticReport.recommended_action}
            </div>
          </div>
        </div>
      ) : (
        <div className="p-8 rounded-2xl bg-slate-950 border border-slate-800 text-center space-y-4">
          <div className="w-12 h-12 mx-auto rounded-xl bg-cyan-950/60 border border-cyan-800/60 flex items-center justify-center text-cyan-400">
            <Scale className="w-6 h-6" />
          </div>
          <div className="space-y-1">
            <h3 className="font-semibold text-white">Validation & Adversarial Critique Awaiting Run</h3>
            <p className="text-xs text-slate-400 max-w-md mx-auto">
              Compare pre-repair baseline <code className="text-cyan-400">v0</code> with post-repair snapshot{' '}
              <code className="text-cyan-400">v1</code> to inspect statistical delta across all 6 canonical quality dimensions.
            </p>
          </div>
          <button
            onClick={handleRunValidation}
            disabled={validating || !selectedDatasetId}
            className="px-6 py-2.5 rounded-xl bg-cyan-600 hover:bg-cyan-500 disabled:bg-slate-800 text-white font-bold text-xs flex items-center gap-2 mx-auto shadow-lg shadow-cyan-950/50 transition-all"
          >
            {validating ? (
              <>
                <Loader2 className="w-4 h-4 animate-spin" />
                <span>Running Empirical Validation & Critic...</span>
              </>
            ) : (
              <>
                <Scale className="w-4 h-4" />
                <span>Execute Validation & Critic</span>
              </>
            )}
          </button>
        </div>
      )}

      {/* Tabs Navigation */}
      {valReport && (
        <div className="space-y-4">
          <div className="flex border-b border-slate-800 gap-6 text-xs">
            <button
              onClick={() => setActiveTab('dimensions')}
              className={`pb-3 font-semibold transition-colors flex items-center gap-2 ${
                activeTab === 'dimensions'
                  ? 'border-b-2 border-cyan-400 text-cyan-400'
                  : 'text-slate-400 hover:text-slate-200'
              }`}
            >
              <Layers className="w-4 h-4" />
              <span>Canonical 6 Dimensions ({valReport.dimension_results.length})</span>
            </button>
            <button
              onClick={() => setActiveTab('shape_dist')}
              className={`pb-3 font-semibold transition-colors flex items-center gap-2 ${
                activeTab === 'shape_dist'
                  ? 'border-b-2 border-cyan-400 text-cyan-400'
                  : 'text-slate-400 hover:text-slate-200'
              }`}
            >
              <BarChart3 className="w-4 h-4" />
              <span>Shape & Distribution Shifts</span>
            </button>
            <button
              onClick={() => setActiveTab('encodings')}
              className={`pb-3 font-semibold transition-colors flex items-center gap-2 ${
                activeTab === 'encodings'
                  ? 'border-b-2 border-cyan-400 text-cyan-400'
                  : 'text-slate-400 hover:text-slate-200'
              }`}
            >
              <Code2 className="w-4 h-4" />
              <span>Encoding & Repair Impact</span>
            </button>
            <button
              onClick={() => setActiveTab('critic')}
              className={`pb-3 font-semibold transition-colors flex items-center gap-2 ${
                activeTab === 'critic'
                  ? 'border-b-2 border-cyan-400 text-cyan-400'
                  : 'text-slate-400 hover:text-slate-200'
              }`}
            >
              <ShieldAlert className="w-4 h-4" />
              <span>Critic Defect Audit ({criticReport?.findings.length || 0})</span>
            </button>
          </div>

          {/* TAB 1: Canonical 6 Dimensions */}
          {activeTab === 'dimensions' && (
            <div className="space-y-4">
              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
                {valReport.dimension_results.map((dim) => (
                  <div
                    key={dim.dimension}
                    className="p-4 rounded-xl bg-slate-950 border border-slate-800 space-y-3"
                  >
                    <div className="flex items-center justify-between">
                      <span className="font-bold text-xs text-white font-mono">{dim.dimension}</span>
                      <span
                        className={`text-[10px] font-bold px-2 py-0.5 rounded border ${
                          dim.status === 'PASS'
                            ? 'bg-emerald-950/60 text-emerald-300 border-emerald-800'
                            : 'bg-amber-950/60 text-amber-300 border-amber-800'
                        }`}
                      >
                        {dim.status}
                      </span>
                    </div>

                    <div className="flex items-baseline justify-between border-t border-slate-900 pt-2 text-xs">
                      <div className="space-y-0.5">
                        <span className="text-[10px] text-slate-500 uppercase">Pre-Score</span>
                        <div className="font-mono text-slate-300">{dim.score_before.toFixed(1)}</div>
                      </div>
                      <div className="space-y-0.5 text-center">
                        <span className="text-[10px] text-slate-500 uppercase">Delta</span>
                        <div
                          className={`font-mono font-bold ${
                            dim.score_delta >= 0 ? 'text-emerald-400' : 'text-rose-400'
                          }`}
                        >
                          {dim.score_delta >= 0 ? `+${dim.score_delta.toFixed(1)}` : dim.score_delta.toFixed(1)}
                        </div>
                      </div>
                      <div className="space-y-0.5 text-right">
                        <span className="text-[10px] text-slate-500 uppercase">Post-Score</span>
                        <div className="font-mono text-cyan-300 font-bold">{dim.score_after.toFixed(1)}</div>
                      </div>
                    </div>

                    {dim.warnings && dim.warnings.length > 0 && (
                      <div className="p-2 rounded bg-amber-950/20 border border-amber-900/40 text-[11px] text-amber-300 space-y-1">
                        {dim.warnings.map((w, idx) => (
                          <div key={idx} className="flex items-start gap-1.5">
                            <span className="text-amber-500">•</span>
                            <span>{w}</span>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* TAB 2: Shape & Distribution Preservation */}
          {activeTab === 'shape_dist' && (
            <div className="space-y-6">
              {/* Shape Overview */}
              <div className="p-4 rounded-xl bg-slate-950 border border-slate-800 space-y-3">
                <h3 className="text-xs font-bold uppercase tracking-wider text-slate-300 flex items-center gap-2">
                  <Database className="w-4 h-4 text-cyan-400" />
                  <span>Dataset Physical Matrix Differential</span>
                </h3>
                <div className="grid grid-cols-2 md:grid-cols-4 gap-4 text-xs">
                  <div className="p-3 rounded-lg bg-slate-900/60 border border-slate-800">
                    <span className="text-[10px] text-slate-400 uppercase">Observations (Rows)</span>
                    <div className="text-base font-bold text-white font-mono mt-0.5">
                      {valReport.shape_comparison.rows_before} → {valReport.shape_comparison.rows_after}
                    </div>
                    <div className="text-[11px] text-slate-400 mt-1">
                      Delta: <strong className="text-cyan-400">{valReport.shape_comparison.row_delta}</strong> ({(valReport.shape_comparison.row_retention_ratio * 100).toFixed(1)}% retained)
                    </div>
                  </div>

                  <div className="p-3 rounded-lg bg-slate-900/60 border border-slate-800">
                    <span className="text-[10px] text-slate-400 uppercase">Features (Columns)</span>
                    <div className="text-base font-bold text-white font-mono mt-0.5">
                      {valReport.shape_comparison.columns_before} → {valReport.shape_comparison.columns_after}
                    </div>
                    <div className="text-[11px] text-slate-400 mt-1">
                      Delta: <strong className="text-cyan-400">{valReport.shape_comparison.column_delta >= 0 ? `+${valReport.shape_comparison.column_delta}` : valReport.shape_comparison.column_delta}</strong>
                    </div>
                  </div>

                  <div className="p-3 rounded-lg bg-slate-900/60 border border-slate-800">
                    <span className="text-[10px] text-slate-400 uppercase">Memory Footprint</span>
                    <div className="text-base font-bold text-white font-mono mt-0.5">
                      {valReport.shape_comparison.memory_before_mb.toFixed(2)} MB → {valReport.shape_comparison.memory_after_mb.toFixed(2)} MB
                    </div>
                    <div className="text-[11px] text-slate-400 mt-1">
                      Net change: {valReport.shape_comparison.memory_delta_mb.toFixed(2)} MB
                    </div>
                  </div>

                  <div className="p-3 rounded-lg bg-slate-900/60 border border-slate-800">
                    <span className="text-[10px] text-slate-400 uppercase">Structural Integrity</span>
                    <div className="space-y-1 mt-1">
                      <div className="flex items-center gap-1.5 text-[11px]">
                        {valReport.shape_comparison.has_accidental_index ? (
                          <XCircle className="w-3.5 h-3.5 text-rose-400" />
                        ) : (
                          <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400" />
                        )}
                        <span className={valReport.shape_comparison.has_accidental_index ? 'text-rose-300 font-semibold' : 'text-slate-300'}>
                          Accidental Index Guard
                        </span>
                      </div>
                      <div className="flex items-center gap-1.5 text-[11px]">
                        {valReport.shape_comparison.has_duplicate_columns ? (
                          <XCircle className="w-3.5 h-3.5 text-rose-400" />
                        ) : (
                          <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400" />
                        )}
                        <span className={valReport.shape_comparison.has_duplicate_columns ? 'text-rose-300 font-semibold' : 'text-slate-300'}>
                          Unique Header Guard
                        </span>
                      </div>
                    </div>
                  </div>
                </div>
              </div>

              {/* Distribution Shifts Table */}
              <div className="p-4 rounded-xl bg-slate-950 border border-slate-800 space-y-3">
                <h3 className="text-xs font-bold uppercase tracking-wider text-slate-300 flex items-center gap-2">
                  <BarChart3 className="w-4 h-4 text-cyan-400" />
                  <span>Statistical Distribution Preservation (Numeric Features)</span>
                </h3>

                {valReport.distribution_results && valReport.distribution_results.length > 0 ? (
                  <div className="overflow-x-auto">
                    <table className="w-full text-left text-xs">
                      <thead>
                        <tr className="border-b border-slate-800 text-slate-400 font-medium">
                          <th className="pb-2">Feature</th>
                          <th className="pb-2">Mean Before → After</th>
                          <th className="pb-2">Mean Shift (σ)</th>
                          <th className="pb-2">Std Shift Ratio</th>
                          <th className="pb-2">Wasserstein Dist</th>
                          <th className="pb-2">KS Test (p-val)</th>
                          <th className="pb-2">Status</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-900 font-mono">
                        {valReport.distribution_results.map((dist) => (
                          <tr key={dist.column} className="hover:bg-slate-900/40">
                            <td className="py-2.5 font-bold text-white">{dist.column}</td>
                            <td className="py-2.5 text-slate-300">
                              {dist.mean_before.toFixed(2)} → {dist.mean_after.toFixed(2)}
                            </td>
                            <td className="py-2.5">
                              <span
                                className={`px-1.5 py-0.5 rounded text-[11px] ${
                                  Math.abs(dist.mean_shift_sigma) > 0.5
                                    ? 'bg-amber-950/60 text-amber-300 border border-amber-800'
                                    : 'text-slate-300'
                                }`}
                              >
                                {dist.mean_shift_sigma.toFixed(3)}σ
                              </span>
                            </td>
                            <td className="py-2.5 text-slate-300">{dist.std_shift_ratio.toFixed(3)}x</td>
                            <td className="py-2.5 text-cyan-400">
                              {dist.wasserstein_distance !== undefined ? dist.wasserstein_distance.toFixed(4) : 'N/A'}
                            </td>
                            <td className="py-2.5 text-slate-300">
                              {dist.ks_p_value !== undefined ? `p=${dist.ks_p_value.toFixed(4)}` : 'N/A'}
                            </td>
                            <td className="py-2.5">
                              <span
                                className={`text-[10px] font-bold px-1.5 py-0.5 rounded border ${
                                  dist.status === 'PASS'
                                    ? 'bg-emerald-950/60 text-emerald-300 border-emerald-800'
                                    : 'bg-amber-950/60 text-amber-300 border-amber-800'
                                }`}
                              >
                                {dist.status}
                              </span>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                ) : (
                  <p className="text-xs text-slate-500 italic">No continuous numeric features available for distribution differential.</p>
                )}
              </div>
            </div>
          )}

          {/* TAB 3: Encoding & Repair Telemetry */}
          {activeTab === 'encodings' && (
            <div className="space-y-6">
              {/* Encodings */}
              <div className="p-4 rounded-xl bg-slate-950 border border-slate-800 space-y-3">
                <h3 className="text-xs font-bold uppercase tracking-wider text-slate-300 flex items-center gap-2">
                  <Code2 className="w-4 h-4 text-cyan-400" />
                  <span>Categorical-to-Numerical Tensor Verification</span>
                </h3>

                {valReport.encoding_results && valReport.encoding_results.length > 0 ? (
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                    {valReport.encoding_results.map((enc) => (
                      <div
                        key={enc.column}
                        className="p-3.5 rounded-lg bg-slate-900/60 border border-slate-800 text-xs space-y-2"
                      >
                        <div className="flex items-center justify-between">
                          <span className="font-bold text-white font-mono">{enc.column}</span>
                          <span className="px-2 py-0.5 rounded bg-cyan-950 text-cyan-300 border border-cyan-800 text-[10px] font-mono">
                            {enc.encoding_type}
                          </span>
                        </div>
                        <div className="grid grid-cols-2 gap-2 text-[11px] text-slate-400 pt-1">
                          <div>
                            Categories Before: <strong className="text-slate-200">{enc.unique_categories_before}</strong>
                          </div>
                          <div>
                            Generated Tensors: <strong className="text-emerald-300">{enc.generated_columns_count}</strong>
                          </div>
                          <div>
                            Expansion Ratio: <strong className="text-slate-200">{enc.dimension_expansion_ratio.toFixed(1)}x</strong>
                          </div>
                          <div>
                            All Tensors Valid: <strong className={enc.all_values_valid ? 'text-emerald-400' : 'text-rose-400'}>{enc.all_values_valid ? 'Yes' : 'No'}</strong>
                          </div>
                        </div>

                        {enc.generated_columns && enc.generated_columns.length > 0 && (
                          <div className="flex items-center gap-1.5 flex-wrap pt-1">
                            <span className="text-[10px] text-slate-500 uppercase">Columns:</span>
                            {enc.generated_columns.map((c) => (
                              <span key={c} className="px-1.5 py-0.5 rounded bg-slate-950 border border-slate-800 font-mono text-[10px] text-cyan-300">
                                {c}
                              </span>
                            ))}
                          </div>
                        )}
                      </div>
                    ))}
                  </div>
                ) : (
                  <p className="text-xs text-slate-500 italic">No categorical encodings recorded in this execution.</p>
                )}
              </div>

              {/* Repair Operations Specific Validation */}
              <div className="p-4 rounded-xl bg-slate-950 border border-slate-800 space-y-3">
                <h3 className="text-xs font-bold uppercase tracking-wider text-slate-300 flex items-center gap-2">
                  <Sliders className="w-4 h-4 text-cyan-400" />
                  <span>Executed Repair Operations Impact Evidence</span>
                </h3>

                {valReport.repair_results && valReport.repair_results.length > 0 ? (
                  <div className="space-y-2">
                    {valReport.repair_results.map((rep, idx) => (
                      <div
                        key={idx}
                        className="p-3 rounded-lg bg-slate-900/40 border border-slate-800 flex items-center justify-between gap-4 text-xs"
                      >
                        <div className="space-y-0.5">
                          <div className="flex items-center gap-2">
                            <span className="font-bold text-white font-mono">{rep.operation_type}</span>
                            <span className="text-[11px] text-slate-400">
                              Targets: {rep.target_columns.join(', ') || 'Global'}
                            </span>
                          </div>
                          <p className="text-[11px] text-slate-400">{rep.delta_summary}</p>
                        </div>
                        <span
                          className={`text-[10px] font-bold px-2 py-0.5 rounded border shrink-0 ${
                            rep.status === 'PASS'
                              ? 'bg-emerald-950/60 text-emerald-300 border-emerald-800'
                              : 'bg-amber-950/60 text-amber-300 border-amber-800'
                          }`}
                        >
                          {rep.status}
                        </span>
                      </div>
                    ))}
                  </div>
                ) : (
                  <p className="text-xs text-slate-500 italic">No repair operation specific impacts recorded.</p>
                )}
              </div>
            </div>
          )}

          {/* TAB 4: Adversarial Critic Defect Audit */}
          {activeTab === 'critic' && criticReport && (
            <div className="space-y-4">
              <div className="p-4 rounded-xl bg-slate-950 border border-slate-800 space-y-2">
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2 font-bold text-white text-xs">
                    <ShieldAlert className="w-4 h-4 text-rose-400" />
                    <span>Adversarial Critic Defect Findings ({criticReport.findings.length})</span>
                  </div>
                  <span className="text-xs text-slate-400 font-mono">
                    Audit ID: {criticReport.critic_id}
                  </span>
                </div>
                <p className="text-xs text-slate-400">
                  The Adversarial Critic independently scrutinizes repair outputs for excessive row loss, dimension explosion, distribution drift, synthetic anomalies, structural damage, and target leakage.
                </p>
              </div>

              {criticReport.findings.length > 0 ? (
                <div className="space-y-3">
                  {criticReport.findings.map((f) => (
                    <div
                      key={f.finding_id}
                      className="p-4 rounded-xl bg-slate-950 border border-slate-800 space-y-2.5 text-xs"
                    >
                      <div className="flex items-start justify-between gap-4">
                        <div className="space-y-1">
                          <div className="flex items-center gap-2">
                            <span className={`px-2 py-0.5 rounded text-[10px] font-bold border font-mono ${getSeverityBadge(f.severity)}`}>
                              {f.severity}
                            </span>
                            <span className="font-mono text-cyan-400 font-semibold">{f.finding_type}</span>
                          </div>
                          <h4 className="font-bold text-white text-sm">{f.title}</h4>
                        </div>
                        <span className="text-[10px] text-slate-500 font-mono shrink-0">{f.finding_id}</span>
                      </div>

                      <p className="text-xs text-slate-300 leading-relaxed">{f.description}</p>

                      <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 p-2.5 rounded-lg bg-slate-900 border border-slate-800 text-[11px]">
                        <div>
                          <span className="text-slate-500">Evidence:</span>{' '}
                          <code className="text-cyan-300 font-mono">{f.evidence}</code>
                        </div>
                        {f.threshold !== undefined && (
                          <div>
                            <span className="text-slate-500">Threshold:</span>{' '}
                            <code className="text-slate-300 font-mono">{String(f.threshold)}</code>
                          </div>
                        )}
                      </div>

                      <div className="p-2.5 rounded-lg bg-cyan-950/20 border border-cyan-900/40 text-[11px] text-cyan-300">
                        <strong>Recommended Corrective Action:</strong> {f.recommended_action}
                      </div>
                    </div>
                  ))}
                </div>
              ) : (
                <div className="p-8 rounded-xl bg-emerald-950/20 border border-emerald-800/40 text-center space-y-2">
                  <ShieldCheck className="w-8 h-8 text-emerald-400 mx-auto" />
                  <h4 className="font-semibold text-emerald-300 text-sm">No Adversarial Defects Flagged</h4>
                  <p className="text-xs text-slate-400 max-w-md mx-auto">
                    The executed repairs complied with all safety constraints: row retention remained within bounds, distributions preserved integrity, and no synthetic anomalies were detected.
                  </p>
                </div>
              )}
            </div>
          )}
          {/* Quick Navigation Footer */}
          <div className="flex flex-col sm:flex-row items-center justify-between gap-4 p-4 rounded-xl bg-slate-950 border border-slate-800 text-xs">
            <span className="text-slate-400">Next stages in autonomous verification pipeline:</span>
            <div className="flex items-center gap-3">
              <Link
                to={`/critic/${selectedDatasetId}`}
                className="px-3.5 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200 font-semibold border border-slate-700 transition-all"
              >
                Stage 7: Critic Audit
              </Link>
              <Link
                to={`/readiness/${selectedDatasetId}`}
                className="px-3.5 py-1.5 rounded-lg bg-cyan-600 hover:bg-cyan-500 text-white font-bold transition-all shadow-sm"
              >
                Stage 8: ML Readiness →
              </Link>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

export default ValidationPage;
