import React, { useEffect, useState } from 'react';
import { NavLink, useLocation } from 'react-router-dom';
import {
  Home,
  UploadCloud,
  Activity,
  Wrench,
  ShieldCheck,
  Award,
  TrendingUp,
  FileText,
  GitBranch,
  ChevronDown,
  ChevronUp,
  FileSpreadsheet,
  CheckCircle2,
  UserCheck,
  PlayCircle,
  BarChart3,
  AlertTriangle,
  Cpu,
} from 'lucide-react';
import { getActiveDatasetId, setActiveDatasetId } from '../../utils/workflow';

interface NavItem {
  to: string;
  label: string;
  icon: React.ComponentType<{ className?: string }>;
  withDataset?: boolean;
}

const primaryWorkflowItems: NavItem[] = [
  { to: '/upload', label: '1. Upload Data', icon: UploadCloud, withDataset: false },
  { to: '/health', label: '2. Check Health', icon: Activity, withDataset: true },
  { to: '/review-fix', label: '3. Fix Issues', icon: Wrench, withDataset: true },
  { to: '/verify', label: '4. Verify & Approve', icon: ShieldCheck, withDataset: true },
  { to: '/trusted', label: '5. Download Data', icon: Award, withDataset: true },
];

const analyticsItems: NavItem[] = [
  { to: '/evaluation', label: 'ML Impact', icon: TrendingUp, withDataset: true },
  { to: '/reports', label: 'Reports & PDF', icon: FileText, withDataset: true },
  { to: '/lineage', label: 'Version History', icon: GitBranch, withDataset: true },
];

const advancedEngineeringItems: NavItem[] = [
  { to: '/profile', label: 'Dataset Profile', icon: FileSpreadsheet, withDataset: true },
  { to: '/quality', label: 'Quality Assessment', icon: CheckCircle2, withDataset: true },
  { to: '/repair-plan', label: 'AI Repair Plan', icon: Wrench, withDataset: true },
  { to: '/gate1', label: 'Human Gate 1 Audit', icon: UserCheck, withDataset: true },
  { to: '/execution', label: 'Agent Execution', icon: PlayCircle, withDataset: true },
  { to: '/validation', label: 'Differential Validation', icon: BarChart3, withDataset: true },
  { to: '/critic', label: 'Adversarial Critic', icon: AlertTriangle, withDataset: true },
  { to: '/readiness', label: 'ML Readiness', icon: Cpu, withDataset: true },
  { to: '/gate2', label: 'Human Gate 2 Audit', icon: Award, withDataset: true },
];

interface SidebarProps {
  onNavigate?: () => void;
}

export const Sidebar: React.FC<SidebarProps> = ({ onNavigate }) => {
  const location = useLocation();
  const [activeId, setActiveId] = useState<string>(() => getActiveDatasetId());
  const [developerMode, setDeveloperMode] = useState<boolean>(() => {
    try {
      return localStorage.getItem('syntera_dev_mode') === 'true';
    } catch {
      return false;
    }
  });
  const [showAdvanced, setShowAdvanced] = useState<boolean>(false);

  // Sync active dataset id from URL or custom events
  useEffect(() => {
    const parts = location.pathname.split('/').filter(Boolean);
    if (parts.length >= 2 && parts[1].startsWith('ds_')) {
      setActiveDatasetId(parts[1]);
      setActiveId(parts[1]);
    }
  }, [location.pathname]);

  useEffect(() => {
    const handler = (e: Event) => {
      const detail = (e as CustomEvent<string>).detail;
      if (detail) setActiveId(detail);
    };
    window.addEventListener('syntera-active-dataset', handler);
    return () => window.removeEventListener('syntera-active-dataset', handler);
  }, []);

  const toggleDeveloperMode = () => {
    const next = !developerMode;
    setDeveloperMode(next);
    setShowAdvanced(next);
    try {
      localStorage.setItem('syntera_dev_mode', String(next));
    } catch {
      // ignore
    }
  };

  const buildTarget = (item: NavItem) => {
    if (item.withDataset && activeId) {
      return `${item.to}/${activeId}`;
    }
    return item.to;
  };

  return (
    <aside className="w-56 bg-slate-950 border-r border-slate-800/80 p-3.5 flex flex-col justify-between shrink-0 h-full">
      <div className="space-y-5 overflow-y-auto">
        {/* Home */}
        <div>
          <NavLink
            to="/"
            end
            onClick={onNavigate}
            className={({ isActive }) =>
              `flex items-center gap-2.5 px-3 py-2 rounded-xl text-xs font-semibold transition-colors ${
                isActive
                  ? 'bg-cyan-600/15 text-cyan-300 border border-cyan-500/30'
                  : 'text-slate-400 hover:text-slate-200 hover:bg-slate-900/60'
              }`
            }
          >
            <Home className="w-4 h-4 text-cyan-400" />
            <span>Home</span>
          </NavLink>
        </div>

        {/* Simple 5-Step Guided Flow */}
        <div>
          <div className="text-[10px] font-bold uppercase tracking-wider text-slate-500 px-3 mb-1.5">
            Clean Your Data
          </div>
          <nav className="space-y-1">
            {primaryWorkflowItems.map((item) => {
              const Icon = item.icon;
              return (
                <NavLink
                  key={item.to}
                  to={buildTarget(item)}
                  onClick={onNavigate}
                  className={({ isActive }) =>
                    `flex items-center gap-2.5 px-3 py-2 rounded-xl text-xs font-medium transition-all ${
                      isActive
                        ? 'bg-cyan-600/20 text-cyan-200 border border-cyan-500/40 font-semibold'
                        : 'text-slate-400 hover:text-slate-200 hover:bg-slate-900/60'
                    }`
                  }
                >
                  <Icon className="w-4 h-4 text-cyan-400 shrink-0" />
                  <span className="truncate">{item.label}</span>
                </NavLink>
              );
            })}
          </nav>
        </div>

        {/* Reports & Extras */}
        <div>
          <div className="text-[10px] font-bold uppercase tracking-wider text-slate-500 px-3 mb-1.5">
            Reports &amp; History
          </div>
          <nav className="space-y-1">
            {analyticsItems.map((item) => {
              const Icon = item.icon;
              return (
                <NavLink
                  key={item.to}
                  to={buildTarget(item)}
                  onClick={onNavigate}
                  className={({ isActive }) =>
                    `flex items-center gap-2.5 px-3 py-2 rounded-xl text-xs font-medium transition-colors ${
                      isActive
                        ? 'bg-cyan-600/15 text-cyan-300 border border-cyan-500/30 font-semibold'
                        : 'text-slate-400 hover:text-slate-200 hover:bg-slate-900/60'
                    }`
                  }
                >
                  <Icon className="w-4 h-4 text-cyan-400 shrink-0" />
                  <span className="truncate">{item.label}</span>
                </NavLink>
              );
            })}
          </nav>
        </div>

        {/* Optional Developer Pages (only shown when Developer View is enabled) */}
        {developerMode && (
          <div>
            <button
              onClick={() => setShowAdvanced(!showAdvanced)}
              className="w-full flex items-center justify-between px-3 py-1.5 text-[10px] font-bold uppercase tracking-wider text-slate-500 hover:text-slate-300 transition-colors"
            >
              <span>Engineering Pages</span>
              {showAdvanced ? <ChevronUp className="w-3.5 h-3.5" /> : <ChevronDown className="w-3.5 h-3.5" />}
            </button>

            {showAdvanced && (
              <nav className="space-y-1 mt-1 pl-1 border-l border-slate-800 ml-3">
                {advancedEngineeringItems.map((item) => {
                  const Icon = item.icon;
                  return (
                    <NavLink
                      key={item.to}
                      to={buildTarget(item)}
                      onClick={onNavigate}
                      className={({ isActive }) =>
                        `flex items-center gap-2 px-2.5 py-1.5 rounded-lg text-[11px] font-medium transition-colors ${
                          isActive
                            ? 'bg-slate-900 text-cyan-300 font-semibold'
                            : 'text-slate-400 hover:text-slate-200 hover:bg-slate-900/40'
                        }`
                      }
                    >
                      <Icon className="w-3.5 h-3.5 text-slate-500 shrink-0" />
                      <span className="truncate">{item.label}</span>
                    </NavLink>
                  );
                })}
              </nav>
            )}
          </div>
        )}
      </div>

      {/* Subtle Developer Mode Toggle */}
      <div className="pt-4 border-t border-slate-800/70">
        <button
          type="button"
          onClick={toggleDeveloperMode}
          className="w-full flex items-center justify-between px-3 py-2 rounded-lg text-[11px] text-slate-500 hover:text-slate-300 hover:bg-slate-900/50 transition-colors cursor-pointer"
        >
          <span>Developer View</span>
          <span
            className={`px-1.5 py-0.5 rounded text-[10px] font-semibold ${
              developerMode ? 'bg-cyan-950 text-cyan-300' : 'bg-slate-900 text-slate-500'
            }`}
          >
            {developerMode ? 'ON' : 'OFF'}
          </span>
        </button>
      </div>
    </aside>
  );
};

export default Sidebar;
