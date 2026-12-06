import React, { useState, useEffect } from 'react';
import { useParams, useNavigate, Link } from 'react-router-dom';
import {
  UserCheck,
  CheckCircle2,
  Sliders,
  XCircle,
  Loader2,
  Wrench,
  Clock,
  ArrowRight,
} from 'lucide-react';
import { apiService } from '../services/api';
import {
  DatasetSummary,
  Gate1StatusResponse,
  RepairPlan,
} from '../types/syntera';

export const Gate1Page: React.FC = () => {
  const { datasetId: paramDatasetId } = useParams<{ datasetId?: string }>();
  const navigate = useNavigate();

  const [datasets, setDatasets] = useState<DatasetSummary[]>([]);
  const [selectedDatasetId, setSelectedDatasetId] = useState<string>(paramDatasetId || '');
  const [gateStatus, setGateStatus] = useState<Gate1StatusResponse | null>(null);
  const [plan, setPlan] = useState<RepairPlan | null>(null);
  const [loading, setLoading] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);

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

  useEffect(() => {
    if (paramDatasetId && paramDatasetId !== selectedDatasetId) {
      setSelectedDatasetId(paramDatasetId);
    }
  }, [paramDatasetId]);

  useEffect(() => {
    if (!selectedDatasetId) return;

    const fetchGateData = async () => {
      setLoading(true);
      setError(null);
      try {
        const statusData = await apiService.getGate1Status(selectedDatasetId);
        setGateStatus(statusData);

        try {
          const planData = await apiService.getRepairPlan(selectedDatasetId);
          setPlan(planData);
        } catch {
          setPlan(null);
        }
      } catch (err: any) {
        const msg = err.response?.data?.detail || err.message || 'Failed to load Gate 1 status.';
        setError(msg);
      } finally {
        setLoading(false);
      }
    };

    fetchGateData();
  }, [selectedDatasetId]);

  return (
    <div className="space-y-6">
      {/* Header & Dataset Selector */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-slate-800 pb-4">
        <div>
          <div className="flex items-center gap-3">
            <h2 className="text-xl font-bold text-white flex items-center gap-2">
              <UserCheck className="w-5 h-5 text-amber-400" />
              <span>Human Gate #1 — Repair Plan Verification</span>
            </h2>
            <span className="text-[10px] font-bold px-2 py-0.5 rounded bg-amber-500/20 text-amber-300 border border-amber-500/30">
              MANDATORY AUDIT
            </span>
          </div>
          <p className="text-xs text-slate-400 mt-0.5">
            Audit trail of human operator authorizations, strategy modifications, and rejection logs before Phase 4 execution.
          </p>
        </div>

        <div className="flex items-center gap-3">
          <label className="text-xs text-slate-400 font-medium">Dataset:</label>
          <select
            value={selectedDatasetId}
            onChange={(e) => {
              setSelectedDatasetId(e.target.value);
              navigate(`/gate1/${e.target.value}`);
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

      {error && (
        <div className="p-4 rounded-xl bg-red-950/40 border border-red-800 text-xs text-red-200 flex items-center gap-3">
          <XCircle className="w-4 h-4 text-red-400 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {loading ? (
        <div className="p-16 text-center text-xs text-slate-400 flex flex-col items-center justify-center gap-3">
          <Loader2 className="w-8 h-8 animate-spin text-amber-400" />
          <span>Loading Human Gate 1 audit logs...</span>
        </div>
      ) : (
        <div className="space-y-6">
          {/* Gate 1 Status Card */}
          <div className="p-6 rounded-2xl bg-slate-950 border border-slate-800 space-y-4">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
              <div className="space-y-1">
                <div className="flex items-center gap-2">
                  <span className="text-xs text-slate-500 font-bold uppercase">Current Authorization Status</span>
                  {gateStatus?.status === 'APPROVED' ? (
                    <span className="px-2.5 py-0.5 rounded text-xs font-bold bg-emerald-950 text-emerald-400 border border-emerald-800 flex items-center gap-1">
                      <CheckCircle2 className="w-3.5 h-3.5" />
                      APPROVED
                    </span>
                  ) : gateStatus?.status === 'MODIFIED' || gateStatus?.status === 'EDITED_AND_APPROVED' ? (
                    <span className="px-2.5 py-0.5 rounded text-xs font-bold bg-cyan-950 text-cyan-400 border border-cyan-800 flex items-center gap-1">
                      <Sliders className="w-3.5 h-3.5" />
                      EDITED & APPROVED
                    </span>
                  ) : gateStatus?.status === 'REJECTED' ? (
                    <span className="px-2.5 py-0.5 rounded text-xs font-bold bg-rose-950 text-rose-400 border border-rose-800 flex items-center gap-1">
                      <XCircle className="w-3.5 h-3.5" />
                      REJECTED
                    </span>
                  ) : (
                    <span className="px-2.5 py-0.5 rounded text-xs font-bold bg-amber-950 text-amber-400 border border-amber-800 flex items-center gap-1 animate-pulse">
                      <Clock className="w-3.5 h-3.5" />
                      PENDING HUMAN REVIEW
                    </span>
                  )}
                </div>
                <p className="text-xs text-slate-400">
                  {gateStatus?.has_decision
                    ? `Decided by ${gateStatus.reviewer_id} at ${new Date(gateStatus.decided_at || '').toLocaleString()}`
                    : 'Awaiting human operator review in the Repair Planning console.'}
                </p>
              </div>

              <Link
                to={`/repair-plan/${selectedDatasetId}`}
                className="px-4 py-2 rounded-lg bg-cyan-600 hover:bg-cyan-500 text-slate-950 text-xs font-bold flex items-center gap-2 transition-colors shrink-0 shadow-lg shadow-cyan-950/40"
              >
                <Wrench className="w-3.5 h-3.5" />
                <span>Open Repair Plan Review</span>
                <ArrowRight className="w-3.5 h-3.5" />
              </Link>
            </div>

            {gateStatus?.comments && (
              <div className="p-3 rounded-lg bg-slate-900 border border-slate-800 text-xs text-slate-300">
                <span className="text-slate-500 font-bold block mb-0.5">Operator Feedback / Comments:</span>
                "{gateStatus.comments}"
              </div>
            )}
          </div>

          {/* Three Decision Pillars */}
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <div className="p-5 rounded-xl bg-slate-950 border border-emerald-900/30 space-y-2">
              <CheckCircle2 className="w-5 h-5 text-emerald-400" />
              <div className="text-xs font-bold text-white uppercase">Approve Plan</div>
              <p className="text-xs text-slate-400 leading-relaxed">
                Authorizes the proposed operations. Dispatches MissingValueAgent, DuplicateAgent, OutlierAgent, and EncodingAgent for execution in Phase 4.
              </p>
            </div>

            <div className="p-5 rounded-xl bg-slate-950 border border-cyan-900/30 space-y-2">
              <Sliders className="w-5 h-5 text-cyan-400" />
              <div className="text-xs font-bold text-white uppercase">Modify Plan</div>
              <p className="text-xs text-slate-400 leading-relaxed">
                Enables granular overrides. Toggle individual operations, choose alternative imputation or encoding methods, and customize hyperparameters.
              </p>
            </div>

            <div className="p-5 rounded-xl bg-slate-950 border border-rose-900/30 space-y-2">
              <XCircle className="w-5 h-5 text-rose-400" />
              <div className="text-xs font-bold text-white uppercase">Reject Plan</div>
              <p className="text-xs text-slate-400 leading-relaxed">
                Safely halts automated repairs. Guaranteed zero modifications: snapshot v0 remains strictly immutable and protected.
              </p>
            </div>
          </div>

          {/* Active Plan Reference */}
          {plan && (
            <div className="p-5 rounded-xl bg-slate-950 border border-slate-800 space-y-3">
              <div className="flex items-center justify-between">
                <h3 className="text-xs font-bold text-white uppercase tracking-wider">Plan Summary</h3>
                <span className="text-xs font-mono text-cyan-400">{plan.plan_id}</span>
              </div>
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
                <div className="p-2.5 rounded bg-slate-900/60 border border-slate-800">
                  <span className="text-slate-500 block text-[10px]">Operations</span>
                  <strong className="text-white">{plan.total_operations}</strong>
                </div>
                <div className="p-2.5 rounded bg-slate-900/60 border border-slate-800">
                  <span className="text-slate-500 block text-[10px]">High Risk Count</span>
                  <strong className="text-orange-400">{plan.high_risk_count}</strong>
                </div>
                <div className="p-2.5 rounded bg-slate-900/60 border border-slate-800">
                  <span className="text-slate-500 block text-[10px]">Overall Risk</span>
                  <strong className="text-amber-400">{plan.overall_risk}</strong>
                </div>
                <div className="p-2.5 rounded bg-slate-900/60 border border-slate-800">
                  <span className="text-slate-500 block text-[10px]">Estimated Runtime</span>
                  <strong className="text-cyan-300">{plan.estimated_runtime_seconds}s</strong>
                </div>
              </div>
            </div>
          )}

          {/* Phase 4 Transition Notice */}
          <div className="p-4 rounded-xl bg-slate-950 border border-slate-800 text-xs text-slate-400 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
            <div className="flex items-center gap-2">
              <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0" />
              <span>Gate 1 Governance: Decisions strictly gate downstream execution. Phase 4 Specialized Agents are ready to execute approved plans.</span>
            </div>
            <div className="flex items-center gap-3 shrink-0">
              <Link
                to={`/repair-plan/${selectedDatasetId}`}
                className="text-slate-400 hover:text-white font-medium text-xs"
              >
                Plan Console
              </Link>
              <Link
                to={`/execution/${selectedDatasetId}`}
                className="px-3 py-1.5 rounded-lg bg-cyan-600 hover:bg-cyan-500 text-white font-bold text-xs flex items-center gap-1.5 transition-colors"
              >
                <span>Execution Board</span>
                <ArrowRight className="w-3.5 h-3.5" />
              </Link>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
export default Gate1Page;
