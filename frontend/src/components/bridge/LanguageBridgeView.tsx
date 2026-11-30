import React, { useState, useEffect } from 'react';
import { useMedLingo } from '../../context/MedLingoContext';
import { medlingoApi } from '../../api/medlingoApi';
import { Encounter, StructuredIntakeSummary, UnclearSpan } from '../../types/medlingo';
import { Button } from '../ui/Button';
import { VisitStatusIndicator } from '../ui/VisitStatusIndicator';
import { ConfidenceIndicator } from '../ui/ConfidenceIndicator';
import { AudioPlayer } from '../ui/AudioPlayer';
import { TranscriptPanel } from '../ui/TranscriptPanel';
import { TranslationComparison } from '../ui/TranslationComparison';
import { PatientInfoRow } from '../ui/PatientInfoRow';
import { EmptyState } from '../ui/States';
import { ModalDrawer } from '../ui/ModalDrawer';
import { inputBaseClasses } from '../ui/FormField';
import { formatAsrOrInputLabel } from '../../utils/providerLabels';
import { ArrowRight, CheckCircle2, ChevronDown, ChevronUp } from 'lucide-react';

export const LanguageBridgeView: React.FC = () => {
  const {
    encounters,
    selectedEncounter,
    selectEncounter,
    languages,
    upsertEncounterInState,
    setActiveTab,
    addToast,
  } = useMedLingo();

  const [clinicianLang, setClinicianLang] = useState('en');
  const [clinicianNotes, setClinicianNotes] = useState('');
  const [translatedEdit, setTranslatedEdit] = useState('');
  const [summaryEdit, setSummaryEdit] = useState<StructuredIntakeSummary | null>(null);
  const [saving, setSaving] = useState(false);
  const [activeUnclear, setActiveUnclear] = useState<UnclearSpan | null>(null);
  const [showAudit, setShowAudit] = useState(false);

  useEffect(() => {
    if (!selectedEncounter) return;
    setClinicianLang(selectedEncounter.clinician_language_code);
    setClinicianNotes(selectedEncounter.clinician_notes);
    setTranslatedEdit(selectedEncounter.translated_transcript);
    setSummaryEdit(selectedEncounter.structured_summary);
  }, [selectedEncounter]);

  if (!selectedEncounter || !summaryEdit) {
    return (
      <EmptyState
        title="No encounter selected"
        description="Start a new patient voice intake to compare patient and clinician languages."
        actionLabel="New Patient Intake"
        onAction={() => setActiveTab('intake')}
      />
    );
  }

  const getLang = (code: string) => languages.find(l => l.code === code);
  const patientLang = getLang(selectedEncounter.patient_language_code);

  const isWisprFlowInput =
    selectedEncounter.processing_mode !== 'demo' &&
    selectedEncounter.asr_provider_used !== 'faster_whisper' &&
    selectedEncounter.input_source !== 'demo_scenario' &&
    selectedEncounter.input_source !== 'optional_local_asr' &&
    (selectedEncounter.input_source === 'wispr_flow_text_field' ||
      selectedEncounter.asr_provider_used === 'wispr_flow_text_field' ||
      selectedEncounter.asr_mode === 'manual_input');

  const qualityLabelMap: Record<string, string> = {
    ready_for_review: 'Ready for review',
    needs_correction: 'Needs correction',
    unable_to_transcribe_reliably: 'Unable to transcribe reliably',
  };

  const handleClinicianLangSwitch = async (nextCode: string) => {
    setClinicianLang(nextCode);
    setSaving(true);
    try {
      const updated = await medlingoApi.updateBridgeReview(selectedEncounter.id, {
        clinician_language_code: nextCode,
        mark_reviewed: false,
      });
      upsertEncounterInState(updated);
      addToast(
        'Clinician language updated',
        `Translated statement to ${getLang(nextCode)?.name || nextCode}.`,
        'info'
      );
    } catch (err) {
      addToast('Translation error', err instanceof Error ? err.message : 'Unable to switch language', 'error');
    } finally {
      setSaving(false);
    }
  };

  const handleFieldEdit = (
    key: keyof Omit<StructuredIntakeSummary, 'missing_or_unclear'>,
    val: string
  ) => {
    setSummaryEdit(prev =>
      prev ? { ...prev, [key]: { value: val, source: 'clinician_edited' } } : prev
    );
  };

  const handleSave = async (markReviewed: boolean) => {
    setSaving(true);
    try {
      const updated: Encounter = await medlingoApi.updateBridgeReview(selectedEncounter.id, {
        clinician_language_code: clinicianLang,
        clinician_notes: clinicianNotes,
        translated_transcript: translatedEdit,
        structured_summary: summaryEdit,
        mark_reviewed: markReviewed,
      });
      upsertEncounterInState(updated);
      addToast(
        markReviewed ? 'Clinician review confirmed' : 'Draft changes saved',
        markReviewed
          ? 'Review saved with original patient statement preserved.'
          : 'Clinician edits stored in SQLite.',
        'success'
      );
    } catch (err) {
      addToast('Save failed', err instanceof Error ? err.message : 'Unable to save review', 'error');
    } finally {
      setSaving(false);
    }
  };

  const handleDeleteAudio = async () => {
    try {
      const updated = await medlingoApi.deleteEncounterAudio(selectedEncounter.id);
      upsertEncounterInState(updated);
      addToast('Audio deleted', 'Stored recording removed per DPDP retention control.', 'success');
    } catch (err) {
      addToast('Delete failed', err instanceof Error ? err.message : 'Could not delete audio', 'error');
    }
  };

  const fields: { key: keyof Omit<StructuredIntakeSummary, 'missing_or_unclear'>; label: string }[] = [
    { key: 'main_concern', label: 'Main concern' },
    { key: 'symptoms', label: 'Symptoms' },
    { key: 'onset', label: 'Onset' },
    { key: 'duration', label: 'Duration' },
    { key: 'severity', label: 'Severity' },
    { key: 'previous_medication', label: 'Previous medication' },
    { key: 'allergies', label: 'Allergies' },
    { key: 'relevant_history', label: 'Relevant history' },
  ];

  return (
    <div className="space-y-5">
      {/* Top Encounter & Independent Language Bar */}
      <div className="bg-white border border-[#DCE3ED] rounded-xl p-4 flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div className="flex flex-wrap items-center gap-3">
          <select
            aria-label="Select patient encounter"
            value={selectedEncounter.id}
            onChange={e => selectEncounter(e.target.value)}
            className="px-3 py-1.5 rounded-lg border border-[#DCE3ED] bg-[#F5F7FA] text-sm font-semibold text-[#172B4D]"
          >
            {encounters.map(enc => (
              <option key={enc.id} value={enc.id}>
                {enc.patient_name} ({enc.synthetic_id})
              </option>
            ))}
          </select>
          <VisitStatusIndicator status={selectedEncounter.status} />
        </div>

        <div className="flex flex-wrap items-center gap-4 text-xs">
          <div>
            <span className="text-[#64748B]">Patient speaks: </span>
            <strong className="text-[#172B4D]">
              {patientLang?.name} ({patientLang?.native_name})
            </strong>
          </div>
          <div className="flex items-center gap-2">
            <label htmlFor="bridge-clinician-lang" className="text-[#64748B]">
              Clinician language:
            </label>
            <select
              id="bridge-clinician-lang"
              value={clinicianLang}
              onChange={e => handleClinicianLangSwitch(e.target.value)}
              className="px-2.5 py-1.5 rounded-lg border border-[#DCE3ED] bg-white text-xs font-semibold text-[#172B4D]"
            >
              {languages.map(l => (
                <option key={l.code} value={l.code}>
                  {l.name} ({l.native_name})
                </option>
              ))}
            </select>
          </div>
        </div>
      </div>

      {/* Two-Column Clinical Comparison Layout */}
      <TranslationComparison
        left={
          <>
            <TranscriptPanel
              title={`Original patient statement · ${patientLang?.native_name || ''} (${patientLang?.name || ''})`}
              subtitle={
                isWisprFlowInput
                  ? `Patient-dictated text supplied through Wispr Flow · Script: ${patientLang?.script || 'Mixed'}`
                  : selectedEncounter.processing_mode === 'demo'
                  ? `Preloaded synthetic demo scenario · Script: ${patientLang?.script || 'Standard'}`
                  : `Optional local audio transcription · Script: ${patientLang?.script || 'Standard'}`
              }
              transcript={
                selectedEncounter.patient_corrected_transcript || selectedEncounter.raw_transcript
              }
              unclearSpans={selectedEncounter.unclear_spans}
              onSelectUnclear={setActiveUnclear}
              badgeText={
                isWisprFlowInput
                  ? 'Wispr Flow dictation'
                  : selectedEncounter.patient_confirmed
                  ? 'Patient confirmed'
                  : undefined
              }
            />

            {selectedEncounter.raw_transcript &&
              selectedEncounter.patient_corrected_transcript &&
              selectedEncounter.raw_transcript.trim() !== selectedEncounter.patient_corrected_transcript.trim() && (
                <div className="p-3 rounded-lg bg-[#F5F7FA] border border-[#DCE3ED] space-y-1">
                  <p className="text-[11px] font-semibold text-[#64748B]">
                    Original dictated transcript prior to patient correction (audit copy)
                  </p>
                  <p className="text-xs text-[#172B4D] whitespace-pre-line">
                    {selectedEncounter.raw_transcript}
                  </p>
                </div>
              )}

            <AudioPlayer
              audioUrl={selectedEncounter.audio_url}
              audioConsent={selectedEncounter.audio_storage_consent}
              onDeleteAudio={handleDeleteAudio}
            />

            <p className="text-[11px] font-mono text-[#64748B]">
              Mode: {(selectedEncounter.processing_mode || 'live').toUpperCase()} · Input:{' '}
              {formatAsrOrInputLabel(
                selectedEncounter.input_source,
                selectedEncounter.asr_provider_used,
                selectedEncounter.asr_model_id
              )}
              {!isWisprFlowInput && selectedEncounter.quality_status
                ? ` · Quality: ${qualityLabelMap[selectedEncounter.quality_status] || selectedEncounter.quality_status}`
                : ''}
            </p>
          </>
        }
        right={
          <>
            <div>
              <h3 className="text-sm font-semibold text-[#172B4D]">
                Translated statement · {getLang(clinicianLang)?.name}
              </h3>
              <p className="text-xs text-[#64748B] mt-0.5">
                Editable clinician translation; original statement remains locked on the left.
              </p>
            </div>

            <ConfidenceIndicator
              level={selectedEncounter.translation_confidence}
              note={selectedEncounter.uncertainty_notes}
              providerUsed={selectedEncounter.translation_provider_used}
              translationFailed={selectedEncounter.translation_failed}
            />

            {selectedEncounter.translation_failed && (
              <div className="p-3 rounded-lg bg-[#FEF2F2] border border-[#FECACA] text-xs text-[#B91C1C]">
                <strong>ML translation was not performed:</strong>{' '}
                {selectedEncounter.uncertainty_notes ||
                  'Local translation model unavailable; verify or edit translation manually using the original patient statement on the left.'}
              </div>
            )}

            <textarea
              rows={4}
              aria-label="Translated statement"
              value={translatedEdit}
              onChange={e => setTranslatedEdit(e.target.value)}
              className={inputBaseClasses}
            />

            <div className="pt-2 border-t border-[#DCE3ED]">
              <p className="text-xs font-semibold text-[#172B4D] mb-1">
                Structured patient-reported information
              </p>
              <div className="divide-y divide-[#DCE3ED]">
                {fields.map(f => (
                  <PatientInfoRow
                    key={f.key}
                    label={f.label}
                    value={summaryEdit[f.key].value}
                    source={summaryEdit[f.key].source}
                    editable
                    onChange={val => handleFieldEdit(f.key, val)}
                  />
                ))}
              </div>
            </div>

            {selectedEncounter.follow_up_questions.length > 0 && (
              <div className="p-3.5 rounded-lg bg-[#EFF4FF]/60 border border-[#DCE3ED] space-y-1">
                <p className="text-xs font-semibold text-[#172B4D]">
                  Neutral follow-up questions for missing history
                </p>
                <ul className="list-disc list-inside text-xs text-[#64748B] space-y-0.5">
                  {selectedEncounter.follow_up_questions.map((q, i) => (
                    <li key={i}>{q}</li>
                  ))}
                </ul>
              </div>
            )}

            <div>
              <label htmlFor="clinician-notes" className="block text-xs font-semibold text-[#172B4D] mb-1">
                Clinician notes
              </label>
              <textarea
                id="clinician-notes"
                rows={2}
                value={clinicianNotes}
                onChange={e => setClinicianNotes(e.target.value)}
                placeholder="Add clarification notes from consultation..."
                className={inputBaseClasses}
              />
            </div>
          </>
        }
      />

      {/* Clinician Action Bar */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <button
          type="button"
          onClick={() => setShowAudit(!showAudit)}
          className="inline-flex items-center gap-1.5 text-xs font-medium text-[#64748B] hover:text-[#172B4D]"
        >
          {showAudit ? <ChevronUp className="w-3.5 h-3.5" /> : <ChevronDown className="w-3.5 h-3.5" />}
          <span>Provenance &amp; audit trail ({selectedEncounter.audit_trail.length})</span>
        </button>

        <div className="flex flex-wrap items-center gap-2.5">
          <Button variant="secondary" loading={saving} onClick={() => handleSave(false)}>
            Save corrections
          </Button>
          <Button
            loading={saving}
            onClick={() => handleSave(true)}
            icon={<CheckCircle2 className="w-4 h-4" />}
          >
            Approve &amp; confirm review
          </Button>
          <Button
            variant="subtle"
            onClick={() => setActiveTab('after_visit')}
            icon={<ArrowRight className="w-4 h-4" />}
          >
            After-Visit Care
          </Button>
        </div>
      </div>

      {showAudit && (
        <div className="bg-white border border-[#DCE3ED] rounded-xl p-4 space-y-2">
          <p className="text-xs font-semibold text-[#172B4D]">Provenance &amp; edit history</p>
          <div className="divide-y divide-[#DCE3ED]">
            {selectedEncounter.audit_trail.map((entry, idx) => (
              <div key={idx} className="py-2 flex items-start justify-between gap-4 text-xs">
                <div>
                  <span className="font-semibold text-[#172B4D]">
                    {entry.actor} · {entry.action}
                  </span>
                  <p className="text-[#64748B]">{entry.details}</p>
                </div>
                <span className="text-[11px] font-mono text-[#64748B] shrink-0">
                  {new Date(entry.timestamp).toLocaleTimeString()}
                </span>
              </div>
            ))}
          </div>
        </div>
      )}

      <ModalDrawer
        open={Boolean(activeUnclear)}
        onClose={() => setActiveUnclear(null)}
        title={activeUnclear ? `Clarification: “${activeUnclear.phrase}”` : ''}
        subtitle="Uncertain or colloquial phrase detected"
        variant="drawer"
      >
        {activeUnclear && (
          <div className="space-y-4 text-sm">
            <div className="p-3.5 rounded-lg bg-[#FFFBEB] border border-[#FDE68A] text-[#B45309] text-xs leading-relaxed">
              {activeUnclear.reason}
            </div>
            <div className="space-y-1">
              <p className="text-xs font-semibold text-[#64748B]">Suggested consultation check</p>
              <p className="text-sm text-[#172B4D]">{activeUnclear.suggestion}</p>
            </div>
          </div>
        )}
      </ModalDrawer>
    </div>
  );
};
