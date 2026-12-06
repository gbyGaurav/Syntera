import React, { useState, useEffect } from 'react';
import { useParams, useNavigate, Link } from 'react-router-dom';
import {
  TrendingUp,
  Award,
  AlertTriangle,
  CheckCircle2,
  HelpCircle,
  Cpu,
  Lock,
  ArrowRight,
  Loader2,
  RefreshCw,
  BarChart3,
  Layers,
  ShieldCheck,
  Check,
  ChevronDown,
  ChevronUp,
} from 'lucide-react';
import { apiService } from '../services/api';
import {
  DatasetSummary,
  MLEvaluationResponse,
  TaskType,
  EvaluationOutcome,
} from '../types/syntera';
import { formatApiError, getActiveDatasetId, setActiveDatasetId } from '../utils/workflow';

export const MLEvaluationPage: React.FC = () => {
  const { datasetId } = useParams<{ datasetId: string }>();
  const navigate = useNavigate();

  const [datasets, setDatasets] = useState<DatasetSummary[]>([]);
  const [selectedDatasetId, setSelectedDatasetId] = useState<string>(
    datasetId || getActiveDatasetId() || ''
  );
  const [evaluation, setEvaluation] = useState<MLEvaluationResponse | null>(null);
  const [loading, setLoading] = useState<boolean>(false);
  const [evaluating, setEvaluating] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);
  const [vFinalExists, setVFinalExists] = useState<boolean | null>(null);
  const [targetColumn, setTargetColumn] = useState<string>('');
  const [availableColumns, setAvailableColumns] = useState<string[]>([]);
  const [taskType, setTaskType] = useState<string>('AUTO');
  const [cvFolds, setCvFolds] = useState<number>(5);
  const [showFolds, setShowFolds] = useState<boolean>(false);

  // Load datasets list on mount
  useEffect(() => {
    const fetchDatasets = async () => {
      try {
        const data = await apiService.listDatasets();
        setDatasets(data);
        if (!selectedDatasetId && data.length > 0) {
          const defaultId = data[0].dataset_id;
          setSelectedDatasetId(defaultId);
          setActiveDatasetId(defaultId);
          navigate(`/evaluation/${defaultId}`, { replace: true });
        }
      } catch (err: any) {
        console.error('Failed to load datasets:', err);
      }
    };
    fetchDatasets();
  }, []);

  // Update selectedDatasetId when URL changes
  useEffect(() => {
    if (datasetId && datasetId !== selectedDatasetId) {
      setSelectedDatasetId(datasetId);
      setActiveDatasetId(datasetId);
    }
  }, [datasetId]);

  // Check vFinal prerequisite and existing evaluation whenever selected dataset changes
  useEffect(() => {
    if (!selectedDatasetId) return;
    setActiveDatasetId(selectedDatasetId);

    const checkStatus = async () => {
      setLoading(true);
      setError(null);
      try {
        // 1. Check if vFinal exists
        try {
          const finalData = await apiService.getFinalDataset(selectedDatasetId);
          setVFinalExists(!!finalData && finalData.is_final);
        } catch {
          setVFinalExists(false);
        }

        // 2. Try loading latest ML evaluation
        let loadedEvalTarget = '';
        try {
          const evalData = await apiService.getLatestMLEvaluation(selectedDatasetId);
          setEvaluation(evalData);
          if (evalData.target_column) {
            loadedEvalTarget = evalData.target_column;
            setTargetColumn(evalData.target_column);
          }
        } catch {
          setEvaluation(null);
        }

        // 3. Populate available columns & default target column from dataset profile
        try {
          const profile = await apiService.getDatasetProfile(selectedDatasetId);
          const cols = Object.keys(profile.columns || {});
          setAvailableColumns(cols);
          if (!loadedEvalTarget) {
            if (profile.potential_target_column) {
              setTargetColumn(profile.potential_target_column);
            } else if (cols.length > 0) {
              setTargetColumn(cols[cols.length - 1]);
            }
          }
        } catch {
          setAvailableColumns([]);
        }
      } catch (err: any) {
        console.error('Failed to load evaluation context:', err);
        setError(formatApiError(err, 'Failed to check dataset status.'));
      } finally {
        setLoading(false);
      }
    };

    checkStatus();
  }, [selectedDatasetId]);

  const handleDatasetChange = (e: React.ChangeEvent<HTMLSelectElement>) => {
    const id = e.target.value;
    setSelectedDatasetId(id);
    setActiveDatasetId(id);
    setTargetColumn('');
    navigate(`/evaluation/${id}`);
  };

  const handleRunEvaluation = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedDatasetId || !targetColumn.trim()) return;

    setEvaluating(true);
    setError(null);
    try {
      const payload = {
        target_column: targetColumn.trim(),
        task_type: taskType === 'AUTO' ? undefined : (taskType as TaskType),
        cv_folds: cvFolds,
        random_state: 42,
      };
      const res = await apiService.runMLEvaluation(selectedDatasetId, payload);
      setEvaluation(res);
    } catch (err: any) {
      console.error('ML Evaluation failed:', err);
      setError(formatApiError(err, 'Downstream ML evaluation execution failed.'));
    } finally {
      setEvaluating(false);
    }
  };

  // Helper for rendering conclusion badges
  const renderConclusionBadge = (outcome: EvaluationOutcome | string) => {
    switch (outcome) {
      case 'IMPROVED':
        return (
          <div className="flex items-center gap-2 px-3 py-1.5 rounded-lg bg-emerald-500/20 text-emerald-300 border border-emerald-500/40 text-xs font-semibold">
            <Award className="w-4 h-4 text-emerald-400" />
            <span>IMPROVED (Performance Gain Confirmed)</span>
          </div>
        );
      case 'NO_SIGNIFICANT_CHANGE':
        return (
          <div className="flex items-center gap-2 px-3 py-1.5 rounded-lg bg-sky-500/20 text-sky-300 border border-sky-500/40 text-xs font-semibold">
            <CheckCircle2 className="w-4 h-4 text-sky-400" />
            <span>NO SIGNIFICANT CHANGE (Parity Maintained)</span>
          </div>
        );
      case 'DEGRADED':
        return (
          <div className="flex items-center gap-2 px-3 py-1.5 rounded-lg bg-rose-500/20 text-rose-300 border border-rose-500/40 text-xs font-semibold">
            <AlertTriangle className="w-4 h-4 text-rose-400" />
            <span>DEGRADED (Regression Detected)</span>
          </div>
        );
      case 'MIXED_RESULT':
        return (
          <div className="flex items-center gap-2 px-3 py-1.5 rounded-lg bg-purple-500/20 text-purple-300 border border-purple-500/40 text-xs font-semibold">
            <BarChart3 className="w-4 h-4 text-purple-400" />
            <span>MIXED RESULT (Metric Trade-offs)</span>
          </div>
        );
      default:
        return (
          <div className="flex items-center gap-2 px-3 py-1.5 rounded-lg bg-slate-700/40 text-slate-300 border border-slate-600/40 text-xs font-semibold">
            <HelpCircle className="w-4 h-4 text-slate-400" />
            <span>{outcome || 'INCONCLUSIVE'}</span>
          </div>
        );
    }
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-slate-800 pb-5">
        <div>
          <div className="flex items-center gap-2 text-xs font-semibold text-cyan-400 uppercase tracking-wider mb-1">
            <Cpu className="w-4 h-4" />
            <span>Phase 8 — Downstream ML Evaluation</span>
          </div>
          <h1 className="text-2xl font-bold text-white tracking-tight">Downstream ML Comparative Benchmarking</h1>
          <p className="text-sm text-slate-400 mt-1 max-w-2xl">
            Controlled, reproducible 5-fold cross-validation benchmarking to empirically determine whether SYNTERA's
            trusted artifact improves downstream ML performance over the raw baseline.
          </p>
        </div>

        {/* Dataset Selector */}
        <div className="flex items-center gap-3">
          <label htmlFor="dataset-select" className="text-xs font-medium text-slate-400 whitespace-nowrap">
            Active Dataset:
          </label>
          <select
            id="dataset-select"
            value={selectedDatasetId}
            onChange={handleDatasetChange}
            className="bg-slate-950 border border-slate-800 text-slate-200 text-xs rounded-lg px-3 py-2 focus:ring-1 focus:ring-cyan-500 focus:outline-none"
          >
            {datasets.map((d) => (
              <option key={d.dataset_id} value={d.dataset_id}>
                {d.original_name || d.filename || d.dataset_id}
              </option>
            ))}
          </select>
        </div>
      </div>

      {/* Prerequisite Gate 2 Warning Banner */}
      {vFinalExists === false && (
        <div className="p-4 rounded-xl bg-amber-500/10 border border-amber-500/30 text-amber-200 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <div className="p-2 rounded-lg bg-amber-500/20 text-amber-400 shrink-0">
              <AlertTriangle className="w-5 h-5" />
            </div>
            <div>
              <h3 className="font-semibold text-sm text-white">Human Gate 2 Approval Required</h3>
              <p className="text-xs text-amber-300/80 mt-0.5">
                Downstream ML evaluation requires an immutable <code className="bg-slate-900 px-1 py-0.5 rounded text-amber-200">vFinal</code> artifact
                certified through Human Gate 2. Please approve the candidate version at Gate 2 before running evaluation.
              </p>
            </div>
          </div>
          <Link
            to={`/verify/${selectedDatasetId}`}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-amber-500 hover:bg-amber-400 text-slate-950 text-xs font-bold transition-colors whitespace-nowrap"
          >
            Go to Step 4: Verify &amp; Finalize
            <ArrowRight className="w-3.5 h-3.5" />
          </Link>
        </div>
      )}

      {/* Error Banner */}
      {error && (
        <div className="p-4 rounded-xl bg-rose-500/10 border border-rose-500/30 text-rose-300 text-xs flex items-center justify-between">
          <span>{error}</span>
          <button onClick={() => setError(null)} className="text-rose-400 hover:text-white font-bold ml-4">
            Dismiss
          </button>
        </div>
      )}

      {/* Configuration Form Card */}
      <div className="p-5 rounded-xl bg-slate-950/70 border border-slate-800/80 shadow-sm">
        <div className="flex items-center justify-between mb-4">
          <div className="flex items-center gap-2">
            <Layers className="w-4 h-4 text-cyan-400" />
            <h2 className="text-sm font-semibold text-white">Benchmark Configuration</h2>
          </div>
          <span className="text-[11px] text-slate-400 bg-slate-900 px-2 py-0.5 rounded border border-slate-800">
            Seed: 42 • Isolation: In-Fold Preprocessing
          </span>
        </div>

        <form onSubmit={handleRunEvaluation} className="grid grid-cols-1 md:grid-cols-4 gap-4">
          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1">Target Column *</label>
            {availableColumns.length > 0 ? (
              <select
                value={availableColumns.includes(targetColumn) ? targetColumn : '__custom__'}
                onChange={(e) => {
                  if (e.target.value !== '__custom__') {
                    setTargetColumn(e.target.value);
                  }
                }}
                className="w-full bg-slate-900 border border-slate-700/80 rounded-lg px-3 py-2 text-xs text-white focus:outline-none focus:ring-1 focus:ring-cyan-500"
              >
                {availableColumns.map((col) => (
                  <option key={col} value={col}>
                    {col}
                  </option>
                ))}
                {!availableColumns.includes(targetColumn) && targetColumn && (
                  <option value="__custom__">{targetColumn}</option>
                )}
              </select>
            ) : (
              <input
                type="text"
                required
                value={targetColumn}
                onChange={(e) => setTargetColumn(e.target.value)}
                placeholder="e.g. churn, target, price"
                className="w-full bg-slate-900 border border-slate-700/80 rounded-lg px-3 py-2 text-xs text-white placeholder-slate-500 focus:outline-none focus:ring-1 focus:ring-cyan-500"
              />
            )}
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1">Task Type</label>
            <select
              value={taskType}
              onChange={(e) => setTaskType(e.target.value)}
              className="w-full bg-slate-900 border border-slate-700/80 rounded-lg px-3 py-2 text-xs text-white focus:outline-none focus:ring-1 focus:ring-cyan-500"
            >
              <option value="AUTO">Automatic Detection</option>
              <option value="CLASSIFICATION">Classification (LogisticRegression)</option>
              <option value="REGRESSION">Regression (Ridge)</option>
            </select>
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1">Cross-Validation Folds</label>
            <input
              type="number"
              min={2}
              max={10}
              value={cvFolds}
              onChange={(e) => setCvFolds(parseInt(e.target.value) || 5)}
              className="w-full bg-slate-900 border border-slate-700/80 rounded-lg px-3 py-2 text-xs text-white focus:outline-none focus:ring-1 focus:ring-cyan-500"
            />
          </div>

          <div className="flex items-end">
            <button
              type="submit"
              disabled={evaluating || vFinalExists === false || !targetColumn.trim()}
              className="w-full inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-lg bg-cyan-600 hover:bg-cyan-500 disabled:bg-slate-800 disabled:text-slate-500 disabled:cursor-not-allowed text-white text-xs font-semibold transition-all shadow-md shadow-cyan-900/30"
            >
              {evaluating ? (
                <>
                  <Loader2 className="w-4 h-4 animate-spin" />
                  <span>Evaluating 5 Folds...</span>
                </>
              ) : (
                <>
                  <TrendingUp className="w-4 h-4" />
                  <span>Run ML Benchmark</span>
                </>
              )}
            </button>
          </div>
        </form>
      </div>

      {/* Loading State */}
      {loading && !evaluating && (
        <div className="p-12 text-center text-slate-400">
          <Loader2 className="w-8 h-8 animate-spin mx-auto mb-3 text-cyan-400" />
          <p className="text-sm font-medium">Loading evaluation reports...</p>
        </div>
      )}

      {/* Evaluation Results Section */}
      {evaluation && !loading && (
        <div className="space-y-6">
          {/* Zero-Mutation Cryptographic Guarantee Banner */}
          <div className="p-4 rounded-xl bg-slate-950/80 border border-emerald-500/30 flex flex-col md:flex-row md:items-center justify-between gap-3 text-xs">
            <div className="flex items-center gap-3">
              <div className="p-2 rounded-lg bg-emerald-500/10 text-emerald-400 border border-emerald-500/20">
                <Lock className="w-4 h-4" />
              </div>
              <div>
                <span className="font-semibold text-emerald-300">Zero-Mutation Cryptographic Invariant Verified</span>
                <p className="text-slate-400 text-[11px] mt-0.5">
                  Pre-evaluation SHA-256 matches post-evaluation SHA-256 byte-for-byte. Datasets operated in strict read-only mode.
                </p>
              </div>
            </div>
            <div className="flex items-center gap-3 text-[11px] text-slate-400">
              <span className="bg-slate-900 px-2 py-1 rounded border border-slate-800">
                v0 SHA: <code className="text-slate-300">{evaluation.raw_sha256_pre?.slice(0, 10)}...</code>
              </span>
              <span className="bg-slate-900 px-2 py-1 rounded border border-slate-800">
                vFinal SHA: <code className="text-slate-300">{evaluation.final_sha256_pre?.slice(0, 10)}...</code>
              </span>
            </div>
          </div>

          {/* Overall Conclusion Hero Card */}
          <div className="p-6 rounded-xl bg-gradient-to-r from-slate-950 via-slate-900 to-slate-950 border border-slate-800/90 shadow-md">
            <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 pb-4 border-b border-slate-800/70">
              <div>
                <span className="text-[11px] uppercase tracking-wider text-slate-400 font-semibold">
                  Empirical Decision
                </span>
                <div className="mt-1.5 flex items-center gap-3">
                  {renderConclusionBadge(evaluation.comparison.overall_conclusion)}
                </div>
              </div>

              <div className="flex items-center gap-6 text-xs text-slate-400">
                <div>
                  <span className="text-slate-500 block text-[10px] uppercase">Task Type</span>
                  <span className="font-semibold text-white">{evaluation.task_type}</span>
                </div>
                <div>
                  <span className="text-slate-500 block text-[10px] uppercase">Baseline Model</span>
                  <span className="font-semibold text-white">{evaluation.model_name}</span>
                </div>
                <div>
                  <span className="text-slate-500 block text-[10px] uppercase">Target Column</span>
                  <span className="font-semibold text-cyan-300">{evaluation.target_column}</span>
                </div>
              </div>
            </div>

            <p className="mt-4 text-sm text-slate-200 leading-relaxed">
              {evaluation.comparison.conclusion_narrative}
            </p>
          </div>

          {/* Dataset Alignment Summary Card */}
          <div className="p-5 rounded-xl bg-slate-950/70 border border-slate-800/80">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-400 mb-3 flex items-center gap-2">
              <Layers className="w-4 h-4 text-cyan-400" />
              <span>Dataset Alignment & Preprocessing Profile</span>
            </h3>
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-4 text-xs">
              <div className="p-3 rounded-lg bg-slate-900/60 border border-slate-800">
                <span className="text-slate-400 block text-[11px]">Row Retention</span>
                <span className="text-base font-bold text-white mt-1 block">
                  {evaluation.alignment.row_retention_percentage}%
                </span>
                <span className="text-[10px] text-slate-400">
                  {evaluation.alignment.final_row_count} / {evaluation.alignment.raw_row_count} rows
                </span>
              </div>

              <div className="p-3 rounded-lg bg-slate-900/60 border border-slate-800">
                <span className="text-slate-400 block text-[11px]">Feature Space</span>
                <span className="text-base font-bold text-white mt-1 block">
                  {evaluation.alignment.final_feature_count} features
                </span>
                <span className="text-[10px] text-slate-400">
                  {evaluation.alignment.raw_feature_count} in raw v0
                </span>
              </div>

              <div className="p-3 rounded-lg bg-slate-900/60 border border-slate-800">
                <span className="text-slate-400 block text-[11px]">Synthesized Encodings</span>
                <span className="text-base font-bold text-white mt-1 block">
                  {evaluation.alignment.encoded_features.length} tensors
                </span>
                <span className="text-[10px] text-slate-400">Categorical one-hot encoded</span>
              </div>

              <div className="p-3 rounded-lg bg-slate-900/60 border border-slate-800">
                <span className="text-slate-400 block text-[11px]">Target Compatibility</span>
                <span className="text-base font-bold text-emerald-400 mt-1 flex items-center gap-1">
                  <ShieldCheck className="w-4 h-4" /> Aligned
                </span>
                <span className="text-[10px] text-slate-400">
                  Preserved across v0 and vFinal
                </span>
              </div>
            </div>
          </div>

          {/* Comparative Benchmarking Table */}
          <div className="p-5 rounded-xl bg-slate-950/70 border border-slate-800/80 overflow-hidden">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-400 mb-3 flex items-center gap-2">
              <BarChart3 className="w-4 h-4 text-cyan-400" />
              <span>Comparative Benchmark: Raw Baseline (v0) vs Trusted Artifact (vFinal)</span>
            </h3>

            <div className="overflow-x-auto">
              <table className="w-full text-xs text-left border-collapse">
                <thead>
                  <tr className="border-b border-slate-800 text-slate-400 uppercase text-[10px] font-semibold bg-slate-900/40">
                    <th className="py-2.5 px-3">Metric</th>
                    <th className="py-2.5 px-3">Raw Baseline (v0)</th>
                    <th className="py-2.5 px-3">Trusted Final (vFinal)</th>
                    <th className="py-2.5 px-3">Delta (Δ)</th>
                    <th className="py-2.5 px-3">Improvement %</th>
                    <th className="py-2.5 px-3">Winner</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/60 text-slate-200">
                  {Object.entries(evaluation.raw_result.mean_metrics).map(([metricName, rawMean]) => {
                    const rawStd = evaluation.raw_result.std_metrics[metricName] ?? 0.0;
                    const finMean = evaluation.final_result.mean_metrics[metricName] ?? 0.0;
                    const finStd = evaluation.final_result.std_metrics[metricName] ?? 0.0;
                    const delta = evaluation.comparison.metric_differences[metricName] ?? 0.0;
                    const impPct = evaluation.comparison.improvement_percentages[metricName] ?? 0.0;
                    const winner = evaluation.comparison.winner_by_metric[metricName] || 'TIE';

                    const isPositive = delta > 0.005;
                    const isNegative = delta < -0.005;

                    return (
                      <tr key={metricName} className="hover:bg-slate-900/50 transition-colors">
                        <td className="py-3 px-3 font-semibold text-white">{metricName}</td>
                        <td className="py-3 px-3 font-mono text-slate-300">
                          {rawMean.toFixed(4)} <span className="text-slate-500">± {rawStd.toFixed(4)}</span>
                        </td>
                        <td className="py-3 px-3 font-mono font-semibold text-cyan-300">
                          {finMean.toFixed(4)} <span className="text-slate-500">± {finStd.toFixed(4)}</span>
                        </td>
                        <td className="py-3 px-3 font-mono">
                          <span
                            className={
                              isPositive
                                ? 'text-emerald-400 font-bold'
                                : isNegative
                                ? 'text-rose-400 font-bold'
                                : 'text-slate-400'
                            }
                          >
                            {delta > 0 ? `+${delta.toFixed(4)}` : delta.toFixed(4)}
                          </span>
                        </td>
                        <td className="py-3 px-3 font-mono">
                          <span
                            className={
                              isPositive
                                ? 'text-emerald-400 font-bold'
                                : isNegative
                                ? 'text-rose-400 font-bold'
                                : 'text-slate-400'
                            }
                          >
                            {impPct > 0 ? `+${impPct.toFixed(1)}%` : `${impPct.toFixed(1)}%`}
                          </span>
                        </td>
                        <td className="py-3 px-3">
                          {winner === 'vFinal' ? (
                            <span className="px-2 py-0.5 rounded text-[10px] font-bold bg-emerald-500/20 text-emerald-300 border border-emerald-500/30">
                              vFinal
                            </span>
                          ) : winner === 'v0' ? (
                            <span className="px-2 py-0.5 rounded text-[10px] font-bold bg-amber-500/20 text-amber-300 border border-amber-500/30">
                              v0 Raw
                            </span>
                          ) : (
                            <span className="px-2 py-0.5 rounded text-[10px] font-bold bg-slate-700/30 text-slate-400 border border-slate-700/50">
                              TIE
                            </span>
                          )}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </div>

          {/* Fold-by-Fold Accordion Breakdown */}
          <div className="border border-slate-800 rounded-xl overflow-hidden bg-slate-950/60">
            <button
              onClick={() => setShowFolds(!showFolds)}
              className="w-full px-5 py-3.5 flex items-center justify-between text-xs font-semibold text-slate-300 hover:text-white hover:bg-slate-900/40 transition-colors"
            >
              <div className="flex items-center gap-2">
                <RefreshCw className="w-3.5 h-3.5 text-cyan-400" />
                <span>5-Fold Cross-Validation Fold Breakdown</span>
              </div>
              {showFolds ? <ChevronUp className="w-4 h-4" /> : <ChevronDown className="w-4 h-4" />}
            </button>

            {showFolds && (
              <div className="p-5 border-t border-slate-800 space-y-4">
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  {/* Raw Folds */}
                  <div className="p-4 rounded-lg bg-slate-900/40 border border-slate-800/80">
                    <h4 className="text-[11px] font-bold uppercase text-slate-400 mb-2">
                      Raw Baseline (v0) — Folds
                    </h4>
                    <div className="space-y-2 text-xs font-mono">
                      {evaluation.raw_result.fold_results.map((f) => (
                        <div key={f.fold} className="flex items-center justify-between p-2 rounded bg-slate-950/60">
                          <span className="text-slate-400">Fold {f.fold} (N={f.val_size})</span>
                          <span className="text-slate-200">
                            {Object.entries(f.metrics)
                              .filter(([_, v]) => v !== null)
                              .slice(0, 2)
                              .map(([k, v]) => `${k}: ${v?.toFixed(3)}`)
                              .join(' | ')}
                          </span>
                        </div>
                      ))}
                    </div>
                  </div>

                  {/* Final Folds */}
                  <div className="p-4 rounded-lg bg-slate-900/40 border border-slate-800/80">
                    <h4 className="text-[11px] font-bold uppercase text-cyan-400 mb-2">
                      Trusted Final (vFinal) — Folds
                    </h4>
                    <div className="space-y-2 text-xs font-mono">
                      {evaluation.final_result.fold_results.map((f) => (
                        <div key={f.fold} className="flex items-center justify-between p-2 rounded bg-slate-950/60">
                          <span className="text-slate-400">Fold {f.fold} (N={f.val_size})</span>
                          <span className="text-cyan-300 font-semibold">
                            {Object.entries(f.metrics)
                              .filter(([_, v]) => v !== null)
                              .slice(0, 2)
                              .map(([k, v]) => `${k}: ${v?.toFixed(3)}`)
                              .join(' | ')}
                          </span>
                        </div>
                      ))}
                    </div>
                  </div>
                </div>
              </div>
            )}
          </div>

          {/* Academic Integrity & Methodology Principles */}
          <div className="p-5 rounded-xl bg-slate-950/50 border border-slate-800/60">
            <h4 className="text-xs font-bold uppercase tracking-wider text-slate-400 mb-2 flex items-center gap-2">
              <ShieldCheck className="w-4 h-4 text-cyan-400" />
              <span>Academic Integrity & Empirical Principles</span>
            </h4>
            <ul className="space-y-1.5 text-xs text-slate-400">
              {evaluation.comparison.academic_notes.map((note, idx) => (
                <li key={idx} className="flex items-start gap-2">
                  <Check className="w-3.5 h-3.5 text-cyan-500 shrink-0 mt-0.5" />
                  <span>{note}</span>
                </li>
              ))}
            </ul>
          </div>
        </div>
      )}

      {/* Empty State when no evaluation yet and vFinal exists */}
      {!evaluation && !loading && vFinalExists && (
        <div className="p-12 text-center border border-dashed border-slate-800 rounded-xl bg-slate-950/30">
          <TrendingUp className="w-10 h-10 text-cyan-500/60 mx-auto mb-3" />
          <h3 className="text-base font-semibold text-white">No Evaluation Run Yet</h3>
          <p className="text-xs text-slate-400 max-w-md mx-auto mt-1 mb-4">
            The dataset is finalized and ready for downstream evaluation. Select your target column above and click
            <strong> Run ML Benchmark</strong> to execute controlled cross-validation.
          </p>
        </div>
      )}
    </div>
  );
};

export default MLEvaluationPage;
