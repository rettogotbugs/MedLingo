import React from 'react';
import { useMedLingo } from '../../context/MedLingoContext';
import { Menu, Plus, Cpu, Wifi, WifiOff, RefreshCw } from 'lucide-react';
import { Button } from '../ui/Button';

interface HeaderProps {
  onMenuToggle: () => void;
}

export const Header: React.FC<HeaderProps> = ({ onMenuToggle }) => {
  const {
    activeTab,
    setActiveTab,
    settings,
    runtimeStatus,
    lowBandwidthMode,
    setLowBandwidthMode,
    backendError,
    refreshAll,
    addToast,
  } = useMedLingo();

  const isNeuralMlActive = Boolean(
    !backendError &&
      ((runtimeStatus?.nllb_200_available && runtimeStatus?.nllb_model_cached) ||
        runtimeStatus?.indic_trans2_available)
  );
  const modeLabel = lowBandwidthMode
    ? 'Low bandwidth'
    : isNeuralMlActive
    ? 'Neural ML mode'
    : 'Standard mode';

  const titles = {
    overview: 'Consultation Queue & Overview',
    intake: 'New Patient Intake',
    bridge: 'Clinician Language Bridge',
    after_visit: 'After-Visit Care',
    visits: 'Visit History',
    reports: 'Reports',
    settings: 'Language & Settings',
  }[activeTab];

  return (
    <header className="sticky top-0 z-30 h-16 bg-white border-b border-[#DCE3ED] px-4 sm:px-6 flex items-center justify-between gap-4 no-print">
      <div className="flex items-center gap-3 min-w-0">
        <button
          type="button"
          onClick={onMenuToggle}
          className="p-2 rounded-lg text-[#64748B] hover:text-[#172B4D] hover:bg-[#F5F7FA] lg:hidden"
          aria-label="Open navigation menu"
        >
          <Menu className="w-5 h-5" />
        </button>

        <div className="min-w-0">
          <h1 className="text-base sm:text-lg font-semibold text-[#172B4D] truncate">
            {titles}
          </h1>
          <p className="text-xs text-[#64748B] truncate hidden sm:block">
            {settings.clinic_name}
          </p>
        </div>
      </div>

      <div className="flex items-center gap-2.5 shrink-0">
        <button
          type="button"
          onClick={() => {
            const next = !lowBandwidthMode;
            setLowBandwidthMode(next);
            addToast(
              next
                ? 'Low-bandwidth mode enabled'
                : isNeuralMlActive
                ? 'Neural ML mode active'
                : 'Standard mode enabled',
              next
                ? 'Reduced visual density and offline draft priority active.'
                : isNeuralMlActive
                ? 'Local NLLB-200 neural translation pipeline active.'
                : 'Standard fallback clinical display active.',
              'info'
            );
          }}
          className={`hidden sm:inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg border text-xs font-medium transition-colors ${
            lowBandwidthMode
              ? 'bg-[#FFFBEB] border-[#FDE68A] text-[#B45309]'
              : isNeuralMlActive
              ? 'bg-[#EFF4FF] border-[#BFDBFE] text-[#1D4ED8]'
              : 'bg-white border-[#DCE3ED] text-[#64748B] hover:text-[#172B4D]'
          }`}
          title={
            isNeuralMlActive
              ? 'Local NLLB-200 neural translation active (click to toggle low-bandwidth mode)'
              : 'Fallback / demo translation mode active (click to toggle low-bandwidth mode)'
          }
        >
          {lowBandwidthMode ? (
            <WifiOff className="w-3.5 h-3.5" />
          ) : isNeuralMlActive ? (
            <Cpu className="w-3.5 h-3.5 text-[#2563EB]" />
          ) : (
            <Wifi className="w-3.5 h-3.5 text-[#15803D]" />
          )}
          <span className="hidden md:inline">{modeLabel}</span>
        </button>

        {backendError && (
          <Button
            variant="secondary"
            size="sm"
            onClick={() => refreshAll()}
            icon={<RefreshCw className="w-3.5 h-3.5" />}
          >
            Retry
          </Button>
        )}

        {activeTab !== 'intake' && (
          <Button size="sm" onClick={() => setActiveTab('intake')} icon={<Plus className="w-4 h-4" />}>
            <span className="hidden sm:inline">New Patient Intake</span>
            <span className="sm:hidden">Intake</span>
          </Button>
        )}
      </div>
    </header>
  );
};
