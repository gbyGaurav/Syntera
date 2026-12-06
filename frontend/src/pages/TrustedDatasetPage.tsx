import React, { useState, useEffect } from 'react';
import { useParams, useNavigate, Link } from 'react-router-dom';
import {
  Award,
  CheckCircle2,
  Download,
  Copy,
  Check,
  TrendingUp,
  FileText,
  GitBranch,
  ArrowRight,
  UploadCloud,
  Loader2,
  Lock,
  ChevronDown,
  ChevronUp,
} from 'lucide-react';
import { apiService } from '../services/api';
import {
  DatasetSummary,
  FinalDatasetResponse,
  Gate2StatusResponse,
} from '../types/syntera';
import { WorkflowError } from '../components/common/WorkflowError';
import { WorkflowHeader } from '../components/common/WorkflowHeader';
import { getActiveDatasetId, setActiveDatasetId } from '../utils/workflow';

export const TrustedDatasetPage: React.FC = () => {
  const { datasetId: paramDatasetId } = useParams<{ datasetId?: string }>();
  const navigate = useNavigate();

  const [datasets, setDatasets] = useState<DatasetSummary[]>([]);
  const [selectedDatasetId, setSelectedDatasetId] = useState<string>(
    paramDatasetId || getActiveDatasetId() || ''
  );
  const [finalData, setFinalData] = useState<FinalDatasetResponse | null>(null);
  const [gate2Status, setGate2Status] = useState<Gate2StatusResponse | null>(null);
  const [datasetSummary, setDatasetSummary] = useState<DatasetSummary | null>(null);

  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);
  const [copiedSha, setCopiedSha] = useState<boolean>(false);
  const [showFingerprint, setShowFingerprint] = useState<boolean>(false);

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
      const [fdResult, gsResult, dsResult] = await Promise.allSettled([
        apiService.getFinalDataset(selectedDatasetId),
        apiService.getGate2Status(selectedDatasetId),
        apiService.getDataset(selectedDatasetId),
      ]);

      if (fdResult.status === 'fulfilled') setFinalData(fdResult.value);
      else setFinalData(null);

      if (gsResult.status === 'fulfilled') setGate2Status(gsResult.value);
      else setGate2Status(null);

      if (dsResult.status === 'fulfilled') setDatasetSummary(dsResult.value);
      else setDatasetSummary(null);
    } catch (err: any) {
      setError(err?.message || 'Failed to load final dataset status.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchData();
  }, [selectedDatasetId]);

  const copySha = (sha: string) => {
    navigator.clipboard.writeText(sha);
    setCopiedSha(true);
    setTimeout(() => setCopiedSha(false), 2000);
  };

  const isFinalized = Boolean(finalData || gate2Status?.is_finalized);
  const sha256 =
    finalData?.sha256_hash || gate2Status?.final_version_sha256 || datasetSummary?.sha256_hash || '';
  const rows = finalData?.row_count ?? datasetSummary?.row_count ?? 0;
  const cols = finalData?.column_count ?? datasetSummary?.column_count ?? 0;

  return (
    <div className="space-y-6">
      <WorkflowHeader
        currentStep={5}
        title="Download Clean Dataset"
        subtitle="Your cleaned, verified dataset is ready to export as CSV or Parquet."
        datasets={datasets}
        selectedDatasetId={selectedDatasetId}
        onDatasetChange={(id) => {
          setSelectedDatasetId(id);
          navigate(`/trusted/${id}`);
        }}
        onRefresh={fetchData}
        loading={loading}
      />

      {error && (
        <WorkflowError
          title="Notice"
          message={error}
          onRetry={fetchData}
          nextActionLabel="Back to Verify"
          nextActionTo={selectedDatasetId ? `/verify/${selectedDatasetId}` : '/upload'}
        />
      )}

      {loading ? (
        <div className="p-16 text-center text-xs text-slate-400 flex flex-col items-center justify-center gap-3 bg-slate-950/50 rounded-2xl border border-slate-800">
          <Loader2 className="w-8 h-8 text-emerald-500 animate-spin" />
          <span>Loading your clean dataset...</span>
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
      ) : !isFinalized ? (
        <div className="p-12 rounded-2xl bg-slate-950 border border-amber-900/60 text-center space-y-4">
          <div className="w-12 h-12 rounded-2xl bg-amber-950/60 border border-amber-800/80 flex items-center justify-center text-amber-400 mx-auto">
            <Lock className="w-6 h-6" />
          </div>
          <div className="space-y-1.5 max-w-md mx-auto">
            <h2 className="text-base font-bold text-white">Verification Needed First</h2>
            <p className="text-xs text-slate-400 leading-relaxed">
              Please verify and approve your dataset in Step 4 before downloading the final clean copy.
            </p>
          </div>
          <Link
            to={`/verify/${selectedDatasetId}`}
            className="px-6 py-3 rounded-xl bg-cyan-600 hover:bg-cyan-500 text-white font-bold text-xs inline-flex items-center gap-2 transition-all"
          >
            <span>Go to Step 4: Verify &amp; Finalize</span>
            <ArrowRight className="w-4 h-4" />
          </Link>
        </div>
      ) : (
        <>
          {/* Clean Download Hero Card */}
          <div className="p-7 rounded-2xl bg-gradient-to-br from-emerald-950/35 via-slate-950 to-slate-950 border border-emerald-800/70 space-y-6 shadow-xl">
            <div className="flex flex-col md:flex-row md:items-center justify-between gap-6">
              <div className="flex items-start gap-4">
                <div className="w-12 h-12 rounded-2xl bg-emerald-500/20 border border-emerald-500/40 flex items-center justify-center text-emerald-400 shrink-0">
                  <CheckCircle2 className="w-7 h-7" />
                </div>
                <div className="space-y-1">
                  <span className="inline-block px-2.5 py-0.5 rounded-full text-[11px] font-bold bg-emerald-950 text-emerald-300 border border-emerald-700">
                    Clean &amp; Verified
                  </span>
                  <h2 className="text-xl font-bold text-white">Your Dataset Is Ready!</h2>
                  <p className="text-xs text-slate-300 max-w-xl">
                    All approved fixes passed verification checks. Download your clean dataset below.
                  </p>
                </div>
              </div>

              <div className="flex flex-wrap items-center gap-3 shrink-0">
                <a
                  href={`/api/v1/datasets/${selectedDatasetId}/download?format=csv`}
                  className="px-5 py-3 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white font-bold text-xs flex items-center gap-2 shadow-lg shadow-emerald-950/50 transition-all"
                >
                  <Download className="w-4 h-4" />
                  <span>Download CSV</span>
                </a>

                <a
                  href={`/api/v1/datasets/${selectedDatasetId}/download?format=parquet`}
                  className="px-4 py-3 rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-200 font-semibold text-xs flex items-center gap-2 border border-slate-700 transition-all"
                >
                  <Download className="w-4 h-4" />
                  <span>Download Parquet</span>
                </a>
              </div>
            </div>

            <div className="grid grid-cols-2 sm:grid-cols-3 gap-3 text-xs">
              <div className="p-3.5 rounded-xl bg-slate-950/80 border border-slate-800">
                <span className="text-slate-400 block text-[11px]">Rows</span>
                <span className="text-base font-bold text-white block mt-0.5">{rows.toLocaleString()}</span>
              </div>

              <div className="p-3.5 rounded-xl bg-slate-950/80 border border-slate-800">
                <span className="text-slate-400 block text-[11px]">Columns</span>
                <span className="text-base font-bold text-cyan-300 block mt-0.5">{cols}</span>
              </div>

              <div className="p-3.5 rounded-xl bg-slate-950/80 border border-slate-800 col-span-2 sm:col-span-1">
                <span className="text-slate-400 block text-[11px]">Approved By</span>
                <span className="text-sm font-bold text-slate-200 block truncate mt-0.5">
                  {finalData?.approved_by || 'Human Operator'}
                </span>
              </div>
            </div>

            {/* Optional Technical Verification Hash */}
            <div>
              <button
                onClick={() => setShowFingerprint(!showFingerprint)}
                className="text-xs text-slate-400 hover:text-slate-200 flex items-center gap-1.5 cursor-pointer"
              >
                <Award className="w-3.5 h-3.5 text-emerald-400" />
                <span>{showFingerprint ? 'Hide file verification hash' : 'Show file verification hash (SHA-256)'}</span>
                {showFingerprint ? <ChevronUp className="w-3.5 h-3.5" /> : <ChevronDown className="w-3.5 h-3.5" />}
              </button>

              {showFingerprint && (
                <div className="mt-2 p-3 rounded-xl bg-slate-950 border border-slate-800 flex items-center justify-between gap-3">
                  <code className="text-[11px] font-mono text-cyan-300 break-all">
                    {sha256 || 'Verified'}
                  </code>
                  {sha256 && (
                    <button
                      onClick={() => copySha(sha256)}
                      className="text-xs text-cyan-400 hover:text-cyan-300 flex items-center gap-1 shrink-0 cursor-pointer"
                    >
                      {copiedSha ? <Check className="w-3.5 h-3.5 text-emerald-400" /> : <Copy className="w-3.5 h-3.5" />}
                      <span>{copiedSha ? 'Copied' : 'Copy'}</span>
                    </button>
                  )}
                </div>
              )}
            </div>
          </div>

          {/* Optional Next Actions */}
          <div className="space-y-3">
            <h3 className="text-xs font-bold text-slate-400 uppercase tracking-wider">
              Optional Extras
            </h3>

            <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
              <Link
                to={`/evaluation/${selectedDatasetId}`}
                className="p-4 rounded-xl bg-slate-950 border border-slate-800 hover:border-cyan-500/50 space-y-2 transition-all group"
              >
                <div className="flex items-center justify-between text-cyan-400">
                  <TrendingUp className="w-4 h-4" />
                  <ArrowRight className="w-4 h-4 text-slate-500 group-hover:text-cyan-400" />
                </div>
                <h4 className="text-sm font-bold text-white">Test ML Impact</h4>
                <p className="text-xs text-slate-400">Compare model accuracy before vs. after cleaning.</p>
              </Link>

              <Link
                to={`/reports/${selectedDatasetId}`}
                className="p-4 rounded-xl bg-slate-950 border border-slate-800 hover:border-cyan-500/50 space-y-2 transition-all group"
              >
                <div className="flex items-center justify-between text-cyan-400">
                  <FileText className="w-4 h-4" />
                  <ArrowRight className="w-4 h-4 text-slate-500 group-hover:text-cyan-400" />
                </div>
                <h4 className="text-sm font-bold text-white">PDF Audit Report</h4>
                <p className="text-xs text-slate-400">Download a full summary of all checks and changes.</p>
              </Link>

              <Link
                to={`/lineage/${selectedDatasetId}`}
                className="p-4 rounded-xl bg-slate-950 border border-slate-800 hover:border-cyan-500/50 space-y-2 transition-all group"
              >
                <div className="flex items-center justify-between text-cyan-400">
                  <GitBranch className="w-4 h-4" />
                  <ArrowRight className="w-4 h-4 text-slate-500 group-hover:text-cyan-400" />
                </div>
                <h4 className="text-sm font-bold text-white">Version History</h4>
                <p className="text-xs text-slate-400">See every version created from original to final.</p>
              </Link>
            </div>
          </div>

          <div className="flex justify-end">
            <Link
              to="/upload"
              className="px-4 py-2.5 rounded-xl bg-slate-950 hover:bg-slate-900 text-slate-200 text-xs font-semibold inline-flex items-center gap-2 border border-slate-800 transition-colors"
            >
              <UploadCloud className="w-4 h-4 text-cyan-400" />
              <span>Clean Another Dataset</span>
            </Link>
          </div>
        </>
      )}
    </div>
  );
};

export default TrustedDatasetPage;
