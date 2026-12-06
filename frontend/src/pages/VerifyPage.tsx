import React, { useState, useEffect } from 'react';
import { useParams, useNavigate, Link } from 'react-router-dom';
import {
  ShieldCheck,
  CheckCircle2,
  PlayCircle,
  ArrowRight,
  Loader2,
  Cpu,
  Scale,
  BarChart3,
  Award,
  ChevronDown,
  ChevronUp,
} from 'lucide-react';
import { apiService } from '../services/api';
import {
  DatasetSummary,
  ValidationReport,
  CriticReport,
  ReadinessReport,
  Gate2StatusResponse,
  HumanGate2Status,
  FinalDatasetResponse,
  CriticFinding,
} from '../types/syntera';
import { WorkflowError } from '../components/common/WorkflowError';
import { WorkflowHeader } from '../components/common/WorkflowHeader';
import { formatApiError, getActiveDatasetId, setActiveDatasetId } from '../utils/workflow';

export type NormalizedStatus = 'PASS' | 'PASS_WITH_WARNINGS' | 'FAIL' | 'BLOCKED' | 'PENDING';

export function normalizeStatus(
  status: any,
  fallbackPassed?: boolean | null
): NormalizedStatus {
  if (status === null || status === undefined || status === '') {
    if (fallbackPassed === true) return 'PASS';
    if (fallbackPassed === false) return 'FAIL';
    return 'PENDING';
  }

  const s = String(status).trim().toUpperCase();
  if (
    s === 'PASS' ||
    s === 'PASSED' ||
    s === 'SUCCESS' ||
    s === 'COMPLETED' ||
    s === 'VALIDATED' ||
    s === 'TRUE'
  ) {
    return 'PASS';
  }
  if (
    s === 'PASS_WITH_WARNINGS' ||
    s === 'PASSED_WITH_WARNINGS' ||
    s === 'WARNING' ||
    s === 'WARNINGS'
  ) {
    return 'PASS_WITH_WARNINGS';
  }
  if (
    s === 'FAIL' ||
    s === 'FAILED' ||
    s === 'ERROR' ||
    s === 'FALSE' ||
    s === 'REJECT' ||
    s === 'REJECTED'
  ) {
    return 'FAIL';
  }
  if (s === 'BLOCKED') {
    return 'BLOCKED';
  }

  if (fallbackPassed === true) return 'PASS';
  if (fallbackPassed === false) return 'FAIL';

  return 'PENDING';
}

export const VerifyPage: React.FC = () => {
  const { datasetId: paramDatasetId } = useParams<{ datasetId?: string }>();
  const navigate = useNavigate();

  const [datasets, setDatasets] = useState<DatasetSummary[]>([]);
  const [selectedDatasetId, setSelectedDatasetId] = useState<string>(
    paramDatasetId || getActiveDatasetId() || ''
  );

  const [validation, setValidation] = useState<ValidationReport | null>(null);
  const [critic, setCritic] = useState<CriticReport | null>(null);
  const [readiness, setReadiness] = useState<ReadinessReport | null>(null);
  const [gate2Status, setGate2Status] = useState<Gate2StatusResponse | null>(null);
  const [, setFinalDataset] = useState<FinalDatasetResponse | null>(null);

  const [loading, setLoading] = useState<boolean>(true);
  const [verifying, setVerifying] = useState<boolean>(false);
  const [approving, setApproving] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);

  const [activeTab, setActiveTab] = useState<'validation' | 'critic' | 'readiness'>('validation');
  const [showTechnicalTabs, setShowTechnicalTabs] = useState<boolean>(false);

  useEffect(() => {
    const loadDatasets = async () => {
      try {
        const list = await apiService.listDatasets();
        setDatasets(list);
        if (!selectedDatasetId && list.length > 0) {
          setSelectedDatasetId(list[0].dataset_id);
          setActiveDatasetId(list[0].dataset_id);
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
      setActiveDatasetId(paramDatasetId);
    }
  }, [paramDatasetId]);

  const fetchData = async () => {
    if (!selectedDatasetId) {
      setLoading(false);
      return;
    }
    setActiveDatasetId(selectedDatasetId);
    setLoading(true);
    setError(null);

    try {
      const [vr, cr, rr, gs] = await Promise.allSettled([
        apiService.getValidationReport(selectedDatasetId),
        apiService.getCriticReport(selectedDatasetId),
        apiService.getReadinessReport(selectedDatasetId),
        apiService.getGate2Status(selectedDatasetId),
      ]);

      if (vr.status === 'fulfilled') setValidation(vr.value);
      else setValidation(null);

      if (cr.status === 'fulfilled') setCritic(cr.value);
      else setCritic(null);

      if (rr.status === 'fulfilled') setReadiness(rr.value);
      else setReadiness(null);

      if (gs.status === 'fulfilled') {
        setGate2Status(gs.value);
        if (gs.value.is_finalized) {
          try {
            const fd = await apiService.getFinalDataset(selectedDatasetId);
            setFinalDataset(fd);
          } catch {
            // ignore
          }
        }
      } else {
        setGate2Status(null);
      }
    } catch (err: any) {
      setError(formatApiError(err, 'Failed to load verification checks.'));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchData();
  }, [selectedDatasetId]);

  const handleRunVerification = async () => {
    if (!selectedDatasetId) return;
    setVerifying(true);
    setError(null);
    setSuccessMessage(null);

    try {
      const valCritRes = await apiService.validateDataset(selectedDatasetId);
      if (valCritRes?.validation_report) {
        setValidation(valCritRes.validation_report);
      }
      if (valCritRes?.critic_report) {
        setCritic(valCritRes.critic_report);
      }

      const criticFailed =
        valCritRes?.critic_report?.verdict === 'FAIL' ||
        valCritRes?.critic_report?.severity === 'HIGH' ||
        valCritRes?.critic_report?.severity === 'CRITICAL';

      if (!criticFailed) {
        try {
          const readyRes = await apiService.assessReadiness(selectedDatasetId);
          setReadiness(readyRes);
        } catch (readyErr: any) {
          console.warn('Readiness assessment notice:', readyErr);
        }
      }

      await fetchData();
      setSuccessMessage('Verification checks completed.');
    } catch (err: any) {
      try {
        await fetchData();
      } catch {
        // ignore
      }
      setError(formatApiError(err, 'Verification encountered an issue.'));
    } finally {
      setVerifying(false);
    }
  };

  const handleGate2Decision = async (decision: HumanGate2Status) => {
    if (!selectedDatasetId) return;
    setApproving(true);
    setError(null);

    const isApprove = decision === 'APPROVED' || decision === 'APPROVE';
    const isReject = decision === 'REJECTED' || decision === 'REJECT';

    try {
      const res = await apiService.submitGate2Decision(selectedDatasetId, {
        decision,
        reviewer_id: 'ML Lead Operator',
        comments: isApprove ? 'All verification criteria met.' : 'User requested changes.',
        reason: isReject ? 'Failed verification thresholds' : undefined,
      });

      setGate2Status(res);
      if (res.is_finalized) {
        const fd = await apiService.getFinalDataset(selectedDatasetId);
        setFinalDataset(fd);
      }

      setSuccessMessage(
        isApprove
          ? 'Approved! Your clean dataset is now finalized and ready to download.'
          : 'Changes rejected. Return to Step 3 to adjust your fixes.'
      );
    } catch (err: any) {
      setError(formatApiError(err, 'Failed to save your approval decision.'));
    } finally {
      setApproving(false);
    }
  };

  const hasCriticEvaluated = Boolean(critic || gate2Status?.critic_verdict);

  const isCriticFailed =
    critic?.verdict === 'FAIL' ||
    (critic?.verdict as string | undefined) === 'REJECT' ||
    ((critic?.severity === 'HIGH' || critic?.severity === 'CRITICAL') && critic?.verdict !== 'PASS') ||
    gate2Status?.critic_verdict === 'FAIL' ||
    gate2Status?.critic_verdict === 'REJECT' ||
    ((gate2Status?.critic_severity === 'HIGH' || gate2Status?.critic_severity === 'CRITICAL') &&
      gate2Status?.critic_verdict !== 'PASS') ||
    (hasCriticEvaluated &&
      gate2Status?.can_approve === false &&
      (gate2Status?.blocking_reasons?.some((r) => {
        const lower = r.toLowerCase();
        return lower.includes('critic') && !lower.includes('not been completed');
      }) ??
        false));

  const evaluatedVersion =
    readiness?.evaluated_version || validation?.repaired_version || gate2Status?.version || 'v1';

  const isValidationVersionAligned =
    !validation?.repaired_version ||
    !evaluatedVersion ||
    validation.repaired_version === evaluatedVersion ||
    evaluatedVersion === 'candidate';

  const alignedValidation = isValidationVersionAligned ? validation : null;

  const rawValStatus =
    alignedValidation?.overall_status ||
    gate2Status?.validation_status ||
    validation?.overall_status ||
    null;

  const normalizedValStatus = normalizeStatus(rawValStatus);

  const effectiveCriticVerdict =
    critic?.verdict ||
    (gate2Status?.critic_verdict as any) ||
    (isCriticFailed ? 'FAIL' : null);

  const effectiveCriticSeverity =
    critic?.severity ||
    (gate2Status?.critic_severity as any) ||
    (isCriticFailed ? 'HIGH' : null);

  const effectiveCriticAction =
    critic?.recommended_action ||
    (isCriticFailed ? 'Reject repair candidate' : null);

  const effectiveReadinessStatus =
    readiness?.overall_status ||
    (gate2Status?.readiness_status as any) ||
    null;

  const effectiveReadinessScore =
    readiness?.readiness_score ??
    gate2Status?.readiness_score ??
    null;

  const isValidationPassed =
    normalizedValStatus === 'PASS' || normalizedValStatus === 'PASS_WITH_WARNINGS';
  const isCriticPassed =
    (effectiveCriticVerdict === 'PASS' || effectiveCriticVerdict === 'WARNING') && !isCriticFailed;
  const isReadinessPassed =
    effectiveReadinessStatus === 'READY' ||
    effectiveReadinessStatus === 'READY_WITH_WARNINGS' ||
    (effectiveReadinessStatus === 'REVIEW_REQUIRED' && gate2Status?.can_approve === true);
  const isGate2Approved =
    !isCriticFailed &&
    (gate2Status?.gate_status === 'APPROVED' ||
      gate2Status?.gate_status === 'APPROVE' ||
      Boolean(gate2Status?.is_finalized));

  const allChecksRun =
    normalizedValStatus !== 'PENDING' &&
    (critic !== null || Boolean(gate2Status?.critic_verdict)) &&
    (readiness !== null || Boolean(gate2Status?.readiness_status));

  const allChecksPassed = isValidationPassed && isCriticPassed && isReadinessPassed && !isCriticFailed;

  return (
    <div className="space-y-6">
      <WorkflowHeader
        currentStep={4}
        title="Verify & Finalize"
        subtitle="Make sure your fixes worked safely, then finalize your clean dataset."
        datasets={datasets}
        selectedDatasetId={selectedDatasetId}
        onDatasetChange={(id) => {
          setSelectedDatasetId(id);
          navigate(`/verify/${id}`);
        }}
        onRefresh={fetchData}
        loading={loading}
      />

      {error && (
        <WorkflowError
          title="Verification Notice"
          message={error}
          onRetry={fetchData}
          nextActionLabel="Back to Fix Issues"
          nextActionTo={selectedDatasetId ? `/review-fix/${selectedDatasetId}` : '/upload'}
        />
      )}

      {successMessage && (
        <div className="p-4 rounded-xl bg-emerald-950/30 border border-emerald-800 text-emerald-300 text-xs flex items-center justify-between">
          <div className="flex items-center gap-2">
            <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0" />
            <span>{successMessage}</span>
          </div>
          <button onClick={() => setSuccessMessage(null)} className="text-emerald-400 hover:text-emerald-200 cursor-pointer">
            Dismiss
          </button>
        </div>
      )}

      {loading ? (
        <div className="p-16 text-center text-xs text-slate-400 flex flex-col items-center justify-center gap-3 bg-slate-950/50 rounded-2xl border border-slate-800">
          <Loader2 className="w-8 h-8 text-cyan-500 animate-spin" />
          <span>Loading verification status...</span>
        </div>
      ) : !selectedDatasetId ? (
        <div className="p-12 text-center bg-slate-950 border border-slate-800 rounded-2xl space-y-4">
          <p className="text-sm text-slate-300">No dataset selected yet.</p>
          <Link
            to="/upload"
            className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-cyan-600 hover:bg-cyan-500 text-white text-xs font-bold"
          >
            <span>Upload a Dataset</span>
            <ArrowRight className="w-4 h-4" />
          </Link>
        </div>
      ) : (
        <>
          {/* Main Status & Primary Action Card */}
          <div
            className={`p-6 rounded-2xl border space-y-6 shadow-xl ${
              isCriticFailed
                ? 'bg-rose-950/20 border-rose-800'
                : 'bg-slate-950 border-slate-800'
            }`}
          >
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-slate-800/80 pb-4">
              <div className="space-y-1">
                <div className="flex items-center gap-2 flex-wrap">
                  <span
                    className={`px-2.5 py-0.5 rounded-full text-[11px] font-bold border ${
                      isCriticFailed
                        ? 'bg-rose-950 text-rose-300 border-rose-700'
                        : isGate2Approved
                        ? 'bg-emerald-950 text-emerald-300 border-emerald-800'
                        : allChecksPassed
                        ? 'bg-cyan-950 text-cyan-300 border-cyan-800'
                        : 'bg-amber-950 text-amber-300 border-amber-800'
                    }`}
                  >
                    {isCriticFailed
                      ? 'CRITIC FAILED — REPAIR CANDIDATE REJECTED'
                      : isGate2Approved
                      ? 'CLEAN DATASET READY'
                      : allChecksPassed
                      ? 'ALL CHECKS PASSED'
                      : allChecksRun
                      ? 'CHECKS COMPLETED WITH WARNINGS'
                      : 'READY TO VERIFY'}
                  </span>
                  <span className="text-xs text-slate-400 font-mono">Version: {evaluatedVersion}</span>
                </div>

                <h2 className="text-base font-bold text-white">
                  {isCriticFailed
                    ? 'The safety check flagged an issue with these fixes.'
                    : isGate2Approved
                    ? 'Your dataset is approved and ready to download.'
                    : allChecksPassed
                    ? 'Everything looks good! Click Approve to finalize your clean file.'
                    : 'Run automated checks to make sure your cleaned data is safe and accurate.'}
                </h2>

                {isCriticFailed && (
                  <p className="text-xs text-rose-300/90">
                    {effectiveCriticAction || 'Reject repair candidate'} (Severity: {effectiveCriticSeverity || 'HIGH'}). Please adjust the fixes in Step 3 before finalizing.
                  </p>
                )}
              </div>

              {/* Single Clear Action Group */}
              <div className="flex flex-wrap items-center gap-2.5 shrink-0">
                {isCriticFailed ? (
                  <>
                    <Link
                      to={`/review-fix/${selectedDatasetId}`}
                      className="px-4 py-2.5 rounded-xl bg-cyan-600 hover:bg-cyan-500 text-white font-bold text-xs flex items-center gap-1.5 shadow-lg shadow-cyan-950/50 transition-all"
                    >
                      <span>Back to Review &amp; Fix</span>
                    </Link>
                    <button
                      onClick={() => {
                        setShowTechnicalTabs(true);
                        setActiveTab('critic');
                        setTimeout(() => {
                          document
                            .getElementById('critic-findings-section')
                            ?.scrollIntoView({ behavior: 'smooth' });
                        }, 100);
                      }}
                      className="px-3.5 py-2.5 rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-200 font-semibold text-xs border border-slate-700 transition-all cursor-pointer"
                    >
                      <span>See Why</span>
                    </button>
                  </>
                ) : !allChecksRun ? (
                  <button
                    onClick={handleRunVerification}
                    disabled={verifying}
                    className="px-5 py-2.5 rounded-xl bg-cyan-600 hover:bg-cyan-500 disabled:bg-cyan-900 text-white font-bold text-xs flex items-center gap-2 shadow-lg shadow-cyan-950/50 transition-all cursor-pointer"
                  >
                    {verifying ? (
                      <>
                        <Loader2 className="w-4 h-4 animate-spin" />
                        <span>Running Checks...</span>
                      </>
                    ) : (
                      <>
                        <PlayCircle className="w-4 h-4" />
                        <span>Run Verification Checks</span>
                      </>
                    )}
                  </button>
                ) : isGate2Approved ? (
                  <Link
                    to={`/trusted/${selectedDatasetId}`}
                    className="px-5 py-2.5 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white font-bold text-xs flex items-center gap-2 shadow-lg shadow-emerald-950/50 transition-all"
                  >
                    <Award className="w-4 h-4" />
                    <span>Next: Download Clean Dataset</span>
                    <ArrowRight className="w-4 h-4" />
                  </Link>
                ) : (
                  <>
                    <button
                      onClick={() => handleGate2Decision('APPROVED')}
                      disabled={approving || gate2Status?.can_approve === false}
                      className="px-5 py-2.5 rounded-xl bg-emerald-600 hover:bg-emerald-500 disabled:bg-emerald-900 text-white font-bold text-xs flex items-center gap-1.5 shadow-lg shadow-emerald-950/50 transition-all cursor-pointer"
                    >
                      <CheckCircle2 className="w-4 h-4" />
                      <span>Approve &amp; Finalize</span>
                    </button>

                    <button
                      onClick={() => handleGate2Decision('REJECTED')}
                      disabled={approving}
                      className="px-3.5 py-2.5 rounded-xl bg-slate-900 hover:bg-rose-950/60 text-slate-300 hover:text-rose-300 font-semibold text-xs border border-slate-800 hover:border-rose-800 transition-all cursor-pointer"
                    >
                      <span>Reject</span>
                    </button>
                  </>
                )}
              </div>
            </div>

            {/* 3 Simple Check Cards */}
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              {/* 1. Quality Check */}
              <div className="p-4 rounded-xl bg-slate-900/60 border border-slate-800 space-y-2">
                <div className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-2 text-white font-semibold text-xs">
                    <Scale className="w-4 h-4 text-cyan-400" />
                    <span>Quality Check</span>
                  </div>
                  <span
                    className={`px-2 py-0.5 rounded-full text-[10px] font-bold ${
                      normalizedValStatus === 'PASS'
                        ? 'bg-emerald-950 text-emerald-300 border border-emerald-800'
                        : normalizedValStatus === 'PASS_WITH_WARNINGS'
                        ? 'bg-amber-950 text-amber-300 border border-amber-800'
                        : normalizedValStatus === 'FAIL' || normalizedValStatus === 'BLOCKED'
                        ? 'bg-rose-950 text-rose-300 border border-rose-800'
                        : 'bg-slate-900 text-slate-400 border border-slate-800'
                    }`}
                  >
                    {normalizedValStatus}
                  </span>
                </div>
                <p className="text-xs text-slate-400 leading-relaxed">
                  {alignedValidation
                    ? `Score changed from ${alignedValidation.pre_repair_score.toFixed(
                        1
                      )} to ${alignedValidation.post_repair_score.toFixed(1)}.`
                    : normalizedValStatus !== 'PENDING'
                    ? `Status: ${normalizedValStatus} for ${evaluatedVersion}.`
                    : 'Compares original data against the cleaned copy.'}
                </p>
                {alignedValidation && (
                  <div className="text-[11px] font-mono text-cyan-300 pt-1">
                    Rows: {alignedValidation.shape_comparison.rows_before} →{' '}
                    {alignedValidation.shape_comparison.rows_after}
                  </div>
                )}
              </div>

              {/* 2. Safety Check */}
              <div
                className={`p-4 rounded-xl border space-y-2 ${
                  isCriticFailed
                    ? 'bg-rose-950/30 border-rose-800'
                    : 'bg-slate-900/60 border-slate-800'
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-2 text-white font-semibold text-xs">
                    <ShieldCheck
                      className={`w-4 h-4 ${isCriticFailed ? 'text-rose-400' : 'text-cyan-400'}`}
                    />
                    <span>Safety Check</span>
                  </div>
                  <span
                    className={`px-2 py-0.5 rounded-full text-[10px] font-bold ${
                      effectiveCriticVerdict === 'FAIL' || isCriticFailed
                        ? 'bg-rose-950 text-rose-300 border border-rose-800'
                        : effectiveCriticVerdict === 'PASS'
                        ? 'bg-emerald-950 text-emerald-300 border border-emerald-800'
                        : effectiveCriticVerdict === 'WARNING'
                        ? 'bg-amber-950 text-amber-300 border border-amber-800'
                        : 'bg-slate-900 text-slate-400 border border-slate-800'
                    }`}
                  >
                    {effectiveCriticVerdict || 'PENDING'}
                  </span>
                </div>
                <p
                  className={`text-xs leading-relaxed ${
                    isCriticFailed ? 'text-rose-200/90' : 'text-slate-400'
                  }`}
                >
                  {critic
                    ? `${critic.findings.length} finding(s) detected.`
                    : isCriticFailed
                    ? 'Blocked due to risky changes detected.'
                    : 'Checks for accidental row loss or data distortion.'}
                </p>
                {(critic || isCriticFailed || effectiveCriticSeverity) && (
                  <div className="text-[11px] font-mono pt-1 text-slate-400">
                    Severity:{' '}
                    <strong className={isCriticFailed ? 'text-rose-400' : 'text-slate-200'}>
                      {effectiveCriticSeverity || (isCriticFailed ? 'HIGH' : 'LOW')}
                    </strong>
                  </div>
                )}
              </div>

              {/* 3. ML Readiness */}
              <div
                className={`p-4 rounded-xl border space-y-2 ${
                  isCriticFailed && !effectiveReadinessStatus
                    ? 'bg-amber-950/20 border-amber-800/60'
                    : 'bg-slate-900/60 border-slate-800'
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-2 text-white font-semibold text-xs">
                    <Cpu
                      className={`w-4 h-4 ${
                        isCriticFailed && !effectiveReadinessStatus
                          ? 'text-amber-400'
                          : 'text-cyan-400'
                      }`}
                    />
                    <span>ML Readiness</span>
                  </div>
                  <span
                    className={`px-2 py-0.5 rounded-full text-[10px] font-bold ${
                      effectiveReadinessStatus === 'READY'
                        ? 'bg-emerald-950 text-emerald-300 border border-emerald-800'
                        : effectiveReadinessStatus === 'READY_WITH_WARNINGS' ||
                          effectiveReadinessStatus === 'REVIEW_REQUIRED'
                        ? 'bg-amber-950 text-amber-300 border border-amber-800'
                        : effectiveReadinessStatus === 'NOT_READY'
                        ? 'bg-rose-950 text-rose-300 border border-rose-800'
                        : isCriticFailed
                        ? 'bg-amber-950/80 text-amber-300 border border-amber-700'
                        : 'bg-slate-900 text-slate-400 border border-slate-800'
                    }`}
                  >
                    {effectiveReadinessStatus ||
                      (isCriticFailed ? 'NOT EVALUATED — CRITIC BLOCKED CANDIDATE' : 'PENDING')}
                  </span>
                </div>
                <p className="text-xs text-slate-400 leading-relaxed">
                  {readiness
                    ? `Score: ${readiness.readiness_score}/100.`
                    : isCriticFailed
                    ? 'Skipped because the safety check rejected this candidate.'
                    : 'Checks if columns are ready for ML training.'}
                </p>
                {effectiveReadinessScore !== null && (
                  <div className="text-[11px] font-mono text-cyan-300 pt-1">
                    Readiness: {effectiveReadinessScore} / 100
                  </div>
                )}
              </div>
            </div>
          </div>

          {/* Collapsible Detailed Check Results */}
          <div className="rounded-2xl bg-slate-950 border border-slate-800 overflow-hidden">
            <button
              onClick={() => setShowTechnicalTabs(!showTechnicalTabs)}
              className="w-full p-4 flex items-center justify-between text-left hover:bg-slate-900/60 transition-colors cursor-pointer"
            >
              <div className="flex items-center gap-2.5">
                <BarChart3 className="w-4 h-4 text-cyan-400" />
                <div>
                  <h4 className="text-xs font-bold text-white">View Detailed Audit &amp; Findings</h4>
                  <p className="text-[11px] text-slate-400">
                    Optional breakdown from quality, safety, and ML readiness checks
                  </p>
                </div>
              </div>
              <div className="flex items-center gap-1.5 text-xs text-slate-400">
                <span>{showTechnicalTabs ? 'Hide' : 'Show'}</span>
                {showTechnicalTabs ? <ChevronUp className="w-4 h-4" /> : <ChevronDown className="w-4 h-4" />}
              </div>
            </button>

            {showTechnicalTabs && (
              <div className="border-t border-slate-800 p-4 space-y-4 bg-slate-900/30">
                <div className="flex items-center gap-2 border-b border-slate-800 pb-3">
                  <button
                    onClick={() => setActiveTab('validation')}
                    className={`px-3 py-1.5 rounded-lg text-xs font-semibold cursor-pointer ${
                      activeTab === 'validation'
                        ? 'bg-cyan-600 text-white'
                        : 'text-slate-400 hover:text-slate-200 hover:bg-slate-800'
                    }`}
                  >
                    Quality Details
                  </button>

                  <button
                    onClick={() => setActiveTab('critic')}
                    className={`px-3 py-1.5 rounded-lg text-xs font-semibold cursor-pointer ${
                      activeTab === 'critic'
                        ? 'bg-cyan-600 text-white'
                        : 'text-slate-400 hover:text-slate-200 hover:bg-slate-800'
                    }`}
                  >
                    Safety Findings
                  </button>

                  <button
                    onClick={() => setActiveTab('readiness')}
                    className={`px-3 py-1.5 rounded-lg text-xs font-semibold cursor-pointer ${
                      activeTab === 'readiness'
                        ? 'bg-cyan-600 text-white'
                        : 'text-slate-400 hover:text-slate-200 hover:bg-slate-800'
                    }`}
                  >
                    ML Readiness
                  </button>
                </div>

                {activeTab === 'validation' && (
                  <div className="space-y-3 text-xs">
                    {validation ? (
                      <div className="space-y-3">
                        <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
                          <div className="p-3 rounded-lg bg-slate-950 border border-slate-800">
                            <span className="text-slate-500 block">Row Change</span>
                            <span className="text-white font-mono font-bold">
                              {validation.shape_comparison?.row_delta ?? 0} (
                              {(
                                (validation.shape_comparison?.row_retention_ratio ??
                                  (validation.shape_comparison?.rows_before
                                    ? validation.shape_comparison.rows_after / validation.shape_comparison.rows_before
                                    : 1)) * 100
                              ).toFixed(1)}
                              % kept)
                            </span>
                          </div>
                          <div className="p-3 rounded-lg bg-slate-950 border border-slate-800">
                            <span className="text-slate-500 block">Column Change</span>
                            <span className="text-white font-mono font-bold">
                              {validation.shape_comparison.column_delta}
                            </span>
                          </div>
                          <div className="p-3 rounded-lg bg-slate-950 border border-slate-800">
                            <span className="text-slate-500 block">Quality Score</span>
                            <span className="text-emerald-400 font-mono font-bold">
                              {validation.pre_repair_score.toFixed(1)} →{' '}
                              {validation.post_repair_score.toFixed(1)}
                            </span>
                          </div>
                          <div className="p-3 rounded-lg bg-slate-950 border border-slate-800">
                            <span className="text-slate-500 block">Status</span>
                            <span className="text-cyan-300 font-mono font-bold">
                              {validation.overall_status}
                            </span>
                          </div>
                        </div>

                        {validation.warnings && validation.warnings.length > 0 && (
                          <div className="p-3 rounded-lg bg-slate-950 border border-slate-800 text-[11px] text-amber-300">
                            Notes: {validation.warnings.join('; ')}
                          </div>
                        )}
                      </div>
                    ) : (
                      <div className="text-slate-500 text-center py-4">No quality details available yet.</div>
                    )}
                  </div>
                )}

                {activeTab === 'critic' && (
                  <div id="critic-findings-section" className="space-y-3 text-xs">
                    {critic ? (
                      <div className="space-y-3">
                        <div className="p-3 rounded-lg bg-slate-950 border border-slate-800 space-y-1">
                          <div className="flex items-center justify-between">
                            <span className="font-bold text-white text-[11px]">Safety Verdict: {critic.verdict}</span>
                            <span className="font-mono text-cyan-400 text-[11px]">
                              Severity: {critic.severity} · Risk: {critic.risk_score}/100
                            </span>
                          </div>
                          <p className="text-slate-300 text-[11px]">{critic.recommended_action}</p>
                        </div>

                        {critic.findings.length > 0 && (
                          <div className="space-y-2">
                            {critic.findings.map((f: CriticFinding, i: number) => (
                              <div
                                key={f.finding_id || i}
                                className="p-2.5 rounded bg-slate-950 border border-slate-800 text-[11px] space-y-1"
                              >
                                <div className="flex items-center justify-between">
                                  <span className="font-semibold text-rose-300">{f.title || f.finding_type}</span>
                                  <span className="text-slate-500">
                                    {f.affected_columns ? f.affected_columns.join(', ') : 'Whole dataset'}
                                  </span>
                                </div>
                                <p className="text-slate-400">{f.description}</p>
                              </div>
                            ))}
                          </div>
                        )}
                      </div>
                    ) : (
                      <div className="text-slate-500 text-center py-4">No safety findings available yet.</div>
                    )}
                  </div>
                )}

                {activeTab === 'readiness' && (
                  <div className="space-y-3 text-xs">
                    {readiness ? (
                      <div className="space-y-3">
                        <div className="flex items-center justify-between p-3 rounded-lg bg-slate-950 border border-slate-800">
                          <div>
                            <span className="text-slate-500 block text-[10px] uppercase font-semibold">
                              Readiness Score
                            </span>
                            <span className="text-xl font-bold font-mono text-cyan-400">
                              {readiness.readiness_score} / 100
                            </span>
                          </div>
                          <div className="text-right">
                            <span className="text-slate-500 block text-[10px] uppercase font-semibold">Status</span>
                            <span
                              className={`font-bold ${
                                readiness.overall_status === 'READY' ? 'text-emerald-400' : 'text-amber-400'
                              }`}
                            >
                              {readiness.overall_status}
                            </span>
                          </div>
                        </div>

                        {readiness.blocking_issues.length > 0 && (
                          <div className="p-3 rounded-lg bg-rose-950/20 border border-rose-900/60 space-y-1">
                            <span className="text-rose-400 font-bold text-[10px] uppercase block">
                              Issues to Fix ({readiness.blocking_issues.length}):
                            </span>
                            {readiness.blocking_issues.map((b: string, i: number) => (
                              <div key={i} className="text-[11px] text-rose-200">
                                • {b}
                              </div>
                            ))}
                          </div>
                        )}
                      </div>
                    ) : (
                      <div className="text-slate-500 text-center py-4">No ML readiness results yet.</div>
                    )}
                  </div>
                )}
              </div>
            )}
          </div>
        </>
      )}
    </div>
  );
};

export default VerifyPage;
