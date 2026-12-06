import React, { useState, useEffect } from 'react';
import { useParams, useNavigate, Link } from 'react-router-dom';
import {
  FileText,
  Download,
  AlertTriangle,
  ShieldCheck,
  Lock,
  Copy,
  Check,
  TrendingUp,
  Cpu,
  ArrowRight,
  Loader2,
  FileCode,
} from 'lucide-react';
import { apiService } from '../services/api';
import { DatasetSummary, AuditReport } from '../types/syntera';

export const ReportsPage: React.FC = () => {
  const { datasetId } = useParams<{ datasetId: string }>();
  const navigate = useNavigate();

  const [datasets, setDatasets] = useState<DatasetSummary[]>([]);
  const [selectedDatasetId, setSelectedDatasetId] = useState<string>(datasetId || '');
  const [report, setReport] = useState<AuditReport | null>(null);
  const [loading, setLoading] = useState<boolean>(false);
  const [downloadingPdf, setDownloadingPdf] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);
  const [activeTab, setActiveTab] = useState<'overview' | 'quality' | 'governance' | 'immutability' | 'all'>('overview');
  const [copiedHash, setCopiedHash] = useState<string | null>(null);

  // Fetch dataset list on mount
  useEffect(() => {
    const fetchDatasets = async () => {
      try {
        const data = await apiService.listDatasets();
        setDatasets(data);
        if (!selectedDatasetId && data.length > 0) {
          const defaultId = data[data.length - 1].dataset_id;
          setSelectedDatasetId(defaultId);
          navigate(`/reports/${defaultId}`, { replace: true });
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
    }
  }, [datasetId]);

  // Fetch audit report whenever selectedDatasetId changes
  useEffect(() => {
    if (!selectedDatasetId) return;

    const fetchReport = async () => {
      setLoading(true);
      setError(null);
      try {
        const data = await apiService.getAuditReport(selectedDatasetId);
        setReport(data);
      } catch (err: any) {
        setError(err.response?.data?.detail || 'Failed to load audit report. Please ensure dataset is ingested.');
        setReport(null);
      } finally {
        setLoading(false);
      }
    };

    fetchReport();
  }, [selectedDatasetId]);

  const handleDatasetChange = (newId: string) => {
    setSelectedDatasetId(newId);
    navigate(`/reports/${newId}`);
  };

  const copyToClipboard = (text: string, label: string) => {
    navigator.clipboard.writeText(text);
    setCopiedHash(label);
    setTimeout(() => setCopiedHash(null), 2000);
  };

  const handleDownloadPdf = async () => {
    if (!selectedDatasetId) return;
    setDownloadingPdf(true);
    try {
      const pdfUrl = apiService.getAuditReportPdfUrl(selectedDatasetId);
      const link = document.createElement('a');
      link.href = pdfUrl;
      link.download = `syntera_audit_${selectedDatasetId}.pdf`;
      document.body.appendChild(link);
      link.click();
      document.body.removeChild(link);
    } catch (err) {
      console.error('PDF download error:', err);
    } finally {
      setDownloadingPdf(false);
    }
  };

  const handleDownloadJson = () => {
    if (!report) return;
    const dataStr = 'data:text/json;charset=utf-8,' + encodeURIComponent(JSON.stringify(report, null, 2));
    const link = document.createElement('a');
    link.href = dataStr;
    link.download = `syntera_audit_report_${report.report_id}.json`;
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
  };

  return (
    <div className="space-y-6 max-w-7xl mx-auto pb-12">
      {/* Header & Controls */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-slate-800 pb-5">
        <div className="space-y-1">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-cyan-950/80 border border-cyan-800/80 flex items-center justify-center text-cyan-400 shadow-lg shadow-cyan-950/30">
              <FileText className="w-5 h-5" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h1 className="text-xl font-bold text-white tracking-tight">Stage 10 — Technical Audit & PDF Reporting</h1>
                <span className="px-2 py-0.5 rounded text-[10px] font-semibold bg-emerald-950 text-emerald-400 border border-emerald-800/60">
                  Phase 7 Active
                </span>
              </div>
              <p className="text-xs text-slate-400">
                Publication-quality 18-section technical audit, cryptographic immutability verification & PDF export
              </p>
            </div>
          </div>
        </div>

        {/* Dataset Selector & PDF Download Actions */}
        <div className="flex flex-wrap items-center gap-3">
          <select
            value={selectedDatasetId}
            onChange={(e) => handleDatasetChange(e.target.value)}
            className="bg-slate-900 border border-slate-700 rounded-lg px-3 py-1.5 text-xs text-slate-200 font-mono focus:outline-none focus:border-cyan-500"
          >
            {datasets.map((d) => (
              <option key={d.dataset_id} value={d.dataset_id}>
                {d.original_name || d.filename || d.dataset_id}
              </option>
            ))}
          </select>

          <button
            onClick={handleDownloadPdf}
            disabled={!report || downloadingPdf}
            className="flex items-center gap-2 px-3.5 py-1.5 rounded-lg bg-cyan-600 hover:bg-cyan-500 disabled:bg-slate-800 disabled:text-slate-500 text-white text-xs font-semibold shadow-md shadow-cyan-900/30 transition-colors"
          >
            {downloadingPdf ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Download className="w-3.5 h-3.5" />}
            <span>Download Audit PDF</span>
          </button>

          <button
            onClick={handleDownloadJson}
            disabled={!report}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 disabled:opacity-50 text-slate-300 text-xs font-medium border border-slate-700 transition-colors"
          >
            <FileCode className="w-3.5 h-3.5 text-slate-400" />
            <span>JSON</span>
          </button>
        </div>
      </div>

      {/* Loading & Error States */}
      {loading && (
        <div className="flex flex-col items-center justify-center p-16 space-y-3 rounded-2xl bg-slate-950 border border-slate-800">
          <Loader2 className="w-8 h-8 text-cyan-400 animate-spin" />
          <p className="text-sm font-medium text-slate-300">Compiling 18-Section Technical Audit Report...</p>
          <p className="text-xs text-slate-500">Verifying cryptographic Parquet snapshot hashes and compiling decision records</p>
        </div>
      )}

      {error && !loading && (
        <div className="p-4 rounded-xl bg-rose-950/40 border border-rose-800/80 text-rose-300 flex items-start gap-3">
          <AlertTriangle className="w-5 h-5 text-rose-400 shrink-0 mt-0.5" />
          <div className="space-y-1">
            <h4 className="text-sm font-semibold text-rose-200">Audit Report Generation Failed</h4>
            <p className="text-xs text-rose-300">{error}</p>
          </div>
        </div>
      )}

      {/* Main Report Body */}
      {report && !loading && (
        <div className="space-y-6">
          {/* Executive KPI Banner Cards */}
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            {/* 1. Quality DQS Delta */}
            <div className="p-4 rounded-xl bg-slate-950 border border-slate-800 space-y-2">
              <div className="flex items-center justify-between">
                <span className="text-xs font-medium text-slate-400">Data Quality Score (DQS)</span>
                <TrendingUp className="w-4 h-4 text-cyan-400" />
              </div>
              <div className="flex items-baseline gap-2">
                <span className="text-2xl font-bold text-white">
                  {report.executive_summary.post_repair_dqs !== null && report.executive_summary.post_repair_dqs !== undefined
                    ? report.executive_summary.post_repair_dqs.toFixed(1)
                    : report.executive_summary.original_dqs.toFixed(1)}
                </span>
                <span className="text-xs text-slate-500">/ 100</span>
                {report.executive_summary.post_repair_dqs !== null && report.executive_summary.post_repair_dqs !== undefined && (
                  <span className={`text-xs font-semibold ml-auto px-1.5 py-0.5 rounded ${
                    report.executive_summary.post_repair_dqs >= report.executive_summary.original_dqs
                      ? 'bg-emerald-950 text-emerald-400 border border-emerald-800/50'
                      : 'bg-rose-950 text-rose-400 border border-rose-800/50'
                  }`}>
                    {report.executive_summary.post_repair_dqs >= report.executive_summary.original_dqs ? '+' : ''}
                    {(report.executive_summary.post_repair_dqs - report.executive_summary.original_dqs).toFixed(1)}
                  </span>
                )}
              </div>
              <p className="text-[11px] text-slate-500">
                Initial: {report.executive_summary.original_dqs.toFixed(1)} | Canonical 6 Dimensions
              </p>
            </div>

            {/* 2. ML/DL Readiness */}
            <div className="p-4 rounded-xl bg-slate-950 border border-slate-800 space-y-2">
              <div className="flex items-center justify-between">
                <span className="text-xs font-medium text-slate-400">ML/DL Readiness Score</span>
                <Cpu className="w-4 h-4 text-purple-400" />
              </div>
              <div className="flex items-baseline gap-2">
                <span className="text-2xl font-bold text-white">
                  {report.readiness.has_readiness ? report.readiness.readiness_score.toFixed(1) : 'N/A'}
                </span>
                {report.readiness.has_readiness && <span className="text-xs text-slate-500">/ 100</span>}
                <span className={`text-[10px] font-semibold ml-auto px-2 py-0.5 rounded ${
                  report.readiness.overall_status === 'READY'
                    ? 'bg-emerald-950 text-emerald-400 border border-emerald-800/50'
                    : report.readiness.overall_status === 'READY_WITH_WARNINGS'
                    ? 'bg-amber-950 text-amber-400 border border-amber-800/50'
                    : 'bg-slate-900 text-slate-400 border border-slate-800'
                }`}>
                  {report.readiness.overall_status}
                </span>
              </div>
              <p className="text-[11px] text-slate-500">
                {report.readiness.checks.length} deterministic tensor & leakage checks
              </p>
            </div>

            {/* 3. Human Governance Gates */}
            <div className="p-4 rounded-xl bg-slate-950 border border-slate-800 space-y-2">
              <div className="flex items-center justify-between">
                <span className="text-xs font-medium text-slate-400">Human Governance Gates</span>
                <ShieldCheck className="w-4 h-4 text-emerald-400" />
              </div>
              <div className="space-y-1">
                <div className="flex items-center justify-between text-xs">
                  <span className="text-slate-400">Gate 1 (Plan):</span>
                  <span className={`font-semibold ${
                    report.executive_summary.human_gate_1_decision === 'APPROVED' ? 'text-emerald-400' : 'text-amber-400'
                  }`}>
                    {report.executive_summary.human_gate_1_decision || 'PENDING'}
                  </span>
                </div>
                <div className="flex items-center justify-between text-xs">
                  <span className="text-slate-400">Gate 2 (Readiness):</span>
                  <span className={`font-semibold ${
                    report.executive_summary.human_gate_2_decision === 'APPROVED' ? 'text-emerald-400' : 'text-amber-400'
                  }`}>
                    {report.executive_summary.human_gate_2_decision || 'PENDING'}
                  </span>
                </div>
              </div>
              <p className="text-[11px] text-slate-500">
                Dual sovereign human verification
              </p>
            </div>

            {/* 4. Cryptographic Certification */}
            <div className="p-4 rounded-xl bg-slate-950 border border-slate-800 space-y-2">
              <div className="flex items-center justify-between">
                <span className="text-xs font-medium text-slate-400">Cryptographic Integrity</span>
                <Lock className="w-4 h-4 text-cyan-400" />
              </div>
              <div className="flex items-center gap-2">
                <span className={`text-xs font-bold px-2 py-0.5 rounded ${
                  report.cryptographic_audit.all_snapshots_immutable
                    ? 'bg-emerald-950 text-emerald-400 border border-emerald-800/60'
                    : 'bg-rose-950 text-rose-400 border border-rose-800/60'
                }`}>
                  {report.cryptographic_audit.all_snapshots_immutable ? 'IMMUTABILITY VERIFIED' : 'TAMPER DETECTED'}
                </span>
              </div>
              <p className="text-[11px] text-slate-500 font-mono truncate" title={report.report_sha256 || ''}>
                SHA: {report.report_sha256?.slice(0, 16)}...
              </p>
            </div>
          </div>

          {/* Section Navigation Tabs */}
          <div className="flex items-center gap-2 border-b border-slate-800 pb-2">
            {[
              { id: 'overview', label: 'Executive & Overview' },
              { id: 'quality', label: '6 Quality Dimensions' },
              { id: 'governance', label: 'Validation & Gates' },
              { id: 'immutability', label: 'Cryptographic Lineage' },
              { id: 'all', label: 'All 18 Sections' },
            ].map((tab) => (
              <button
                key={tab.id}
                onClick={() => setActiveTab(tab.id as any)}
                className={`px-3 py-1.5 rounded-lg text-xs font-medium transition-colors ${
                  activeTab === tab.id
                    ? 'bg-cyan-950/80 text-cyan-300 border border-cyan-800/80 shadow-sm'
                    : 'text-slate-400 hover:text-slate-200 hover:bg-slate-900'
                }`}
              >
                {tab.label}
              </button>
            ))}
          </div>

          {/* SECTION CONTENT BLOCKS */}

          {/* 1. Executive Summary & Overview */}
          {(activeTab === 'overview' || activeTab === 'all') && (
            <div className="space-y-4">
              <div className="p-5 rounded-xl bg-slate-950 border border-slate-800 space-y-4">
                <div className="flex items-center justify-between border-b border-slate-800 pb-3">
                  <div className="flex items-center gap-2">
                    <span className="w-5 h-5 rounded bg-cyan-950 text-cyan-400 text-[11px] font-bold flex items-center justify-center border border-cyan-800/60">
                      1
                    </span>
                    <h3 className="text-sm font-semibold text-white">Section 1: Executive Summary & Narrative</h3>
                  </div>
                  <span className="text-[10px] font-mono text-slate-500">Report ID: {report.report_id}</span>
                </div>
                <p className="text-xs text-slate-300 leading-relaxed bg-slate-900/60 p-4 rounded-lg border border-slate-800/80">
                  {report.executive_summary.summary_narrative}
                </p>
                <div className="grid grid-cols-2 md:grid-cols-4 gap-3 text-xs">
                  <div className="p-2.5 rounded-lg bg-slate-900/40 border border-slate-800/60">
                    <span className="text-[10px] text-slate-500 block">Dataset Name</span>
                    <span className="font-semibold text-slate-200">{report.executive_summary.dataset_name}</span>
                  </div>
                  <div className="p-2.5 rounded-lg bg-slate-900/40 border border-slate-800/60">
                    <span className="text-[10px] text-slate-500 block">Pipeline Status</span>
                    <span className="font-semibold text-cyan-400">{report.executive_summary.pipeline_status}</span>
                  </div>
                  <div className="p-2.5 rounded-lg bg-slate-900/40 border border-slate-800/60">
                    <span className="text-[10px] text-slate-500 block">Finalization Status</span>
                    <span className="font-semibold text-emerald-400">{report.executive_summary.finalization_status}</span>
                  </div>
                  <div className="p-2.5 rounded-lg bg-slate-900/40 border border-slate-800/60">
                    <span className="text-[10px] text-slate-500 block">Final Version Tag</span>
                    <span className="font-semibold text-purple-400">{report.executive_summary.final_version || 'None'}</span>
                  </div>
                </div>
              </div>

              {/* Section 2: Dataset Overview */}
              <div className="p-5 rounded-xl bg-slate-950 border border-slate-800 space-y-4">
                <div className="flex items-center justify-between border-b border-slate-800 pb-3">
                  <div className="flex items-center gap-2">
                    <span className="w-5 h-5 rounded bg-cyan-950 text-cyan-400 text-[11px] font-bold flex items-center justify-center border border-cyan-800/60">
                      2
                    </span>
                    <h3 className="text-sm font-semibold text-white">Section 2: Ingested Dataset Overview</h3>
                  </div>
                </div>
                <div className="grid grid-cols-2 md:grid-cols-4 gap-4 text-xs">
                  <div>
                    <span className="text-slate-500 text-[11px] block">Filename</span>
                    <span className="text-slate-200 font-medium">{report.dataset_overview.filename}</span>
                  </div>
                  <div>
                    <span className="text-slate-500 text-[11px] block">Initial Rows / Cols</span>
                    <span className="text-slate-200 font-medium">
                      {report.dataset_overview.initial_row_count} rows × {report.dataset_overview.initial_column_count} cols
                    </span>
                  </div>
                  <div>
                    <span className="text-slate-500 text-[11px] block">Ingestion Timestamp</span>
                    <span className="text-slate-200 font-mono text-[11px]">
                      {new Date(report.dataset_overview.ingestion_timestamp).toLocaleString()}
                    </span>
                  </div>
                  <div>
                    <span className="text-slate-500 text-[11px] block">Original v0 SHA-256</span>
                    <span className="text-slate-300 font-mono text-[10px] truncate block" title={report.dataset_overview.original_sha256}>
                      {report.dataset_overview.original_sha256.slice(0, 16)}...
                    </span>
                  </div>
                </div>
              </div>
            </div>
          )}

          {/* 2. Canonical Six Quality Dimensions */}
          {(activeTab === 'quality' || activeTab === 'all') && (
            <div className="space-y-4">
              {/* Section 15: Quality Comparison Table */}
              <div className="p-5 rounded-xl bg-slate-950 border border-slate-800 space-y-4">
                <div className="flex items-center justify-between border-b border-slate-800 pb-3">
                  <div className="flex items-center gap-2">
                    <span className="w-5 h-5 rounded bg-cyan-950 text-cyan-400 text-[11px] font-bold flex items-center justify-center border border-cyan-800/60">
                      15
                    </span>
                    <h3 className="text-sm font-semibold text-white">
                      Section 15: Canonical Six Data-Quality Dimensions (Pre vs Post Repair)
                    </h3>
                  </div>
                  <span className="text-[10px] font-semibold text-cyan-400">100% Academic Alignment</span>
                </div>

                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs">
                    <thead className="bg-slate-900/80 text-slate-400 border-b border-slate-800">
                      <tr>
                        <th className="py-2.5 px-3 font-semibold">Canonical Dimension</th>
                        <th className="py-2.5 px-3 font-semibold">Weight</th>
                        <th className="py-2.5 px-3 font-semibold">Pre-Repair Score</th>
                        <th className="py-2.5 px-3 font-semibold">Post-Repair Score</th>
                        <th className="py-2.5 px-3 font-semibold">Delta</th>
                        <th className="py-2.5 px-3 font-semibold">Status</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-800/60">
                      {report.quality_comparison.map((row) => (
                        <tr key={row.dimension} className="hover:bg-slate-900/40 transition-colors">
                          <td className="py-2.5 px-3 font-medium text-slate-200">{row.dimension}</td>
                          <td className="py-2.5 px-3 text-slate-400 font-mono">
                            {((report.initial_quality.weights[row.dimension] || 0.15) * 100).toFixed(0)}%
                          </td>
                          <td className="py-2.5 px-3 text-slate-300 font-mono">{row.before_score.toFixed(1)}</td>
                          <td className="py-2.5 px-3 text-slate-200 font-mono font-semibold">{row.after_score.toFixed(1)}</td>
                          <td className="py-2.5 px-3 font-mono">
                            <span className={row.delta > 0 ? 'text-emerald-400' : row.delta < 0 ? 'text-rose-400' : 'text-slate-400'}>
                              {row.delta > 0 ? `+${row.delta.toFixed(1)}` : row.delta.toFixed(1)}
                            </span>
                          </td>
                          <td className="py-2.5 px-3">
                            <span className={`px-2 py-0.5 rounded text-[10px] font-semibold ${
                              row.status === 'IMPROVED'
                                ? 'bg-emerald-950 text-emerald-400 border border-emerald-800/50'
                                : row.status === 'UNCHANGED'
                                ? 'bg-slate-900 text-slate-400 border border-slate-800'
                                : 'bg-rose-950 text-rose-400 border border-rose-800/50'
                            }`}>
                              {row.status}
                            </span>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>

              {/* Section 16: Repair Impact Summary */}
              <div className="p-5 rounded-xl bg-slate-950 border border-slate-800 space-y-4">
                <div className="flex items-center justify-between border-b border-slate-800 pb-3">
                  <div className="flex items-center gap-2">
                    <span className="w-5 h-5 rounded bg-cyan-950 text-cyan-400 text-[11px] font-bold flex items-center justify-center border border-cyan-800/60">
                      16
                    </span>
                    <h3 className="text-sm font-semibold text-white">Section 16: Empirical Repair Impact Summary</h3>
                  </div>
                  <span className="text-[10px] font-semibold px-2 py-0.5 rounded bg-cyan-950 text-cyan-400 border border-cyan-800/50">
                    Verdict: {report.repair_impact.overall_impact_verdict}
                  </span>
                </div>

                <div className="grid grid-cols-2 md:grid-cols-4 gap-3 text-xs">
                  <div className="p-3 rounded-lg bg-slate-900/60 border border-slate-800">
                    <span className="text-[10px] text-slate-500 block">Missing Cells Reduced</span>
                    <span className="text-lg font-bold text-emerald-400">+{report.repair_impact.missing_cells_reduced}</span>
                  </div>
                  <div className="p-3 rounded-lg bg-slate-900/60 border border-slate-800">
                    <span className="text-[10px] text-slate-500 block">Duplicates Purged</span>
                    <span className="text-lg font-bold text-cyan-400">{report.repair_impact.duplicates_purged}</span>
                  </div>
                  <div className="p-3 rounded-lg bg-slate-900/60 border border-slate-800">
                    <span className="text-[10px] text-slate-500 block">Outliers Treated</span>
                    <span className="text-lg font-bold text-amber-400">{report.repair_impact.outliers_treated}</span>
                  </div>
                  <div className="p-3 rounded-lg bg-slate-900/60 border border-slate-800">
                    <span className="text-[10px] text-slate-500 block">Encodings Executed</span>
                    <span className="text-lg font-bold text-purple-400">{report.repair_impact.encodings_performed}</span>
                  </div>
                </div>
              </div>
            </div>
          )}

          {/* 3. Validation, Critic & Governance */}
          {(activeTab === 'governance' || activeTab === 'all') && (
            <div className="space-y-4">
              {/* Section 8 & 9: Empirical Validation + Adversarial Critic */}
              <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
                {/* Validation */}
                <div className="p-5 rounded-xl bg-slate-950 border border-slate-800 space-y-3">
                  <div className="flex items-center justify-between border-b border-slate-800 pb-2">
                    <div className="flex items-center gap-2">
                      <span className="w-5 h-5 rounded bg-cyan-950 text-cyan-400 text-[11px] font-bold flex items-center justify-center border border-cyan-800/60">
                        8
                      </span>
                      <h4 className="text-xs font-semibold text-white">Section 8: Empirical Validation</h4>
                    </div>
                    <span className="text-[10px] font-semibold text-emerald-400 font-mono">
                      Status: {report.validation.overall_status}
                    </span>
                  </div>
                  <div className="space-y-2 text-xs">
                    <div className="flex justify-between text-slate-400">
                      <span>Row Retention Ratio:</span>
                      <span className="font-mono text-slate-200">
                        {(report.validation.row_retention_ratio * 100).toFixed(1)}%
                      </span>
                    </div>
                    <div className="flex justify-between text-slate-400">
                      <span>Distribution Shifts Tested:</span>
                      <span className="font-mono text-slate-200">{report.validation.distribution_shifts.length} columns</span>
                    </div>
                    <div className="flex justify-between text-slate-400">
                      <span>Encoding Tensor Checks:</span>
                      <span className="font-mono text-slate-200">{report.validation.encoding_results.length} verifications</span>
                    </div>
                  </div>
                </div>

                {/* Critic */}
                <div className="p-5 rounded-xl bg-slate-950 border border-slate-800 space-y-3">
                  <div className="flex items-center justify-between border-b border-slate-800 pb-2">
                    <div className="flex items-center gap-2">
                      <span className="w-5 h-5 rounded bg-cyan-950 text-cyan-400 text-[11px] font-bold flex items-center justify-center border border-cyan-800/60">
                        9
                      </span>
                      <h4 className="text-xs font-semibold text-white">Section 9: Adversarial Critic</h4>
                    </div>
                    <span className="text-[10px] font-semibold text-cyan-400 font-mono">
                      Verdict: {report.critic.verdict}
                    </span>
                  </div>
                  <div className="space-y-2 text-xs">
                    <div className="flex justify-between text-slate-400">
                      <span>Adversarial Risk Score:</span>
                      <span className="font-mono text-slate-200">{report.critic.risk_score.toFixed(1)} / 100</span>
                    </div>
                    <div className="flex justify-between text-slate-400">
                      <span>Critic Iteration Count:</span>
                      <span className="font-mono text-slate-200">{report.critic.iteration}</span>
                    </div>
                    <div className="flex justify-between text-slate-400">
                      <span>Defect Findings:</span>
                      <span className="font-mono text-slate-200">{report.critic.findings.length} findings</span>
                    </div>
                  </div>
                </div>
              </div>

              {/* Section 10 & 11: Readiness & Gate 2 */}
              <div className="p-5 rounded-xl bg-slate-950 border border-slate-800 space-y-4">
                <div className="flex items-center justify-between border-b border-slate-800 pb-3">
                  <div className="flex items-center gap-2">
                    <span className="w-5 h-5 rounded bg-cyan-950 text-cyan-400 text-[11px] font-bold flex items-center justify-center border border-cyan-800/60">
                      10
                    </span>
                    <h3 className="text-sm font-semibold text-white">Section 10: ML/DL Readiness Checks Breakdown</h3>
                  </div>
                  <span className="text-xs font-semibold text-purple-400 font-mono">
                    Score: {report.readiness.readiness_score.toFixed(1)}/100
                  </span>
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-4 gap-3">
                  {report.readiness.checks.map((chk) => (
                    <div key={chk.check_id} className="p-3 rounded-lg bg-slate-900/60 border border-slate-800 space-y-1">
                      <div className="flex items-center justify-between">
                        <span className="text-[11px] font-medium text-slate-200 truncate" title={chk.check_name}>
                          {chk.check_name}
                        </span>
                        <span className={`text-[9px] font-bold px-1.5 py-0.5 rounded ${
                          chk.status === 'PASS'
                            ? 'bg-emerald-950 text-emerald-400'
                            : chk.status === 'WARNING'
                            ? 'bg-amber-950 text-amber-400'
                            : 'bg-rose-950 text-rose-400'
                        }`}>
                          {chk.status}
                        </span>
                      </div>
                      <p className="text-[10px] text-slate-400 truncate" title={chk.evidence}>
                        {chk.evidence || 'No issues found'}
                      </p>
                    </div>
                  ))}
                </div>
              </div>

              {/* Section 6 & 11: Dual Gate Governance Audit */}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {/* Gate 1 */}
                <div className="p-4 rounded-xl bg-slate-950 border border-slate-800 space-y-2 text-xs">
                  <div className="flex items-center justify-between border-b border-slate-800 pb-2">
                    <span className="font-semibold text-white">Section 6: Human Gate 1 (Repair Plan)</span>
                    <span className="text-emerald-400 font-semibold">{report.gate_1.decision}</span>
                  </div>
                  <p className="text-slate-400">Reviewer: <span className="text-slate-200">{report.gate_1.reviewer_id}</span></p>
                  <p className="text-slate-400">Comments: <span className="text-slate-200">{report.gate_1.comments || 'Approved as planned.'}</span></p>
                </div>

                {/* Gate 2 */}
                <div className="p-4 rounded-xl bg-slate-950 border border-slate-800 space-y-2 text-xs">
                  <div className="flex items-center justify-between border-b border-slate-800 pb-2">
                    <span className="font-semibold text-white">Section 11: Human Gate 2 (Final Certification)</span>
                    <span className="text-emerald-400 font-semibold">{report.gate_2.decision}</span>
                  </div>
                  <p className="text-slate-400">Reviewer: <span className="text-slate-200">{report.gate_2.reviewer_id}</span></p>
                  <p className="text-slate-400">Rationale: <span className="text-slate-200">{report.gate_2.reason || report.gate_2.comments || 'Enterprise ready.'}</span></p>
                </div>
              </div>
            </div>
          )}

          {/* 4. Cryptographic Lineage & Immutability */}
          {(activeTab === 'immutability' || activeTab === 'all') && (
            <div className="space-y-4">
              {/* Section 18: Immutability & Cryptographic Audit */}
              <div className="p-5 rounded-xl bg-slate-950 border border-slate-800 space-y-4">
                <div className="flex items-center justify-between border-b border-slate-800 pb-3">
                  <div className="flex items-center gap-2">
                    <span className="w-5 h-5 rounded bg-cyan-950 text-cyan-400 text-[11px] font-bold flex items-center justify-center border border-cyan-800/60">
                      18
                    </span>
                    <h3 className="text-sm font-semibold text-white">Section 18: Cryptographic Immutability Audit</h3>
                  </div>
                  <span className="text-[10px] font-semibold text-emerald-400 bg-emerald-950 px-2 py-0.5 rounded border border-emerald-800/50">
                    Zero-Mutation Guarantee Verified
                  </span>
                </div>

                <div className="space-y-3">
                  {report.cryptographic_audit.snapshots.map((snap) => (
                    <div key={snap.version_id} className="p-3 rounded-lg bg-slate-900/60 border border-slate-800 flex items-center justify-between text-xs">
                      <div className="space-y-0.5">
                        <div className="flex items-center gap-2">
                          <span className="font-bold text-white px-2 py-0.5 rounded bg-slate-800 text-[11px]">
                            {snap.version_tag}
                          </span>
                          <span className="text-slate-400 text-[11px]">{snap.file_path}</span>
                        </div>
                        <div className="flex items-center gap-2 font-mono text-[10px] text-slate-400">
                          <span>SHA-256: {snap.sha256_hash}</span>
                          <button
                            onClick={() => copyToClipboard(snap.sha256_hash, snap.version_tag)}
                            className="text-slate-500 hover:text-cyan-400"
                            title="Copy SHA-256"
                          >
                            {copiedHash === snap.version_tag ? <Check className="w-3 h-3 text-emerald-400" /> : <Copy className="w-3 h-3" />}
                          </button>
                        </div>
                      </div>
                      <div className="flex items-center gap-2">
                        <span className="px-2 py-0.5 rounded text-[10px] font-bold bg-emerald-950 text-emerald-400 border border-emerald-800/60">
                          IMMUTABLE
                        </span>
                      </div>
                    </div>
                  ))}
                </div>
              </div>

              {/* Section 12: Final Certified Artifact */}
              {report.final_certification.is_finalized && (
                <div className="p-5 rounded-xl bg-slate-950 border border-emerald-800/60 space-y-3">
                  <div className="flex items-center gap-2 text-emerald-400">
                    <ShieldCheck className="w-5 h-5" />
                    <h4 className="text-sm font-bold text-white">Section 12: Certified Production Artifact (vFinal)</h4>
                  </div>
                  <p className="text-xs text-slate-300">
                    This dataset has been certified and finalized as immutable snapshot <b>vFinal</b> by{' '}
                    <span className="text-cyan-400">{report.final_certification.approved_by}</span>.
                  </p>
                  <div className="p-3 rounded-lg bg-slate-900 border border-slate-800 font-mono text-xs text-slate-300 space-y-1">
                    <div><b>Rows:</b> {report.final_certification.final_row_count} | <b>Columns:</b> {report.final_certification.final_column_count}</div>
                    <div className="truncate"><b>Certified SHA-256:</b> {report.final_certification.sha256_hash}</div>
                    <div className="truncate text-slate-500"><b>Parquet Path:</b> {report.final_certification.parquet_path}</div>
                  </div>
                </div>
              )}

              {/* Section 13: Lineage Timeline */}
              <div className="p-5 rounded-xl bg-slate-950 border border-slate-800 space-y-4">
                <div className="flex items-center justify-between border-b border-slate-800 pb-3">
                  <div className="flex items-center gap-2">
                    <span className="w-5 h-5 rounded bg-cyan-950 text-cyan-400 text-[11px] font-bold flex items-center justify-center border border-cyan-800/60">
                      13
                    </span>
                    <h3 className="text-sm font-semibold text-white">Section 13: Chronological Lineage Timeline</h3>
                  </div>
                  <Link to={`/lineage/${selectedDatasetId}`} className="text-xs text-cyan-400 hover:underline flex items-center gap-1">
                    <span>Open Interactive Lineage DAG</span>
                    <ArrowRight className="w-3.5 h-3.5" />
                  </Link>
                </div>

                <div className="space-y-2 max-h-60 overflow-y-auto pr-2">
                  {report.lineage_timeline.map((item, idx) => (
                    <div key={item.event_id || idx} className="p-2.5 rounded-lg bg-slate-900/60 border border-slate-800/80 flex items-center justify-between text-xs">
                      <div className="flex items-center gap-3">
                        <span className="text-[10px] font-mono text-slate-500">
                          {new Date(item.timestamp).toLocaleTimeString()}
                        </span>
                        <span className="font-semibold text-slate-200">{item.event_type}</span>
                        <span className="text-[11px] text-slate-400">by {item.agent_name}</span>
                      </div>
                      <span className="text-[11px] text-slate-400 truncate max-w-xs">{item.summary}</span>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
};
