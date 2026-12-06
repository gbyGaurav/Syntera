import React, { useState, useEffect } from 'react';
import { useParams, useNavigate, Link } from 'react-router-dom';
import {
  PlayCircle,
  Cpu,
  CheckCircle2,
  XCircle,
  ArrowRight,
  ShieldAlert,
  Database,
  Clock,
  Sliders,
  RefreshCw,
  Loader2,
  ShieldCheck,
} from 'lucide-react';
import { apiService } from '../services/api';
import {
  DatasetSummary,
  Gate1StatusResponse,
  RepairPlan,
  RepairPlanExecutionSummary,
  RepairExecutionResult,
  DatasetRepairExecutionsResponse,
  DatasetRepairVersionItem,
} from '../types/syntera';

export const ExecutionPage: React.FC = () => {
  const { datasetId: paramDatasetId } = useParams<{ datasetId?: string }>();
  const navigate = useNavigate();

  const [datasets, setDatasets] = useState<DatasetSummary[]>([]);
  const [selectedDatasetId, setSelectedDatasetId] = useState<string>(paramDatasetId || '');
  const [gateStatus, setGateStatus] = useState<Gate1StatusResponse | null>(null);
  const [plan, setPlan] = useState<RepairPlan | null>(null);
  const [executions, setExecutions] = useState<RepairPlanExecutionSummary[]>([]);
  const [repairVersions, setRepairVersions] = useState<DatasetRepairExecutionsResponse | null>(null);
  const [latestExecution, setLatestExecution] = useState<RepairPlanExecutionSummary | null>(null);
  const [loading, setLoading] = useState<boolean>(false);
  const [executing, setExecuting] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);

  // Load datasets on mount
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

  // Fetch gate status, plan, and execution history when dataset changes
  const fetchData = async () => {
    if (!selectedDatasetId) return;
    setLoading(true);
    setError(null);
    try {
      // 1. Gate 1 status
      try {
        const gate = await apiService.getGate1Status(selectedDatasetId);
        setGateStatus(gate);
      } catch {
        setGateStatus(null);
      }

      // 2. Repair Plan
      try {
        const p = await apiService.getRepairPlan(selectedDatasetId);
        setPlan(p);
      } catch {
        setPlan(null);
      }

      // 3. Execution History & Versions
      try {
        const versionData = await apiService.getRepairExecutions(selectedDatasetId);
        setRepairVersions(versionData);
      } catch {
        setRepairVersions(null);
      }
    } catch (err: any) {
      setError(err.response?.data?.detail || err.message || 'Failed to load execution data');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchData();
  }, [selectedDatasetId]);

  // Trigger repair execution
  const handleExecuteRepairs = async () => {
    if (!selectedDatasetId) return;
    setExecuting(true);
    setError(null);
    setSuccessMessage(null);

    try {
      const summary = await apiService.executeRepairPlan(selectedDatasetId);
      setLatestExecution(summary);
      setExecutions((prev) => (Array.isArray(prev) ? [summary, ...prev] : [summary]));
      setSuccessMessage(
        `Successfully executed ${summary.executed_operations} repair operations! Version ${summary.resulting_version} generated.`
      );
      try {
        const versionData = await apiService.getRepairExecutions(selectedDatasetId);
        setRepairVersions(versionData);
      } catch {
        // ignore
      }
    } catch (err: any) {
      const detail = err.response?.data?.detail || err.message || 'Repair execution failed';
      setError(detail);
    } finally {
      setExecuting(false);
    }
  };

  const isGateApproved =
    gateStatus?.status === 'APPROVED' ||
    gateStatus?.status === 'EDITED_AND_APPROVED' ||
    gateStatus?.status === 'MODIFIED';

  const isGateRejected = gateStatus?.status === 'REJECTED';

  // Agent descriptions for the agent board
  const agentDefs = [
    {
      name: 'DuplicateAgent',
      role: 'Exact & Near-duplicate Purging',
      desc: 'Removes duplicate records deterministically before downstream mutations.',
    },
    {
      name: 'MissingValueAgent',
      role: 'Statistical Imputation',
      desc: 'Applies median, mean, mode, constant filling, or row/column drop.',
    },
    {
      name: 'EncodingAgent',
      role: 'Categorical Tensor Encoding',
      desc: 'Transforms categoricals into binary, one-hot, or ordinal numerical tensors with collision safety.',
    },
    {
      name: 'OutlierAgent',
      role: 'Statistical Plausibility',
      desc: 'IQR clipping, percentile winsorization, robust scaling, and variance stabilization.',
    },
    {
      name: 'TransformationAgent',
      role: 'Structural Normalization',
      desc: 'Infinity remediation, text canonicalization, and strict dtype casting.',
    },
    {
      name: 'FeatureProcessingAgent',
      role: 'Dimensionality & Cleanliness',
      desc: 'Drops zero-variance constant features and strips column headers.',
    },
  ];

  return (
    <div className="space-y-6">
      {/* Top Header & Dataset Selector */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-slate-800 pb-4">
        <div>
          <div className="flex items-center gap-3">
            <div className="w-8 h-8 rounded-lg bg-cyan-950/60 border border-cyan-800/60 flex items-center justify-center text-cyan-400">
              <PlayCircle className="w-5 h-5" />
            </div>
            <div>
              <h2 className="text-xl font-bold text-white flex items-center gap-2">
                <span>Stage 5 — Specialized Agent Execution Board</span>
              </h2>
              <p className="text-xs text-slate-400 mt-0.5">
                Deterministic transformation execution, categorical encoding, immutable version snapshotting, and telemetry auditing.
              </p>
            </div>
          </div>
        </div>

        <div className="flex items-center gap-3">
          <label className="text-xs text-slate-400 font-medium">Dataset:</label>
          <select
            value={selectedDatasetId}
            onChange={(e) => {
              setSelectedDatasetId(e.target.value);
              navigate(`/execution/${e.target.value}`);
            }}
            className="px-3 py-1.5 rounded-lg bg-slate-900 border border-slate-800 text-xs text-white focus:outline-none focus:border-cyan-500"
          >
            {datasets.map((d) => (
              <option key={d.dataset_id} value={d.dataset_id}>
                {d.original_name} ({d.dataset_id.slice(0, 12)}...)
              </option>
            ))}
          </select>

          <button
            onClick={fetchData}
            disabled={loading}
            className="p-1.5 rounded-lg bg-slate-900 border border-slate-800 text-slate-400 hover:text-white"
            title="Refresh"
          >
            <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
          </button>
        </div>
      </div>

      {/* Notifications */}
      {error && (
        <div className="p-4 rounded-xl bg-rose-950/30 border border-rose-800 text-rose-300 text-xs flex items-center justify-between">
          <div className="flex items-center gap-2">
            <XCircle className="w-4 h-4 text-rose-400 shrink-0" />
            <span>{error}</span>
          </div>
          <button onClick={() => setError(null)} className="text-rose-400 hover:text-rose-200">
            Dismiss
          </button>
        </div>
      )}

      {successMessage && (
        <div className="p-4 rounded-xl bg-emerald-950/30 border border-emerald-800 text-emerald-300 text-xs flex items-center justify-between">
          <div className="flex items-center gap-2">
            <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0" />
            <span>{successMessage}</span>
          </div>
          <button onClick={() => setSuccessMessage(null)} className="text-emerald-400 hover:text-emerald-200">
            Dismiss
          </button>
        </div>
      )}

      {/* Gate 1 Governance Authorization Banner */}
      <div className="rounded-2xl border p-5 transition-all">
        {isGateApproved ? (
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
            <div className="space-y-1">
              <div className="flex items-center gap-2">
                <span className="px-2.5 py-0.5 rounded text-xs font-bold bg-emerald-950 text-emerald-300 border border-emerald-700 flex items-center gap-1.5">
                  <CheckCircle2 className="w-3.5 h-3.5" />
                  GATE 1 AUTHORIZATION CONFIRMED
                </span>
                <span className="text-xs text-slate-400">
                  Decision by: <strong className="text-slate-200">{gateStatus?.reviewer_id || 'Human Reviewer'}</strong>
                  {plan && (
                    <span className="ml-2 font-mono text-[11px] text-cyan-400">
                      • {plan.total_operations} operations authorized ({plan.plan_id})
                    </span>
                  )}
                </span>
              </div>
              <p className="text-xs text-slate-400">
                The repair plan is officially approved. You may execute the approved deterministic repair pipeline.
                This will generate immutable snapshot <code className="text-cyan-400">v1</code> without mutating <code className="text-slate-300">v0</code>.
              </p>
            </div>

            <button
              onClick={handleExecuteRepairs}
              disabled={executing}
              className="px-5 py-2.5 rounded-xl bg-cyan-600 hover:bg-cyan-500 disabled:bg-cyan-900/60 disabled:cursor-not-allowed text-white font-bold text-xs flex items-center gap-2 shadow-lg shadow-cyan-950/50 shrink-0 transition-all"
            >
              {executing ? (
                <>
                  <Loader2 className="w-4 h-4 animate-spin" />
                  <span>Executing Specialized Agents...</span>
                </>
              ) : (
                <>
                  <PlayCircle className="w-4 h-4" />
                  <span>Execute Approved Repairs</span>
                </>
              )}
            </button>
          </div>
        ) : isGateRejected ? (
          <div className="flex items-center gap-4 bg-rose-950/20 border-rose-800/60 rounded-xl p-2">
            <XCircle className="w-6 h-6 text-rose-400 shrink-0" />
            <div className="space-y-1">
              <div className="text-xs font-bold text-rose-300 uppercase">
                Human Gate 1 Rejected — Zero Mutation Safeguard Active
              </div>
              <p className="text-xs text-slate-400">
                The human reviewer rejected this repair plan ({gateStatus?.comments || 'No comments'}).
                Under SYNTERA governance rules, no repair agent may execute. Dataset version <code className="text-cyan-400">v0</code> remains permanently protected and unmodified.
              </p>
            </div>
          </div>
        ) : (
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 bg-amber-950/20 border-amber-800/60 rounded-xl p-2">
            <div className="flex items-center gap-3">
              <ShieldAlert className="w-6 h-6 text-amber-400 shrink-0" />
              <div>
                <div className="text-xs font-bold text-amber-300 uppercase">
                  Execution Blocked: Awaiting Human Gate 1 Approval
                </div>
                <p className="text-xs text-slate-400">
                  Repairs cannot execute until a human reviewer authorizes the proposed plan.
                </p>
              </div>
            </div>
            <Link
              to={`/repair-plan/${selectedDatasetId}`}
              className="px-4 py-2 rounded-lg bg-amber-600 hover:bg-amber-500 text-white font-bold text-xs flex items-center gap-1.5 shrink-0 transition-colors"
            >
              <span>Review & Approve Plan in Stage 4</span>
              <ArrowRight className="w-3.5 h-3.5" />
            </Link>
          </div>
        )}
      </div>

      {/* Latest Execution Summary (if available) */}
      {latestExecution && (
        <div className="rounded-2xl bg-slate-950 border border-cyan-800/50 p-6 space-y-6 shadow-xl">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-slate-800 pb-4">
            <div className="space-y-1">
              <div className="flex items-center gap-2">
                <span className="px-2.5 py-0.5 rounded text-xs font-bold bg-cyan-950 text-cyan-300 border border-cyan-700">
                  EXECUTION SUMMARY: {latestExecution.status}
                </span>
                <span className="text-xs text-slate-400">
                  Executed at {new Date(latestExecution.executed_at).toLocaleTimeString()} ({latestExecution.duration_ms} ms)
                </span>
              </div>
              <h3 className="text-sm font-bold text-white flex items-center gap-2">
                <Database className="w-4 h-4 text-cyan-400" />
                <span>Dataset Progression: {latestExecution.source_version} → {latestExecution.resulting_version || 'v1'}</span>
              </h3>
            </div>

            <div className="flex items-center gap-3">
              {executions.length > 1 && (
                <div className="flex items-center gap-1.5 text-xs text-slate-400">
                  <span className="text-[11px] text-slate-500">Run:</span>
                  <select
                    value={latestExecution.executed_at}
                    onChange={(e) => {
                      const found = executions.find((x) => x.executed_at === e.target.value);
                      if (found) setLatestExecution(found);
                    }}
                    className="px-2 py-1 rounded bg-slate-900 border border-slate-800 text-xs text-white focus:outline-none"
                  >
                    {executions.map((x, i) => (
                      <option key={x.executed_at || i} value={x.executed_at}>
                        Run #{executions.length - i} ({new Date(x.executed_at).toLocaleTimeString()})
                      </option>
                    ))}
                  </select>
                </div>
              )}

              {latestExecution.resulting_sha256 && (
                <div className="px-3 py-1.5 rounded-lg bg-slate-900 border border-slate-800 text-[11px] font-mono text-slate-300 flex items-center gap-2">
                  <span className="text-slate-500">{latestExecution.resulting_version || 'Candidate'} SHA-256:</span>
                  <span className="text-cyan-400 font-bold" title={latestExecution.resulting_sha256}>
                    {latestExecution.resulting_sha256.slice(0, 16)}...
                  </span>
                </div>
              )}
            </div>
          </div>

          {/* Metrics comparison grid */}
          <div className="grid grid-cols-2 sm:grid-cols-5 gap-3">
            <div className="p-3 rounded-xl bg-slate-900/60 border border-slate-800 space-y-1">
              <span className="text-[10px] text-slate-500 font-medium uppercase">Rows Delta</span>
              <div className="text-sm font-bold text-white flex items-center gap-1.5">
                <span>{latestExecution.rows_before}</span>
                <ArrowRight className="w-3 h-3 text-cyan-400" />
                <span className={latestExecution.rows_after !== latestExecution.rows_before ? 'text-amber-400' : 'text-emerald-400'}>
                  {latestExecution.rows_after}
                </span>
              </div>
            </div>

            <div className="p-3 rounded-xl bg-slate-900/60 border border-slate-800 space-y-1">
              <span className="text-[10px] text-slate-500 font-medium uppercase">Columns Delta</span>
              <div className="text-sm font-bold text-white flex items-center gap-1.5">
                <span>{latestExecution.columns_before}</span>
                <ArrowRight className="w-3 h-3 text-cyan-400" />
                <span className={latestExecution.columns_after !== latestExecution.columns_before ? 'text-cyan-300' : 'text-slate-300'}>
                  {latestExecution.columns_after}
                </span>
              </div>
            </div>

            <div className="p-3 rounded-xl bg-slate-900/60 border border-slate-800 space-y-1">
              <span className="text-[10px] text-slate-500 font-medium uppercase">Operations Executed</span>
              <div className="text-sm font-bold text-emerald-400">
                {latestExecution.executed_operations} / {latestExecution.total_operations}
              </div>
            </div>

            <div className="p-3 rounded-xl bg-slate-900/60 border border-slate-800 space-y-1">
              <span className="text-[10px] text-slate-500 font-medium uppercase">Guarded / Blocked</span>
              <div className="text-sm font-bold text-amber-400">
                {latestExecution.blocked_operations}
              </div>
            </div>

            <div className="p-3 rounded-xl bg-slate-900/60 border border-slate-800 space-y-1">
              <span className="text-[10px] text-slate-500 font-medium uppercase">Execution Latency</span>
              <div className="text-sm font-bold text-cyan-300 flex items-center gap-1">
                <Clock className="w-3.5 h-3.5 text-cyan-400" />
                <span>{latestExecution.duration_ms} ms</span>
              </div>
            </div>
          </div>

          {/* Operation results accordion/list */}
          <div className="space-y-3">
            <h4 className="text-xs font-bold text-slate-300 uppercase tracking-wider flex items-center gap-2">
              <Cpu className="w-3.5 h-3.5 text-cyan-400" />
              <span>Granular Agent Operation Traces ({latestExecution.operation_results.length})</span>
            </h4>

            <div className="space-y-2">
              {latestExecution.operation_results.map((res: RepairExecutionResult, idx: number) => {
                const isSuccess = res.status === 'SUCCESS';
                const isBlocked = res.status === 'BLOCKED';
                const isFailed = res.status === 'FAILED';

                return (
                  <div
                    key={res.operation_id || idx}
                    className="p-3.5 rounded-xl bg-slate-900/40 border border-slate-800/80 space-y-2"
                  >
                    <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                      <div className="flex items-center gap-2">
                        <span className="font-mono text-xs font-bold text-cyan-300">{res.agent_name}</span>
                        <span className="text-xs text-slate-500">•</span>
                        <span className="text-xs font-semibold text-slate-200">{res.operation_type}</span>
                        {isSuccess && (
                          <span className="px-1.5 py-0.5 rounded text-[10px] font-bold bg-emerald-950 text-emerald-400 border border-emerald-800">
                            SUCCESS
                          </span>
                        )}
                        {isBlocked && (
                          <span className="px-1.5 py-0.5 rounded text-[10px] font-bold bg-amber-950 text-amber-400 border border-amber-800">
                            BLOCKED ({res.error_code || 'SAFETY_GUARD'})
                          </span>
                        )}
                        {isFailed && (
                          <span className="px-1.5 py-0.5 rounded text-[10px] font-bold bg-rose-950 text-rose-400 border border-rose-800">
                            FAILED
                          </span>
                        )}
                      </div>

                      <div className="flex items-center gap-3 text-xs text-slate-400">
                        {res.execution_time_ms !== undefined && (
                          <span className="font-mono text-[11px] text-slate-500">{res.execution_time_ms} ms</span>
                        )}
                        <span>
                          Targets: <strong className="text-slate-300">{res.affected_columns.join(', ') || 'N/A'}</strong>
                        </span>
                      </div>
                    </div>

                    <p className="text-xs text-slate-400">{res.changes_summary}</p>

                    {/* Encoding Metadata Details (if present) */}
                    {res.encoding_metadata && (
                      <div className="p-2.5 rounded-lg bg-slate-950 border border-slate-800/60 text-xs space-y-1.5 mt-2">
                        <div className="flex items-center justify-between text-[11px]">
                          <span className="font-semibold text-cyan-400">
                            Encoding: {res.encoding_metadata.encoding_type} (Cardinality: {res.encoding_metadata.cardinality || 'N/A'})
                          </span>
                          {res.encoding_metadata.dropped_column && (
                            <span className="text-slate-500">
                              Dropped original: <code className="text-rose-400">{res.encoding_metadata.dropped_column}</code>
                            </span>
                          )}
                        </div>

                        {res.encoding_metadata.mapping && (
                          <div className="flex items-center gap-2 flex-wrap">
                            <span className="text-[10px] text-slate-500 uppercase font-medium">Mapped Values:</span>
                            {Object.entries(res.encoding_metadata.mapping).map(([k, v]) => (
                              <span key={k} className="px-1.5 py-0.5 rounded bg-slate-900 border border-slate-800 text-[10px] font-mono text-cyan-300">
                                {k} → {String(v)}
                              </span>
                            ))}
                          </div>
                        )}

                        {res.encoding_metadata.generated_columns && res.encoding_metadata.generated_columns.length > 0 && (
                          <div className="flex items-center gap-2 flex-wrap">
                            <span className="text-[10px] text-slate-500 uppercase font-medium">Generated Tensors:</span>
                            {res.encoding_metadata.generated_columns.map((c) => (
                              <span key={c} className="px-1.5 py-0.5 rounded bg-emerald-950/40 border border-emerald-800/60 text-[10px] font-mono text-emerald-300">
                                {c}
                              </span>
                            ))}
                          </div>
                        )}
                      </div>
                    )}

                    {/* Blocked or Error Explanation */}
                    {res.error && (
                      <div className="p-2 rounded bg-amber-950/20 border border-amber-900/50 text-[11px] text-amber-300">
                        <strong>Reason:</strong> {res.error}
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          </div>
        </div>
      )}

      {/* Immutable Version Snapshots */}
      {repairVersions && repairVersions.versions && repairVersions.versions.length > 0 && (
        <div className="p-4 rounded-2xl bg-slate-950 border border-slate-800 space-y-3">
          <div className="flex items-center justify-between">
            <h4 className="text-xs font-bold text-slate-300 uppercase tracking-wider flex items-center gap-2">
              <Database className="w-3.5 h-3.5 text-cyan-400" />
              <span>Immutable Version Snapshots ({repairVersions.versions.length})</span>
            </h4>
            <span className="text-[11px] text-slate-500">Current: <code className="text-cyan-400 font-bold">{repairVersions.current_version}</code></span>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 gap-3">
            {repairVersions.versions.map((ver: DatasetRepairVersionItem) => (
              <div key={ver.version_id} className="p-3 rounded-xl bg-slate-900/60 border border-slate-800 space-y-1">
                <div className="flex items-center justify-between">
                  <span className="px-2 py-0.5 rounded text-xs font-mono font-bold bg-cyan-950 text-cyan-300 border border-cyan-800">
                    {ver.version_tag}
                  </span>
                  <span className="text-[11px] text-slate-400">{ver.row_count} rows × {ver.column_count} cols</span>
                </div>
                <div className="text-[10px] font-mono text-slate-400 truncate" title={ver.sha256_hash}>
                  SHA: {ver.sha256_hash ? ver.sha256_hash.slice(0, 16) + '...' : 'N/A'}
                </div>
                <div className="text-[10px] text-slate-500">
                  {new Date(ver.created_at).toLocaleString()}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* 6 Specialized Repair Agents Overview */}
      <div className="space-y-3">
        <div className="flex items-center justify-between">
          <h3 className="text-xs font-bold text-white uppercase tracking-wider flex items-center gap-2">
            <Sliders className="w-3.5 h-3.5 text-cyan-400" />
            <span>Specialized Deterministic Repair Agents</span>
          </h3>
          <span className="text-[11px] text-slate-500">Adheres strictly to approved RepairPlan</span>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 gap-4">
          {agentDefs.map((agent) => {
            const hasExecuted = latestExecution?.operation_results.some(
              (r) => r.agent_name === agent.name
            );

            return (
              <div
                key={agent.name}
                className="p-4 rounded-xl bg-slate-950 border border-slate-800 space-y-2 hover:border-slate-700 transition-colors"
              >
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-xs text-white">{agent.name}</span>
                  <span
                    className={`text-[10px] font-mono px-2 py-0.5 rounded font-bold ${
                      hasExecuted
                        ? 'bg-emerald-950 text-emerald-400 border border-emerald-800'
                        : 'bg-slate-900 text-slate-400 border border-slate-800'
                    }`}
                  >
                    {hasExecuted ? 'EXECUTED' : 'STANDBY'}
                  </span>
                </div>
                <div className="text-[11px] font-medium text-cyan-300">{agent.role}</div>
                <p className="text-[11px] text-slate-400 leading-relaxed">{agent.desc}</p>
              </div>
            );
          })}
        </div>
      </div>

      {/* Next Stage Boundary Notice */}
      <div className="p-5 rounded-2xl bg-slate-950 border border-slate-800 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div className="space-y-1">
          <div className="flex items-center gap-2 text-white font-bold text-sm">
            <ShieldCheck className="w-4 h-4 text-emerald-400" />
            <span>Phase 4 Execution Ready → Next Stage: Empirical Validation & Adversarial Critic</span>
          </div>
          <p className="text-xs text-slate-400 max-w-2xl">
            Deterministic operations produce immutable version <code className="text-cyan-400">v1</code>.
            In Phase 5, the ValidationAgent and Adversarial Critic will empirically evaluate pre- and post-repair quality metrics.
          </p>
        </div>

        <Link
          to={`/validation/${selectedDatasetId}`}
          className="px-5 py-2.5 rounded-xl bg-cyan-600 hover:bg-cyan-500 text-white text-xs font-bold flex items-center gap-2 shrink-0 shadow-lg shadow-cyan-950/50 transition-all"
        >
          <ArrowRight className="w-4 h-4" />
          <span>Proceed to Stage 6 Validation</span>
        </Link>
      </div>
    </div>
  );
};

export default ExecutionPage;
