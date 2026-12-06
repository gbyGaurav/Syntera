import React, { useState, useEffect } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import {
  FileSpreadsheet,
  BarChart2,
  ArrowRight,
  Loader2,
  Search,
} from 'lucide-react';
import { apiService } from '../services/api';
import { DatasetProfile, DatasetSummary } from '../types/syntera';

export const ProfilePage: React.FC = () => {
  const { datasetId: paramDatasetId } = useParams<{ datasetId?: string }>();
  const navigate = useNavigate();

  const [datasets, setDatasets] = useState<DatasetSummary[]>([]);
  const [selectedDatasetId, setSelectedDatasetId] = useState<string>(paramDatasetId || '');
  const [profile, setProfile] = useState<DatasetProfile | null>(null);
  const [loading, setLoading] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);
  const [searchQuery, setSearchQuery] = useState<string>('');
  const [typeFilter, setTypeFilter] = useState<string>('ALL');

  // Load available datasets for the dropdown
  useEffect(() => {
    const loadDatasets = async () => {
      try {
        const list = await apiService.listDatasets();
        setDatasets(list);
        if (!selectedDatasetId && list.length > 0) {
          setSelectedDatasetId(list[0].dataset_id);
        }
      } catch (err: any) {
        console.error('Failed to load dataset list', err);
      }
    };
    loadDatasets();
  }, []);

  // When selectedDatasetId changes, fetch the profile
  useEffect(() => {
    if (!selectedDatasetId) return;

    const fetchProfile = async () => {
      setLoading(true);
      setError(null);
      try {
        const data = await apiService.getDatasetProfile(selectedDatasetId);
        setProfile(data);
      } catch (err: any) {
        const msg = err.response?.data?.detail || err.message || 'Failed to load dataset profile.';
        setError(msg);
        setProfile(null);
      } finally {
        setLoading(false);
      }
    };

    fetchProfile();
  }, [selectedDatasetId]);

  // Update selected if url param changes
  useEffect(() => {
    if (paramDatasetId && paramDatasetId !== selectedDatasetId) {
      setSelectedDatasetId(paramDatasetId);
    }
  }, [paramDatasetId]);

  const columnsList = profile ? Object.values(profile.columns) : [];

  const filteredColumns = columnsList.filter((col) => {
    const matchesSearch = col.name.toLowerCase().includes(searchQuery.toLowerCase());
    if (typeFilter === 'ALL') return matchesSearch;
    if (typeFilter === 'NUMERIC') return matchesSearch && (col.is_numeric || ['int64', 'float64', 'numeric', 'integer', 'float'].some(t => col.inferred_type.toLowerCase().includes(t)));
    if (typeFilter === 'CATEGORICAL') return matchesSearch && (col.is_categorical || col.inferred_type.toLowerCase().includes('categor'));
    if (typeFilter === 'DATETIME') return matchesSearch && (col.is_datetime || col.inferred_type.toLowerCase().includes('date'));
    if (typeFilter === 'BOOLEAN') return matchesSearch && (col.is_boolean || col.inferred_type.toLowerCase().includes('bool'));
    return matchesSearch;
  });

  return (
    <div className="space-y-6">
      {/* Header & Dataset Selector */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-slate-800 pb-4">
        <div>
          <h2 className="text-xl font-bold text-white flex items-center gap-2">
            <span>Stage 2 — Data Profiling Intelligence</span>
          </h2>
          <p className="text-xs text-slate-400">
            Statistical distribution extraction, semantic types, missingness, and cardinality profiling.
          </p>
        </div>

        <div className="flex items-center gap-3">
          <label className="text-xs text-slate-400 font-medium">Dataset:</label>
          <select
            value={selectedDatasetId}
            onChange={(e) => {
              setSelectedDatasetId(e.target.value);
              navigate(`/profile/${e.target.value}`);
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
          <span>Generating statistical profiles and column distributions...</span>
        </div>
      ) : error ? (
        <div className="p-8 rounded-xl bg-red-950/40 border border-red-800 text-center space-y-2">
          <p className="text-sm font-semibold text-red-400">{error}</p>
          <p className="text-xs text-slate-400">Please select an existing dataset or upload a new one.</p>
        </div>
      ) : profile ? (
        <div className="space-y-6">
          {/* Top Metrics Banner */}
          <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
            <div className="p-4 rounded-xl bg-slate-950 border border-slate-800">
              <span className="text-[11px] text-slate-500 font-medium block">Dataset Shape</span>
              <span className="text-base font-bold text-white mt-1 block">
                {profile.row_count.toLocaleString()} × {profile.column_count}
              </span>
              <span className="text-[10px] text-slate-500 font-mono">rows × columns</span>
            </div>

            <div className="p-4 rounded-xl bg-slate-950 border border-slate-800">
              <span className="text-[11px] text-slate-500 font-medium block">Version & Storage</span>
              <div className="flex items-center gap-1.5 mt-1">
                <span className="px-1.5 py-0.5 rounded text-[10px] font-mono bg-cyan-950 text-cyan-400 border border-cyan-800">
                  {profile.version_id || 'v0'}
                </span>
                <span className="text-xs font-semibold text-slate-300">{profile.memory_usage_mb} MB</span>
              </div>
              <span className="text-[10px] text-slate-500 uppercase">{profile.file_format} snapshot</span>
            </div>

            <div className="p-4 rounded-xl bg-slate-950 border border-slate-800">
              <span className="text-[11px] text-slate-500 font-medium block">Missing Cells</span>
              <span className={`text-base font-bold mt-1 block ${profile.missing_cell_percentage && profile.missing_cell_percentage > 5 ? 'text-amber-400' : 'text-emerald-400'}`}>
                {profile.missing_cell_percentage ?? 0}%
              </span>
              <span className="text-[10px] text-slate-500 font-mono">
                {profile.total_missing_cells ?? 0} empty cells
              </span>
            </div>

            <div className="p-4 rounded-xl bg-slate-950 border border-slate-800">
              <span className="text-[11px] text-slate-500 font-medium block">Exact Duplicates</span>
              <span className={`text-base font-bold mt-1 block ${profile.duplicate_row_percentage > 0 ? 'text-amber-400' : 'text-emerald-400'}`}>
                {profile.duplicate_row_percentage}%
              </span>
              <span className="text-[10px] text-slate-500 font-mono">
                {profile.exact_duplicate_rows} duplicate rows
              </span>
            </div>

            <div className="p-4 rounded-xl bg-slate-950 border border-slate-800">
              <span className="text-[11px] text-slate-500 font-medium block">Type Breakdown</span>
              <div className="flex items-center gap-2 mt-1.5 text-xs">
                <span className="text-cyan-400 font-semibold" title="Numeric">
                  {profile.numeric_columns?.length ?? 0} Num
                </span>
                <span className="text-slate-600">/</span>
                <span className="text-purple-400 font-semibold" title="Categorical">
                  {profile.categorical_columns?.length ?? 0} Cat
                </span>
              </div>
              <span className="text-[10px] text-slate-500">
                {(profile.datetime_columns?.length ?? 0) + (profile.boolean_columns?.length ?? 0)} other types
              </span>
            </div>

            <div className="p-4 rounded-xl bg-cyan-950/30 border border-cyan-800/60 flex flex-col justify-between">
              <div>
                <span className="text-[11px] text-cyan-300 font-semibold block">Quality Assessment</span>
                <span className="text-xs text-slate-400 mt-0.5 block">View 6-dimension scores</span>
              </div>
              <button
                onClick={() => navigate(`/quality/${profile.dataset_id}`)}
                className="mt-2 w-full py-1.5 rounded bg-cyan-600 hover:bg-cyan-500 text-white text-[11px] font-semibold flex items-center justify-center gap-1.5 transition-colors"
              >
                <span>View Quality</span>
                <ArrowRight className="w-3 h-3" />
              </button>
            </div>
          </div>

          {/* Correlations & Highlights */}
          {profile.strong_correlations && profile.strong_correlations.length > 0 && (
            <div className="p-4 rounded-xl bg-slate-950 border border-slate-800 space-y-2">
              <div className="flex items-center gap-2 text-xs font-semibold text-slate-200">
                <BarChart2 className="w-4 h-4 text-cyan-400" />
                <span>Strong Numeric Correlations (|r| ≥ 0.60)</span>
              </div>
              <div className="flex flex-wrap gap-2 pt-1">
                {profile.strong_correlations.map((pair, idx) => (
                  <span
                    key={idx}
                    className="px-2.5 py-1 rounded-md text-xs bg-slate-900 border border-slate-700 text-slate-300 flex items-center gap-1.5"
                  >
                    <span className="font-medium text-white">{pair.column_a}</span>
                    <span className="text-slate-500">↔</span>
                    <span className="font-medium text-white">{pair.column_b}</span>
                    <span
                      className={`font-mono text-[11px] font-bold ${
                        pair.correlation > 0 ? 'text-cyan-400' : 'text-amber-400'
                      }`}
                    >
                      ({pair.correlation > 0 ? '+' : ''}{pair.correlation})
                    </span>
                  </span>
                ))}
              </div>
            </div>
          )}

          {/* Interactive Column Profiles Matrix */}
          <div className="space-y-3">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
              <div className="flex items-center gap-2">
                <FileSpreadsheet className="w-4 h-4 text-cyan-400" />
                <h3 className="text-sm font-bold text-white">Column Profiles Matrix</h3>
                <span className="text-xs text-slate-500">({filteredColumns.length} columns)</span>
              </div>

              <div className="flex items-center gap-2">
                {/* Search */}
                <div className="relative">
                  <Search className="w-3.5 h-3.5 text-slate-500 absolute left-2.5 top-2" />
                  <input
                    type="text"
                    placeholder="Search column..."
                    value={searchQuery}
                    onChange={(e) => setSearchQuery(e.target.value)}
                    className="pl-8 pr-3 py-1 rounded-lg bg-slate-900 border border-slate-800 text-xs text-white placeholder-slate-500 focus:outline-none focus:border-cyan-500 w-44"
                  />
                </div>

                {/* Filter */}
                <select
                  value={typeFilter}
                  onChange={(e) => setTypeFilter(e.target.value)}
                  className="px-2.5 py-1 rounded-lg bg-slate-900 border border-slate-800 text-xs text-slate-300 focus:outline-none focus:border-cyan-500"
                >
                  <option value="ALL">All Types</option>
                  <option value="NUMERIC">Numeric</option>
                  <option value="CATEGORICAL">Categorical</option>
                  <option value="DATETIME">Datetime</option>
                  <option value="BOOLEAN">Boolean</option>
                </select>
              </div>
            </div>

            <div className="overflow-x-auto rounded-xl border border-slate-800 bg-slate-950">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-slate-800 bg-slate-900/70 text-slate-400 font-medium">
                  <tr>
                    <th className="py-3 px-4">Column Name</th>
                    <th className="py-3 px-4">Semantic Type</th>
                    <th className="py-3 px-4">Missingness</th>
                    <th className="py-3 px-4">Cardinality</th>
                    <th className="py-3 px-4">Statistical Distributions</th>
                    <th className="py-3 px-4">Characteristics</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800 text-slate-300">
                  {filteredColumns.map((col) => {
                    const isNum = col.is_numeric || col.mean !== undefined;
                    return (
                      <tr key={col.name} className="hover:bg-slate-900/40 transition-colors">
                        {/* Name */}
                        <td className="py-3 px-4 font-mono font-medium text-white">
                          <div className="flex items-center gap-1.5">
                            <span>{col.name}</span>
                            {col.is_primary_key_candidate && (
                              <span className="px-1.5 py-0.5 rounded text-[9px] bg-cyan-950 text-cyan-400 border border-cyan-800 font-mono font-semibold" title="Primary Key Candidate">
                                ID
                              </span>
                            )}
                          </div>
                        </td>

                        {/* Semantic Type */}
                        <td className="py-3 px-4">
                          <span className="px-2 py-0.5 rounded text-[10px] font-mono bg-slate-900 border border-slate-800 text-slate-300">
                            {col.inferred_type}
                          </span>
                        </td>

                        {/* Missingness */}
                        <td className="py-3 px-4">
                          <div className="space-y-1">
                            <div className="flex items-center justify-between text-[11px]">
                              <span className={col.null_percentage > 5 ? 'text-amber-400 font-semibold' : 'text-slate-400'}>
                                {col.null_count} ({col.null_percentage}%)
                              </span>
                            </div>
                            <div className="w-24 h-1.5 rounded-full bg-slate-800 overflow-hidden">
                              <div
                                className={`h-full ${col.null_percentage > 20 ? 'bg-red-500' : col.null_percentage > 5 ? 'bg-amber-500' : 'bg-emerald-500'}`}
                                style={{ width: `${Math.min(col.null_percentage, 100)}%` }}
                              />
                            </div>
                          </div>
                        </td>

                        {/* Cardinality */}
                        <td className="py-3 px-4">
                          <div>
                            <span className="text-white font-medium">{col.unique_count}</span>
                            <span className="text-slate-500 text-[10px] ml-1">
                              ({(col.cardinality_ratio * 100).toFixed(1)}%)
                            </span>
                          </div>
                        </td>

                        {/* Statistics or Top Categories */}
                        <td className="py-3 px-4">
                          {isNum ? (
                            <div className="space-y-0.5 text-[11px] font-mono">
                              <div className="text-slate-400">
                                <span className="text-slate-500">μ:</span> {col.mean?.toFixed(2)} |{' '}
                                <span className="text-slate-500">σ:</span> {col.std?.toFixed(2)}
                              </div>
                              <div className="text-slate-400">
                                <span className="text-slate-500">range:</span> [{col.min?.toFixed(1)}, {col.max?.toFixed(1)}]
                              </div>
                              {col.outlier_count !== undefined && col.outlier_count > 0 && (
                                <div className="text-amber-400">
                                  <span>{col.outlier_count} IQR outliers</span> ({col.outlier_percentage}%)
                                </div>
                              )}
                            </div>
                          ) : col.top_categories ? (
                            <div className="flex flex-wrap gap-1 max-w-xs">
                              {Object.entries(col.top_categories).slice(0, 3).map(([cat, cnt]) => (
                                <span
                                  key={cat}
                                  className="px-1.5 py-0.5 rounded text-[10px] bg-slate-900 text-slate-300 border border-slate-800"
                                >
                                  {cat}: {cnt}
                                </span>
                              ))}
                            </div>
                          ) : (
                            <span className="text-slate-600 text-[10px]">N/A</span>
                          )}
                        </td>

                        {/* Characteristics */}
                        <td className="py-3 px-4">
                          <div className="flex flex-wrap gap-1">
                            {col.is_constant && (
                              <span className="px-1.5 py-0.5 rounded text-[10px] bg-red-950 text-red-400 border border-red-800">
                                Constant (0 var)
                              </span>
                            )}
                            {col.infinite_count !== undefined && col.infinite_count > 0 && (
                              <span className="px-1.5 py-0.5 rounded text-[10px] bg-red-950 text-red-400 border border-red-800">
                                {col.infinite_count} Infs
                              </span>
                            )}
                            {col.skewness !== undefined && Math.abs(col.skewness) > 1.0 && (
                              <span className="px-1.5 py-0.5 rounded text-[10px] bg-amber-950 text-amber-400 border border-amber-800">
                                Skewed ({col.skewness.toFixed(1)})
                              </span>
                            )}
                            {!col.is_constant && (!col.infinite_count || col.infinite_count === 0) && (!col.skewness || Math.abs(col.skewness) <= 1.0) && (
                              <span className="text-slate-600 text-[10px]">Standard</span>
                            )}
                          </div>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      ) : (
        <div className="p-12 text-center text-xs text-slate-500 bg-slate-950 rounded-xl border border-slate-800">
          No profile available. Select an ingested dataset above.
        </div>
      )}

      {/* Contract Notice */}
      <div className="p-4 rounded-xl bg-slate-950 border border-slate-800 text-xs text-slate-400 space-y-2">
        <div className="flex items-center gap-2 text-slate-300 font-semibold">
          <BarChart2 className="w-4 h-4 text-cyan-400" />
          <span>Deterministic Profiling Contract</span>
        </div>
        <p>
          Profiles are extracted deterministically via <code className="text-cyan-400">DataProfilingAgent</code> without LLM hallucination.
          All distributions, quartiles, IQR bounds, and missingness metrics strictly reflect immutable snapshot <code className="text-cyan-400 font-mono">v0</code>.
        </p>
      </div>
    </div>
  );
};
export default ProfilePage;
