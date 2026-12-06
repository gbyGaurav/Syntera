import React, { useState, useEffect } from 'react';
import { useParams, useNavigate, Link } from 'react-router-dom';
import {
  ShieldCheck,
  Scale,
  ArrowRight,
  Loader2,
} from 'lucide-react';
import { apiService } from '../services/api';
import { DatasetSummary, CriticReport, CriticFinding } from '../types/syntera';

export const CriticPage: React.FC = () => {
  const { datasetId } = useParams<{ datasetId: string }>();
  const navigate = useNavigate();

  const [datasets, setDatasets] = useState<DatasetSummary[]>([]);
  const [selectedDatasetId, setSelectedDatasetId] = useState<string>(datasetId || '');
  const [criticReport, setCriticReport] = useState<CriticReport | null>(null);
  const [loading, setLoading] = useState<boolean>(false);

  useEffect(() => {
    const fetchDatasets = async () => {
      try {
        const data = await apiService.listDatasets();
        setDatasets(data);
        if (!selectedDatasetId && data.length > 0) {
          setSelectedDatasetId(data[0].dataset_id);
          navigate(`/critic/${data[0].dataset_id}`, { replace: true });
        }
      } catch (err: any) {
        console.error('Failed to load datasets:', err);
      }
    };
    fetchDatasets();
  }, []);

  useEffect(() => {
    if (datasetId && datasetId !== selectedDatasetId) {
      setSelectedDatasetId(datasetId);
    }
  }, [datasetId]);

  useEffect(() => {
    if (!selectedDatasetId) return;

    const loadReport = async () => {
      setLoading(true);
      try {
        const crit = await apiService.getCriticReport(selectedDatasetId);
        setCriticReport(crit);
      } catch (err: any) {
        setCriticReport(null);
      } finally {
        setLoading(false);
      }
    };

    loadReport();
  }, [selectedDatasetId]);

  const getSeverityBadge = (severity: string) => {
    switch (severity) {
      case 'CRITICAL':
        return 'bg-rose-950/80 text-rose-300 border-rose-800';
      case 'HIGH':
        return 'bg-rose-950/40 text-rose-400 border-rose-900';
      case 'MEDIUM':
        return 'bg-amber-950/40 text-amber-400 border-amber-900';
      case 'LOW':
      default:
        return 'bg-slate-800 text-slate-300 border-slate-700';
    }
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-slate-800 pb-4">
        <div>
          <div className="flex items-center gap-2">
            <span className="px-2 py-0.5 rounded text-[10px] font-mono uppercase bg-rose-950 text-rose-400 border border-rose-800">
              Stage 7 • Phase 5
            </span>
            <span className="text-xs text-slate-500 font-mono">
              Adversarial Critic Defect Audit
            </span>
          </div>
          <h2 className="text-xl font-bold text-white mt-1">
            Stage 7 — Adversarial Critic Audit
          </h2>
          <p className="text-xs text-slate-400">
            Independent adversarial audit scrutinizing repairs for row loss, dimension explosion, drift, and leakage.
          </p>
        </div>

        {/* Dataset selector */}
        <div className="flex items-center gap-3">
          <label className="text-xs text-slate-400 shrink-0 font-medium">Dataset:</label>
          <select
            value={selectedDatasetId}
            onChange={(e) => {
              const id = e.target.value;
              setSelectedDatasetId(id);
              navigate(`/critic/${id}`);
            }}
            className="px-3 py-1.5 rounded-lg bg-slate-900 border border-slate-800 text-xs text-white focus:outline-none focus:border-cyan-500 font-mono"
          >
            {datasets.map((d) => (
              <option key={d.dataset_id} value={d.dataset_id}>
                {d.original_name} ({d.dataset_id})
              </option>
            ))}
          </select>
        </div>
      </div>

      {/* Critic Overview Cards */}
      {loading ? (
        <div className="flex items-center justify-center p-12 text-slate-400 gap-2 font-mono text-xs">
          <Loader2 className="w-5 h-5 animate-spin text-cyan-400" />
          <span>Loading Adversarial Critic report...</span>
        </div>
      ) : criticReport ? (
        <div className="space-y-6">
          <div className="grid grid-cols-1 sm:grid-cols-4 gap-4">
            <div className="p-4 rounded-xl bg-slate-950 border border-slate-800 space-y-1">
              <span className="text-[10px] text-slate-400 uppercase font-semibold">Verdict</span>
              <div className="flex items-center gap-2">
                <span
                  className={`text-sm font-bold font-mono px-2.5 py-1 rounded border ${
                    criticReport.verdict === 'PASS'
                      ? 'bg-emerald-950 text-emerald-300 border-emerald-800'
                      : criticReport.verdict === 'WARNING'
                      ? 'bg-amber-950 text-amber-300 border-amber-800'
                      : 'bg-rose-950 text-rose-300 border-rose-800'
                  }`}
                >
                  {criticReport.verdict}
                </span>
              </div>
            </div>

            <div className="p-4 rounded-xl bg-slate-950 border border-slate-800 space-y-1">
              <span className="text-[10px] text-slate-400 uppercase font-semibold">Severity</span>
              <div className="text-sm font-bold text-white font-mono mt-0.5">
                {criticReport.severity}
              </div>
            </div>

            <div className="p-4 rounded-xl bg-slate-950 border border-slate-800 space-y-1">
              <span className="text-[10px] text-slate-400 uppercase font-semibold">Composite Risk Score</span>
              <div className="text-xl font-bold font-mono text-cyan-400">
                {criticReport.risk_score.toFixed(1)} <span className="text-xs text-slate-500">/ 100</span>
              </div>
            </div>

            <div className="p-4 rounded-xl bg-slate-950 border border-slate-800 space-y-1">
              <span className="text-[10px] text-slate-400 uppercase font-semibold">Feedback Iteration</span>
              <div className="text-sm font-bold text-white font-mono mt-0.5">
                Iteration {criticReport.iteration} of 3
              </div>
            </div>
          </div>

          {/* Action Recommendation */}
          <div className="p-4 rounded-xl bg-slate-950 border border-slate-800 space-y-2">
            <span className="text-xs font-bold uppercase tracking-wider text-slate-400">
              Recommended Action
            </span>
            <p className="text-xs text-slate-200 leading-relaxed font-mono">
              {criticReport.recommended_action}
            </p>
          </div>

          {/* Findings List */}
          <div className="space-y-3">
            <h3 className="text-xs font-bold uppercase tracking-wider text-slate-400">
              Adversarial Findings ({criticReport.findings.length})
            </h3>
            {criticReport.findings.length > 0 ? (
              criticReport.findings.map((f: CriticFinding) => (
                <div
                  key={f.finding_id}
                  className="p-4 rounded-xl bg-slate-950 border border-slate-800 space-y-2 text-xs"
                >
                  <div className="flex items-center justify-between">
                    <div className="flex items-center gap-2">
                      <span className={`px-2 py-0.5 rounded text-[10px] font-bold border font-mono ${getSeverityBadge(f.severity)}`}>
                        {f.severity}
                      </span>
                      <span className="font-mono text-cyan-400 font-semibold">{f.finding_type}</span>
                      <h4 className="font-bold text-white">{f.title}</h4>
                    </div>
                    <span className="text-[10px] text-slate-500 font-mono">{f.finding_id}</span>
                  </div>

                  <p className="text-slate-300">{f.description}</p>
                  <div className="p-2 rounded bg-slate-900 border border-slate-800 text-[11px] text-slate-400">
                    <strong className="text-slate-300">Evidence:</strong> {f.evidence}
                  </div>
                </div>
              ))
            ) : (
              <div className="p-6 rounded-xl bg-emerald-950/20 border border-emerald-800/40 text-center space-y-1">
                <ShieldCheck className="w-6 h-6 text-emerald-400 mx-auto" />
                <p className="text-xs font-semibold text-emerald-300">Zero Critical or High Defects Flagged</p>
              </div>
            )}
          </div>

          <div className="flex items-center justify-between gap-4">
            <Link
              to={`/validation/${selectedDatasetId}`}
              className="px-4 py-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200 font-semibold text-xs flex items-center gap-2 border border-slate-700 transition-all"
            >
              <span>View Differential Matrix</span>
            </Link>
            <Link
              to={`/readiness/${selectedDatasetId}`}
              className="px-4 py-2 rounded-lg bg-cyan-600 hover:bg-cyan-500 text-white font-bold text-xs flex items-center gap-2 shadow-lg shadow-cyan-950/50 transition-all"
            >
              <span>Proceed to Stage 8: ML Readiness</span>
              <ArrowRight className="w-4 h-4" />
            </Link>
          </div>
        </div>
      ) : (
        <div className="p-8 rounded-2xl bg-slate-950 border border-slate-800 text-center space-y-3">
          <Scale className="w-8 h-8 text-slate-500 mx-auto" />
          <h3 className="font-semibold text-white text-sm">No Critic Report Available</h3>
          <p className="text-xs text-slate-400 max-w-md mx-auto">
            Run validation on an executed repair candidate in Stage 6 to generate adversarial critique.
          </p>
          <Link
            to={`/validation/${selectedDatasetId}`}
            className="inline-flex px-4 py-2 rounded-lg bg-cyan-600 hover:bg-cyan-500 text-white font-bold text-xs items-center gap-1.5 transition-colors"
          >
            <span>Go to Stage 6 Validation</span>
            <ArrowRight className="w-3.5 h-3.5" />
          </Link>
        </div>
      )}
    </div>
  );
};

export default CriticPage;
