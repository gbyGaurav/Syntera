import React, { useState, useEffect } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import {
  ShieldAlert,
  AlertTriangle,
  Info,
  XCircle,
  ArrowRight,
  Filter,
  Loader2,
} from 'lucide-react';
import { apiService } from '../services/api';
import { DatasetSummary, QualityIssue, QualityReport, RiskLevel } from '../types/syntera';

export const QualityPage: React.FC = () => {
  const { datasetId: paramDatasetId } = useParams<{ datasetId?: string }>();
  const navigate = useNavigate();

  const [datasets, setDatasets] = useState<DatasetSummary[]>([]);
  const [selectedDatasetId, setSelectedDatasetId] = useState<string>(paramDatasetId || '');
  const [report, setReport] = useState<QualityReport | null>(null);
  const [loading, setLoading] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);

  // Filters
  const [severityFilter, setSeverityFilter] = useState<string>('ALL');
  const [dimensionFilter, setDimensionFilter] = useState<string>('ALL');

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
    if (!selectedDatasetId) return;

    const fetchReport = async () => {
      setLoading(true);
      setError(null);
      try {
        const data = await apiService.getQualityReport(selectedDatasetId);
        setReport(data);
      } catch (err: any) {
        const msg = err.response?.data?.detail || err.message || 'Failed to load quality report.';
        setError(msg);
        setReport(null);
      } finally {
        setLoading(false);
      }
    };

    fetchReport();
  }, [selectedDatasetId]);

  useEffect(() => {
    if (paramDatasetId && paramDatasetId !== selectedDatasetId) {
      setSelectedDatasetId(paramDatasetId);
    }
  }, [paramDatasetId]);

  const issuesList: QualityIssue[] = report ? report.issues : [];

  const formatDimensionName = (dim: string) => {
    switch (dim.toLowerCase()) {
      case 'completeness':
        return 'Completeness';
      case 'uniqueness':
        return 'Uniqueness';
      case 'validity':
        return 'Validity';
      case 'consistency':
        return 'Consistency';
      case 'accuracy_plausibility':
        return 'Accuracy / Plausibility';
      case 'integrity':
        return 'Integrity';
      default:
        return dim.replace(/_/g, ' ');
    }
  };

  const filteredIssues = issuesList.filter((issue) => {
    const matchesSeverity = severityFilter === 'ALL' || issue.severity.toUpperCase() === severityFilter.toUpperCase();
    const matchesDimension = dimensionFilter === 'ALL' || issue.dimension.toLowerCase() === dimensionFilter.toLowerCase();
    return matchesSeverity && matchesDimension;
  });

  const getScoreColor = (score: number) => {
    if (score >= 90) return 'text-emerald-400 border-emerald-500/50 bg-emerald-950/20';
    if (score >= 75) return 'text-cyan-400 border-cyan-500/50 bg-cyan-950/20';
    if (score >= 60) return 'text-amber-400 border-amber-500/50 bg-amber-950/20';
    return 'text-red-400 border-red-500/50 bg-red-950/20';
  };

  const getSeverityBadge = (severity: RiskLevel) => {
    switch (severity) {
      case 'CRITICAL':
        return (
          <span className="px-2 py-0.5 rounded text-[10px] font-bold bg-red-950 text-red-400 border border-red-800 flex items-center gap-1">
            <XCircle className="w-3 h-3" />
            CRITICAL
          </span>
        );
      case 'HIGH':
        return (
          <span className="px-2 py-0.5 rounded text-[10px] font-bold bg-orange-950 text-orange-400 border border-orange-800 flex items-center gap-1">
            <AlertTriangle className="w-3 h-3" />
            HIGH
          </span>
        );
      case 'MEDIUM':
        return (
          <span className="px-2 py-0.5 rounded text-[10px] font-semibold bg-amber-950 text-amber-400 border border-amber-800 flex items-center gap-1">
            <ShieldAlert className="w-3 h-3" />
            MEDIUM
          </span>
        );
      case 'LOW':
        return (
          <span className="px-2 py-0.5 rounded text-[10px] font-medium bg-blue-950 text-blue-400 border border-blue-800 flex items-center gap-1">
            <Info className="w-3 h-3" />
            LOW
          </span>
        );
    }
  };

  const dimensionsData = report
    ? [
        { name: 'Completeness', score: report.dimension_scores.completeness, weight: '25%', key: 'completeness' },
        { name: 'Uniqueness', score: report.dimension_scores.uniqueness, weight: '15%', key: 'uniqueness' },
        { name: 'Validity', score: report.dimension_scores.validity, weight: '20%', key: 'validity' },
        { name: 'Consistency', score: report.dimension_scores.consistency, weight: '15%', key: 'consistency' },
        { name: 'Accuracy / Plausibility', score: report.dimension_scores.accuracy_plausibility, weight: '15%', key: 'accuracy_plausibility' },
        { name: 'Integrity', score: report.dimension_scores.integrity, weight: '10%', key: 'integrity' },
      ]
    : [];

  return (
    <div className="space-y-6">
      {/* Header & Dataset Selector */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-slate-800 pb-4">
        <div>
          <h2 className="text-xl font-bold text-white flex items-center gap-2">
            <span>Stage 3 — Data Quality Assessment</span>
          </h2>
          <p className="text-xs text-slate-400">
            Explainable weighted 6-dimension scoring, threshold verification, and granular defect cataloging.
          </p>
        </div>

        <div className="flex items-center gap-3">
          <label className="text-xs text-slate-400 font-medium">Dataset:</label>
          <select
            value={selectedDatasetId}
            onChange={(e) => {
              setSelectedDatasetId(e.target.value);
              navigate(`/quality/${e.target.value}`);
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

      {loading ? (
        <div className="p-16 text-center text-xs text-slate-400 flex flex-col items-center justify-center gap-3">
          <Loader2 className="w-8 h-8 animate-spin text-cyan-400" />
          <span>Evaluating 6 dimensions of data quality and defect severity...</span>
        </div>
      ) : error ? (
        <div className="p-8 rounded-xl bg-red-950/40 border border-red-800 text-center space-y-2">
          <p className="text-sm font-semibold text-red-400">{error}</p>
          <p className="text-xs text-slate-400">Please select an existing dataset or upload a new one.</p>
        </div>
      ) : report ? (
        <div className="space-y-6">
          {/* Overall Quality Score Card */}
          <div className="p-6 rounded-2xl bg-slate-950 border border-slate-800 flex flex-col md:flex-row items-center justify-between gap-6">
            <div className="flex items-center gap-5">
              {/* Score Circular Badge */}
              <div
                className={`w-24 h-24 rounded-2xl border-2 flex flex-col items-center justify-center shrink-0 shadow-lg ${getScoreColor(
                  report.overall_score
                )}`}
              >
                <span className="text-3xl font-extrabold tracking-tight">{report.overall_score}</span>
                <span className="text-[10px] uppercase font-bold tracking-wider opacity-80">Score / 100</span>
              </div>

              <div className="space-y-1.5">
                <div className="flex items-center gap-2">
                  <h3 className="text-base font-bold text-white">Overall Data Quality Assessment</h3>
                  <span
                    className={`px-2 py-0.5 rounded text-[10px] font-bold uppercase tracking-wider ${
                      report.overall_score >= 90
                        ? 'bg-emerald-950 text-emerald-400 border border-emerald-800'
                        : report.overall_score >= 75
                        ? 'bg-cyan-950 text-cyan-400 border border-cyan-800'
                        : report.overall_score >= 60
                        ? 'bg-amber-950 text-amber-400 border border-amber-800'
                        : 'bg-red-950 text-red-400 border border-red-800'
                    }`}
                  >
                    {report.overall_score >= 90
                      ? 'Excellent'
                      : report.overall_score >= 75
                      ? 'Good'
                      : report.overall_score >= 60
                      ? 'Fair'
                      : 'Poor'}
                  </span>
                </div>
                <p className="text-xs text-slate-300 max-w-xl leading-relaxed">{report.summary_text}</p>
                <div className="flex items-center gap-4 text-xs text-slate-400 pt-1">
                  <span>
                    Defects Cataloged: <strong className="text-white">{report.issues.length}</strong>
                  </span>
                  <span>
                    Critical: <strong className="text-red-400">{report.critical_issues_count ?? 0}</strong>
                  </span>
                  <span>
                    High: <strong className="text-orange-400">{report.high_issues_count ?? 0}</strong>
                  </span>
                </div>
              </div>
            </div>

            <button
              onClick={() => navigate(`/profile/${report.dataset_id}`)}
              className="px-4 py-2 rounded-lg bg-slate-900 hover:bg-slate-800 border border-slate-700 text-slate-200 text-xs font-medium flex items-center gap-2 transition-colors shrink-0"
            >
              <span>View Data Profile</span>
              <ArrowRight className="w-3.5 h-3.5" />
            </button>
          </div>

          {/* 6 Dimension Cards */}
          <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-6 gap-3">
            {dimensionsData.map((dim) => (
              <div
                key={dim.name}
                className="p-4 rounded-xl bg-slate-950 border border-slate-800 flex flex-col justify-between space-y-2 hover:border-slate-700 transition-colors"
              >
                <div>
                  <div className="flex items-center justify-between text-[11px] text-slate-400">
                    <span className="font-semibold">{dim.name}</span>
                    <span className="text-slate-500 font-mono">{dim.weight}</span>
                  </div>
                  <div className="text-xl font-extrabold text-white mt-2">
                    {dim.score}
                    <span className="text-[10px] text-slate-500 font-normal ml-0.5">/100</span>
                  </div>
                </div>

                <div className="w-full h-1.5 rounded-full bg-slate-900 overflow-hidden">
                  <div
                    className={`h-full ${
                      dim.score >= 90 ? 'bg-emerald-500' : dim.score >= 75 ? 'bg-cyan-500' : dim.score >= 60 ? 'bg-amber-500' : 'bg-red-500'
                    }`}
                    style={{ width: `${Math.min(dim.score, 100)}%` }}
                  />
                </div>
              </div>
            ))}
          </div>

          {/* Quality Issues Catalog */}
          <div className="space-y-3">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
              <div className="flex items-center gap-2">
                <ShieldAlert className="w-4 h-4 text-amber-400" />
                <h3 className="text-sm font-bold text-white">Quality Issues Catalog</h3>
                <span className="text-xs text-slate-500">({filteredIssues.length} issues)</span>
              </div>

              {/* Filters */}
              <div className="flex items-center gap-2">
                <div className="flex items-center gap-1.5 text-xs text-slate-400">
                  <Filter className="w-3.5 h-3.5" />
                  <span>Filter:</span>
                </div>

                {/* Severity Filter */}
                <select
                  value={severityFilter}
                  onChange={(e) => setSeverityFilter(e.target.value)}
                  className="px-2.5 py-1 rounded-lg bg-slate-900 border border-slate-800 text-xs text-slate-300 focus:outline-none focus:border-cyan-500"
                >
                  <option value="ALL">All Severities</option>
                  <option value="CRITICAL">Critical</option>
                  <option value="HIGH">High</option>
                  <option value="MEDIUM">Medium</option>
                  <option value="LOW">Low</option>
                </select>

                {/* Dimension Filter */}
                <select
                  value={dimensionFilter}
                  onChange={(e) => setDimensionFilter(e.target.value)}
                  className="px-2.5 py-1 rounded-lg bg-slate-900 border border-slate-800 text-xs text-slate-300 focus:outline-none focus:border-cyan-500"
                >
                  <option value="ALL">All Dimensions</option>
                  <option value="completeness">Completeness</option>
                  <option value="uniqueness">Uniqueness</option>
                  <option value="validity">Validity</option>
                  <option value="consistency">Consistency</option>
                  <option value="accuracy_plausibility">Accuracy / Plausibility</option>
                  <option value="integrity">Integrity</option>
                </select>
              </div>
            </div>

            {filteredIssues.length === 0 ? (
              <div className="p-8 text-center text-xs text-slate-400 bg-slate-950 rounded-xl border border-slate-800">
                No quality issues match the selected filters.
              </div>
            ) : (
              <div className="overflow-x-auto rounded-xl border border-slate-800 bg-slate-950">
                <table className="w-full text-left text-xs">
                  <thead className="border-b border-slate-800 bg-slate-900/70 text-slate-400 font-medium">
                    <tr>
                      <th className="py-3 px-4">Severity</th>
                      <th className="py-3 px-4">Dimension</th>
                      <th className="py-3 px-4">Target Column</th>
                      <th className="py-3 px-4">Description & Impact</th>
                      <th className="py-3 px-4">Evidence & Threshold</th>
                      <th className="py-3 px-4">Suggested Remedy</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800 text-slate-300">
                    {filteredIssues.map((issue) => (
                      <tr key={issue.issue_id} className="hover:bg-slate-900/40 transition-colors">
                        <td className="py-3 px-4 whitespace-nowrap">{getSeverityBadge(issue.severity)}</td>
                        <td className="py-3 px-4 font-medium text-slate-300 whitespace-nowrap">
                          {formatDimensionName(issue.dimension)}
                        </td>
                        <td className="py-3 px-4 font-mono font-medium text-cyan-300 whitespace-nowrap">
                          {issue.column || <span className="text-slate-500">Dataset-level</span>}
                        </td>
                        <td className="py-3 px-4 max-w-xs">
                          <p className="text-white font-medium">{issue.description}</p>
                          {issue.affected_rows > 0 && (
                            <p className="text-[11px] text-slate-500 mt-0.5">
                              Impact: {issue.affected_rows} rows ({issue.affected_percentage}%)
                            </p>
                          )}
                        </td>
                        <td className="py-3 px-4 max-w-xs">
                          <div className="text-[11px] font-mono space-y-0.5">
                            {issue.metric && (
                              <div className="text-slate-400">
                                <span className="text-slate-500">metric:</span> {issue.metric}
                              </div>
                            )}
                            {issue.observed_value !== undefined && (
                              <div className="text-slate-300">
                                <span className="text-slate-500">observed:</span> {String(issue.observed_value)}
                                {issue.threshold !== undefined && (
                                  <span className="text-slate-500 ml-1">
                                    (threshold: {String(issue.threshold)})
                                  </span>
                                )}
                              </div>
                            )}
                            {issue.evidence && <p className="text-slate-400 text-[10px] italic">{issue.evidence}</p>}
                          </div>
                        </td>
                        <td className="py-3 px-4 max-w-xs text-slate-300 text-[11px]">
                          {issue.suggested_remedy || 'Review and determine repair strategy.'}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>

          {/* Phase 3 Navigation: Repair Planning & Human Gate 1 */}
          <div className="p-5 rounded-2xl bg-cyan-950/20 border border-cyan-800/60 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
            <div className="space-y-1">
              <div className="flex items-center gap-2 text-cyan-300 font-bold text-sm">
                <ArrowRight className="w-4 h-4 text-cyan-400" />
                <span>Stage 4 Ready — AI Repair Planning & Human Gate 1</span>
              </div>
              <p className="text-xs text-slate-400 max-w-2xl">
                The dataset has been ingested into immutable snapshot <code className="text-cyan-400 font-mono">v0</code>, profiled, and assessed.
                Proceed to generate explainable AI repair recommendations and submit Human Gate 1 approval.
              </p>
            </div>

            <button
              onClick={() => navigate(`/repair-plan/${report.dataset_id}`)}
              className="px-4 py-2 rounded-lg bg-cyan-600 hover:bg-cyan-500 text-slate-950 font-bold text-xs flex items-center gap-2 shrink-0 transition-colors shadow-lg shadow-cyan-950/50"
            >
              <span>Proceed to Repair Planning</span>
              <ArrowRight className="w-3.5 h-3.5" />
            </button>
          </div>
        </div>
      ) : (
        <div className="p-12 text-center text-xs text-slate-500 bg-slate-950 rounded-xl border border-slate-800">
          No quality report available. Select an ingested dataset above.
        </div>
      )}
    </div>
  );
};
export default QualityPage;
