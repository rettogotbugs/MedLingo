import React, { useState, useEffect } from 'react';
import { useMedLingo } from '../../context/MedLingoContext';
import { medlingoApi } from '../../api/medlingoApi';
import { Button } from '../ui/Button';
import { FormField, inputBaseClasses } from '../ui/FormField';
import { TranslationComparison } from '../ui/TranslationComparison';
import { ConfidenceIndicator } from '../ui/ConfidenceIndicator';
import { EmptyState } from '../ui/States';
import {
  Printer,
  Download,
  Volume2,
  CheckCircle2,
  HelpCircle,
  ChevronDown,
  ChevronUp,
} from 'lucide-react';

export const AfterVisitInstructionsView: React.FC = () => {
  const {
    encounters,
    selectedEncounter,
    selectEncounter,
    languages,
    upsertEncounterInState,
    setActiveTab,
    addToast,
  } = useMedLingo();

  const [instructionsRaw, setInstructionsRaw] = useState('');
  const [medsVerbatim, setMedsVerbatim] = useState('');
  const [followUpDate, setFollowUpDate] = useState('');
  const [clinicContact, setClinicContact] = useState('');
  const [saving, setSaving] = useState(false);
  const [speaking, setSpeaking] = useState(false);
  const [showTeachBack, setShowTeachBack] = useState(false);
  const [teachBackInput, setTeachBackInput] = useState('');
  const instructionFieldRef = React.useRef<HTMLTextAreaElement | null>(null);

  useEffect(() => {
    if (!selectedEncounter) return;
    setInstructionsRaw(selectedEncounter.clinician_instructions_raw || '');
    setMedsVerbatim(selectedEncounter.medications_verbatim || '');
    setFollowUpDate(selectedEncounter.follow_up_date || '');
    setClinicContact(selectedEncounter.clinic_contact || '');
    setTeachBackInput(selectedEncounter.teach_back_transcript || '');
    if (selectedEncounter.teach_back_transcript) setShowTeachBack(true);
  }, [selectedEncounter]);

  if (!selectedEncounter) {
    return (
      <EmptyState
        title="No encounter selected"
        description="Select a patient encounter to prepare and approve translated after-visit care instructions."
        actionLabel="View visit history"
        onAction={() => setActiveTab('visits')}
      />
    );
  }

  const patientLang = languages.find(l => l.code === selectedEncounter.patient_language_code);

  const handleSave = async (approve: boolean) => {
    if (!instructionsRaw.trim()) {
      addToast('Missing instructions', 'Enter the clinician instructions first.', 'warning');
      return;
    }
    setSaving(true);
    try {
      const updated = await medlingoApi.saveAfterVisitInstructions(selectedEncounter.id, {
        clinician_instructions_raw: instructionsRaw,
        medications_verbatim: medsVerbatim,
        follow_up_date: followUpDate,
        clinic_contact: clinicContact,
        approve_for_patient: approve,
        clinician_name: selectedEncounter.clinician_name,
      });
      upsertEncounterInState(updated);
      addToast(
        approve ? 'Instructions approved' : 'Draft saved',
        approve
          ? `Approved patient visit card in ${patientLang?.name || ''}.`
          : 'Saved as draft. Clinician approval is required before sharing.',
        'success'
      );
    } catch (err) {
      addToast('Save failed', err instanceof Error ? err.message : 'Unable to save instructions', 'error');
    } finally {
      setSaving(false);
    }
  };

  const handleSpeak = () => {
    const text = selectedEncounter.translated_care_summary;
    if (!text) return;
    if (!('speechSynthesis' in window)) {
      addToast('Audio unavailable', 'Browser speech synthesis is unavailable.', 'warning');
      return;
    }
    window.speechSynthesis.cancel();
    const utterance = new SpeechSynthesisUtterance(text);
    const bcpMap: Record<string, string> = {
      as: 'as-IN',
      bn: 'bn-IN',
      hi: 'hi-IN',
      en: 'en-IN',
    };
    const desired = bcpMap[selectedEncounter.patient_language_code] || 'en-IN';
    const voices = window.speechSynthesis.getVoices();
    const match = voices.find(v => v.lang.toLowerCase().startsWith(desired.split('-')[0]));
    if (match) {
      utterance.voice = match;
    } else {
      addToast(
        'System voice fallback',
        `No OS speech voice installed for ${patientLang?.name}; attempting default device voice.`,
        'info'
      );
    }
    utterance.lang = desired;
    utterance.onstart = () => setSpeaking(true);
    utterance.onend = () => setSpeaking(false);
    utterance.onerror = () => setSpeaking(false);
    window.speechSynthesis.speak(utterance);
  };

  const handleDownload = () => {
    const content = `MEDLINGO PATIENT VISIT CARD (SYNTHETIC)
Patient: ${selectedEncounter.patient_name} (${selectedEncounter.synthetic_id})
Language: ${patientLang?.name} (${patientLang?.native_name})
Clinician: ${selectedEncounter.clinician_name}
Status: ${selectedEncounter.instructions_approved ? 'Clinician Approved' : 'Draft'}
Follow-up date: ${selectedEncounter.follow_up_date || 'Not specified'}
Clinic contact: ${selectedEncounter.clinic_contact || 'Not specified'}

PATIENT SUMMARY (${patientLang?.name}):
${selectedEncounter.translated_care_summary}

CLINICIAN ORIGINAL INSTRUCTIONS:
${selectedEncounter.clinician_instructions_raw}

MEDICATIONS (VERBATIM):
${selectedEncounter.medications_verbatim || 'None entered'}

MedLingo assists with multilingual communication and patient information organisation. It does not diagnose conditions or replace professional medical judgement.`;

    const blob = new Blob([content], { type: 'text/plain;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = `MedLingo_Visit_Card_${selectedEncounter.synthetic_id}.txt`;
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    URL.revokeObjectURL(url);
    addToast('Visit card downloaded', `Saved MedLingo_Visit_Card_${selectedEncounter.synthetic_id}.txt`, 'success');
  };

  const handleAcknowledge = async (status: 'understood' | 'needs_clarification') => {
    try {
      const updated = await medlingoApi.acknowledgeCare(selectedEncounter.id, status);
      upsertEncounterInState(updated);
      addToast(
        status === 'understood' ? 'Acknowledgement saved' : 'Staff clarification requested',
        status === 'understood'
          ? 'Patient confirmed understanding.'
          : 'Staff flagged to review care instructions with patient.',
        status === 'understood' ? 'success' : 'warning'
      );
    } catch (err) {
      addToast('Cannot acknowledge', err instanceof Error ? err.message : 'Approval required first', 'error');
    }
  };

  const handleSaveTeachBack = async () => {
    if (!teachBackInput.trim()) return;
    try {
      const updated = await medlingoApi.recordTeachBack(selectedEncounter.id, teachBackInput);
      upsertEncounterInState(updated);
      addToast(
        'Teach-back recorded',
        'Saved verbatim for staff review. MedLingo does not auto-grade understanding.',
        'success'
      );
    } catch (err) {
      addToast('Save failed', err instanceof Error ? err.message : 'Unable to save teach-back', 'error');
    }
  };

  return (
    <div className="space-y-5">
      <div className="bg-white border border-[#DCE3ED] rounded-xl p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-4 no-print">
        <div className="flex flex-wrap items-center gap-3">
          <select
            aria-label="Select encounter"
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

          <span
            className={`px-2.5 py-0.5 rounded-md text-xs font-medium border ${
              selectedEncounter.instructions_approved
                ? 'bg-[#F0FDF4] text-[#15803D] border-[#BBF7D0]'
                : 'bg-[#FFFBEB] text-[#B45309] border-[#FDE68A]'
            }`}
          >
            {selectedEncounter.instructions_approved ? 'Clinician approved' : 'Draft — approval required'}
          </span>
        </div>

        <div className="flex items-center gap-2">
          <Button variant="secondary" size="sm" onClick={() => window.print()} icon={<Printer className="w-3.5 h-3.5" />}>
            Print visit card
          </Button>
          <Button variant="secondary" size="sm" onClick={handleDownload} icon={<Download className="w-3.5 h-3.5" />}>
            Download
          </Button>
        </div>
      </div>

      {/* Side-by-Side Original Instructions vs Translated Visit Card */}
      <TranslationComparison
        hideLeftOnPrint
        left={
          <div className="space-y-4 no-print">
            <div>
              <h2 className="text-sm font-semibold text-[#172B4D]">
                Dictate the instructions given to the patient
              </h2>
              <p className="text-xs text-[#64748B] mt-0.5">
                Dictate via Wispr Flow or type manually. MedLingo&apos;s Python NLLB-200 translator converts text while preserving drug names, dosages, units, and dates verbatim.
              </p>
            </div>

            <div className="flex items-center justify-between gap-2 px-3 py-2 rounded-lg bg-[#EFF4FF]/70 border border-[#BFDBFE] text-xs text-[#172B4D]">
              <span>Voice input: Place your cursor here and dictate using Wispr Flow.</span>
              <button
                type="button"
                onClick={() => instructionFieldRef.current?.focus()}
                className="text-[#2563EB] font-semibold hover:underline shrink-0"
              >
                Focus field
              </button>
            </div>

            <FormField id="care-instructions" label="Care & follow-up instructions" required>
              <textarea
                ref={instructionFieldRef}
                id="care-instructions"
                rows={5}
                value={instructionsRaw}
                onChange={e => setInstructionsRaw(e.target.value)}
                placeholder="Place cursor here and dictate via Wispr Flow (e.g. Drink plenty of clean water, rest well, and return if fever lasts more than 2 days.)"
                className={inputBaseClasses}
              />
            </FormField>

            <FormField
              id="meds-verbatim"
              label="Clinician-prescribed medications (verbatim)"
              hint="Preserved verbatim as entered; dosages and frequencies are never altered."
            >
              <input
                id="meds-verbatim"
                type="text"
                value={medsVerbatim}
                onChange={e => setMedsVerbatim(e.target.value)}
                placeholder="e.g. Tab. Paracetamol 500 mg"
                className={inputBaseClasses}
              />
            </FormField>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <FormField id="follow-up-date" label="Follow-up date">
                <input
                  id="follow-up-date"
                  type="date"
                  value={followUpDate}
                  onChange={e => setFollowUpDate(e.target.value)}
                  className={inputBaseClasses}
                />
              </FormField>
              <FormField id="clinic-contact" label="Clinic contact">
                <input
                  id="clinic-contact"
                  type="text"
                  value={clinicContact}
                  onChange={e => setClinicContact(e.target.value)}
                  placeholder="Clinic desk phone or address"
                  className={inputBaseClasses}
                />
              </FormField>
            </div>

            <div className="flex flex-wrap items-center gap-2.5 pt-2">
              <Button variant="secondary" loading={saving} onClick={() => handleSave(false)}>
                Translate &amp; preview draft
              </Button>
              <Button loading={saving} onClick={() => handleSave(true)}>
                Approve &amp; translate to {patientLang?.name}
              </Button>
            </div>
          </div>
        }
        right={
          <div className="space-y-5 print-only-card">
            <div className="flex items-start justify-between gap-3 border-b border-[#DCE3ED] pb-3">
              <div>
                <p className="text-xs font-medium text-[#2563EB]">
                  Patient visit card · {patientLang?.name} ({patientLang?.native_name})
                </p>
                <h3 className="text-base font-bold text-[#172B4D] mt-0.5">
                  {selectedEncounter.patient_name}
                </h3>
                <p className="text-xs text-[#64748B]">
                  {selectedEncounter.synthetic_id} · {selectedEncounter.clinician_name}
                </p>
              </div>
              <Button
                variant="secondary"
                size="sm"
                onClick={handleSpeak}
                disabled={!selectedEncounter.translated_care_summary}
                icon={<Volume2 className="w-3.5 h-3.5 text-[#2563EB]" />}
                className="no-print"
              >
                {speaking ? 'Speaking' : 'Listen'}
              </Button>
            </div>

            {selectedEncounter.translated_care_summary && (
              <ConfidenceIndicator
                level={selectedEncounter.care_translation_confidence}
                translationFailed={selectedEncounter.safety_preservation_warnings.some(
                  w =>
                    w.toLowerCase().includes('fallback only') ||
                    w.toLowerCase().includes('model unavailable') ||
                    w.toLowerCase().includes('neural translation unavailable')
                )}
                providerUsed={
                  selectedEncounter.safety_preservation_warnings.some(w =>
                    w.toLowerCase().includes('nllb-200') && !w.toLowerCase().includes('unavailable')
                  )
                    ? 'nllb_200_local_cpu'
                    : undefined
                }
                note={
                  selectedEncounter.safety_preservation_warnings.length > 0
                    ? selectedEncounter.safety_preservation_warnings.join(' ')
                    : undefined
                }
              />
            )}

            {selectedEncounter.translated_care_summary ? (
              <div className="space-y-3">
                <div className="p-4 rounded-lg bg-[#EFF4FF]/50 border border-[#DCE3ED] text-[15px] leading-relaxed text-[#172B4D] whitespace-pre-line">
                  {selectedEncounter.translated_care_summary}
                </div>
                <div className="hidden print:block text-[11px] text-[#64748B] pt-2 border-t border-[#DCE3ED]">
                  MedLingo assists with multilingual communication and patient information organisation. It does not diagnose conditions or replace professional medical judgement.
                </div>
              </div>
            ) : (
              <p className="text-sm text-[#64748B] py-6 text-center bg-[#F5F7FA] rounded-lg border border-[#DCE3ED]">
                Enter instructions on the left and approve to generate the translated patient visit card.
              </p>
            )}

            <div className="pt-2 border-t border-[#DCE3ED] space-y-2.5 no-print">
              <div className="flex items-center justify-between text-xs">
                <span className="font-semibold text-[#172B4D]">Patient acknowledgement</span>
                <span className="text-[#64748B]">
                  Status: <strong className="text-[#172B4D]">{selectedEncounter.patient_acknowledgement}</strong>
                </span>
              </div>
              <div className="flex flex-wrap gap-2">
                <Button
                  size="sm"
                  disabled={!selectedEncounter.instructions_approved}
                  onClick={() => handleAcknowledge('understood')}
                  icon={<CheckCircle2 className="w-3.5 h-3.5" />}
                >
                  I understand these instructions
                </Button>
                <Button
                  variant="secondary"
                  size="sm"
                  disabled={!selectedEncounter.instructions_approved}
                  onClick={() => handleAcknowledge('needs_clarification')}
                  icon={<HelpCircle className="w-3.5 h-3.5" />}
                >
                  Need staff clarification
                </Button>
              </div>
            </div>

            <div className="pt-2 border-t border-[#DCE3ED] no-print">
              <button
                type="button"
                onClick={() => setShowTeachBack(!showTeachBack)}
                className="inline-flex items-center gap-1.5 text-xs font-medium text-[#64748B] hover:text-[#172B4D]"
              >
                {showTeachBack ? <ChevronUp className="w-3.5 h-3.5" /> : <ChevronDown className="w-3.5 h-3.5" />}
                <span>Optional patient teach-back (for staff review)</span>
              </button>

              {showTeachBack && (
                <div className="mt-3 space-y-2.5">
                  <textarea
                    rows={2}
                    value={teachBackInput}
                    onChange={e => setTeachBackInput(e.target.value)}
                    placeholder={`Patient restates instructions in ${patientLang?.name || 'their own words'}...`}
                    className={inputBaseClasses}
                  />
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-[11px] text-[#64748B]">
                      Saved verbatim for staff review — not automatically graded.
                    </span>
                    <Button
                      variant="secondary"
                      size="sm"
                      disabled={!teachBackInput.trim()}
                      onClick={handleSaveTeachBack}
                    >
                      Save teach-back
                    </Button>
                  </div>
                </div>
              )}
            </div>
          </div>
        }
      />
    </div>
  );
};
