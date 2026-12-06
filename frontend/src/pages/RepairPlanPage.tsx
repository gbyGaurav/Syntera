import React, { useState, useEffect } from 'react';
import { useParams, useNavigate, Link } from 'react-router-dom';
import {
  Wrench,
  CheckCircle2,
  XCircle,
  Sliders,
  AlertTriangle,
  ShieldAlert,
  Loader2,
  Lock,
  Layers,
  Sparkles,
  Eye,
  Key,
  ArrowRight,
} from 'lucide-react';
import { apiService } from '../services/api';
import {
  DatasetSummary,
  QualityReport,
  RepairPlan,
  RepairOperation,
  RiskLevel,
  HumanGate1Status,
  ModificationItem,
} from '../types/syntera';

export const RepairPlanPage: React.FC = () => {
  const { datasetId: paramDatasetId } = useParams<{ datasetId?: string }>();
  const navigate = useNavigate();

  const [datasets, setDatasets] = useState<DatasetSummary[]>([]);
  const [selectedDatasetId, setSelectedDatasetId] = useState<string>(paramDatasetId || '');
  const [report, setReport] = useState<QualityReport | null>(null);
  const [plan, setPlan] = useState<RepairPlan | null>(null);
  const [loading, setLoading] = useState<boolean>(false);
  const [generating, setGenerating] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);
  const [actionMessage, setActionMessage] = useState<string | null>(null);

  // Edit Mode & Human Gate 1 State
  const [isEditing, setIsEditing] = useState<boolean>(false);
  const [operationOverrides, setOperationOverrides] = useState<Record<string, {
    enabled: boolean;
    strategy: string;
    comments: string;
  }>>({});
  const [rejectionComments, setRejectionComments] = useState<string>('');
  const [showRejectModal, setShowRejectModal] = useState<boolean>(false);
  const [submittingGate, setSubmittingGate] = useState<boolean>(false);

  // Load dataset list on mount
  useEffect(() => {
    const loadDatasets = async () => {
      try {
        const list = await apiService.listDatasets();
        setDatasets(list);
        if (!selectedDatasetId && list.length > 0) {
          setSelectedDatasetId(list[0].dataset_id);
        }
      } catch (err: any) {
        console.error('Failed to load datasets', err);
      }
    };
    loadDatasets();
  }, []);

  // Update selectedDatasetId if URL param changes
  useEffect(() => {
    if (paramDatasetId && paramDatasetId !== selectedDatasetId) {
      setSelectedDatasetId(paramDatasetId);
    }
  }, [paramDatasetId]);

  // Load Quality Report & Repair Plan when selectedDatasetId changes
  useEffect(() => {
    if (!selectedDatasetId) return;

    const fetchData = async () => {
      setLoading(true);
      setError(null);
      setActionMessage(null);
      try {
        // Load quality report
        const qualData = await apiService.getQualityReport(selectedDatasetId);
        setReport(qualData);

        // Try loading existing repair plan
        try {
          const planData = await apiService.getRepairPlan(selectedDatasetId);
          setPlan(planData);
          initOverrides(planData.operations);
        } catch {
          // No plan exists yet for this dataset
          setPlan(null);
        }
      } catch (err: any) {
        const msg = err.response?.data?.detail || err.message || 'Failed to load dataset details.';
        setError(msg);
        setReport(null);
        setPlan(null);
      } finally {
        setLoading(false);
      }
    };

    fetchData();
  }, [selectedDatasetId]);

  const initOverrides = (ops: RepairOperation[]) => {
    const initial: Record<string, { enabled: boolean; strategy: string; comments: string }> = {};
    ops.forEach((op) => {
      initial[op.operation_id] = {
        enabled: op.user_status !== 'REJECTED' && op.is_enabled !== false,
        strategy: op.user_override_strategy || op.strategy,
        comments: op.user_comments || '',
      };
    });
    setOperationOverrides(initial);
  };

  const handleGeneratePlan = async () => {
    if (!selectedDatasetId) return;
    setGenerating(true);
    setError(null);
    setActionMessage(null);
    try {
      const generated = await apiService.generateRepairPlan(selectedDatasetId);
      setPlan(generated);
      initOverrides(generated.operations);
      setActionMessage(`AI Repair Plan successfully synthesized: ${generated.total_operations} operations proposed.`);
    } catch (err: any) {
      const msg = err.response?.data?.detail || err.message || 'Failed to generate repair plan.';
      setError(msg);
    } finally {
      setGenerating(false);
    }
  };

  const handleApproveAll = async () => {
    if (!selectedDatasetId || !plan) return;
    setSubmittingGate(true);
    try {
      const res = await apiService.submitGate1Decision(selectedDatasetId, {
        decision: 'APPROVED',
        reviewer_id: 'human_operator',
        comments: 'Plan approved without modifications.',
      });
      // Refresh plan
      const updated = await apiService.getRepairPlan(selectedDatasetId);
      setPlan(updated);
      setIsEditing(false);
      setActionMessage(res.message || 'Human Gate 1 APPROVED: Plan committed for Phase 4 execution.');
    } catch (err: any) {
      setError(err.response?.data?.detail || err.message || 'Approval failed.');
    } finally {
      setSubmittingGate(false);
    }
  };

  const handleSubmitModifications = async () => {
    if (!selectedDatasetId || !plan) return;
    setSubmittingGate(true);
    try {
      const modifications: ModificationItem[] = plan.operations.map((op) => {
        const override = operationOverrides[op.operation_id];
        const isModified = override && (override.strategy !== op.strategy || !override.enabled);
        const action: HumanGate1Status = !override || !override.enabled ? 'REJECTED' : isModified ? 'MODIFIED' : 'APPROVED';

        return {
          recommendation_id: op.operation_id,
          action,
          override_strategy: override ? override.strategy : op.strategy,
          override_parameters: op.proposed_parameters,
          comments: override ? override.comments : undefined,
        };
      });

      const res = await apiService.submitGate1Decision(selectedDatasetId, {
        decision: 'MODIFIED',
        reviewer_id: 'human_operator',
        comments: 'Human operator customized repair operations.',
        modifications,
      });

      const updated = await apiService.getRepairPlan(selectedDatasetId);
      setPlan(updated);
      setIsEditing(false);
      setActionMessage(res.message || 'Human Gate 1 MODIFICATIONS APPLIED: Customized plan saved.');
    } catch (err: any) {
      setError(err.response?.data?.detail || err.message || 'Submission failed.');
    } finally {
      setSubmittingGate(false);
    }
  };

  const handleRejectPlan = async () => {
    if (!selectedDatasetId || !plan) return;
    setSubmittingGate(true);
    try {
      const res = await apiService.submitGate1Decision(selectedDatasetId, {
        decision: 'REJECTED',
        reviewer_id: 'human_operator',
        comments: rejectionComments || 'Plan rejected by human operator.',
      });
      const updated = await apiService.getRepairPlan(selectedDatasetId);
      setPlan(updated);
      setShowRejectModal(false);
      setIsEditing(false);
      setActionMessage(res.message || 'Human Gate 1 REJECTED: Dataset v0 remains untouched and immutable.');
    } catch (err: any) {
      setError(err.response?.data?.detail || err.message || 'Rejection failed.');
    } finally {
      setSubmittingGate(false);
    }
  };

  const getRiskBadge = (risk: RiskLevel) => {
    switch (risk) {
      case 'CRITICAL':
        return (
          <span className="px-2 py-0.5 rounded text-[10px] font-bold bg-red-950 text-red-400 border border-red-800 flex items-center gap-1">
            <XCircle className="w-3 h-3" />
            CRITICAL RISK
          </span>
        );
      case 'HIGH':
        return (
          <span className="px-2 py-0.5 rounded text-[10px] font-bold bg-orange-950 text-orange-400 border border-orange-800 flex items-center gap-1">
            <AlertTriangle className="w-3 h-3" />
            HIGH RISK
          </span>
        );
      case 'MEDIUM':
        return (
          <span className="px-2 py-0.5 rounded text-[10px] font-semibold bg-amber-950 text-amber-400 border border-amber-800 flex items-center gap-1">
            <ShieldAlert className="w-3 h-3" />
            MEDIUM RISK
          </span>
        );
      case 'LOW':
        return (
          <span className="px-2 py-0.5 rounded text-[10px] font-medium bg-emerald-950 text-emerald-400 border border-emerald-800 flex items-center gap-1">
            <CheckCircle2 className="w-3 h-3" />
            LOW RISK
          </span>
        );
    }
  };

  const getStatusBadge = (status: HumanGate1Status) => {
    switch (status) {
      case 'APPROVED':
        return (
          <span className="px-2.5 py-1 rounded text-xs font-bold bg-emerald-950 text-emerald-300 border border-emerald-700 flex items-center gap-1.5 shadow-sm">
            <CheckCircle2 className="w-3.5 h-3.5" />
            GATE 1 APPROVED
          </span>
        );
      case 'MODIFIED':
      case 'EDITED_AND_APPROVED':
        return (
          <span className="px-2.5 py-1 rounded text-xs font-bold bg-cyan-950 text-cyan-300 border border-cyan-700 flex items-center gap-1.5 shadow-sm">
            <Sliders className="w-3.5 h-3.5" />
            EDITED & APPROVED
          </span>
        );
      case 'REJECTED':
        return (
          <span className="px-2.5 py-1 rounded text-xs font-bold bg-rose-950 text-rose-300 border border-rose-700 flex items-center gap-1.5 shadow-sm">
            <XCircle className="w-3.5 h-3.5" />
            GATE 1 REJECTED (v0 PRESERVED)
          </span>
        );
      default:
        return (
          <span className="px-2.5 py-1 rounded text-xs font-semibold bg-amber-950 text-amber-300 border border-amber-800 flex items-center gap-1.5 animate-pulse">
            <ShieldAlert className="w-3.5 h-3.5" />
            AWAITING HUMAN GATE 1
          </span>
        );
    }
  };

  const formatDimensionName = (dim: string) => {
    switch (dim.toLowerCase()) {
      case 'completeness': return 'Completeness';
      case 'uniqueness': return 'Uniqueness';
      case 'validity': return 'Validity';
      case 'consistency': return 'Consistency';
      case 'accuracy_plausibility': return 'Accuracy / Plausibility';
      case 'integrity': return 'Integrity';
      default: return dim.replace(/_/g, ' ');
    }
  };

  return (
    <div className="space-y-6">
      {/* Top Header & Dataset Selector */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-slate-800 pb-4">
        <div>
          <div className="flex items-center gap-3">
            <h2 className="text-xl font-bold text-white flex items-center gap-2">
              <Wrench className="w-5 h-5 text-cyan-400" />
              <span>Stage 4 — AI Repair Planning & Human Gate 1</span>
            </h2>
            {plan && getStatusBadge(plan.status)}
          </div>
          <p className="text-xs text-slate-400 mt-0.5">
            Deterministic repair strategy formulation, categorical encoding planning, and human-in-the-loop governance.
          </p>
        </div>

        <div className="flex items-center gap-3">
          <label className="text-xs text-slate-400 font-medium">Dataset:</label>
          <select
            value={selectedDatasetId}
            onChange={(e) => {
              setSelectedDatasetId(e.target.value);
              navigate(`/repair-plan/${e.target.value}`);
            }}
            className="px-3 py-1.5 rounded-lg bg-slate-900 border border-slate-700 text-xs text-white focus:outline-none focus:border-cyan-500 font-mono"
          >
            {datasets.map((ds) => (
              <option key={ds.dataset_id} value={ds.dataset_id}>
                {ds.original_name} ({ds.dataset_id})
              </option>
            ))}
          </select>
        </div>
      </div>

      {actionMessage && (
        <div className="p-4 rounded-xl bg-cyan-950/40 border border-cyan-800 text-xs text-cyan-200 flex items-center gap-3">
          <CheckCircle2 className="w-4 h-4 text-cyan-400 shrink-0" />
          <span>{actionMessage}</span>
        </div>
      )}

      {error && (
        <div className="p-4 rounded-xl bg-red-950/40 border border-red-800 text-xs text-red-200 flex items-center gap-3">
          <XCircle className="w-4 h-4 text-red-400 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {loading ? (
        <div className="p-16 text-center text-xs text-slate-400 flex flex-col items-center justify-center gap-3">
          <Loader2 className="w-8 h-8 animate-spin text-cyan-400" />
          <span>Loading quality report and repair plan...</span>
        </div>
      ) : report ? (
        <div className="space-y-6">
          {/* Quality Assessment Summary Banner */}
          <div className="p-5 rounded-2xl bg-slate-950 border border-slate-800 flex flex-col md:flex-row items-center justify-between gap-5">
            <div className="flex items-center gap-4">
              <div className="w-16 h-16 rounded-xl bg-slate-900 border border-slate-700 flex flex-col items-center justify-center shrink-0">
                <span className="text-xl font-extrabold text-cyan-400">{report.overall_score}</span>
                <span className="text-[9px] uppercase font-bold text-slate-400">Score / 100</span>
              </div>
              <div>
                <h3 className="text-sm font-bold text-white">Phase 2 Quality Baseline (v0)</h3>
                <p className="text-xs text-slate-400 mt-0.5">
                  Completeness: <strong className="text-slate-200">{report.dimension_scores.completeness}%</strong> |{' '}
                  Uniqueness: <strong className="text-slate-200">{report.dimension_scores.uniqueness}%</strong> |{' '}
                  Validity: <strong className="text-slate-200">{report.dimension_scores.validity}%</strong> |{' '}
                  Consistency: <strong className="text-slate-200">{report.dimension_scores.consistency}%</strong> |{' '}
                  Accuracy/Plausibility: <strong className="text-slate-200">{report.dimension_scores.accuracy_plausibility}%</strong> |{' '}
                  Integrity: <strong className="text-slate-200">{report.dimension_scores.integrity}%</strong>
                </p>
              </div>
            </div>

            <div className="flex items-center gap-2">
              <Link
                to={`/quality/${selectedDatasetId}`}
                className="px-3 py-1.5 rounded-lg bg-slate-900 hover:bg-slate-800 border border-slate-700 text-slate-300 text-xs font-medium flex items-center gap-1.5 transition-colors"
              >
                <Eye className="w-3.5 h-3.5" />
                <span>View Quality Catalog</span>
              </Link>
            </div>
          </div>

          {/* Plan Generation or Actions Bar */}
          {!plan ? (
            <div className="p-8 rounded-2xl bg-slate-950 border border-slate-800 text-center space-y-4">
              <div className="w-12 h-12 mx-auto rounded-xl bg-cyan-950/60 border border-cyan-800 flex items-center justify-center text-cyan-400">
                <Sparkles className="w-6 h-6" />
              </div>
              <div>
                <h3 className="text-base font-bold text-white">No Repair Plan Generated Yet</h3>
                <p className="text-xs text-slate-400 max-w-lg mx-auto mt-1 leading-relaxed">
                  Trigger the <strong className="text-cyan-300">RepairPlannerAgent</strong> to formulate deterministic repair operations
                  and categorical encoding strategies across the canonical 6 quality dimensions.
                </p>
              </div>
              <button
                onClick={handleGeneratePlan}
                disabled={generating}
                className="px-5 py-2.5 rounded-lg bg-cyan-600 hover:bg-cyan-500 text-slate-950 font-bold text-xs inline-flex items-center gap-2 transition-colors shadow-lg shadow-cyan-950/50"
              >
                {generating ? <Loader2 className="w-4 h-4 animate-spin" /> : <Sparkles className="w-4 h-4" />}
                <span>Synthesize AI Repair Plan</span>
              </button>
            </div>
          ) : (
            <div className="space-y-6">
              {/* Human Gate 1 Action Controls Card */}
              <div className="p-6 rounded-2xl bg-slate-950 border border-cyan-900/40 space-y-4 shadow-xl shadow-cyan-950/20">
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-slate-800/80 pb-4">
                  <div>
                    <div className="flex items-center gap-2">
                      <Lock className="w-4 h-4 text-amber-400" />
                      <h3 className="text-sm font-bold text-white">Human Gate 1 Governance Checkpoint</h3>
                    </div>
                    <p className="text-xs text-slate-400 mt-1">
                      {plan.status === 'APPROVED' || plan.status === 'MODIFIED' || plan.status === 'EDITED_AND_APPROVED' ? (
                        <span className="text-emerald-400 font-medium">
                          ✓ Plan has been authorized. Specialized agents stand ready for Phase 4 execution.
                        </span>
                      ) : plan.status === 'REJECTED' ? (
                        <span className="text-rose-400 font-medium">
                          ✗ Plan was rejected. Dataset snapshot v0 remains preserved without modifications.
                        </span>
                      ) : (
                        <span>
                          Review the proposed repair operations below. You may approve all, customize individual operations, or reject the plan.
                        </span>
                      )}
                    </p>
                  </div>

                  {/* Buttons */}
                  <div className="flex items-center gap-2 shrink-0">
                    {isEditing ? (
                      <>
                        <button
                          onClick={() => setIsEditing(false)}
                          className="px-3 py-1.5 rounded-lg bg-slate-900 hover:bg-slate-800 border border-slate-700 text-slate-400 text-xs font-semibold"
                        >
                          Cancel
                        </button>
                        <button
                          onClick={handleSubmitModifications}
                          disabled={submittingGate}
                          className="px-4 py-1.5 rounded-lg bg-cyan-600 hover:bg-cyan-500 text-slate-950 text-xs font-bold flex items-center gap-1.5 transition-colors"
                        >
                          {submittingGate && <Loader2 className="w-3.5 h-3.5 animate-spin" />}
                          <span>Save & Authorize Modified Plan</span>
                        </button>
                      </>
                    ) : (
                      <>
                        <button
                          onClick={() => setIsEditing(true)}
                          className="px-3 py-1.5 rounded-lg bg-slate-900 hover:bg-slate-800 border border-slate-700 text-cyan-300 text-xs font-semibold flex items-center gap-1.5 transition-colors"
                        >
                          <Sliders className="w-3.5 h-3.5" />
                          <span>Customize Plan</span>
                        </button>

                        <button
                          onClick={() => setShowRejectModal(true)}
                          className="px-3 py-1.5 rounded-lg bg-rose-950/40 hover:bg-rose-900/60 border border-rose-800 text-rose-300 text-xs font-semibold flex items-center gap-1.5 transition-colors"
                        >
                          <XCircle className="w-3.5 h-3.5" />
                          <span>Reject Plan</span>
                        </button>

                        <button
                          onClick={handleApproveAll}
                          disabled={submittingGate}
                          className="px-4 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-slate-950 text-xs font-bold flex items-center gap-1.5 transition-colors shadow-lg shadow-emerald-950/40"
                        >
                          {submittingGate ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <CheckCircle2 className="w-3.5 h-3.5" />}
                          <span>Approve Plan</span>
                        </button>
                      </>
                    )}
                  </div>
                </div>

                {/* Plan Metadata Strip */}
                <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
                  <div className="p-3 rounded-lg bg-slate-900/60 border border-slate-800">
                    <span className="text-slate-500 block text-[10px] uppercase font-bold">Total Operations</span>
                    <strong className="text-white text-sm">{plan.total_operations} proposed</strong>
                  </div>
                  <div className="p-3 rounded-lg bg-slate-900/60 border border-slate-800">
                    <span className="text-slate-500 block text-[10px] uppercase font-bold">Overall Risk Tier</span>
                    <div className="mt-0.5">{getRiskBadge(plan.overall_risk)}</div>
                  </div>
                  <div className="p-3 rounded-lg bg-slate-900/60 border border-slate-800">
                    <span className="text-slate-500 block text-[10px] uppercase font-bold">High-Risk Operations</span>
                    <strong className="text-orange-400 text-sm">{plan.high_risk_count} requiring review</strong>
                  </div>
                  <div className="p-3 rounded-lg bg-slate-900/60 border border-slate-800">
                    <span className="text-slate-500 block text-[10px] uppercase font-bold">Est. Execution Time</span>
                    <strong className="text-cyan-300 text-sm">{plan.estimated_runtime_seconds || 0.5}s (Phase 4)</strong>
                  </div>
                </div>

                <div className="p-3 rounded-lg bg-slate-900/40 border border-slate-800 text-xs text-slate-300 leading-relaxed font-mono">
                  <span className="text-cyan-400 font-bold font-sans">Planner Rationale:</span> {plan.rationale}
                </div>
              </div>

              {/* Proposed Operations List */}
              <div className="space-y-4">
                <div className="flex items-center justify-between">
                  <h3 className="text-sm font-bold text-white flex items-center gap-2">
                    <Layers className="w-4 h-4 text-cyan-400" />
                    <span>Proposed Repair Operations ({plan.operations.length})</span>
                  </h3>
                  <span className="text-xs text-slate-500 font-mono">Source Version: v0 (Immutable)</span>
                </div>

                <div className="space-y-3">
                  {plan.operations.map((op, idx) => {
                    const override = operationOverrides[op.operation_id] || {
                      enabled: op.user_status !== 'REJECTED' && op.is_enabled !== false,
                      strategy: op.user_override_strategy || op.strategy,
                      comments: op.user_comments || '',
                    };
                    const isHighRisk = op.risk_level === 'HIGH' || op.risk_level === 'CRITICAL';
                    const isIdentifier = op.operation_type === 'ID_COLUMN_REVIEW';

                    return (
                      <div
                        key={op.operation_id}
                        className={`p-5 rounded-xl border transition-all ${
                          !override.enabled
                            ? 'bg-slate-950/40 border-slate-800/50 opacity-60'
                            : isIdentifier
                            ? 'bg-slate-950 border-purple-800/40 shadow-sm'
                            : isHighRisk
                            ? 'bg-slate-950 border-orange-800/40 shadow-sm'
                            : 'bg-slate-950 border-slate-800 hover:border-slate-700'
                        }`}
                      >
                        <div className="flex flex-col sm:flex-row sm:items-start justify-between gap-3">
                          {/* Operation Header */}
                          <div className="space-y-1">
                            <div className="flex flex-wrap items-center gap-2">
                              <span className="text-xs font-mono text-slate-500">#{idx + 1}</span>
                              <span className="px-2 py-0.5 rounded text-[10px] font-bold uppercase tracking-wider bg-slate-900 border border-slate-700 text-cyan-300 font-mono">
                                {op.operation_type.replace(/_/g, ' ')}
                              </span>
                              <span className="px-2 py-0.5 rounded text-[10px] font-medium bg-slate-900 border border-slate-800 text-slate-400">
                                {formatDimensionName(op.quality_dimension)}
                              </span>
                              {getRiskBadge(op.risk_level)}
                              {isIdentifier && (
                                <span className="px-2 py-0.5 rounded text-[10px] font-bold bg-purple-950 text-purple-300 border border-purple-800 flex items-center gap-1">
                                  <Key className="w-3 h-3" />
                                  ID PROTECTION (DO NOT ENCODE)
                                </span>
                              )}
                            </div>

                            <h4 className="text-sm font-semibold text-white pt-1">
                              Target Column(s):{' '}
                              <span className="text-cyan-300 font-mono">
                                {op.target_columns.length > 0 ? op.target_columns.join(', ') : 'Whole Dataset'}
                              </span>
                            </h4>
                          </div>

                          {/* Strategy & Status */}
                          <div className="flex items-center gap-3 shrink-0">
                            {isEditing ? (
                              <div className="flex items-center gap-3">
                                <label className="text-xs text-slate-400 flex items-center gap-1.5 cursor-pointer">
                                  <input
                                    type="checkbox"
                                    checked={override.enabled}
                                    onChange={(e) =>
                                      setOperationOverrides({
                                        ...operationOverrides,
                                        [op.operation_id]: { ...override, enabled: e.target.checked },
                                      })
                                    }
                                    className="rounded border-slate-700 text-cyan-500 focus:ring-0"
                                  />
                                  <span>Enabled</span>
                                </label>

                                {op.alternatives.length > 0 && (
                                  <select
                                    value={override.strategy}
                                    onChange={(e) =>
                                      setOperationOverrides({
                                        ...operationOverrides,
                                        [op.operation_id]: { ...override, strategy: e.target.value },
                                      })
                                    }
                                    className="px-2 py-1 rounded bg-slate-900 border border-slate-700 text-xs text-white focus:outline-none focus:border-cyan-500 font-mono"
                                  >
                                    <option value={op.strategy}>Proposed: {op.strategy}</option>
                                    {op.alternatives.map((alt) => (
                                      <option key={alt.strategy} value={alt.strategy}>
                                        Alt: {alt.strategy}
                                      </option>
                                    ))}
                                  </select>
                                )}
                              </div>
                            ) : (
                              <div className="text-right">
                                <div className="text-xs font-mono text-cyan-300 font-bold">
                                  Strategy: {override.strategy}
                                </div>
                                <span className="text-[10px] text-slate-500 block">
                                  Agent: {op.execution_agent} (Phase 4)
                                </span>
                              </div>
                            )}
                          </div>
                        </div>

                        {/* Explainable Reasoning Strip */}
                        <div className="mt-4 pt-3 border-t border-slate-800/80 grid grid-cols-1 md:grid-cols-3 gap-3 text-xs">
                          <div className="space-y-1">
                            <span className="text-[10px] font-bold text-slate-500 uppercase tracking-wider block">
                              Empirical Evidence
                            </span>
                            <p className="text-slate-300">{op.evidence || 'Baseline profiling evidence.'}</p>
                          </div>

                          <div className="space-y-1 md:col-span-2">
                            <span className="text-[10px] font-bold text-slate-500 uppercase tracking-wider block">
                              Technical Rationale
                            </span>
                            <p className="text-slate-300 leading-relaxed">{op.reason}</p>
                          </div>
                        </div>

                        {/* Effect & Dependencies */}
                        <div className="mt-3 pt-2 border-t border-slate-900 flex flex-wrap items-center justify-between gap-2 text-[11px] text-slate-400">
                          <div>
                            <strong className="text-slate-300">Expected Impact:</strong> {op.expected_effect}
                          </div>
                          {op.depends_on.length > 0 && (
                            <div className="font-mono text-slate-500 text-[10px]">
                              Dependencies: {op.depends_on.join(', ')}
                            </div>
                          )}
                        </div>

                        {/* If Human Override Was Applied */}
                        {override.strategy !== op.strategy && (
                          <div className="mt-2.5 p-2 rounded bg-cyan-950/30 border border-cyan-800/40 text-[11px] text-cyan-300 flex items-center gap-2">
                            <Sliders className="w-3.5 h-3.5 shrink-0" />
                            <span>
                              Human Override Strategy: <strong className="font-mono">{override.strategy}</strong> (originally: {op.strategy})
                            </span>
                          </div>
                        )}
                      </div>
                    );
                  })}
                </div>
              </div>

              {/* Phase 4 Execution Transition Banner */}
              <div className="p-5 rounded-2xl bg-cyan-950/20 border border-cyan-800/60 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
                <div className="space-y-1">
                  <div className="flex items-center gap-2 text-cyan-300 font-bold text-sm">
                    {plan.status === 'APPROVED' || plan.status === 'EDITED_AND_APPROVED' || plan.status === 'MODIFIED' ? (
                      <>
                        <CheckCircle2 className="w-4 h-4 text-emerald-400" />
                        <span>Human Gate 1 Authorized — Specialized Repair Execution Ready (Stage 5)</span>
                      </>
                    ) : plan.status === 'REJECTED' ? (
                      <>
                        <XCircle className="w-4 h-4 text-rose-400" />
                        <span>Human Gate 1 Rejected — Version v0 Protected from Mutation</span>
                      </>
                    ) : (
                      <>
                        <Lock className="w-4 h-4 text-amber-400" />
                        <span>Awaiting Human Gate 1 Approval Before Execution</span>
                      </>
                    )}
                  </div>
                  <p className="text-xs text-slate-400 max-w-2xl">
                    {plan.status === 'APPROVED' || plan.status === 'EDITED_AND_APPROVED' || plan.status === 'MODIFIED' ? (
                      <span>
                        Approved operations can now be dispatched to the 6 specialized repair agents.
                        Execution produces immutable snapshot <code className="text-cyan-400">v1</code> without modifying raw <code className="text-slate-300">v0</code>.
                      </span>
                    ) : (
                      <span>
                        In strict compliance with SYNTERA architecture, <strong>no mutations are executed without explicit Gate 1 approval</strong>.
                      </span>
                    )}
                  </p>
                </div>

                {plan.status === 'APPROVED' || plan.status === 'EDITED_AND_APPROVED' || plan.status === 'MODIFIED' ? (
                  <Link
                    to={`/execution/${selectedDatasetId}`}
                    className="px-5 py-2.5 rounded-xl bg-cyan-600 hover:bg-cyan-500 text-white font-bold text-xs flex items-center gap-2 shadow-lg shadow-cyan-950/50 shrink-0 transition-all"
                  >
                    <span>Proceed to Execution Board</span>
                    <ArrowRight className="w-4 h-4" />
                  </Link>
                ) : (
                  <button
                    disabled
                    className="px-4 py-2 rounded-lg bg-slate-900 border border-slate-800 text-slate-500 text-xs font-semibold cursor-not-allowed flex items-center gap-2 shrink-0"
                    title="Awaiting Human Gate 1 Approval"
                  >
                    <Lock className="w-3.5 h-3.5" />
                    <span>Execute Repairs (Gate 1 Locked)</span>
                  </button>
                )}
              </div>
            </div>
          )}
        </div>
      ) : (
        <div className="p-12 text-center text-xs text-slate-500 bg-slate-950 rounded-xl border border-slate-800">
          No quality report available. Select an ingested dataset above.
        </div>
      )}

      {/* Reject Plan Modal */}
      {showRejectModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 backdrop-blur-sm p-4">
          <div className="w-full max-w-md rounded-2xl bg-slate-950 border border-slate-800 p-6 space-y-4 shadow-2xl">
            <div className="flex items-center gap-2 text-rose-400 font-bold">
              <XCircle className="w-5 h-5" />
              <span>Reject AI Repair Plan</span>
            </div>

            <p className="text-xs text-slate-400 leading-relaxed">
              Rejecting this plan ensures <strong>zero mutations</strong> occur. Dataset version <code className="text-cyan-400">v0</code> remains preserved
              and fully intact. You may optionally supply feedback for a future replanning iteration.
            </p>

            <div className="space-y-1.5">
              <label className="text-xs text-slate-400 font-medium">Rejection Reason / Comments:</label>
              <textarea
                value={rejectionComments}
                onChange={(e) => setRejectionComments(e.target.value)}
                placeholder="Explain why this repair plan was rejected..."
                rows={3}
                className="w-full px-3 py-2 rounded-lg bg-slate-900 border border-slate-800 text-xs text-white focus:outline-none focus:border-rose-500"
              />
            </div>

            <div className="flex items-center justify-end gap-2 pt-2">
              <button
                onClick={() => setShowRejectModal(false)}
                className="px-3 py-1.5 rounded-lg bg-slate-900 text-slate-400 text-xs font-semibold hover:bg-slate-800"
              >
                Cancel
              </button>
              <button
                onClick={handleRejectPlan}
                disabled={submittingGate}
                className="px-4 py-1.5 rounded-lg bg-rose-600 hover:bg-rose-500 text-white text-xs font-bold flex items-center gap-1.5 transition-colors"
              >
                {submittingGate && <Loader2 className="w-3.5 h-3.5 animate-spin" />}
                <span>Confirm Rejection</span>
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
export default RepairPlanPage;
