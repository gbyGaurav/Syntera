import { Component, ErrorInfo, ReactNode } from 'react';
import { AlertTriangle, RefreshCw, Home, ChevronDown, ChevronUp, ShieldCheck } from 'lucide-react';

interface Props {
  children: ReactNode;
  fallbackTitle?: string;
  onReset?: () => void;
}

interface State {
  hasError: boolean;
  error: Error | null;
  errorInfo: ErrorInfo | null;
  showDetails: boolean;
}

export class ErrorBoundary extends Component<Props, State> {
  public state: State = {
    hasError: false,
    error: null,
    errorInfo: null,
    showDetails: false,
  };

  public static getDerivedStateFromError(error: Error): Partial<State> {
    return { hasError: true, error };
  }

  public componentDidCatch(error: Error, errorInfo: ErrorInfo) {
    console.error('SYNTERA ErrorBoundary caught an unhandled render error:', error, errorInfo);
    this.setState({ error, errorInfo });
  }

  private handleReset = () => {
    this.setState({
      hasError: false,
      error: null,
      errorInfo: null,
      showDetails: false,
    });
    if (this.props.onReset) {
      this.props.onReset();
    }
  };

  private handleReturnToWorkflow = () => {
    window.location.href = '/';
  };

  private toggleDetails = () => {
    this.setState((prev) => ({ showDetails: !prev.showDetails }));
  };

  public render() {
    if (this.state.hasError) {
      return (
        <div className="min-h-[420px] flex items-center justify-center p-6">
          <div className="w-full max-w-2xl rounded-2xl bg-slate-900/90 border border-slate-800 p-8 shadow-2xl backdrop-blur-sm space-y-6">
            {/* Header Icon & Title */}
            <div className="flex items-start gap-4">
              <div className="w-12 h-12 rounded-xl bg-amber-950/60 border border-amber-800/80 flex items-center justify-center text-amber-400 shrink-0">
                <AlertTriangle className="w-6 h-6" />
              </div>
              <div className="space-y-1">
                <h3 className="text-lg font-bold text-white">
                  {this.props.fallbackTitle || "Something went wrong"}
                </h3>
                <p className="text-sm text-slate-300">
                  SYNTERA couldn't open this part of the workflow. Your original dataset is completely safe and unmodified.
                </p>
              </div>
            </div>

            {/* Immutability Assurance Note */}
            <div className="flex items-center gap-3 p-3.5 rounded-xl bg-emerald-950/20 border border-emerald-900/50 text-xs text-emerald-300">
              <ShieldCheck className="w-5 h-5 text-emerald-400 shrink-0" />
              <span>
                <strong>Zero Mutation Safeguard:</strong> Raw snapshot <code>v0</code> is stored as an immutable Parquet archive. No data has been corrupted.
              </span>
            </div>

            {/* User Action Buttons */}
            <div className="flex flex-wrap items-center gap-3 pt-2">
              <button
                type="button"
                onClick={this.handleReset}
                className="px-4 py-2.5 rounded-xl bg-cyan-600 hover:bg-cyan-500 text-white text-xs font-semibold flex items-center gap-2 shadow-lg shadow-cyan-950/50 transition-all cursor-pointer"
              >
                <RefreshCw className="w-4 h-4" />
                <span>Try Again</span>
              </button>

              <button
                type="button"
                onClick={this.handleReturnToWorkflow}
                className="px-4 py-2.5 rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-200 text-xs font-semibold flex items-center gap-2 border border-slate-700 transition-all cursor-pointer"
              >
                <Home className="w-4 h-4" />
                <span>Return to Workflow</span>
              </button>

              <button
                type="button"
                onClick={this.toggleDetails}
                className="ml-auto text-xs text-slate-400 hover:text-slate-200 flex items-center gap-1.5 transition-colors py-2 px-1"
              >
                <span>Technical details</span>
                {this.state.showDetails ? (
                  <ChevronUp className="w-3.5 h-3.5" />
                ) : (
                  <ChevronDown className="w-3.5 h-3.5" />
                )}
              </button>
            </div>

            {/* Collapsible Technical Details */}
            {this.state.showDetails && (
              <div className="rounded-xl bg-slate-950 border border-slate-800 p-4 space-y-3 text-xs">
                <div className="font-mono text-rose-400 font-medium break-all">
                  {this.state.error?.name}: {this.state.error?.message}
                </div>
                {this.state.error?.stack && (
                  <pre className="text-[11px] font-mono text-slate-400 whitespace-pre-wrap max-h-48 overflow-y-auto bg-slate-900/80 p-3 rounded-lg border border-slate-800/80">
                    {this.state.error.stack}
                  </pre>
                )}
                {this.state.errorInfo?.componentStack && (
                  <div className="space-y-1">
                    <span className="text-[10px] text-slate-500 uppercase tracking-wider font-semibold">Component Stack:</span>
                    <pre className="text-[11px] font-mono text-slate-400 whitespace-pre-wrap max-h-36 overflow-y-auto bg-slate-900/80 p-2.5 rounded-lg border border-slate-800/80">
                      {this.state.errorInfo.componentStack}
                    </pre>
                  </div>
                )}
              </div>
            )}
          </div>
        </div>
      );
    }

    return this.props.children;
  }
}

export default ErrorBoundary;
