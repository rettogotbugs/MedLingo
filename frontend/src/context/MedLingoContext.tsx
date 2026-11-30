import React, { createContext, useContext, useState, useEffect, useCallback } from 'react';
import {
  ClinicRegionPreset,
  ClinicSettings,
  Encounter,
  LanguageCapability,
  OperationalMetrics,
  ProviderRuntimeStatus,
} from '../types/medlingo';
import { medlingoApi } from '../api/medlingoApi';
import { FALLBACK_LANGUAGES, FALLBACK_REGIONS } from '../data/languageRegistry';

export type NavigationTab =
  | 'overview'
  | 'intake'
  | 'visits'
  | 'bridge'
  | 'after_visit'
  | 'reports'
  | 'settings';

export interface ToastNotification {
  id: string;
  title: string;
  description: string;
  type: 'success' | 'info' | 'warning' | 'error';
}

interface MedLingoContextType {
  activeTab: NavigationTab;
  setActiveTab: (tab: NavigationTab) => void;

  // Backend data & status
  loading: boolean;
  backendError: string | null;
  refreshAll: () => Promise<void>;
  encounters: Encounter[];
  selectedEncounterId: string | null;
  selectedEncounter: Encounter | null;
  selectEncounter: (id: string, targetTab?: NavigationTab) => void;
  upsertEncounterInState: (enc: Encounter) => void;
  removeEncounterFromState: (id: string) => void;

  // Language & clinic capabilities
  languages: LanguageCapability[];
  regions: ClinicRegionPreset[];
  settings: ClinicSettings;
  updateSettingsState: (next: ClinicSettings) => Promise<void>;
  runtimeStatus: ProviderRuntimeStatus | null;
  metrics: OperationalMetrics | null;

  // Search & filters
  searchQuery: string;
  setSearchQuery: (q: string) => void;

  // Low-bandwidth / patient accessible mode
  lowBandwidthMode: boolean;
  setLowBandwidthMode: (val: boolean) => void;

  // Toast notifications
  toasts: ToastNotification[];
  addToast: (title: string, description: string, type?: 'success' | 'info' | 'warning' | 'error') => void;
  removeToast: (id: string) => void;
}

const MedLingoContext = createContext<MedLingoContextType | undefined>(undefined);

const DEFAULT_SETTINGS: ClinicSettings = {
  clinic_name: 'Guwahati Community Health Centre (Synthetic Sandbox)',
  region_id: 'assam_northeast',
  default_clinician_language: 'en',
  audio_retention_hours: 24,
  auto_delete_expired_audio: true,
};

export const MedLingoProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [activeTab, setActiveTab] = useState<NavigationTab>('overview');
  const [loading, setLoading] = useState<boolean>(true);
  const [backendError, setBackendError] = useState<string | null>(null);

  const [encounters, setEncounters] = useState<Encounter[]>([]);
  const [selectedEncounterId, setSelectedEncounterId] = useState<string | null>(null);
  const [languages, setLanguages] = useState<LanguageCapability[]>(FALLBACK_LANGUAGES);
  const [regions, setRegions] = useState<ClinicRegionPreset[]>(FALLBACK_REGIONS);
  const [settings, setSettings] = useState<ClinicSettings>(DEFAULT_SETTINGS);
  const [runtimeStatus, setRuntimeStatus] = useState<ProviderRuntimeStatus | null>(null);
  const [metrics, setMetrics] = useState<OperationalMetrics | null>(null);

  const [searchQuery, setSearchQuery] = useState('');
  const [lowBandwidthMode, setLowBandwidthMode] = useState(false);
  const [toasts, setToasts] = useState<ToastNotification[]>([]);

  const removeToast = useCallback((id: string) => {
    setToasts(prev => prev.filter(t => t.id !== id));
  }, []);

  const addToast = useCallback(
    (title: string, description: string, type: 'success' | 'info' | 'warning' | 'error' = 'info') => {
      const id = Math.random().toString(36).slice(2, 9);
      setToasts(prev => [...prev, { id, title, description, type }]);
      setTimeout(() => removeToast(id), 4500);
    },
    [removeToast]
  );

  const refreshAll = useCallback(async () => {
    setLoading(true);
    setBackendError(null);
    try {
      const [capData, encList, settingsData, metricsData] = await Promise.all([
        medlingoApi.getCapabilities(),
        medlingoApi.listEncounters(),
        medlingoApi.getSettings(),
        medlingoApi.getMetrics(),
      ]);
      setLanguages(capData.languages);
      setRegions(capData.regions);
      setRuntimeStatus(capData.runtime);
      setEncounters(encList);
      setSettings(settingsData);
      setMetrics(metricsData);
      setSelectedEncounterId(prev => prev || (encList[0]?.id ?? null));
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Unable to reach MedLingo FastAPI backend';
      setBackendError(msg);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refreshAll();
  }, [refreshAll]);

  const selectEncounter = (id: string, targetTab?: NavigationTab) => {
    setSelectedEncounterId(id);
    if (targetTab) {
      setActiveTab(targetTab);
    }
    window.scrollTo({ top: 0, behavior: 'smooth' });
  };

  const upsertEncounterInState = (enc: Encounter) => {
    setEncounters(prev => {
      const exists = prev.some(e => e.id === enc.id);
      return exists ? prev.map(e => (e.id === enc.id ? enc : e)) : [enc, ...prev];
    });
    setSelectedEncounterId(enc.id);
    medlingoApi.getMetrics().then(setMetrics).catch(() => {});
  };

  const removeEncounterFromState = (id: string) => {
    setEncounters(prev => prev.filter(e => e.id !== id));
    setSelectedEncounterId(prev => (prev === id ? null : prev));
    medlingoApi.getMetrics().then(setMetrics).catch(() => {});
  };

  const updateSettingsState = async (next: ClinicSettings) => {
    const saved = await medlingoApi.updateSettings(next);
    setSettings(saved);
    addToast('Clinic Settings Saved', `Active region updated and persisted to SQLite.`, 'success');
  };

  const selectedEncounter =
    encounters.find(e => e.id === selectedEncounterId) || encounters[0] || null;

  return (
    <MedLingoContext.Provider
      value={{
        activeTab,
        setActiveTab,
        loading,
        backendError,
        refreshAll,
        encounters,
        selectedEncounterId,
        selectedEncounter,
        selectEncounter,
        upsertEncounterInState,
        removeEncounterFromState,
        languages,
        regions,
        settings,
        updateSettingsState,
        runtimeStatus,
        metrics,
        searchQuery,
        setSearchQuery,
        lowBandwidthMode,
        setLowBandwidthMode,
        toasts,
        addToast,
        removeToast,
      }}
    >
      {children}
    </MedLingoContext.Provider>
  );
};

export const useMedLingo = () => {
  const ctx = useContext(MedLingoContext);
  if (!ctx) throw new Error('useMedLingo must be used inside MedLingoProvider');
  return ctx;
};
