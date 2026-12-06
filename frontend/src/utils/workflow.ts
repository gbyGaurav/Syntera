import { DatasetSummary } from '../types/syntera';

const ACTIVE_DATASET_KEY = 'syntera_active_dataset_id';

export function getActiveDatasetId(): string {
  try {
    return localStorage.getItem(ACTIVE_DATASET_KEY) || '';
  } catch {
    return '';
  }
}

export function setActiveDatasetId(datasetId: string): void {
  if (!datasetId) return;
  try {
    localStorage.setItem(ACTIVE_DATASET_KEY, datasetId);
    window.dispatchEvent(new CustomEvent('syntera-active-dataset', { detail: datasetId }));
  } catch {
    // ignore storage errors
  }
}

export interface FriendlyStatusMeta {
  label: string;
  tone: 'neutral' | 'info' | 'warning' | 'danger' | 'success';
}

export function getFriendlyStatus(status?: string | null): FriendlyStatusMeta {
  const s = (status || '').toUpperCase();
  if (s === 'FINALIZED' || s === 'TRUSTED' || s === 'GATE2_APPROVED') {
    return { label: 'Clean & Ready', tone: 'success' };
  }
  if (s === 'VALIDATED' || s === 'CRITIQUED' || s === 'READY') {
    return { label: 'Verified — Ready to Finalize', tone: 'info' };
  }
  if (s === 'CRITIC_FAILED' || s === 'VALIDATION_FAILED' || s === 'CRITIC_ESCALATED') {
    return { label: 'Needs Fix Adjustment', tone: 'danger' };
  }
  if (s === 'REPAIRED' || s === 'EXECUTED') {
    return { label: 'Fixes Applied — Ready to Verify', tone: 'info' };
  }
  if (s === 'GATE1_APPROVED' || s === 'APPROVED' || s === 'EDITED_AND_APPROVED' || s === 'MODIFIED') {
    return { label: 'Fixes Approved', tone: 'warning' };
  }
  if (s === 'PLAN_GENERATED') {
    return { label: 'Fixes Suggested', tone: 'warning' };
  }
  if (s === 'REJECTED' || s === 'GATE1_REJECTED' || s === 'GATE2_REJECTED') {
    return { label: 'Changes Skipped', tone: 'neutral' };
  }
  if (s === 'ASSESSED' || s === 'PROFILED' || s === 'INGESTED' || s === 'UPLOADED') {
    return { label: 'Ready to Check', tone: 'info' };
  }
  return { label: status || 'Uploaded', tone: 'neutral' };
}

export function getStatusBadgeClass(tone: FriendlyStatusMeta['tone']): string {
  switch (tone) {
    case 'success':
      return 'bg-emerald-950/80 text-emerald-300 border border-emerald-800';
    case 'info':
      return 'bg-cyan-950/80 text-cyan-300 border border-cyan-800';
    case 'warning':
      return 'bg-amber-950/80 text-amber-300 border border-amber-800';
    case 'danger':
      return 'bg-rose-950/80 text-rose-300 border border-rose-800';
    default:
      return 'bg-slate-900 text-slate-300 border border-slate-700';
  }
}

export function formatApiError(err: any, fallback = 'Something went wrong. Please try again.'): string {
  const detail = err?.response?.data?.detail;
  if (typeof detail === 'string' && detail.trim()) {
    return detail;
  }
  if (Array.isArray(detail)) {
    const msgs = detail
      .map((item) => (typeof item === 'string' ? item : item?.msg || JSON.stringify(item)))
      .filter(Boolean);
    if (msgs.length > 0) return msgs.join('; ');
  }
  if (detail && typeof detail === 'object') {
    return detail.msg || detail.message || JSON.stringify(detail);
  }
  if (typeof err?.message === 'string' && err.message.trim()) {
    return err.message;
  }
  return fallback;
}

export function getRecommendedRouteForDataset(ds: DatasetSummary): string {
  const s = (ds.status || '').toUpperCase();
  if (s === 'FINALIZED' || s === 'TRUSTED' || s === 'GATE2_APPROVED' || ds.current_version === 'vFinal') {
    return `/trusted/${ds.dataset_id}`;
  }
  if (s === 'REPAIRED' || s === 'EXECUTED' || s === 'VALIDATED' || s === 'CRITIC_FAILED' || s === 'VALIDATION_FAILED') {
    return `/verify/${ds.dataset_id}`;
  }
  if (s === 'PLAN_GENERATED' || s === 'GATE1_APPROVED' || s === 'APPROVED' || s === 'MODIFIED' || s === 'EDITED_AND_APPROVED') {
    return `/review-fix/${ds.dataset_id}`;
  }
  return `/health/${ds.dataset_id}`;
}
