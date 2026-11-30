import React, { useState } from 'react';
import { Sidebar } from './Sidebar';
import { Header } from './Header';
import { ToastContainer } from '../common/ToastContainer';
import { useMedLingo } from '../../context/MedLingoContext';
import { CLINICAL_SAFETY_DISCLAIMER } from '../../data/languageRegistry';
import { ErrorState, LoadingState } from '../ui/States';

interface MedLingoLayoutProps {
  children: React.ReactNode;
}

export const MedLingoLayout: React.FC<MedLingoLayoutProps> = ({ children }) => {
  const [mobileOpen, setMobileOpen] = useState(false);
  const { backendError, refreshAll, loading } = useMedLingo();

  return (
    <div className="min-h-screen bg-[#F5F7FA] text-[#172B4D] flex">
      <Sidebar mobileOpen={mobileOpen} setMobileOpen={setMobileOpen} />

      <div className="flex-1 lg:pl-60 print:pl-0 flex flex-col min-w-0">
        <Header onMenuToggle={() => setMobileOpen(!mobileOpen)} />

        <main className="flex-1 px-4 sm:px-6 py-6 max-w-[1440px] w-full mx-auto space-y-6">
          {backendError && (
            <ErrorState
              title="Backend connection unavailable"
              message={`${backendError}. Offline draft saving remains available in New Patient Intake.`}
              onRetry={() => refreshAll()}
            />
          )}

          {loading ? <LoadingState /> : children}
        </main>

        <footer className="px-4 sm:px-6 py-3.5 border-t border-[#DCE3ED] bg-white text-xs text-[#64748B] no-print">
          <div className="max-w-[1440px] mx-auto flex flex-col sm:flex-row sm:items-center justify-between gap-2">
            <span>{CLINICAL_SAFETY_DISCLAIMER}</span>
            <span className="shrink-0">Synthetic demonstration data</span>
          </div>
        </footer>
      </div>

      <ToastContainer />
    </div>
  );
};
