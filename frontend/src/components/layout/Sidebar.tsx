import React from 'react';
import { useMedLingo, NavigationTab } from '../../context/MedLingoContext';
import {
  LayoutDashboard,
  Mic,
  Languages,
  ClipboardCheck,
  FileText,
  BarChart3,
  Settings,
} from 'lucide-react';
import { NavItem } from '../ui/NavItem';

interface SidebarProps {
  mobileOpen: boolean;
  setMobileOpen: (open: boolean) => void;
}

export const Sidebar: React.FC<SidebarProps> = ({ mobileOpen, setMobileOpen }) => {
  const { activeTab, setActiveTab, encounters, settings } = useMedLingo();

  const awaitingCount = encounters.filter(e => !e.clinician_reviewed).length;
  const pendingCareCount = encounters.filter(
    e => e.clinician_reviewed && !e.instructions_approved
  ).length;

  const clinicalNav: {
    id: NavigationTab;
    label: string;
    icon: React.ElementType;
    badge?: string | number;
  }[] = [
    { id: 'overview', label: 'Overview', icon: LayoutDashboard },
    { id: 'intake', label: 'New Patient Intake', icon: Mic },
    {
      id: 'bridge',
      label: 'Language Bridge',
      icon: Languages,
      badge: awaitingCount > 0 ? awaitingCount : undefined,
    },
    {
      id: 'after_visit',
      label: 'After-Visit Care',
      icon: ClipboardCheck,
      badge: pendingCareCount > 0 ? pendingCareCount : undefined,
    },
    {
      id: 'visits',
      label: 'Visit History',
      icon: FileText,
      badge: encounters.length,
    },
  ];

  const workspaceNav: {
    id: NavigationTab;
    label: string;
    icon: React.ElementType;
  }[] = [
    { id: 'reports', label: 'Reports', icon: BarChart3 },
    { id: 'settings', label: 'Language & Settings', icon: Settings },
  ];

  const handleNav = (tab: NavigationTab) => {
    setActiveTab(tab);
    setMobileOpen(false);
  };

  return (
    <>
      {mobileOpen && (
        <div
          onClick={() => setMobileOpen(false)}
          className="fixed inset-0 z-40 bg-[#101D35]/50 lg:hidden"
        />
      )}

      <aside
        className={`fixed top-0 bottom-0 left-0 z-50 w-60 bg-[#101D35] border-r border-[#1E3A68]/60 text-white flex flex-col transition-transform duration-200 lg:translate-x-0 ${
          mobileOpen ? 'translate-x-0' : '-translate-x-full'
        }`}
      >
        {/* MEDLINGO Brand Header */}
        <div className="px-4 h-16 border-b border-[#1E3A68]/70 flex items-center gap-2.5 shrink-0">
          <div
            className="w-7 h-7 rounded-lg bg-[#2563EB] flex items-center justify-center shrink-0"
            aria-hidden="true"
          >
            <svg
              viewBox="0 0 24 24"
              className="w-4 h-4 text-white"
              fill="none"
              stroke="currentColor"
              strokeWidth="2.5"
              strokeLinecap="round"
            >
              <path d="M12 5v14M5 12h14" />
            </svg>
          </div>
          <div className="min-w-0">
            <span className="text-sm font-bold tracking-wide text-white block leading-none">
              MEDLINGO
            </span>
            <span className="text-[11px] text-slate-300 block mt-1 truncate">
              Healthcare without language barriers
            </span>
          </div>
        </div>

        {/* Grouped Navigation */}
        <nav className="flex-1 px-3 py-4 space-y-6 overflow-y-auto" aria-label="Sidebar navigation">
          <div className="space-y-1">
            <p className="px-3 pb-1 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
              Clinical Workflows
            </p>
            {clinicalNav.map(item => (
              <NavItem
                key={item.id}
                label={item.label}
                icon={item.icon}
                active={activeTab === item.id}
                badge={item.badge}
                onClick={() => handleNav(item.id)}
              />
            ))}
          </div>

          <div className="space-y-1">
            <p className="px-3 pb-1 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
              Clinic Workspace
            </p>
            {workspaceNav.map(item => (
              <NavItem
                key={item.id}
                label={item.label}
                icon={item.icon}
                active={activeTab === item.id}
                onClick={() => handleNav(item.id)}
              />
            ))}
          </div>
        </nav>

        {/* Clinic Context & Clinician Profile */}
        <div className="p-3 border-t border-[#1E3A68]/70 space-y-2.5">
          <button
            type="button"
            onClick={() => handleNav('settings')}
            className="w-full text-left px-2.5 py-2 rounded-lg bg-[#1E3A68]/40 hover:bg-[#1E3A68]/70 border border-[#1E3A68] transition-colors"
          >
            <p className="text-xs font-medium text-slate-100 truncate">{settings.clinic_name}</p>
            <p className="text-[11px] text-slate-400 mt-0.5">Synthetic demo environment</p>
          </button>

          <div className="flex items-center gap-2.5 px-1 py-0.5">
            <div className="w-7 h-7 rounded-full bg-[#2563EB] text-white flex items-center justify-center text-xs font-semibold shrink-0">
              AS
            </div>
            <div className="min-w-0">
              <p className="text-xs font-medium text-white truncate">Dr. Ananya Sharma</p>
              <p className="text-[11px] text-slate-400 truncate">Attending Clinician</p>
            </div>
          </div>
        </div>
      </aside>
    </>
  );
};
