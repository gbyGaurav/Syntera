import React, { useState, useEffect } from 'react';
import { useParams, useNavigate, Link } from 'react-router-dom';
import {
  GitBranch,
  Copy,
  Check,
  ArrowRight,
  ShieldCheck,
  Clock,
  Layers,
  Loader2,
  AlertTriangle,
  ChevronDown,
  ChevronUp,
} from 'lucide-react';
import { apiService } from '../services/api';
import { DatasetSummary, DatasetLineageResponse, AuditEventItem } from '../types/syntera';

export const LineagePage: React.FC = () => {
  const { datasetId } = useParams<{ datasetId: string }>();
  const navigate = useNavigate();

  const [datasets, setDatasets] = useState<DatasetSummary[]>([]);
  const [selectedDatasetId, setSelectedDatasetId] = useState<string>(datasetId || '');
  const [lineage, setLineage] = useState<DatasetLineageResponse | null>(null);
  const [auditEvents, setAuditEvents] = useState<AuditEventItem[]>([]);
  const [loading, setLoading] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);
  const [copiedHash, setCopiedHash] = useState<string | null>(null);
  const [expandedEventId, setExpandedEventId] = useState<string | null>(null);
  const [eventFilter, setEventFilter] = useState<string>('ALL');

  // Load datasets list on mount
  useEffect(() => {
    const fetchDatasets = async () => {
      try {
        const data = await apiService.listDatasets();
        setDatasets(data);
        if (!selectedDatasetId && data.length > 0) {
          const defaultId = data[data.length - 1].dataset_id;
          setSelectedDatasetId(defaultId);
          navigate(`/lineage/${defaultId}`, { replace: true });
        }
      } catch (err: any) {
        console.error('Failed to load datasets:', err);
      }
    };
    fetchDatasets();
  }, []);

  // Update selectedDatasetId on URL changes
  useEffect(() => {
    if (datasetId && datasetId !== selectedDatasetId) {
      setSelectedDatasetId(datasetId);
    }
  }, [datasetId]);

  // Fetch lineage & audit events when dataset changes
  useEffect(() => {
    if (!selectedDatasetId) return;

    const fetchLineageData = async () => {
      setLoading(true);
      setError(null);
      try {
        const [lineageRes, eventsRes] = await Promise.all([
          apiService.getDatasetLineage(selectedDatasetId),
          apiService.getAuditEvents(selectedDatasetId),
        ]);
        setLineage(lineageRes);
        setAuditEvents(eventsRes);
      } catch (err: any) {
        setError(err.response?.data?.detail || 'Failed to load dataset lineage.');
        setLineage(null);
        setAuditEvents([]);
      } finally {
        setLoading(false);
      }
    };

    fetchLineageData();
  }, [selectedDatasetId]);

  const handleDatasetChange = (newId: string) => {
    setSelectedDatasetId(newId);
    navigate(`/lineage/${newId}`);
  };

  const copyToClipboard = (text: string, label: string) => {
    navigator.clipboard.writeText(text);
    setCopiedHash(label);
    setTimeout(() => setCopiedHash(null), 2000);
  };

  const filteredEvents = auditEvents.filter((e) => {
    if (eventFilter === 'ALL') return true;
    return e.event_type.includes(eventFilter);
  });

  return (
    <div className="space-y-6 max-w-7xl mx-auto pb-12">
      {/* Header & Controls */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-slate-800 pb-5">
        <div className="space-y-1">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-cyan-950/80 border border-cyan-800/80 flex items-center justify-center text-cyan-400 shadow-lg shadow-cyan-950/30">
              <GitBranch className="w-5 h-5" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h1 className="text-xl font-bold text-white tracking-tight">Stage 9 — Immutable Data Lineage (DAG)</h1>
                <span className="px-2 py-0.5 rounded text-[10px] font-semibold bg-emerald-950 text-emerald-400 border border-emerald-800/60">
                  Append-Only Audit Trail
                </span>
              </div>
              <p className="text-xs text-slate-400">
                Cryptographic provenance, zero-mutation Parquet snapshot tracking & chronological governance logs
              </p>
            </div>
          </div>
        </div>

        {/* Dataset Selector & Reports link */}
        <div className="flex items-center gap-3">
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

          <Link
            to={`/reports/${selectedDatasetId}`}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-cyan-950/80 text-cyan-400 hover:bg-cyan-900/60 text-xs font-semibold border border-cyan-800/60 transition-colors"
          >
            <span>View Full Audit Report</span>
            <ArrowRight className="w-3.5 h-3.5" />
          </Link>
        </div>
      </div>

      {/* Loading & Error States */}
      {loading && (
        <div className="flex flex-col items-center justify-center p-16 space-y-3 rounded-2xl bg-slate-950 border border-slate-800">
          <Loader2 className="w-8 h-8 text-cyan-400 animate-spin" />
          <p className="text-sm font-medium text-slate-300">Loading Lineage DAG & Audit Records...</p>
        </div>
      )}

      {error && !loading && (
        <div className="p-4 rounded-xl bg-rose-950/40 border border-rose-800/80 text-rose-300 flex items-start gap-3">
          <AlertTriangle className="w-5 h-5 text-rose-400 shrink-0 mt-0.5" />
          <div className="space-y-1">
            <h4 className="text-sm font-semibold text-rose-200">Failed to Load Lineage</h4>
            <p className="text-xs text-rose-300">{error}</p>
          </div>
        </div>
      )}

      {/* Main Lineage Content */}
      {lineage && !loading && (
        <div className="space-y-6">
          {/* Cryptographic Zero-Mutation Guarantee Banner */}
          <div className="p-4 rounded-xl bg-slate-950 border border-slate-800 flex items-center justify-between text-xs">
            <div className="flex items-center gap-3">
              <div className="w-8 h-8 rounded-lg bg-emerald-950 flex items-center justify-center text-emerald-400 border border-emerald-800/60 shrink-0">
                <ShieldCheck className="w-4 h-4" />
              </div>
              <div className="space-y-0.5">
                <h4 className="font-semibold text-slate-200">Cryptographic Zero-Mutation Guarantee</h4>
                <p className="text-slate-400 text-[11px]">
                  All dataset versions are stored as append-only Parquet snapshots on disk. Source v0 is mathematically
                  immutable ($H_0 == H_0'$).
                </p>
              </div>
            </div>
            <div className="flex items-center gap-2">
              <span className="font-mono text-[11px] text-cyan-400 bg-cyan-950/60 px-2.5 py-1 rounded border border-cyan-800/60">
                {lineage.versions.length} Immutable Versions
              </span>
              <span className="font-mono text-[11px] text-purple-400 bg-purple-950/60 px-2.5 py-1 rounded border border-purple-800/60">
                {lineage.total_events} Lineage Events
              </span>
            </div>
          </div>

          {/* Directed Acyclic Graph (DAG) Visualization */}
          <div className="p-6 rounded-2xl bg-slate-950 border border-slate-800 space-y-4">
            <div className="flex items-center justify-between border-b border-slate-800 pb-3">
              <div className="flex items-center gap-2">
                <Layers className="w-4 h-4 text-cyan-400" />
                <h3 className="text-sm font-semibold text-white">Directed Version Lineage Tree (DAG)</h3>
              </div>
              <span className="text-[11px] text-slate-500 font-mono">Topological Version Progression</span>
            </div>

            {/* Version Nodes Chain */}
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4 relative">
              {lineage.versions.map((ver) => (
                <div
                  key={ver.version_id}
                  className={`p-4 rounded-xl border relative flex flex-col justify-between space-y-3 ${
                    ver.is_final
                      ? 'bg-slate-900/90 border-emerald-600/80 shadow-lg shadow-emerald-950/20'
                      : 'bg-slate-900/50 border-slate-800'
                  }`}
                >
                  <div className="space-y-2">
                    <div className="flex items-center justify-between">
                      <div className="flex items-center gap-2">
                        <span className={`px-2 py-0.5 rounded text-xs font-bold font-mono ${
                          ver.is_final
                            ? 'bg-emerald-950 text-emerald-400 border border-emerald-800/80'
                            : 'bg-cyan-950 text-cyan-400 border border-cyan-800/80'
                        }`}>
                          {ver.version_tag}
                        </span>
                        {ver.is_final && (
                          <span className="text-[10px] font-semibold text-emerald-400 bg-emerald-950/80 px-1.5 py-0.5 rounded border border-emerald-800/40">
                            CERTIFIED FINAL
                          </span>
                        )}
                      </div>
                      <span className="text-[10px] font-mono text-slate-500">
                        {new Date(ver.created_at).toLocaleTimeString()}
                      </span>
                    </div>

                    <div className="text-xs space-y-1 text-slate-300">
                      <div className="flex justify-between">
                        <span className="text-slate-500">Dimensions:</span>
                        <span className="font-semibold text-slate-200">
                          {ver.row_count} rows × {ver.column_count} cols
                        </span>
                      </div>
                      <div className="flex justify-between">
                        <span className="text-slate-500">Parent Version:</span>
                        <span className="font-mono text-slate-400">
                          {ver.parent_version_id ? ver.parent_version_id.slice(0, 10) : 'None (Root Ingestion)'}
                        </span>
                      </div>
                    </div>
                  </div>

                  {/* SHA-256 Hash Display */}
                  <div className="pt-2 border-t border-slate-800/80">
                    <div className="flex items-center justify-between text-[10px] font-mono text-slate-400">
                      <span className="truncate max-w-[200px]" title={ver.sha256_hash}>
                        SHA: {ver.sha256_hash.slice(0, 16)}...
                      </span>
                      <button
                        onClick={() => copyToClipboard(ver.sha256_hash, ver.version_tag)}
                        className="text-slate-500 hover:text-cyan-400 ml-1 p-0.5"
                        title="Copy Full SHA-256"
                      >
                        {copiedHash === ver.version_tag ? <Check className="w-3 h-3 text-emerald-400" /> : <Copy className="w-3 h-3" />}
                      </button>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          </div>

          {/* Chronological Audit Event Stream */}
          <div className="p-6 rounded-2xl bg-slate-950 border border-slate-800 space-y-4">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-slate-800 pb-3">
              <div className="flex items-center gap-2">
                <Clock className="w-4 h-4 text-purple-400" />
                <h3 className="text-sm font-semibold text-white">Append-Only Audit Event Trail</h3>
                <span className="text-xs text-slate-500">({auditEvents.length} events logged)</span>
              </div>

              {/* Event Filter */}
              <div className="flex items-center gap-2">
                <span className="text-xs text-slate-400">Filter:</span>
                <select
                  value={eventFilter}
                  onChange={(e) => setEventFilter(e.target.value)}
                  className="bg-slate-900 border border-slate-700 rounded-lg px-2.5 py-1 text-xs text-slate-300 font-mono focus:outline-none focus:border-cyan-500"
                >
                  <option value="ALL">All Events</option>
                  <option value="DATASET">Dataset Lifecycle</option>
                  <option value="GATE">Human Gates</option>
                  <option value="REPAIR">Repairs</option>
                  <option value="VALIDATION">Validation & Critic</option>
                  <option value="READINESS">ML/DL Readiness</option>
                  <option value="REPORT">Audit & PDF Reports</option>
                </select>
              </div>
            </div>

            {/* Events List */}
            <div className="space-y-2">
              {filteredEvents.map((ev) => {
                const isExpanded = expandedEventId === ev.id;
                return (
                  <div
                    key={ev.id}
                    className="p-3 rounded-xl bg-slate-900/60 border border-slate-800/80 space-y-2 text-xs transition-colors hover:border-slate-700"
                  >
                    <div className="flex items-center justify-between">
                      <div className="flex items-center gap-3">
                        <span className="font-mono text-[10px] text-slate-500">
                          {new Date(ev.timestamp).toLocaleTimeString()}
                        </span>
                        <span className={`px-2 py-0.5 rounded text-[10px] font-bold font-mono ${
                          ev.event_type.includes('GATE') || ev.event_type.includes('FINAL')
                            ? 'bg-purple-950 text-purple-400 border border-purple-800/50'
                            : ev.event_type.includes('REPAIR')
                            ? 'bg-amber-950 text-amber-400 border border-amber-800/50'
                            : ev.event_type.includes('REPORT')
                            ? 'bg-cyan-950 text-cyan-400 border border-cyan-800/50'
                            : 'bg-slate-800 text-slate-300'
                        }`}>
                          {ev.event_type}
                        </span>
                        <span className="font-medium text-slate-300">
                          {ev.operation} <span className="text-slate-500">({ev.agent_name})</span>
                        </span>
                      </div>

                      <div className="flex items-center gap-3">
                        {ev.source_version_id && (
                          <span className="text-[11px] text-slate-400 font-mono">
                            src: <span className="text-slate-200">{ev.source_version_id}</span>
                          </span>
                        )}
                        {ev.resulting_version_id && (
                          <span className="text-[11px] text-emerald-400 font-mono">
                            res: <span className="text-emerald-300">{ev.resulting_version_id}</span>
                          </span>
                        )}
                        <button
                          onClick={() => setExpandedEventId(isExpanded ? null : ev.id)}
                          className="text-slate-500 hover:text-slate-300 p-1"
                        >
                          {isExpanded ? <ChevronUp className="w-3.5 h-3.5" /> : <ChevronDown className="w-3.5 h-3.5" />}
                        </button>
                      </div>
                    </div>

                    {/* Expanded Payload / Metadata Details */}
                    {isExpanded && (
                      <div className="pt-2 border-t border-slate-800/60 font-mono text-[11px] space-y-1">
                        {ev.metadata && Object.keys(ev.metadata).length > 0 && (
                          <div>
                            <span className="text-slate-500 block text-[10px]">Metadata:</span>
                            <pre className="p-2 rounded bg-slate-950 border border-slate-800 text-slate-300 overflow-x-auto">
                              {JSON.stringify(ev.metadata, null, 2)}
                            </pre>
                          </div>
                        )}
                        {ev.parameters && Object.keys(ev.parameters).length > 0 && (
                          <div>
                            <span className="text-slate-500 block text-[10px]">Parameters:</span>
                            <pre className="p-2 rounded bg-slate-950 border border-slate-800 text-slate-300 overflow-x-auto">
                              {JSON.stringify(ev.parameters, null, 2)}
                            </pre>
                          </div>
                        )}
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
