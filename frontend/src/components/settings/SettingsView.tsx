import React, { useState, useEffect } from 'react';
import { useMedLingo } from '../../context/MedLingoContext';
import { getCapabilityBadge, sortLanguagesByRegion } from '../../data/languageRegistry';
import { Button } from '../ui/Button';
import { FormField, inputBaseClasses } from '../ui/FormField';
import { Search, ChevronDown, ChevronUp } from 'lucide-react';

export const SettingsView: React.FC = () => {
  const { settings, updateSettingsState, regions, languages, runtimeStatus, addToast } = useMedLingo();

  const [clinicName, setClinicName] = useState(settings.clinic_name);
  const [regionId, setRegionId] = useState(settings.region_id);
  const [defaultClinicianLang, setDefaultClinicianLang] = useState(settings.default_clinician_language);
  const [retentionHours, setRetentionHours] = useState(settings.audio_retention_hours);
  const [autoDelete, setAutoDelete] = useState(settings.auto_delete_expired_audio);
  const [search, setSearch] = useState('');
  const [saving, setSaving] = useState(false);
  const [showRuntime, setShowRuntime] = useState(false);

  useEffect(() => {
    setClinicName(settings.clinic_name);
    setRegionId(settings.region_id);
    setDefaultClinicianLang(settings.default_clinician_language);
    setRetentionHours(settings.audio_retention_hours);
    setAutoDelete(settings.auto_delete_expired_audio);
  }, [settings]);

  const handleReset = () => {
    setClinicName(settings.clinic_name);
    setRegionId(settings.region_id);
    setDefaultClinicianLang(settings.default_clinician_language);
    setRetentionHours(settings.audio_retention_hours);
    setAutoDelete(settings.auto_delete_expired_audio);
    addToast('Changes reverted', 'Form fields reset to saved clinic settings.', 'info');
  };

  const handleSave = async () => {
    setSaving(true);
    try {
      await updateSettingsState({
        clinic_name: clinicName,
        region_id: regionId,
        default_clinician_language: defaultClinicianLang,
        audio_retention_hours: retentionHours,
        auto_delete_expired_audio: autoDelete,
      });
    } catch (err) {
      addToast('Save failed', err instanceof Error ? err.message : 'Unable to save settings', 'error');
    } finally {
      setSaving(false);
    }
  };

  const activeRegion = regions.find(r => r.id === regionId) || regions[0];
  const filtered = sortLanguagesByRegion(languages, activeRegion).filter(
    l =>
      l.name.toLowerCase().includes(search.toLowerCase()) ||
      l.native_name.toLowerCase().includes(search.toLowerCase()) ||
      l.script.toLowerCase().includes(search.toLowerCase())
  );

  const indianLanguages = filtered.filter(l => l.category !== 'international');
  const internationalLanguages = filtered.filter(l => l.category === 'international');

  return (
    <div className="space-y-6 max-w-5xl">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h2 className="text-base font-semibold text-[#172B4D]">
            Clinic Administration &amp; Language Settings
          </h2>
          <p className="text-xs text-[#64748B]">
            Configure clinic region priorities, DPDP audio retention, and review language capability status.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Button variant="secondary" onClick={handleReset}>
            Cancel
          </Button>
          <Button loading={saving} onClick={handleSave}>
            Save changes
          </Button>
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        <div className="bg-white border border-[#DCE3ED] rounded-xl p-5 space-y-4">
          <h3 className="text-sm font-semibold text-[#172B4D]">Clinic identity &amp; region</h3>

          <FormField id="clinic-name" label="Clinic name">
            <input
              id="clinic-name"
              type="text"
              value={clinicName}
              onChange={e => setClinicName(e.target.value)}
              className={inputBaseClasses}
            />
          </FormField>

          <FormField id="clinic-region" label="Clinic region" hint={activeRegion?.description}>
            <select
              id="clinic-region"
              value={regionId}
              onChange={e => setRegionId(e.target.value)}
              className={inputBaseClasses}
            >
              {regions.map(r => (
                <option key={r.id} value={r.id}>
                  {r.name}
                </option>
              ))}
            </select>
          </FormField>

          <FormField id="default-clinician-lang" label="Default clinician preferred language">
            <select
              id="default-clinician-lang"
              value={defaultClinicianLang}
              onChange={e => setDefaultClinicianLang(e.target.value)}
              className={inputBaseClasses}
            >
              {languages.map(l => (
                <option key={l.code} value={l.code}>
                  {l.name} ({l.native_name})
                </option>
              ))}
            </select>
          </FormField>
        </div>

        <div className="bg-white border border-[#DCE3ED] rounded-xl p-5 space-y-4">
          <h3 className="text-sm font-semibold text-[#172B4D]">
            DPDP privacy &amp; audio retention
          </h3>

          <FormField
            id="retention-hours"
            label="Audio retention period (hours)"
            hint="Stored audio recordings expire automatically after this duration."
          >
            <input
              id="retention-hours"
              type="number"
              min={1}
              max={720}
              value={retentionHours}
              onChange={e => setRetentionHours(parseInt(e.target.value, 10) || 24)}
              className={inputBaseClasses}
            />
          </FormField>

          <label className="flex items-start gap-2.5 text-xs text-[#172B4D] cursor-pointer pt-1">
            <input
              type="checkbox"
              checked={autoDelete}
              onChange={e => setAutoDelete(e.target.checked)}
              className="w-4 h-4 mt-0.5 rounded border-[#DCE3ED] text-[#2563EB] focus:ring-[#2563EB]"
            />
            <span>Automatically purge expired audio binaries on startup and health checks</span>
          </label>

          {runtimeStatus && (
            <div className="pt-2 border-t border-[#DCE3ED]">
              <button
                type="button"
                onClick={() => setShowRuntime(!showRuntime)}
                className="inline-flex items-center gap-1.5 text-xs font-medium text-[#64748B] hover:text-[#172B4D]"
              >
                {showRuntime ? <ChevronUp className="w-3.5 h-3.5" /> : <ChevronDown className="w-3.5 h-3.5" />}
                <span>Local AI provider &amp; model availability</span>
              </button>

              {showRuntime && (
                <div className="mt-2.5 p-3 rounded-lg bg-[#F5F7FA] border border-[#DCE3ED] text-xs space-y-1.5">
                  <p className="text-[#172B4D]">{runtimeStatus.honest_capability_summary}</p>
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-1 text-[11px] font-mono text-[#64748B]">
                    <span>NLLB-200 runtime: {runtimeStatus.nllb_200_available ? 'Installed' : 'Not installed'}</span>
                    <span>NLLB-200 weights: {runtimeStatus.nllb_model_cached ? 'Cached (ready)' : 'Not cached'}</span>
                    <span>Whisper runtime: {runtimeStatus.whisper_local_available ? 'Installed' : 'Not installed'}</span>
                    <span>Whisper weights: {runtimeStatus.whisper_model_cached ? 'Cached (ready)' : 'Not cached'}</span>
                    <span>IndicConformer: {runtimeStatus.indic_conformer_available ? 'Installed' : 'Gated / optional'}</span>
                    <span>IndicTrans2: {runtimeStatus.indic_trans2_available ? 'Installed' : 'Gated / optional'}</span>
                    <span>API keys: {runtimeStatus.api_keys_configured ? 'Set' : 'None required'}</span>
                    <span>Translation mode: {runtimeStatus.active_translation_mode}</span>
                  </div>
                </div>
              )}
            </div>
          )}
        </div>
      </div>

      {/* Capability Registry Table */}
      <div className="space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div>
            <h3 className="text-sm font-semibold text-[#172B4D]">
              Language capability registry (22 Scheduled Indian + International)
            </h3>
            <p className="text-xs text-[#64748B]">
              Capabilities are reported by speech recognition, translation, and voice playback availability.
            </p>
          </div>
          <div className="relative w-full sm:w-64">
            <Search className="w-3.5 h-3.5 text-[#64748B] absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              value={search}
              onChange={e => setSearch(e.target.value)}
              placeholder="Filter languages or scripts..."
              aria-label="Filter language registry"
              className="w-full pl-8 pr-3 py-1.5 rounded-lg border border-[#DCE3ED] bg-white text-xs text-[#172B4D]"
            />
          </div>
        </div>

        <div className="bg-white border border-[#DCE3ED] rounded-xl overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs text-[#172B4D]">
              <thead>
                <tr className="bg-[#F5F7FA] border-b border-[#DCE3ED] text-[#64748B]">
                  <th className="py-2.5 px-4 font-semibold">Indian languages ({indianLanguages.length})</th>
                  <th className="py-2.5 px-3 font-semibold">Script</th>
                  <th className="py-2.5 px-3 font-semibold">Speech recognition</th>
                  <th className="py-2.5 px-3 font-semibold">Translation</th>
                  <th className="py-2.5 px-3 font-semibold">Voice playback</th>
                  <th className="py-2.5 px-4 font-semibold">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#DCE3ED]">
                {indianLanguages.map(l => {
                  const cap = getCapabilityBadge(l);
                  return (
                    <tr key={l.code} className="hover:bg-[#F5F7FA]">
                      <td className="py-2.5 px-4 font-semibold">
                        {l.name} <span className="text-[#64748B] font-normal">({l.native_name})</span>
                      </td>
                      <td className="py-2.5 px-3 text-[#64748B]">{l.script}</td>
                      <td className="py-2.5 px-3">{l.asr_available ? 'Demo / Adapter' : 'Manual assist'}</td>
                      <td className="py-2.5 px-3">{l.translation_available ? 'Available' : 'Manual'}</td>
                      <td className="py-2.5 px-3">{l.tts_available ? 'Browser speech' : 'Text card'}</td>
                      <td className="py-2.5 px-4">
                        <span className={`px-2 py-0.5 rounded border text-[11px] font-medium ${cap.classes}`}>
                          {cap.label}
                        </span>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>

        <div className="space-y-2">
          <h4 className="text-xs font-semibold text-[#64748B]">
            International languages ({internationalLanguages.length})
          </h4>
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5">
            {internationalLanguages.map(l => {
              const cap = getCapabilityBadge(l);
              return (
                <div key={l.code} className="p-3 rounded-lg bg-white border border-[#DCE3ED] text-xs">
                  <p className="font-semibold text-[#172B4D]">{l.name}</p>
                  <p className="text-[#64748B] text-[11px]">{l.native_name}</p>
                  <span className={`inline-block mt-1.5 px-2 py-0.5 rounded border text-[10px] font-medium ${cap.classes}`}>
                    {cap.label}
                  </span>
                </div>
              );
            })}
          </div>
        </div>
      </div>
    </div>
  );
};
