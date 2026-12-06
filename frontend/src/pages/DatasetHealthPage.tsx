import React, { useState, useEffect } from 'react';
import { useParams, useNavigate, Link } from 'react-router-dom';
import {
  Activity,
  ShieldAlert,
  AlertTriangle,
  Info,
  CheckCircle2,
  ArrowRight,
  Database,
  Layers,
  Sparkles,
  ChevronDown,
  ChevronUp,
} from 'lucide-react';
import { apiService } from '../services/api';
import {
  DatasetSummary,
  QualityReport,
  QualityIssue,
  DatasetProfile,
  DimensionScores,
} from '../types/syntera';
import { WorkflowError } from '../components/common/WorkflowError';
import { WorkflowHeader } from '../components/common/WorkflowHeader';
import { getActiveDatasetId, setActiveDatasetId } from '../utils/workflow';

export const DatasetHealthPage: React.FC = () => {
  const { datasetId: paramDatasetId } = useParams<{ datasetId?: string }>();
  const navigate = useNavigate();

  const [datasets, setDatasets] = useState<DatasetSummary[]>([]);
  const [selectedDatasetId, setSelectedDatasetId] = useState<string>(
    paramDatasetId || getActiveDatasetId() || ''
  );
  const [report, setReport] = useState<QualityReport | null>(null);
  const [profile, setProfile] = useState<DatasetProfile | null>(null);
  const [datasetInfo, setDatasetInfo] = useState<DatasetSummary | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);
  const [showDimensions, setShowDimensions] = useState<boolean>(false);
  const [expandedIssueId, setExpandedIssueId] = useState<string | null>(null);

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
      const [qReport, dProfile, dInfo] = await Promise.all([
        apiService.getQualityReport(selectedDatasetId).catch(() => null),
        apiService.getDatasetProfile(selectedDatasetId).catch(() => null),
        apiService.getDataset(selectedDatasetId).catch(() => null),
      ]);

      setReport(qReport);
      setProfile(dProfile);
      setDatasetInfo(dInfo);

      if (!qReport && !dProfile) {
        setError('Health check results are not ready for this dataset yet.');
      }
    } catch (err: any) {
      const msg = err.response?.data?.detail || err.message || 'Failed to load health check.';
      setError(msg);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchData();
  }, [selectedDatasetId]);

  const getHealthDescriptor = (score: number, issueCount: number) => {
    if (score >= 90) {
      return {
        label: 'Great Shape',
        desc: issueCount === 0 ? 'No problems found in your dataset.' : `${issueCount} minor note(s) found.`,
        color: 'text-emerald-400',
        bgColor: 'bg-emerald-950/30 border-emerald-800/70',
        badgeBg: 'bg-emerald-950 text-emerald-300 border-emerald-700',
      };
    }
    if (score >= 70) {
      return {
        label: 'Good, With Some Issues',
        desc: `${issueCount} issue(s) found that we can help clean up.`,
        color: 'text-amber-400',
        bgColor: 'bg-amber-950/25 border-amber-800/70',
        badgeBg: 'bg-amber-950 text-amber-300 border-amber-700',
      };
    }
    return {
      label: 'Needs Cleaning',
      desc: `${issueCount} issue(s) found. Recommended fixes are ready in Step 3.`,
      color: 'text-rose-400',
      bgColor: 'bg-rose-950/25 border-rose-800/70',
      badgeBg: 'bg-rose-950 text-rose-300 border-rose-700',
    };
  };

  const issues = report?.issues || [];
  const criticalIssues = issues.filter((i) => i.severity === 'CRITICAL' || i.severity === 'HIGH');
  const importantIssues = issues.filter((i) => i.severity === 'MEDIUM');
  const advisoryIssues = issues.filter(
    (i) => i.severity === 'LOW' || !['CRITICAL', 'HIGH', 'MEDIUM'].includes(i.severity)
  );

  const overallScore = report ? Number(report.overall_score.toFixed(1)) : 0;
  const descriptor = getHealthDescriptor(overallScore, issues.length);

  const dimensionList: { key: keyof DimensionScores; label: string; desc: string }[] = [
    { key: 'completeness', label: 'Completeness', desc: 'Checks for missing or blank values' },
    { key: 'uniqueness', label: 'Uniqueness', desc: 'Checks for duplicate rows' },
    { key: 'validity', label: 'Validity', desc: 'Checks data types and expected formats' },
    { key: 'consistency', label: 'Consistency', desc: 'Checks uniform values across columns' },
    { key: 'accuracy_plausibility', label: 'Plausibility', desc: 'Checks for extreme outliers' },
    { key: 'integrity', label: 'ML Readiness', desc: 'Checks column usability for training' },
  ];

  return (
    <div className="space-y-6">
      <WorkflowHeader
        currentStep={2}
        title="Dataset Health Check"
        subtitle="See your data quality score and a plain summary of any issues detected."
        datasets={datasets}
        selectedDatasetId={selectedDatasetId}
        onDatasetChange={(id) => {
          setSelectedDatasetId(id);
          navigate(`/health/${id}`);
        }}
        onRefresh={fetchData}
        loading={loading}
      />

      {error && (
        <WorkflowError
          title="Could Not Load Health Check"
          message={error}
          onRetry={fetchData}
          nextActionLabel="Upload a Dataset"
          nextActionTo="/upload"
        />
      )}

      {loading ? (
        <div className="p-16 text-center text-xs text-slate-400 flex flex-col items-center justify-center gap-3 bg-slate-950/50 rounded-2xl border border-slate-800">
          <Activity className="w-8 h-8 text-cyan-500 animate-pulse" />
          <span>Loading your dataset health check...</span>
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
      ) : report ? (
        <>
          {/* Main Health Score Card */}
          <div className={`p-6 rounded-2xl border ${descriptor.bgColor} shadow-xl`}>
            <div className="flex flex-col md:flex-row md:items-center justify-between gap-6">
              <div className="flex items-center gap-5">
                <div className="w-20 h-20 rounded-2xl bg-slate-950/90 border border-slate-800 flex flex-col items-center justify-center shrink-0">
                  <span className={`text-2xl font-black font-mono ${descriptor.color}`}>{overallScore}</span>
                  <span className="text-[10px] text-slate-500 font-semibold">/ 100</span>
                </div>

                <div className="space-y-1">
                  <span className={`inline-block px-2.5 py-0.5 rounded-full text-[11px] font-bold border ${descriptor.badgeBg}`}>
                    {descriptor.label}
                  </span>
                  <h2 className="text-base font-bold text-white">{descriptor.desc}</h2>
                  <p className="text-xs text-slate-400">
                    Your original file stays safely backed up while we prepare recommended fixes.
                  </p>
                </div>
              </div>

              <Link
                to={`/review-fix/${selectedDatasetId}`}
                className="px-5 py-3 rounded-xl bg-cyan-600 hover:bg-cyan-500 text-white font-bold text-xs flex items-center justify-center gap-2 shadow-lg shadow-cyan-950/50 transition-all shrink-0"
              >
                <span>Next: Review &amp; Fix Issues</span>
                <ArrowRight className="w-4 h-4" />
              </Link>
            </div>
          </div>

          {/* 4 Simple Key Numbers */}
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
            <div className="p-4 rounded-xl bg-slate-950 border border-slate-800/80 space-y-1">
              <span className="text-[11px] text-slate-400 font-medium">Rows</span>
              <div className="text-base font-bold text-white flex items-center gap-2">
                <Database className="w-4 h-4 text-cyan-400" />
                <span>{profile ? profile.row_count.toLocaleString() : datasetInfo?.row_count?.toLocaleString() || 'N/A'}</span>
              </div>
            </div>

            <div className="p-4 rounded-xl bg-slate-950 border border-slate-800/80 space-y-1">
              <span className="text-[11px] text-slate-400 font-medium">Columns</span>
              <div className="text-base font-bold text-white flex items-center gap-2">
                <Layers className="w-4 h-4 text-cyan-400" />
                <span>{profile ? profile.column_count : datasetInfo?.column_count || 'N/A'}</span>
              </div>
            </div>

            <div className="p-4 rounded-xl bg-slate-950 border border-slate-800/80 space-y-1">
              <span className="text-[11px] text-slate-400 font-medium">Missing Cells</span>
              <div className="text-base font-bold">
                <span className={profile && (profile.missing_cell_percentage ?? 0) > 0 ? 'text-amber-400' : 'text-emerald-400'}>
                  {profile && profile.missing_cell_percentage !== undefined ? `${profile.missing_cell_percentage.toFixed(1)}%` : '0%'}
                </span>
              </div>
            </div>

            <div className="p-4 rounded-xl bg-slate-950 border border-slate-800/80 space-y-1">
              <span className="text-[11px] text-slate-400 font-medium">Duplicate Rows</span>
              <div className="text-base font-bold">
                <span className={profile && profile.exact_duplicate_rows > 0 ? 'text-rose-400' : 'text-emerald-400'}>
                  {profile ? `${profile.exact_duplicate_rows}` : '0'}
                </span>
              </div>
            </div>
          </div>

          {/* Issues List */}
          <div className="space-y-3">
            <div className="flex items-center justify-between">
              <h3 className="text-xs font-bold text-slate-300 uppercase tracking-wider">
                Issues Found ({issues.length})
              </h3>
              <div className="flex items-center gap-2 text-[11px] font-semibold">
                {criticalIssues.length > 0 && (
                  <span className="px-2 py-0.5 rounded-full bg-rose-950 text-rose-300 border border-rose-800">
                    {criticalIssues.length} High
                  </span>
                )}
                {importantIssues.length > 0 && (
                  <span className="px-2 py-0.5 rounded-full bg-amber-950 text-amber-300 border border-amber-800">
                    {importantIssues.length} Medium
                  </span>
                )}
                {advisoryIssues.length > 0 && (
                  <span className="px-2 py-0.5 rounded-full bg-slate-900 text-slate-300 border border-slate-700">
                    {advisoryIssues.length} Low
                  </span>
                )}
              </div>
            </div>

            {issues.length === 0 ? (
              <div className="p-8 rounded-2xl bg-slate-950 border border-slate-800 text-center space-y-2">
                <CheckCircle2 className="w-8 h-8 text-emerald-400 mx-auto" />
                <h4 className="text-sm font-bold text-white">No Issues Found</h4>
                <p className="text-xs text-slate-400 max-w-md mx-auto">
                  Everything looks clean across all quality checks.
                </p>
              </div>
            ) : (
              <div className="space-y-2.5">
                {criticalIssues.map((issue) => (
                  <IssueCard
                    key={issue.issue_id}
                    issue={issue}
                    variant="critical"
                    isExpanded={expandedIssueId === issue.issue_id}
                    onToggle={() => setExpandedIssueId(expandedIssueId === issue.issue_id ? null : issue.issue_id)}
                  />
                ))}
                {importantIssues.map((issue) => (
                  <IssueCard
                    key={issue.issue_id}
                    issue={issue}
                    variant="important"
                    isExpanded={expandedIssueId === issue.issue_id}
                    onToggle={() => setExpandedIssueId(expandedIssueId === issue.issue_id ? null : issue.issue_id)}
                  />
                ))}
                {advisoryIssues.map((issue) => (
                  <IssueCard
                    key={issue.issue_id}
                    issue={issue}
                    variant="advisory"
                    isExpanded={expandedIssueId === issue.issue_id}
                    onToggle={() => setExpandedIssueId(expandedIssueId === issue.issue_id ? null : issue.issue_id)}
                  />
                ))}
              </div>
            )}
          </div>

          {/* Optional Collapsible Breakdown */}
          <div className="rounded-2xl bg-slate-950 border border-slate-800 overflow-hidden">
            <button
              onClick={() => setShowDimensions(!showDimensions)}
              className="w-full p-4 flex items-center justify-between text-left hover:bg-slate-900/60 transition-colors cursor-pointer"
            >
              <div>
                <h4 className="text-xs font-bold text-white">View Detailed Score Breakdown</h4>
                <p className="text-[11px] text-slate-400">See individual scores across 6 quality categories</p>
              </div>
              <div className="flex items-center gap-1.5 text-xs text-slate-400">
                <span>{showDimensions ? 'Hide' : 'Show'}</span>
                {showDimensions ? <ChevronUp className="w-4 h-4" /> : <ChevronDown className="w-4 h-4" />}
              </div>
            </button>

            {showDimensions && report.dimension_scores && (
              <div className="p-4 pt-3 border-t border-slate-800 bg-slate-900/30 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
                {dimensionList.map((dim) => {
                  const score = report.dimension_scores[dim.key] ?? 100;
                  const isGood = score >= 90;
                  const isWarning = score >= 70 && score < 90;
                  return (
                    <div key={dim.key} className="p-3.5 rounded-xl bg-slate-950 border border-slate-800/80 space-y-2">
                      <div className="flex items-center justify-between">
                        <span className="text-xs font-bold text-white">{dim.label}</span>
                        <span
                          className={`font-mono text-xs font-bold px-2 py-0.5 rounded ${
                            isGood
                              ? 'bg-emerald-950 text-emerald-300 border border-emerald-800'
                              : isWarning
                              ? 'bg-amber-950 text-amber-300 border border-amber-800'
                              : 'bg-rose-950 text-rose-300 border border-rose-800'
                          }`}
                        >
                          {Number(score.toFixed(1))}
                        </span>
                      </div>
                      <p className="text-[11px] text-slate-400">{dim.desc}</p>
                      <div className="w-full bg-slate-900 rounded-full h-1.5 overflow-hidden">
                        <div
                          className={`h-full rounded-full ${
                            isGood ? 'bg-emerald-500' : isWarning ? 'bg-amber-500' : 'bg-rose-500'
                          }`}
                          style={{ width: `${Math.min(100, Math.max(0, score))}%` }}
                        />
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </div>
        </>
      ) : null}
    </div>
  );
};

interface IssueCardProps {
  issue: QualityIssue;
  variant: 'critical' | 'important' | 'advisory';
  isExpanded: boolean;
  onToggle: () => void;
}

const IssueCard: React.FC<IssueCardProps> = ({ issue, variant, isExpanded, onToggle }) => {
  const config = {
    critical: {
      border: 'border-rose-900/60',
      bg: 'bg-rose-950/15',
      badge: 'bg-rose-950 text-rose-300 border-rose-800',
      badgeLabel: 'High',
      icon: ShieldAlert,
      iconColor: 'text-rose-400',
    },
    important: {
      border: 'border-amber-900/60',
      bg: 'bg-amber-950/15',
      badge: 'bg-amber-950 text-amber-300 border-amber-800',
      badgeLabel: 'Medium',
      icon: AlertTriangle,
      iconColor: 'text-amber-400',
    },
    advisory: {
      border: 'border-slate-800',
      bg: 'bg-slate-950/60',
      badge: 'bg-slate-900 text-slate-300 border-slate-700',
      badgeLabel: 'Low',
      icon: Info,
      iconColor: 'text-blue-400',
    },
  }[variant];

  const Icon = config.icon;

  return (
    <div className={`p-4 rounded-xl border ${config.border} ${config.bg} space-y-2.5`}>
      <div className="flex flex-col sm:flex-row sm:items-start justify-between gap-2">
        <div className="flex items-start gap-2.5">
          <Icon className={`w-4 h-4 mt-0.5 shrink-0 ${config.iconColor}`} />
          <div className="space-y-1">
            <div className="flex items-center gap-2 flex-wrap">
              <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold border ${config.badge}`}>
                {config.badgeLabel}
              </span>
              <span className="text-xs font-bold text-white">
                {issue.column ? `Column: ${issue.column}` : 'Whole Dataset'}
              </span>
            </div>
            <p className="text-xs text-slate-300 leading-relaxed">{issue.description}</p>
          </div>
        </div>

        <button
          onClick={onToggle}
          className="text-[11px] text-slate-400 hover:text-slate-200 flex items-center gap-1 shrink-0 self-end sm:self-auto cursor-pointer"
        >
          <span>{isExpanded ? 'Hide Details' : 'Details'}</span>
          {isExpanded ? <ChevronUp className="w-3.5 h-3.5" /> : <ChevronDown className="w-3.5 h-3.5" />}
        </button>
      </div>

      {issue.suggested_remedy && (
        <div className="p-2.5 rounded-lg bg-slate-900/70 border border-slate-800/80 text-xs flex items-center gap-2 text-slate-300">
          <Sparkles className="w-3.5 h-3.5 text-cyan-400 shrink-0" />
          <span>
            <strong className="text-white">Suggested fix: </strong>
            {issue.suggested_remedy}
          </span>
        </div>
      )}

      {isExpanded && (
        <div className="p-3 rounded-lg bg-slate-950 border border-slate-800 space-y-1.5 text-[11px] font-mono text-slate-400">
          {issue.metric && <div>Metric: {issue.metric}</div>}
          {issue.observed_value !== undefined && <div>Observed: {String(issue.observed_value)}</div>}
          {issue.threshold !== undefined && <div>Threshold: {String(issue.threshold)}</div>}
          {issue.evidence && <div>Details: {issue.evidence}</div>}
        </div>
      )}
    </div>
  );
};

export default DatasetHealthPage;
