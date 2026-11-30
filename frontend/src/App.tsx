import React from 'react';
import { MedLingoProvider, useMedLingo } from './context/MedLingoContext';
import { MedLingoLayout } from './components/layout/MedLingoLayout';
import { OverviewDashboard } from './components/dashboard/OverviewDashboard';
import { NewPatientIntake } from './components/intake/NewPatientIntake';
import { PatientVisitsView } from './components/visits/PatientVisitsView';
import { LanguageBridgeView } from './components/bridge/LanguageBridgeView';
import { AfterVisitInstructionsView } from './components/afterVisit/AfterVisitInstructionsView';
import { ReportsView } from './components/reports/ReportsView';
import { SettingsView } from './components/settings/SettingsView';

const MedLingoContent: React.FC = () => {
  const { activeTab } = useMedLingo();

  return (
    <MedLingoLayout>
      {activeTab === 'overview' && <OverviewDashboard />}
      {activeTab === 'intake' && <NewPatientIntake />}
      {activeTab === 'visits' && <PatientVisitsView />}
      {activeTab === 'bridge' && <LanguageBridgeView />}
      {activeTab === 'after_visit' && <AfterVisitInstructionsView />}
      {activeTab === 'reports' && <ReportsView />}
      {activeTab === 'settings' && <SettingsView />}
    </MedLingoLayout>
  );
};

export const App: React.FC = () => {
  return (
    <MedLingoProvider>
      <MedLingoContent />
    </MedLingoProvider>
  );
};

export default App;
