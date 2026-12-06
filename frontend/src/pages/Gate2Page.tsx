import React, { useState, useEffect } from 'react';
import { useParams, useNavigate, Link } from 'react-router-dom';
import {
  Award,
  CheckCircle2,
  XCircle,
  RotateCcw,
  ShieldCheck,
  Loader2,
  FileCheck2,
  Lock,
  Copy,
  Check,
  Cpu,
  Scale,
  BarChart3,
  AlertTriangle,
  ArrowRight,
} from 'lucide-react';
import { apiService } from '../services/api';
import { formatApiError } from '../utils/workflow';
import {
  DatasetSummary,
  Gate2StatusResponse,
  FinalDatasetResponse,
  ReadinessReport,
  ValidationReport,
  CriticReport,
  HumanGate2Status,
} from '../types/syntera';

export const Gate2Page: React.FC = () => {
  const { datasetId } = useParams<{ datasetId: string }>();
  const navigate = useNavigate();

  const [datasets, setDatasets] = useState<DatasetSummary[]>([]);
  const [selectedDatasetId, setSelectedDatasetId] = useState<string>(datasetId || '');
  const [gateStatus, setGateStatus] = useState<Gate2StatusResponse | null>(null);
  const [finalDataset, setFinalDataset] = useState<FinalDatasetResponse | null>(null);
  const [readiness, setReadiness] = useState<ReadinessReport | null>(null);
  const [critic, setCritic] = useState<CriticReport | null>(null);
  const [validation, setValidation] = useState<ValidationReport | null>(null);

  const [loading, setLoading] = useState<boolean>(false);
  const [submitting, setSubmitting] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);
  const [copiedSha, setCopiedSha] = useState<boolean>(false);

  // Form State
  const [decision, setDecision] = useState<HumanGate2Status>('APPROVED');
  const [reviewerId, setReviewerId] = useState<string>('Lead ML Engineer');
  const [reason, setReason] = useState<string>('');
  const [comments, setComments] = useState<string>('');
  const [acknowledgedRisks, setAcknowledgedRisks] = useState<string[]>([]);

  // Fetch datasets list on mount
  useEffect(() => {
    const fetchDatasets = async () => {
      try {
        const data = await apiService.listDatasets();
        setDatasets(data);
        if (!selectedDatasetId && data.length > 0) {
          setSelectedDatasetId(data[0].dataset_id);
          navigate(`/gate2/${data[0].dataset_id}`, { replace: true });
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

  // Load gate status & telemetry for selected dataset
  useEffect(() => {
    if (!selectedDatasetId) return;

    const loadData = async () => {
      setLoading(true);
      setError(null);
      try {
        const [gs, rr, cr, vr] = await Promise.allSettled([
          apiService.getGate2Status(selectedDatasetId),
          apiService.getReadinessReport(selectedDatasetId),
          apiService.getCriticReport(selectedDatasetId),
          apiService.getValidationReport(selectedDatasetId),
        ]);

        if (gs.status === 'fulfilled') {
          setGateStatus(gs.value);
          if (gs.value.is_finalized) {
            try {
              const fd = await apiService.getFinalDataset(selectedDatasetId);
              setFinalDataset(fd);
            } catch {
              // Ignore
            }
          }
        } else {
          setGateStatus(null);
        }

        if (rr.status === 'fulfilled') setReadiness(rr.value);
        else setReadiness(null);

        if (cr.status === 'fulfilled') setCritic(cr.value);
        else setCritic(null);

        if (vr.status === 'fulfilled') setValidation(vr.value);
        else setValidation(null);
      } catch (err: any) {
        setError(err?.message || 'Failed to load Gate 2 state');
      } finally {
        setLoading(false);
      }
    };

    loadData();
  }, [selectedDatasetId]);

  const handleSubmitDecision = async () => {
    if (!selectedDatasetId) return;

    // Reason is mandatory for REJECT and REQUEST_CHANGES
    if ((decision === 'REJECTED' || decision === 'REJECT' || decision === 'REQUEST_CHANGES') && !reason.trim()) {
      setError(`A specific reason is mandatory when choosing ${decision.replace('_', ' ')}.`);
      return;
    }

    setSubmitting(true);
    setError(null);

    try {
      const res = await apiService.submitGate2Decision(selectedDatasetId, {
        decision,
        reviewer_id: reviewerId.trim() || 'Lead ML Engineer',
        reason: reason.trim() || undefined,
        comments: comments.trim() || undefined,
        acknowledged_risks: acknowledgedRisks,
      });

      setGateStatus(res);

      if (res.is_finalized) {
        const fd = await apiService.getFinalDataset(selectedDatasetId);
        setFinalDataset(fd);
      }
    } catch (err: any) {
      setError(formatApiError(err, 'Failed to submit Human Gate 2 decision'));
    } finally {
      setSubmitting(false);
    }
  };

  const handleCopySha = (sha: string) => {
    navigator.clipboard.writeText(sha);
    setCopiedSha(true);
    setTimeout(() => setCopiedSha(false), 2000);
  };

  const toggleRiskAcknowledgment = (risk: string) => {
    setAcknowledgedRisks((prev) =>
      prev.includes(risk) ? prev.filter((r) => r !== risk) : [...prev, risk]
    );
  };

  const isFinalized = gateStatus?.is_finalized || Boolean(finalDataset);

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-slate-800 pb-4">
        <div>
          <div className="flex items-center gap-2">
            <span className="px-2 py-0.5 rounded text-[10px] font-mono uppercase bg-emerald-950 text-emerald-400 border border-emerald-800 font-bold">
              Stage 9 • Phase 6
            </span>
            <span className="text-[10px] font-bold px-2 py-0.5 rounded bg-emerald-500/20 text-emerald-300 border border-emerald-500/30">
              FINAL GOVERNANCE GATE
            </span>
          </div>
          <h2 className="text-xl font-bold text-white mt-1">
            Human Gate #2 — Final Dataset Verification & Commitment
          </h2>
          <p className="text-xs text-slate-400">
            Sovereign human governance checkpoint. The system will NEVER commit <code className="text-cyan-400 font-mono">vFinal</code> without explicit Human Gate 2 approval.
          </p>
        </div>

        {/* Dataset selector */}
        <div className="flex items-center gap-3">
          <label className="text-xs text-slate-400 shrink-0 font-medium">Dataset:</label>
          <select
            value={selectedDatasetId}
            onChange={(e) => {
              setSelectedDatasetId(e.target.value);
              navigate(`/gate2/${e.target.value}`);
            }}
            className="bg-slate-950 border border-slate-800 rounded-lg px-3 py-1.5 text-xs text-white focus:outline-none focus:border-cyan-500 max-w-[200px] truncate"
          >
            {datasets.map((d) => (
              <option key={d.dataset_id} value={d.dataset_id}>
                {d.filename || d.original_name || d.dataset_id.slice(0, 8)}
              </option>
            ))}
          </select>
        </div>
      </div>

      {error && (
        <div className="p-4 rounded-xl bg-rose-950/50 border border-rose-800/80 text-rose-300 text-xs flex items-start gap-2.5">
          <AlertTriangle className="w-4 h-4 text-rose-400 shrink-0 mt-0.5" />
          <div>
            <p className="font-semibold">Action Required</p>
            <p className="text-rose-400/90 mt-0.5">{error}</p>
          </div>
        </div>
      )}

      {loading ? (
        <div className="p-12 text-center text-slate-400 flex flex-col items-center justify-center space-y-3">
          <Loader2 className="w-8 h-8 animate-spin text-emerald-400" />
          <p className="text-xs">Loading Gate 2 verification state...</p>
        </div>
      ) : (
        <div className="space-y-6">
          {/* Complete Pipeline Trace Overview */}
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            {/* 1. Quality Before vs After */}
            <div className="p-4 rounded-2xl bg-slate-950 border border-slate-800 space-y-2">
              <div className="flex items-center justify-between text-xs text-slate-400 font-medium">
                <span>Differential Quality</span>
                <BarChart3 className="w-4 h-4 text-cyan-400" />
              </div>
              <div className="flex items-baseline gap-2">
                <span className="text-2xl font-bold text-white">
                  {validation?.score_delta !== undefined
                    ? `${validation.score_delta > 0 ? '+' : ''}${validation.score_delta.toFixed(1)}`
                    : '—'}
                </span>
                <span className="text-[11px] text-slate-500">score delta</span>
              </div>
              <div className="text-[11px] text-slate-400 flex items-center justify-between pt-1">
                <span>v0: {validation?.pre_repair_score?.toFixed(1) || '—'}</span>
                <span>→</span>
                <span className="text-emerald-400 font-semibold">
                  v1: {validation?.post_repair_score?.toFixed(1) || '—'}
                </span>
              </div>
            </div>

            {/* 2. Adversarial Critic Verdict */}
            <div className="p-4 rounded-2xl bg-slate-950 border border-slate-800 space-y-2">
              <div className="flex items-center justify-between text-xs text-slate-400 font-medium">
                <span>Critic Audit</span>
                <Scale className="w-4 h-4 text-rose-400" />
              </div>
              <div>
                <span
                  className={`inline-block px-2.5 py-0.5 rounded text-xs font-bold font-mono border ${
                    critic?.verdict === 'PASS'
                      ? 'bg-emerald-950/80 text-emerald-300 border-emerald-800'
                      : critic?.verdict === 'WARNING'
                      ? 'bg-amber-950/80 text-amber-300 border-amber-800'
                      : 'bg-rose-950/80 text-rose-300 border-rose-800'
                  }`}
                >
                  {critic?.verdict || 'PENDING'}
                </span>
              </div>
              <p className="text-[11px] text-slate-400">
                {critic?.findings?.length || 0} defects scrutinized
              </p>
            </div>

            {/* 3. ML Readiness Score */}
            <div className="p-4 rounded-2xl bg-slate-950 border border-slate-800 space-y-2">
              <div className="flex items-center justify-between text-xs text-slate-400 font-medium">
                <span>ML/DL Readiness</span>
                <Cpu className="w-4 h-4 text-cyan-400" />
              </div>
              <div className="flex items-baseline gap-2">
                <span className="text-2xl font-bold text-white">
                  {readiness?.readiness_score !== undefined ? readiness.readiness_score : '—'}
                </span>
                <span className="text-xs text-slate-500 font-mono">/ 100</span>
              </div>
              <div className="text-[11px]">
                <span
                  className={`font-semibold ${
                    readiness?.overall_status === 'READY'
                      ? 'text-emerald-400'
                      : readiness?.overall_status === 'READY_WITH_WARNINGS'
                      ? 'text-amber-400'
                      : 'text-rose-400'
                  }`}
                >
                  {readiness?.overall_status || 'NOT ASSESSED'}
                </span>
              </div>
            </div>

            {/* 4. Gate 2 Current State */}
            <div className="p-4 rounded-2xl bg-slate-950 border border-slate-800 space-y-2">
              <div className="flex items-center justify-between text-xs text-slate-400 font-medium">
                <span>Gate 2 State</span>
                <Award className="w-4 h-4 text-emerald-400" />
              </div>
              <div>
                <span
                  className={`inline-block px-2.5 py-0.5 rounded text-xs font-bold font-mono border ${
                    isFinalized
                      ? 'bg-emerald-950/90 text-emerald-300 border-emerald-800'
                      : gateStatus?.gate_status === 'REJECTED' || gateStatus?.gate_status === 'REJECT'
                      ? 'bg-rose-950/90 text-rose-300 border-rose-800'
                      : gateStatus?.gate_status === 'REQUEST_CHANGES'
                      ? 'bg-amber-950/90 text-amber-300 border-amber-800'
                      : 'bg-indigo-950/90 text-indigo-300 border-indigo-800'
                  }`}
                >
                  {isFinalized ? 'FINALIZED (APPROVED)' : gateStatus?.gate_status || 'PENDING'}
                </span>
              </div>
              <p className="text-[11px] text-slate-400">
                {isFinalized ? 'vFinal committed & locked' : 'Awaiting human sign-off'}
              </p>
            </div>
          </div>

          {/* If Finalized: Display the Finalized Artifact Card */}
          {isFinalized && (finalDataset || gateStatus?.final_version_sha256) && (
            <div className="p-6 rounded-2xl bg-gradient-to-br from-emerald-950/40 via-slate-950 to-slate-950 border border-emerald-800/80 space-y-5">
              <div className="flex items-center justify-between border-b border-emerald-900/50 pb-4">
                <div className="flex items-center gap-3">
                  <div className="w-10 h-10 rounded-xl bg-emerald-900/60 border border-emerald-700/80 flex items-center justify-center text-emerald-400">
                    <FileCheck2 className="w-5 h-5" />
                  </div>
                  <div>
                    <div className="flex items-center gap-2">
                      <h3 className="text-base font-bold text-white">Immutable Dataset Finalized</h3>
                      <span className="px-2 py-0.5 rounded text-[10px] font-mono font-bold bg-emerald-500/20 text-emerald-300 border border-emerald-500/40">
                        {finalDataset?.version_tag || 'vFinal'}
                      </span>
                    </div>
                    <p className="text-xs text-slate-400 mt-0.5">
                      Cryptographically locked and certified ready for production ML/DL pipelines.
                    </p>
                  </div>
                </div>

                <div className="flex items-center gap-2">
                  <Lock className="w-4 h-4 text-emerald-400" />
                  <span className="text-xs font-mono font-bold text-emerald-400 uppercase">
                    IMMUTABLE
                  </span>
                </div>
              </div>

              {/* Parquet & SHA-256 Details */}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs">
                <div className="p-3.5 rounded-xl bg-slate-900/80 border border-slate-800 space-y-2">
                  <span className="text-slate-400 font-semibold block">SHA-256 Cryptographic Fingerprint</span>
                  <div className="flex items-center justify-between gap-2 p-2 rounded bg-slate-950 border border-slate-800 font-mono text-[11px] text-cyan-300 break-all">
                    <span>
                      {finalDataset?.sha256_hash || gateStatus?.final_version_sha256}
                    </span>
                    <button
                      onClick={() =>
                        handleCopySha(
                          finalDataset?.sha256_hash || gateStatus?.final_version_sha256 || ''
                        )
                      }
                      className="p-1 rounded hover:bg-slate-800 text-slate-400 hover:text-white shrink-0"
                      title="Copy SHA-256"
                    >
                      {copiedSha ? <Check className="w-3.5 h-3.5 text-emerald-400" /> : <Copy className="w-3.5 h-3.5" />}
                    </button>
                  </div>
                </div>

                <div className="p-3.5 rounded-xl bg-slate-900/80 border border-slate-800 space-y-2">
                  <span className="text-slate-400 font-semibold block">Storage Artifact</span>
                  <div className="p-2 rounded bg-slate-950 border border-slate-800 font-mono text-[11px] text-slate-300 truncate">
                    {finalDataset?.parquet_path || gateStatus?.final_parquet_path || 'vFinal.parquet'}
                  </div>
                </div>
              </div>

              {/* Provenance Metadata */}
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs pt-1">
                <div>
                  <span className="text-slate-500 block text-[11px]">Parent Candidate</span>
                  <span className="font-mono text-slate-300">
                    {finalDataset?.parent_version_id || gateStatus?.version || 'v1'}
                  </span>
                </div>
                <div>
                  <span className="text-slate-500 block text-[11px]">Certified Dimensions</span>
                  <span className="font-semibold text-white">
                    {finalDataset?.row_count?.toLocaleString() || '—'} rows ×{' '}
                    {finalDataset?.column_count || '—'} cols
                  </span>
                </div>
                <div>
                  <span className="text-slate-500 block text-[11px]">Approved By</span>
                  <span className="font-medium text-emerald-400">
                    {finalDataset?.approved_by || gateStatus?.reviewer_id || 'Lead ML Engineer'}
                  </span>
                </div>
                <div>
                  <span className="text-slate-500 block text-[11px]">Finalized Timestamp</span>
                  <span className="font-mono text-slate-400 text-[11px]">
                    {finalDataset?.finalized_at
                      ? new Date(finalDataset.finalized_at).toLocaleString()
                      : gateStatus?.decided_at
                      ? new Date(gateStatus.decided_at).toLocaleString()
                      : 'Just now'}
                  </span>
                </div>
              </div>

              {/* Action link to Downstream ML Evaluation */}
              <div className="pt-2 border-t border-emerald-900/40 flex items-center justify-between">
                <span className="text-xs text-emerald-300 font-medium">Ready for empirical comparative benchmarking.</span>
                <Link
                  to={`/evaluation/${selectedDatasetId}`}
                  className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-cyan-600 hover:bg-cyan-500 text-white text-xs font-semibold transition-all shadow-md shadow-cyan-950/40"
                >
                  <span>Evaluate Downstream ML Utility</span>
                  <ArrowRight className="w-3.5 h-3.5" />
                </Link>
              </div>
            </div>
          )}

          {/* Human Gate 2 Decision Controls (When Not Finalized) */}
          {!isFinalized && (
            <div className="p-6 rounded-2xl bg-slate-950 border border-slate-800 space-y-6">
              <div className="flex items-center justify-between border-b border-slate-800/80 pb-4">
                <div className="flex items-center gap-2">
                  <Award className="w-5 h-5 text-emerald-400" />
                  <h3 className="font-bold text-white text-base">Human Verification Decision</h3>
                </div>
                <span className="text-[11px] text-slate-500 font-mono">
                  Candidate Snapshot Preserved
                </span>
              </div>

              {/* 3 Decision Radio Tiles */}
              <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                {/* 1. APPROVE */}
                <button
                  type="button"
                  onClick={() => setDecision('APPROVED')}
                  className={`p-4 rounded-xl border text-left transition-all ${
                    decision === 'APPROVED'
                      ? 'bg-emerald-950/60 border-emerald-500 ring-2 ring-emerald-500/20'
                      : 'bg-slate-900/60 border-slate-800 hover:border-slate-700'
                  }`}
                >
                  <div className="flex items-center justify-between mb-2">
                    <CheckCircle2
                      className={`w-5 h-5 ${
                        decision === 'APPROVED' ? 'text-emerald-400' : 'text-slate-500'
                      }`}
                    />
                    <span className="text-[10px] font-mono uppercase font-bold text-emerald-400">
                      Commit
                    </span>
                  </div>
                  <h4 className="text-sm font-bold text-white">Approve & Finalize</h4>
                  <p className="text-xs text-slate-400 mt-1 leading-relaxed">
                    Commits immutable <code className="text-cyan-400 font-mono">vFinal</code>, computes SHA-256 fingerprint, and certifies ML/DL readiness.
                  </p>
                </button>

                {/* 2. REQUEST_CHANGES */}
                <button
                  type="button"
                  onClick={() => setDecision('REQUEST_CHANGES')}
                  className={`p-4 rounded-xl border text-left transition-all ${
                    decision === 'REQUEST_CHANGES'
                      ? 'bg-amber-950/60 border-amber-500 ring-2 ring-amber-500/20'
                      : 'bg-slate-900/60 border-slate-800 hover:border-slate-700'
                  }`}
                >
                  <div className="flex items-center justify-between mb-2">
                    <RotateCcw
                      className={`w-5 h-5 ${
                        decision === 'REQUEST_CHANGES' ? 'text-amber-400' : 'text-slate-500'
                      }`}
                    />
                    <span className="text-[10px] font-mono uppercase font-bold text-amber-400">
                      Iterate
                    </span>
                  </div>
                  <h4 className="text-sm font-bold text-white">Request Changes</h4>
                  <p className="text-xs text-slate-400 mt-1 leading-relaxed">
                    Provides specific feedback to refine repairs. Candidate snapshot is preserved byte-for-byte without creating vFinal.
                  </p>
                </button>

                {/* 3. REJECT */}
                <button
                  type="button"
                  onClick={() => setDecision('REJECTED')}
                  className={`p-4 rounded-xl border text-left transition-all ${
                    decision === 'REJECTED'
                      ? 'bg-rose-950/60 border-rose-500 ring-2 ring-rose-500/20'
                      : 'bg-slate-900/60 border-slate-800 hover:border-slate-700'
                  }`}
                >
                  <div className="flex items-center justify-between mb-2">
                    <XCircle
                      className={`w-5 h-5 ${
                        decision === 'REJECTED' ? 'text-rose-400' : 'text-slate-500'
                      }`}
                    />
                    <span className="text-[10px] font-mono uppercase font-bold text-rose-400">
                      Terminate
                    </span>
                  </div>
                  <h4 className="text-sm font-bold text-white">Reject Candidate</h4>
                  <p className="text-xs text-slate-400 mt-1 leading-relaxed">
                    Rejects candidate dataset. Candidate snapshot remains untouched, no vFinal is created, and pipeline terminates at END.
                  </p>
                </button>
              </div>

              {/* Reviewer Name */}
              <div className="space-y-1.5">
                <label className="text-xs font-semibold text-slate-300">Reviewer ID / Signature</label>
                <input
                  type="text"
                  value={reviewerId}
                  onChange={(e) => setReviewerId(e.target.value)}
                  placeholder="e.g. Lead ML Engineer / Gaurav"
                  className="w-full bg-slate-900 border border-slate-800 rounded-xl px-3.5 py-2 text-xs text-white focus:outline-none focus:border-cyan-500"
                />
              </div>

              {/* Mandatory Reason for REJECT / REQUEST_CHANGES */}
              {(decision === 'REJECTED' || decision === 'REQUEST_CHANGES') && (
                <div className="space-y-1.5">
                  <label className="text-xs font-semibold text-rose-300 flex items-center gap-1.5">
                    <span>Specific Reason for {decision.replace('_', ' ')}</span>
                    <span className="text-rose-500 font-bold">* MANDATORY</span>
                  </label>
                  <textarea
                    rows={3}
                    value={reason}
                    onChange={(e) => setReason(e.target.value)}
                    placeholder={`Please specify why this candidate is ${
                      decision === 'REJECTED' ? 'rejected' : 'requiring adjustments'
                    }...`}
                    className="w-full bg-slate-900 border border-rose-900/60 focus:border-rose-500 rounded-xl p-3 text-xs text-white focus:outline-none"
                  />
                </div>
              )}

              {/* Optional Comments */}
              <div className="space-y-1.5">
                <label className="text-xs font-semibold text-slate-300">
                  Audit Notes & Governance Comments (Optional)
                </label>
                <textarea
                  rows={2}
                  value={comments}
                  onChange={(e) => setComments(e.target.value)}
                  placeholder="Additional context on distribution shifts, downstream target tasks, or risk tolerance..."
                  className="w-full bg-slate-900 border border-slate-800 rounded-xl p-3 text-xs text-white focus:outline-none focus:border-cyan-500"
                />
              </div>

              {/* Acknowledged Risks Checklist */}
              {readiness?.warnings && readiness.warnings.length > 0 && (
                <div className="p-4 rounded-xl bg-slate-900/60 border border-slate-800 space-y-3">
                  <span className="text-xs font-semibold text-slate-300 block">
                    Acknowledge Non-Blocking Warnings
                  </span>
                  <div className="space-y-2">
                    {readiness.warnings.map((w, idx) => (
                      <label
                        key={idx}
                        className="flex items-start gap-2.5 text-xs text-slate-400 cursor-pointer select-none"
                      >
                        <input
                          type="checkbox"
                          checked={acknowledgedRisks.includes(w)}
                          onChange={() => toggleRiskAcknowledgment(w)}
                          className="mt-0.5 rounded border-slate-700 bg-slate-950 text-cyan-600 focus:ring-cyan-500"
                        />
                        <span>{w}</span>
                      </label>
                    ))}
                  </div>
                </div>
              )}

              {/* Submit CTA */}
              <div className="flex justify-end pt-2">
                <button
                  type="button"
                  onClick={handleSubmitDecision}
                  disabled={submitting}
                  className={`px-6 py-2.5 rounded-xl font-bold text-xs flex items-center gap-2 shadow-lg transition-all disabled:opacity-50 ${
                    decision === 'APPROVED'
                      ? 'bg-emerald-600 hover:bg-emerald-500 text-white shadow-emerald-950/50'
                      : decision === 'REQUEST_CHANGES'
                      ? 'bg-amber-600 hover:bg-amber-500 text-white shadow-amber-950/50'
                      : 'bg-rose-600 hover:bg-rose-500 text-white shadow-rose-950/50'
                  }`}
                >
                  {submitting ? (
                    <>
                      <Loader2 className="w-4 h-4 animate-spin" />
                      <span>Submitting Gate 2 Decision...</span>
                    </>
                  ) : (
                    <>
                      <ShieldCheck className="w-4 h-4" />
                      <span>Confirm {decision.replace('_', ' ')} Decision</span>
                    </>
                  )}
                </button>
              </div>
            </div>
          )}

          {/* Quick Jump Links to Upstream Stages */}
          <div className="flex flex-wrap items-center justify-between gap-3 p-4 rounded-xl bg-slate-950 border border-slate-800 text-xs text-slate-400">
            <span className="font-medium text-slate-300">Audit Provenance Inspect:</span>
            <div className="flex items-center gap-3">
              <Link
                to={`/readiness/${selectedDatasetId}`}
                className="hover:text-cyan-400 flex items-center gap-1 transition-colors"
              >
                <Cpu className="w-3.5 h-3.5" />
                <span>Stage 8 ML Readiness</span>
              </Link>
              <span>•</span>
              <Link
                to={`/critic/${selectedDatasetId}`}
                className="hover:text-cyan-400 flex items-center gap-1 transition-colors"
              >
                <Scale className="w-3.5 h-3.5" />
                <span>Stage 7 Adversarial Critic</span>
              </Link>
              <span>•</span>
              <Link
                to={`/validation/${selectedDatasetId}`}
                className="hover:text-cyan-400 flex items-center gap-1 transition-colors"
              >
                <BarChart3 className="w-3.5 h-3.5" />
                <span>Stage 6 Validation</span>
              </Link>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

export default Gate2Page;
