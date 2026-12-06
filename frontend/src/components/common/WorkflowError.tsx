import React, { useState } from 'react';
import { AlertCircle, RefreshCw, ChevronDown, ChevronUp, ArrowRight } from 'lucide-react';
import { Link } from 'react-router-dom';

export interface WorkflowErrorProps {
  title?: string;
  message?: unknown;
  technicalDetail?: string | null;
  onRetry?: () => void;
  nextActionLabel?: string;
  nextActionTo?: string;
  onNextAction?: () => void;
  compact?: boolean;
}

function normalizeMessage(msg: unknown): string {
  if (typeof msg === 'string' && msg.trim()) return msg;
  if (Array.isArray(msg)) {
    const parts = msg
      .map((item: any) => (typeof item === 'string' ? item : item?.msg || JSON.stringify(item)))
      .filter(Boolean);
    if (parts.length > 0) return parts.join('; ');
  }
  if (msg && typeof msg === 'object') {
    const anyMsg = msg as any;
    return anyMsg.msg || anyMsg.message || JSON.stringify(msg);
  }
  return 'We encountered an issue processing this request. Your data remains safe and unchanged.';
}

export const WorkflowError: React.FC<WorkflowErrorProps> = ({
  title = 'Something unexpected happened',
  message = 'We encountered an issue processing this request. Your data remains safe and unchanged.',
  technicalDetail,
  onRetry,
  nextActionLabel,
  nextActionTo,
  onNextAction,
  compact = false,
}) => {
  const [showTechnical, setShowTechnical] = useState(false);
  const safeMessage = normalizeMessage(message);

  if (compact) {
    return (
      <div className="p-3.5 rounded-xl bg-rose-950/30 border border-rose-900/60 text-xs text-rose-200 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div className="flex items-center gap-2.5">
          <AlertCircle className="w-4 h-4 text-rose-400 shrink-0" />
          <div>
            <span className="font-semibold text-rose-300">{title}: </span>
            <span className="text-slate-300">{safeMessage}</span>
          </div>
        </div>
        <div className="flex items-center gap-2 shrink-0">
          {onRetry && (
            <button
              onClick={onRetry}
              className="px-2.5 py-1 rounded-lg bg-slate-900 hover:bg-slate-800 text-slate-300 text-[11px] font-medium border border-slate-700 flex items-center gap-1.5 transition-colors"
            >
              <RefreshCw className="w-3 h-3" />
              <span>Retry</span>
            </button>
          )}
          {nextActionTo && nextActionLabel && (
            <Link
              to={nextActionTo}
              className="px-2.5 py-1 rounded-lg bg-cyan-700/80 hover:bg-cyan-600 text-white text-[11px] font-medium flex items-center gap-1 transition-colors"
            >
              <span>{nextActionLabel}</span>
              <ArrowRight className="w-3 h-3" />
            </Link>
          )}
        </div>
      </div>
    );
  }

  return (
    <div className="p-5 rounded-2xl bg-slate-900/90 border border-rose-900/50 space-y-4 shadow-lg">
      <div className="flex items-start gap-3.5">
        <div className="w-9 h-9 rounded-xl bg-rose-950/60 border border-rose-800 flex items-center justify-center text-rose-400 shrink-0">
          <AlertCircle className="w-5 h-5" />
        </div>
        <div className="space-y-1">
          <h4 className="text-sm font-bold text-white">{title}</h4>
          <p className="text-xs text-slate-300 leading-relaxed">{safeMessage}</p>
        </div>
      </div>

      <div className="flex flex-wrap items-center gap-3 pt-1">
        {onRetry && (
          <button
            onClick={onRetry}
            className="px-3.5 py-1.5 rounded-xl bg-slate-800 hover:bg-slate-700 text-white text-xs font-semibold flex items-center gap-1.5 border border-slate-700 transition-colors"
          >
            <RefreshCw className="w-3.5 h-3.5" />
            <span>Try Again</span>
          </button>
        )}

        {nextActionTo && nextActionLabel && (
          <Link
            to={nextActionTo}
            className="px-3.5 py-1.5 rounded-xl bg-cyan-600 hover:bg-cyan-500 text-white text-xs font-semibold flex items-center gap-1.5 transition-colors"
          >
            <span>{nextActionLabel}</span>
            <ArrowRight className="w-3.5 h-3.5" />
          </Link>
        )}

        {onNextAction && nextActionLabel && !nextActionTo && (
          <button
            onClick={onNextAction}
            className="px-3.5 py-1.5 rounded-xl bg-cyan-600 hover:bg-cyan-500 text-white text-xs font-semibold flex items-center gap-1.5 transition-colors"
          >
            <span>{nextActionLabel}</span>
            <ArrowRight className="w-3.5 h-3.5" />
          </button>
        )}

        {technicalDetail && (
          <button
            onClick={() => setShowTechnical(!showTechnical)}
            className="ml-auto text-xs text-slate-400 hover:text-slate-200 flex items-center gap-1 transition-colors py-1"
          >
            <span>Technical details</span>
            {showTechnical ? <ChevronUp className="w-3 h-3" /> : <ChevronDown className="w-3 h-3" />}
          </button>
        )}
      </div>

      {showTechnical && technicalDetail && (
        <div className="p-3 rounded-xl bg-slate-950 border border-slate-800 font-mono text-[11px] text-rose-300 break-all whitespace-pre-wrap max-h-40 overflow-y-auto">
          {technicalDetail}
        </div>
      )}
    </div>
  );
};

export default WorkflowError;
