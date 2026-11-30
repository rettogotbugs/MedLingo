import React, { useState, useEffect, useRef } from 'react';
import { useMedLingo } from '../../context/MedLingoContext';
import { medlingoApi } from '../../api/medlingoApi';
import { InputSource, IntakeTranscribeResponse, ProcessingMode } from '../../types/medlingo';
import { Button } from '../ui/Button';
import { FormField, inputBaseClasses } from '../ui/FormField';
import { LanguageSelector } from '../ui/LanguageSelector';
import { RecordingInterface } from '../ui/RecordingInterface';
import { PatientInfoRow } from '../ui/PatientInfoRow';
import { ConfirmationAction } from '../ui/ConfirmationAction';
import {
  formatAsrOrInputLabel,
  getBadgeClasses,
  getTranslationProviderMeta,
} from '../../utils/providerLabels';
import {
  Save,
  Trash2,
  ArrowLeft,
  ArrowRight,
  ShieldCheck,
  Check,
  AlertCircle,
  MessageSquareText,
  Mic,
  RefreshCw,
} from 'lucide-react';

const DRAFT_STORAGE_KEY = 'medlingo_intake_draft_v3';
const MAX_UPLOAD_BYTES = 25 * 1024 * 1024;

type IntakeStep = 1 | 2 | 3 | 4 | 5 | 6;
type IntakeRouteMode = 'wispr' | 'audio' | 'demo';

const FICTIONAL_DICTATION_EXAMPLES: {
  label: string;
  lang: string;
  text: string;
}[] = [
  {
    label: 'Hinglish · Fever & body pain',
    lang: 'hinglish',
    text: 'Mujhe three days se fever aur body pain ho raha hai. Kal se cough bhi hai. Maine paracetamol li hai aur koi allergy nahi hai.',
  },
  {
    label: 'Hindi · Morning headache',
    lang: 'hi',
    text: 'पिछले चार दिनों से मुझे सुबह उठने पर तेज सिरदर्द और कमजोरी महसूस हो रही है। मैंने कोई दवा नहीं ली है और मुझे किसी दवा से एलर्जी नहीं है।',
  },
  {
    label: 'Assamese · Fever & cough',
    lang: 'as',
    text: 'মোৰ যোৱা তিনিদিন ধৰি জ্বৰ আৰু গা বিষ হৈ আছে। অলপ কাহো আছে। মই আগতে পেৰাচিটামল খাইছিলোঁ।',
  },
  {
    label: 'Bengali · Stomach pain',
    lang: 'bn',
    text: 'গত পাঁচ দিন ধরে খাওয়ার পরে আমার পেটের উপরের দিকে ব্যথা হচ্ছে এবং সকালে হালকা মাথা ঘোরছে। আমি আগে কোনো ওষুধ খাইনি।',
  },
  {
    label: 'English · Dry cough',
    lang: 'en',
    text: 'I have had a dry cough for 4 days, mostly at night. Severity is moderate. No known drug allergies.',
  },
];

function pickSupportedRecorderMime(): string | undefined {
  if (typeof MediaRecorder === 'undefined' || typeof MediaRecorder.isTypeSupported !== 'function') {
    return undefined;
  }
  const candidates = [
    'audio/webm;codecs=opus',
    'audio/webm',
    'audio/mp4',
    'audio/ogg;codecs=opus',
    'audio/ogg',
  ];
  return candidates.find(m => MediaRecorder.isTypeSupported(m));
}

export const NewPatientIntake: React.FC = () => {
  const {
    languages,
    regions,
    settings,
    upsertEncounterInState,
    selectEncounter,
    addToast,
  } = useMedLingo();

  const currentRegion = regions.find(r => r.id === settings.region_id) || regions[0];

  const [step, setStep] = useState<IntakeStep>(1);

  // Step 1: Patient information
  const [patientName, setPatientName] = useState('Asha Bora (Synthetic)');
  const [age, setAge] = useState(38);
  const [gender, setGender] = useState('Female');
  const [clinicianLangCode, setClinicianLangCode] = useState(
    settings.default_clinician_language || 'en'
  );

  // Step 2: Preferred language
  const [patientLangCode, setPatientLangCode] = useState(
    currentRegion?.priority_languages[0] || 'hinglish'
  );

  // Step 3: Consent
  const [consentGiven, setConsentGiven] = useState(false);
  const [audioStorageConsent, setAudioStorageConsent] = useState(false);

  // Step 4: Wispr Flow Primary Dictation vs Optional Local Audio vs Demo
  const [routeMode, setRouteMode] = useState<IntakeRouteMode>('wispr');
  const [wisprText, setWisprText] = useState('');
  const [wisprValidationError, setWisprValidationError] = useState<string | null>(null);
  const wisprFieldRef = useRef<HTMLTextAreaElement | null>(null);

  // Secondary Optional Audio state
  const [intakeMode, setIntakeMode] = useState<ProcessingMode>('live');
  const [isRecording, setIsRecording] = useState(false);
  const [isPaused, setIsPaused] = useState(false);
  const [recordingSeconds, setRecordingSeconds] = useState(0);
  const [waveformBars, setWaveformBars] = useState<number[]>(Array.from({ length: 28 }, () => 14));
  const [recordedBlob, setRecordedBlob] = useState<Blob | null>(null);
  const [recordedPreviewUrl, setRecordedPreviewUrl] = useState<string | null>(null);
  const [uploadedFile, setUploadedFile] = useState<File | null>(null);
  const [permissionError, setPermissionError] = useState<string | null>(null);

  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const mediaChunksRef = useRef<Blob[]>([]);
  const timerRef = useRef<number | null>(null);
  const waveRef = useRef<number | null>(null);

  // Step 5 & 6: Verification, Review, Translation & Patient confirmation
  const [processing, setProcessing] = useState(false);
  const [uploadProgress, setUploadProgress] = useState<number>(0);
  const [submitting, setSubmitting] = useState(false);
  const [transcribeResult, setTranscribeResult] = useState<IntakeTranscribeResponse | null>(null);
  const [correctedTranscript, setCorrectedTranscript] = useState('');
  const [lastTranslatedText, setLastTranslatedText] = useState('');
  const [patientConfirmed, setPatientConfirmed] = useState(false);
  const [hasSavedOfflineDraft, setHasSavedOfflineDraft] = useState(false);

  useEffect(() => {
    try {
      if (localStorage.getItem(DRAFT_STORAGE_KEY)) setHasSavedOfflineDraft(true);
    } catch {
      // ignore
    }
  }, []);

  useEffect(() => {
    if (!correctedTranscript && !wisprText) return;
    try {
      localStorage.setItem(
        DRAFT_STORAGE_KEY,
        JSON.stringify({
          patientName,
          age,
          gender,
          patientLangCode,
          clinicianLangCode,
          correctedTranscript,
          wisprText,
          consentGiven,
        })
      );
    } catch {
      // ignore
    }
  }, [patientName, age, gender, patientLangCode, clinicianLangCode, correctedTranscript, wisprText, consentGiven]);

  const resumeDraft = () => {
    try {
      const raw = localStorage.getItem(DRAFT_STORAGE_KEY);
      if (!raw) return;
      const d = JSON.parse(raw);
      setPatientName(d.patientName || 'Asha Bora (Synthetic)');
      setAge(d.age || 38);
      setGender(d.gender || 'Female');
      setPatientLangCode(d.patientLangCode || 'hinglish');
      setClinicianLangCode(d.clinicianLangCode || 'en');
      setCorrectedTranscript(d.correctedTranscript || '');
      setWisprText(d.wisprText || '');
      setConsentGiven(Boolean(d.consentGiven));
      setHasSavedOfflineDraft(false);
      addToast('Draft restored', 'Saved intake draft resumed from local storage.', 'success');
    } catch {
      addToast('Draft error', 'Unable to restore saved draft.', 'error');
    }
  };

  const clearDraft = () => {
    localStorage.removeItem(DRAFT_STORAGE_KEY);
    setHasSavedOfflineDraft(false);
  };

  useEffect(() => {
    if (isRecording && !isPaused) {
      timerRef.current = window.setInterval(() => setRecordingSeconds(s => s + 1), 1000);
      waveRef.current = window.setInterval(() => {
        setWaveformBars(Array.from({ length: 28 }, () => Math.floor(18 + Math.random() * 75)));
      }, 140);
    } else {
      if (timerRef.current) clearInterval(timerRef.current);
      if (waveRef.current) clearInterval(waveRef.current);
      if (!isRecording) setWaveformBars(Array.from({ length: 28 }, () => 14));
    }
    return () => {
      if (timerRef.current) clearInterval(timerRef.current);
      if (waveRef.current) clearInterval(waveRef.current);
    };
  }, [isRecording, isPaused]);

  const startRecording = async () => {
    setPermissionError(null);
    setRecordedBlob(null);
    setUploadedFile(null);
    setRecordedPreviewUrl(null);
    setRecordingSeconds(0);
    setIsPaused(false);

    try {
      if (!navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === 'undefined') {
        throw new Error('Browser MediaRecorder API is not supported in this browser.');
      }
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const mimeType = pickSupportedRecorderMime();
      const recorder = mimeType ? new MediaRecorder(stream, { mimeType }) : new MediaRecorder(stream);

      mediaChunksRef.current = [];
      recorder.ondataavailable = e => {
        if (e.data && e.data.size > 0) mediaChunksRef.current.push(e.data);
      };
      recorder.onerror = () => {
        setIsRecording(false);
        setPermissionError('Audio recording encountered a browser media error. Use Wispr Flow dictation instead or upload a file.');
      };
      recorder.onstop = () => {
        const blobType = recorder.mimeType || mimeType || 'audio/webm';
        const blob = new Blob(mediaChunksRef.current, { type: blobType });
        stream.getTracks().forEach(t => t.stop());
        if (blob.size < 64) {
          setPermissionError('Recorded audio clip was empty. Please speak clearly for at least 1 second.');
          return;
        }
        setRecordedBlob(blob);
        setRecordedPreviewUrl(URL.createObjectURL(blob));
      };

      mediaRecorderRef.current = recorder;
      recorder.start(250);
      setIsRecording(true);
    } catch (err) {
      setIsRecording(false);
      setPermissionError(
        err instanceof Error
          ? `${err.message}. Use Wispr Flow Dictation in the primary tab or upload an audio file.`
          : 'Microphone access denied. Use Wispr Flow Dictation in the primary tab or upload an audio file.'
      );
    }
  };

  const pauseRecording = () => {
    if (mediaRecorderRef.current?.state === 'recording' && mediaRecorderRef.current.pause) {
      mediaRecorderRef.current.pause();
    }
    setIsPaused(true);
  };

  const resumeRecording = () => {
    if (mediaRecorderRef.current?.state === 'paused' && mediaRecorderRef.current.resume) {
      mediaRecorderRef.current.resume();
    }
    setIsPaused(false);
  };

  const stopRecording = () => {
    setIsRecording(false);
    setIsPaused(false);
    if (mediaRecorderRef.current && mediaRecorderRef.current.state !== 'inactive') {
      mediaRecorderRef.current.stop();
    }
  };

  const resetRecording = () => {
    setIsRecording(false);
    setIsPaused(false);
    setRecordingSeconds(0);
    setRecordedBlob(null);
    setRecordedPreviewUrl(null);
    setUploadedFile(null);
    setPermissionError(null);
  };

  const handleFileUpload = (file: File | null) => {
    if (!file) {
      setUploadedFile(null);
      return;
    }
    if (file.size === 0) {
      setPermissionError('Selected audio file is empty (0 bytes).');
      return;
    }
    if (file.size > MAX_UPLOAD_BYTES) {
      setPermissionError('Audio file exceeds the 25 MB upload limit.');
      return;
    }
    setPermissionError(null);
    setRecordedBlob(null);
    setRecordedPreviewUrl(URL.createObjectURL(file));
    setUploadedFile(file);
    addToast('Audio file ready', `${file.name} (${(file.size / 1024).toFixed(1)} KB)`, 'info');
  };

  // Primary Wispr Flow Intake handler: preserves exact inserted text verbatim and opens verification step BEFORE translation
  const processWisprDictation = () => {
    const cleaned = wisprText.trim();
    if (!cleaned) {
      setWisprValidationError('Please dictate via Wispr Flow or type the patient concern before continuing.');
      wisprFieldRef.current?.focus();
      return;
    }
    if (cleaned.length > 10000) {
      setWisprValidationError('Statement exceeds 10,000 characters. Please shorten and resubmit.');
      wisprFieldRef.current?.focus();
      return;
    }
    setWisprValidationError(null);
    setIntakeMode('live');
    setCorrectedTranscript(cleaned);
    setLastTranslatedText('');
    setPatientConfirmed(false);
    setTranscribeResult({
      processing_mode: 'live',
      input_source: 'wispr_flow_text_field',
      selected_language: patientLangCode,
      detected_language: null,
      raw_transcript: cleaned,
      translated_transcript: '',
      asr_provider_used: 'wispr_flow_text_field',
      asr_model_id: null,
      asr_mode: 'manual_input',
      asr_confidence: null,
      asr_error: null,
      quality_status: 'ready_for_review',
      quality_warnings: [],
      audio_diagnostics: null,
      processing_time_ms: null,
      translation_provider_used: 'pending_patient_review',
      translation_model_id: null,
      translation_failed: false,
      translation_error: null,
      translation_confidence: 'moderate',
      uncertainty_notes: 'Review and correct any speech-recognition errors before running clinical translation.',
      unclear_spans: [],
      structured_summary: {
        main_concern: { value: 'Unknown / Not Documented', source: 'unknown' },
        symptoms: { value: 'Unknown / Not Documented', source: 'unknown' },
        onset: { value: 'Unknown / Not Documented', source: 'unknown' },
        duration: { value: 'Unknown / Not Documented', source: 'unknown' },
        severity: { value: 'Unknown / Not Documented', source: 'unknown' },
        previous_medication: { value: 'Unknown / Not Documented', source: 'unknown' },
        allergies: { value: 'Unknown / Not Documented', source: 'unknown' },
        relevant_history: { value: 'Unknown / Not Documented', source: 'unknown' },
        missing_or_unclear: [],
      },
      follow_up_questions: [],
      transcription_failed: false,
      honest_status_notice:
        'Original text inserted via Wispr Flow preserved verbatim. Verify and correct any recognition errors before translating.',
    });
    setStep(5);
    addToast('Transcript ready to verify', 'Check for recognition errors before translating.', 'info');
  };

  // Secondary Optional Audio ASR / Demo Mode handler
  const runAudioOrDemo = async (opts?: { demoScenarioId?: string }) => {
    const mode: ProcessingMode = opts?.demoScenarioId ? 'demo' : 'live';
    const audio = mode === 'demo' ? null : uploadedFile || recordedBlob;

    if (mode === 'live' && (!audio || audio.size < 64)) {
      setPermissionError('Please record a voice clip or upload a valid audio file first.');
      return;
    }
    if (audio && audio.size > MAX_UPLOAD_BYTES) {
      setPermissionError('Audio exceeds 25 MB limit.');
      return;
    }

    setProcessing(true);
    setUploadProgress(0);
    try {
      // For live optional local audio, strictly stop after ASR + Quality Checks so patient reviews BEFORE translation!
      const res = await medlingoApi.transcribeIntake({
        patient_language_code: patientLangCode,
        clinician_language_code: clinicianLangCode,
        processing_mode: mode,
        input_source: mode === 'demo' ? 'demo_scenario' : 'optional_local_asr',
        skip_translation: mode === 'live',
        demo_scenario_id: opts?.demoScenarioId,
        audio_file: audio,
        onUploadProgress: pct => setUploadProgress(pct),
      });
      setIntakeMode(res.processing_mode);
      setTranscribeResult(res);
      setCorrectedTranscript(res.raw_transcript);
      setLastTranslatedText(mode === 'demo' ? res.raw_transcript : '');
      setPatientConfirmed(false);
      setStep(5);
      addToast(
        res.transcription_failed ? 'Transcription needs manual input' : mode === 'demo' ? 'Demo scenario loaded' : 'Transcript ready for review',
        res.honest_status_notice,
        res.transcription_failed || res.quality_status !== 'ready_for_review' ? 'warning' : 'success'
      );
    } catch (err) {
      addToast(
        'Processing unavailable',
        `${err instanceof Error ? err.message : 'Request failed'}. Use Wispr Flow dictation instead.`,
        'error'
      );
    } finally {
      setProcessing(false);
      setUploadProgress(0);
    }
  };

  // Step 5 explicit translation/re-extraction after reviewing or editing transcript
  const runPostReviewTranslation = async () => {
    if (!correctedTranscript.trim()) return;
    setProcessing(true);
    try {
      const res = await medlingoApi.translateIntake({
        text: correctedTranscript.trim(),
        patient_language_code: patientLangCode,
        clinician_language_code: clinicianLangCode,
        processing_mode: transcribeResult?.processing_mode || intakeMode,
        input_source: (transcribeResult?.input_source || 'wispr_flow_text_field') as InputSource,
        raw_transcript: transcribeResult?.raw_transcript || correctedTranscript.trim(),
        asr_provider_used: transcribeResult?.asr_provider_used,
        asr_model_id: transcribeResult?.asr_model_id,
        asr_mode: transcribeResult?.asr_mode,
        detected_language: transcribeResult?.detected_language,
        quality_status: transcribeResult?.quality_status || 'ready_for_review',
        quality_warnings: transcribeResult?.quality_warnings || [],
        audio_diagnostics: transcribeResult?.audio_diagnostics,
        processing_time_ms: transcribeResult?.processing_time_ms,
      });
      setTranscribeResult(res);
      setLastTranslatedText(correctedTranscript.trim());
      addToast('Translation updated', 'Translated statement and extracted summary refreshed.', 'success');
    } catch (err) {
      addToast('Translation failed', err instanceof Error ? err.message : 'Unable to translate', 'error');
    } finally {
      setProcessing(false);
    }
  };

  const handleFinalSubmit = async () => {
    setSubmitting(true);
    try {
      const created = await medlingoApi.createEncounter(
        {
          patient_name: patientName.trim() || 'Anonymous Patient (Synthetic)',
          age,
          gender,
          is_synthetic_demo: true,
          processing_mode: transcribeResult?.processing_mode || intakeMode,
          input_source: transcribeResult?.input_source || 'wispr_flow_text_field',
          consent_given: consentGiven,
          audio_storage_consent: routeMode === 'audio' ? audioStorageConsent : false,
          patient_language_code: patientLangCode,
          clinician_language_code: clinicianLangCode,
          raw_transcript: transcribeResult?.raw_transcript || correctedTranscript,
          patient_corrected_transcript: correctedTranscript,
          patient_confirmed: patientConfirmed,
          asr_provider_used: transcribeResult?.asr_provider_used || 'wispr_flow_text_field',
          asr_model_id: transcribeResult?.asr_model_id || null,
          asr_mode: transcribeResult?.asr_mode || 'manual_input',
          asr_confidence: null,
          detected_language: transcribeResult?.detected_language || patientLangCode,
          quality_status: transcribeResult?.quality_status || 'ready_for_review',
          quality_warnings: transcribeResult?.quality_warnings || [],
          transcription_failed: transcribeResult?.transcription_failed || false,
          translation_provider_used: transcribeResult?.translation_provider_used,
          translation_model_id: transcribeResult?.translation_model_id || null,
          translation_failed: transcribeResult?.translation_failed || false,
          audio_duration_seconds: routeMode === 'audio' ? recordingSeconds : 0,
          structured_summary: transcribeResult?.structured_summary,
          follow_up_questions: transcribeResult?.follow_up_questions,
        },
        routeMode === 'audio' && intakeMode === 'live' ? uploadedFile || recordedBlob : null
      );

      clearDraft();
      upsertEncounterInState(created);
      addToast('Intake confirmed', `Encounter ${created.synthetic_id} sent to Language Bridge.`, 'success');
      selectEncounter(created.id, 'bridge');
    } catch (err) {
      addToast(
        'Save failed (draft preserved)',
        err instanceof Error ? err.message : 'Could not save encounter',
        'error'
      );
    } finally {
      setSubmitting(false);
    }
  };

  const selectedLang = languages.find(l => l.code === patientLangCode);
  const steps = [
    { id: 1, label: 'Patient info' },
    { id: 2, label: 'Language' },
    { id: 3, label: 'Consent' },
    { id: 4, label: 'Dictate story (Wispr Flow)' },
    { id: 5, label: 'Review & translate' },
    { id: 6, label: 'Patient confirmation' },
  ];

  const canJumpTo = (id: number) =>
    id <= 3 || (id === 4 && consentGiven) || (id >= 5 && Boolean(transcribeResult));

  const pendingPostAsrTranslation =
    transcribeResult?.translation_provider_used === 'pending_patient_review' ||
    (Boolean(transcribeResult) && correctedTranscript.trim() !== lastTranslatedText.trim() && transcribeResult?.processing_mode !== 'demo');

  const qualityBadgeStyle: Record<string, { label: string; cls: string }> = {
    ready_for_review: {
      label: 'Ready for review',
      cls: 'bg-[#F0FDF4] text-[#15803D] border-[#BBF7D0]',
    },
    needs_correction: {
      label: 'Needs correction',
      cls: 'bg-[#FFFBEB] text-[#B45309] border-[#FDE68A]',
    },
    unable_to_transcribe_reliably: {
      label: 'Unable to transcribe reliably',
      cls: 'bg-[#FEF2F2] text-[#B91C1C] border-[#FECACA]',
    },
  };

  return (
    <div className="max-w-5xl mx-auto space-y-6">
      {hasSavedOfflineDraft && (
        <div className="p-3.5 rounded-lg bg-[#FFFBEB] border border-[#FDE68A] flex items-center justify-between gap-3">
          <div className="flex items-center gap-2 text-xs text-[#B45309]">
            <Save className="w-4 h-4 shrink-0" />
            <span>An offline intake draft is saved locally on this device.</span>
          </div>
          <div className="flex items-center gap-2">
            <Button size="sm" variant="secondary" onClick={resumeDraft}>
              Resume draft
            </Button>
            <button
              type="button"
              onClick={clearDraft}
              className="p-1.5 text-[#B45309] hover:text-[#172B4D]"
              aria-label="Discard draft"
            >
              <Trash2 className="w-4 h-4" />
            </button>
          </div>
        </div>
      )}

      {/* Stepper */}
      <nav aria-label="Intake workflow steps" className="bg-white border border-[#DCE3ED] rounded-xl p-4">
        <ol className="hidden sm:flex flex-wrap items-center justify-between gap-2">
          {steps.map(s => {
            const isCurrent = step === s.id;
            const isDone = step > s.id;
            const allowed = canJumpTo(s.id);
            return (
              <li key={s.id} className="flex-1 min-w-fit">
                <button
                  type="button"
                  disabled={!allowed && !isDone && !isCurrent}
                  onClick={() => allowed && setStep(s.id as IntakeStep)}
                  className={`w-full text-left px-2.5 py-2 rounded-lg border transition-colors ${
                    isCurrent
                      ? 'bg-[#EFF4FF] border-[#2563EB] text-[#2563EB]'
                      : isDone
                      ? 'bg-white border-[#DCE3ED] text-[#15803D] hover:bg-[#F5F7FA]'
                      : 'bg-[#F5F7FA]/60 border-transparent text-[#64748B] disabled:opacity-60'
                  }`}
                >
                  <div className="flex items-center gap-1.5">
                    <span
                      className={`w-5 h-5 rounded-full text-[11px] font-semibold flex items-center justify-center shrink-0 ${
                        isCurrent
                          ? 'bg-[#2563EB] text-white'
                          : isDone
                          ? 'bg-[#15803D] text-white'
                          : 'bg-[#DCE3ED] text-[#64748B]'
                      }`}
                    >
                      {isDone ? <Check className="w-3 h-3" /> : s.id}
                    </span>
                    <span className="text-xs font-medium whitespace-nowrap">{s.label}</span>
                  </div>
                </button>
              </li>
            );
          })}
        </ol>

        <ol className="flex sm:hidden flex-col gap-1.5">
          {steps.map(s => {
            const isCurrent = step === s.id;
            const isDone = step > s.id;
            const allowed = canJumpTo(s.id);
            return (
              <li key={s.id}>
                <button
                  type="button"
                  disabled={!allowed && !isDone && !isCurrent}
                  onClick={() => allowed && setStep(s.id as IntakeStep)}
                  className={`w-full flex items-center justify-between px-3 py-1.5 rounded-lg text-xs ${
                    isCurrent
                      ? 'bg-[#EFF4FF] text-[#2563EB] font-semibold'
                      : isDone
                      ? 'text-[#15803D] font-medium'
                      : 'text-[#64748B]'
                  }`}
                >
                  <span className="flex items-center gap-2">
                    <span
                      className={`w-5 h-5 rounded-full text-[11px] flex items-center justify-center ${
                        isCurrent
                          ? 'bg-[#2563EB] text-white'
                          : isDone
                          ? 'bg-[#15803D] text-white'
                          : 'bg-[#DCE3ED] text-[#64748B]'
                      }`}
                    >
                      {isDone ? <Check className="w-3 h-3" /> : s.id}
                    </span>
                    <span>{s.label}</span>
                  </span>
                  {isCurrent && <span className="text-[11px]">Current</span>}
                </button>
              </li>
            );
          })}
        </ol>
      </nav>

      {/* STEP 1: Patient Information */}
      {step === 1 && (
        <div className="bg-white border border-[#DCE3ED] rounded-xl p-6 space-y-5">
          <div>
            <h2 className="text-base font-semibold text-[#172B4D]">1. Patient information</h2>
            <p className="text-xs text-[#64748B] mt-0.5">
              Enter synthetic patient details for this intake record. Do not enter real patient identifiers.
            </p>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <FormField id="patient-name" label="Patient name (synthetic)" required>
              <input
                id="patient-name"
                type="text"
                value={patientName}
                onChange={e => setPatientName(e.target.value)}
                className={inputBaseClasses}
              />
            </FormField>

            <FormField id="patient-age" label="Age">
              <input
                id="patient-age"
                type="number"
                min={0}
                max={120}
                value={age}
                onChange={e => setAge(parseInt(e.target.value, 10) || 30)}
                className={inputBaseClasses}
              />
            </FormField>

            <FormField id="patient-gender" label="Gender">
              <select
                id="patient-gender"
                value={gender}
                onChange={e => setGender(e.target.value)}
                className={inputBaseClasses}
              >
                <option value="Female">Female</option>
                <option value="Male">Male</option>
                <option value="Other">Other</option>
                <option value="Unspecified">Unspecified</option>
              </select>
            </FormField>

            <FormField id="clinician-lang" label="Clinician preferred language">
              <select
                id="clinician-lang"
                value={clinicianLangCode}
                onChange={e => setClinicianLangCode(e.target.value)}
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

          <div className="flex justify-end pt-2 border-t border-[#DCE3ED]">
            <Button onClick={() => setStep(2)}>
              <span>Next: Preferred language</span>
              <ArrowRight className="w-4 h-4" />
            </Button>
          </div>
        </div>
      )}

      {/* STEP 2: Preferred Language */}
      {step === 2 && (
        <div className="bg-white border border-[#DCE3ED] rounded-xl p-6 space-y-5">
          <div>
            <h2 className="text-base font-semibold text-[#172B4D]">2. Preferred spoken language</h2>
            <p className="text-xs text-[#64748B] mt-0.5">
              Manually choose the language or mixed style (e.g. Hinglish, Hindi, Assamese, Bengali, English) the patient will dictate in.
            </p>
          </div>

          <LanguageSelector
            languages={languages}
            selectedCode={patientLangCode}
            onSelect={setPatientLangCode}
            region={currentRegion}
            label="Patient spoken language"
          />

          <div className="flex items-center justify-between pt-3 border-t border-[#DCE3ED]">
            <Button variant="secondary" onClick={() => setStep(1)} icon={<ArrowLeft className="w-4 h-4" />}>
              Back
            </Button>
            <Button onClick={() => setStep(3)}>
              <span>Next: Consent</span>
              <ArrowRight className="w-4 h-4" />
            </Button>
          </div>
        </div>
      )}

      {/* STEP 3: Consent */}
      {step === 3 && (
        <div className="bg-white border border-[#DCE3ED] rounded-xl p-6 space-y-5">
          <div className="flex items-start gap-3">
            <ShieldCheck className="w-5 h-5 text-[#2563EB] shrink-0 mt-0.5" />
            <div>
              <h2 className="text-base font-semibold text-[#172B4D]">3. Informed consent &amp; privacy</h2>
              <p className="text-sm text-[#64748B] mt-1 leading-relaxed">
                MedLingo collects only the health concern you choose to share via Wispr Flow text dictation or optional
                audio upload so the clinician can review it in their preferred language. Original wording is preserved verbatim.
              </p>
            </div>
          </div>

          <div className="space-y-3">
            <label className="flex items-start gap-3 p-4 rounded-lg border border-[#DCE3ED] bg-[#EFF4FF]/50 cursor-pointer">
              <input
                type="checkbox"
                checked={consentGiven}
                onChange={e => setConsentGiven(e.target.checked)}
                className="w-4 h-4 mt-0.5 rounded border-[#DCE3ED] text-[#2563EB] focus:ring-[#2563EB]"
              />
              <span className="text-sm font-medium text-[#172B4D]">
                I give explicit informed consent to submit and translate this synthetic health intake for clinician communication.
              </span>
            </label>

            <label className="flex items-start gap-3 px-4 py-3 rounded-lg border border-[#DCE3ED] cursor-pointer">
              <input
                type="checkbox"
                checked={audioStorageConsent}
                onChange={e => setAudioStorageConsent(e.target.checked)}
                className="w-4 h-4 mt-0.5 rounded border-[#DCE3ED] text-[#2563EB] focus:ring-[#2563EB]"
              />
              <span className="text-xs text-[#64748B]">
                Optional audio uploads only: allow temporary local audio playback storage for clinician verification (max {settings.audio_retention_hours} hours).
              </span>
            </label>
          </div>

          <div className="flex items-center justify-between pt-3 border-t border-[#DCE3ED]">
            <Button variant="secondary" onClick={() => setStep(2)} icon={<ArrowLeft className="w-4 h-4" />}>
              Back
            </Button>
            <Button disabled={!consentGiven} onClick={() => setStep(4)}>
              <span>Next: Dictate patient concern</span>
              <ArrowRight className="w-4 h-4" />
            </Button>
          </div>
        </div>
      )}

      {/* STEP 4: WISPR FLOW PRIMARY INTAKE vs OPTIONAL AUDIO ASR vs DEMO */}
      {step === 4 && (
        <div className="bg-white border border-[#DCE3ED] rounded-xl p-6 space-y-5">
          <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-3">
            <div>
              <h2 className="text-lg font-bold text-[#172B4D]">Tell us what brought you here</h2>
              <p className="text-xs text-[#64748B] mt-0.5">
                Speak naturally in your preferred language. Use Wispr Flow to dictate directly into this field, or type manually as fallback.
              </p>
            </div>

            <div className="inline-flex flex-wrap rounded-lg border border-[#DCE3ED] bg-[#F5F7FA] p-0.5 text-xs shrink-0">
              <button
                type="button"
                onClick={() => setRouteMode('wispr')}
                className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md font-medium ${
                  routeMode === 'wispr'
                    ? 'bg-white text-[#2563EB] border border-[#DCE3ED]'
                    : 'text-[#64748B]'
                }`}
              >
                <MessageSquareText className="w-3.5 h-3.5" />
                Wispr Flow Dictation (Primary)
              </button>
              <button
                type="button"
                onClick={() => setRouteMode('audio')}
                className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md font-medium ${
                  routeMode === 'audio'
                    ? 'bg-white text-[#172B4D] border border-[#DCE3ED]'
                    : 'text-[#64748B]'
                }`}
              >
                <Mic className="w-3.5 h-3.5" />
                Audio Upload / Local ASR (Optional)
              </button>
              <button
                type="button"
                onClick={() => setRouteMode('demo')}
                className={`px-3 py-1.5 rounded-md font-medium ${
                  routeMode === 'demo'
                    ? 'bg-white text-[#B45309] border border-[#DCE3ED]'
                    : 'text-[#64748B]'
                }`}
              >
                Demo Scenarios
              </button>
            </div>
          </div>

          {/* Quick Inline Patient & Clinician Language Selectors */}
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 p-3.5 rounded-lg bg-[#F5F7FA] border border-[#DCE3ED]">
            <div>
              <label htmlFor="intake-inline-patient-lang" className="block text-[11px] font-semibold text-[#64748B] mb-1">
                Patient spoken language (manual selection)
              </label>
              <select
                id="intake-inline-patient-lang"
                value={patientLangCode}
                onChange={e => setPatientLangCode(e.target.value)}
                className={inputBaseClasses}
              >
                {languages.map(l => (
                  <option key={l.code} value={l.code}>
                    {l.name} — {l.native_name}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label htmlFor="intake-inline-clinician-lang" className="block text-[11px] font-semibold text-[#64748B] mb-1">
                Clinician preferred language
              </label>
              <select
                id="intake-inline-clinician-lang"
                value={clinicianLangCode}
                onChange={e => setClinicianLangCode(e.target.value)}
                className={inputBaseClasses}
              >
                {languages.map(l => (
                  <option key={l.code} value={l.code}>
                    {l.name} ({l.native_name})
                  </option>
                ))}
              </select>
            </div>
          </div>

          {routeMode === 'wispr' && (
            <div className="space-y-4">
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 px-3.5 py-2.5 rounded-lg bg-[#EFF4FF] border border-[#BFDBFE] text-xs text-[#172B4D]">
                <span>Voice input: Place your cursor here and dictate using Wispr Flow.</span>
                <div className="flex items-center gap-3 shrink-0">
                  <button
                    type="button"
                    onClick={() => wisprFieldRef.current?.focus()}
                    className="text-[#2563EB] font-semibold hover:underline"
                  >
                    Focus text field
                  </button>
                  {wisprText && (
                    <button
                      type="button"
                      onClick={() => {
                        setWisprText('');
                        wisprFieldRef.current?.focus();
                      }}
                      className="text-[#64748B] hover:text-[#172B4D]"
                    >
                      Clear
                    </button>
                  )}
                </div>
              </div>

              <FormField
                id="wispr-patient-story"
                label={`Patient concern in ${selectedLang?.name || patientLangCode} (${selectedLang?.script || 'Verbatim'})`}
                hint="Wispr Flow supplies text insertion only; MedLingo's Python backend (NLLB-200) handles translation and extraction while keeping your exact words."
                error={wisprValidationError || undefined}
              >
                <textarea
                  ref={wisprFieldRef}
                  id="wispr-patient-story"
                  rows={6}
                  autoFocus
                  value={wisprText}
                  onChange={e => {
                    setWisprText(e.target.value);
                    if (wisprValidationError) setWisprValidationError(null);
                  }}
                  placeholder={`Place your cursor here and speak via Wispr Flow (or type manually) in ${selectedLang?.name || 'your language'}...`}
                  className={`${inputBaseClasses} text-base leading-relaxed`}
                />
              </FormField>

              <div className="space-y-2">
                <p className="text-xs font-semibold text-[#64748B]">
                  Dictation guidance &amp; sample fictional phrases (click to insert for testing):
                </p>
                <div className="flex flex-wrap gap-2">
                  {FICTIONAL_DICTATION_EXAMPLES.map(ex => (
                    <button
                      key={ex.lang}
                      type="button"
                      onClick={() => {
                        setPatientLangCode(ex.lang);
                        setWisprText(ex.text);
                        wisprFieldRef.current?.focus();
                      }}
                      className="px-2.5 py-1.5 rounded-lg border border-[#DCE3ED] bg-[#F5F7FA] hover:bg-[#EFF4FF] hover:border-[#BFDBFE] text-xs font-medium text-[#172B4D] transition-colors"
                    >
                      {ex.label}
                    </button>
                  ))}
                </div>
              </div>

              <div className="flex items-center justify-between pt-3 border-t border-[#DCE3ED]">
                <Button variant="secondary" onClick={() => setStep(3)} icon={<ArrowLeft className="w-4 h-4" />}>
                  Back
                </Button>
                <Button
                  loading={processing}
                  onClick={processWisprDictation}
                >
                  <span>Verify transcript before translation</span>
                  <ArrowRight className="w-4 h-4" />
                </Button>
              </div>
            </div>
          )}

          {routeMode === 'audio' && (
            <div className="space-y-4">
              <div className="p-3 rounded-lg bg-[#F5F7FA] border border-[#DCE3ED] text-xs text-[#64748B]">
                <strong className="text-[#172B4D]">Optional Local Audio Route (Experimental):</strong> Use only when
                dictating without Wispr Flow. Transcribes audio locally with faster-whisper before letting you review
                and correct text prior to translation.
              </div>

              <RecordingInterface
                languageLabel={`${selectedLang?.native_name || ''} (${selectedLang?.name || patientLangCode})`}
                isRecording={isRecording}
                isPaused={isPaused}
                durationSeconds={recordingSeconds}
                waveformBars={waveformBars}
                permissionError={permissionError}
                hasAudioReady={Boolean(recordedBlob || uploadedFile)}
                uploadedFileName={uploadedFile?.name}
                onStart={startRecording}
                onPause={pauseRecording}
                onResume={resumeRecording}
                onStop={stopRecording}
                onReset={resetRecording}
                onUploadFile={handleFileUpload}
              />

              {recordedPreviewUrl && (
                <div className="p-3 rounded-lg bg-[#F5F7FA] border border-[#DCE3ED] flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                  <span className="text-xs font-medium text-[#172B4D]">
                    Audio preview ({uploadedFile ? uploadedFile.name : `${((recordedBlob?.size || 0) / 1024).toFixed(1)} KB`})
                  </span>
                  <audio controls src={recordedPreviewUrl} className="h-8 max-w-full" />
                </div>
              )}

              {processing && (
                <div className="p-3.5 rounded-lg bg-[#EFF4FF] border border-[#BFDBFE] space-y-2">
                  <div className="flex justify-between text-xs font-medium text-[#172B4D]">
                    <span>
                      {uploadProgress < 100
                        ? `Uploading audio (${uploadProgress}%)...`
                        : 'Running optional local speech recognition & audio quality checks...'}
                    </span>
                    <span className="font-mono">{uploadProgress}%</span>
                  </div>
                  <div className="h-1.5 w-full bg-white rounded-full overflow-hidden border border-[#DCE3ED]">
                    <div style={{ width: `${uploadProgress}%` }} className="h-full bg-[#2563EB] transition-all" />
                  </div>
                </div>
              )}

              <div className="flex items-center justify-between pt-3 border-t border-[#DCE3ED]">
                <Button variant="secondary" onClick={() => setStep(3)} icon={<ArrowLeft className="w-4 h-4" />}>
                  Back
                </Button>
                <Button
                  loading={processing}
                  disabled={!recordedBlob && !uploadedFile}
                  onClick={() => runAudioOrDemo()}
                >
                  <span>Transcribe audio for review</span>
                  <ArrowRight className="w-4 h-4" />
                </Button>
              </div>
            </div>
          )}

          {routeMode === 'demo' && (
            <div className="space-y-4">
              <div className="p-5 rounded-xl bg-[#FFFBEB] border border-[#FDE68A] space-y-3">
                <div>
                  <p className="text-sm font-semibold text-[#B45309]">
                    Demo Mode · Preloaded Synthetic Patient Scenarios
                  </p>
                  <p className="text-xs text-[#92400E] mt-0.5">
                    Demo scenarios use preloaded fictional text fixtures and are clearly labelled rather than claiming live dictation or audio.
                  </p>
                </div>
                <div className="flex flex-wrap gap-2">
                  <Button
                    variant="secondary"
                    size="sm"
                    loading={processing}
                    onClick={() => {
                      setPatientLangCode('hinglish');
                      setClinicianLangCode('en');
                      runAudioOrDemo({ demoScenarioId: 'hinglish_fever' });
                    }}
                  >
                    Hinglish → English (Fever &amp; body pain)
                  </Button>
                  <Button
                    variant="secondary"
                    size="sm"
                    loading={processing}
                    onClick={() => {
                      setPatientLangCode('as');
                      setClinicianLangCode('en');
                      runAudioOrDemo({ demoScenarioId: 'assamese_fever' });
                    }}
                  >
                    Assamese → English (Fever &amp; body ache)
                  </Button>
                  <Button
                    variant="secondary"
                    size="sm"
                    loading={processing}
                    onClick={() => {
                      setPatientLangCode('bn');
                      setClinicianLangCode('hi');
                      runAudioOrDemo({ demoScenarioId: 'bengali_stomach' });
                    }}
                  >
                    Bengali → Hindi (Stomach discomfort)
                  </Button>
                  <Button
                    variant="secondary"
                    size="sm"
                    loading={processing}
                    onClick={() => {
                      setPatientLangCode('hi');
                      setClinicianLangCode('en');
                      runAudioOrDemo({ demoScenarioId: 'hindi_headache' });
                    }}
                  >
                    Hindi → English (Morning headache)
                  </Button>
                </div>
              </div>

              <div className="flex justify-start pt-2 border-t border-[#DCE3ED]">
                <Button variant="secondary" onClick={() => setStep(3)} icon={<ArrowLeft className="w-4 h-4" />}>
                  Back
                </Button>
              </div>
            </div>
          )}
        </div>
      )}

      {/* STEP 5: Review, Quality Verification & Translation */}
      {step === 5 && (
        <div className="bg-white border border-[#DCE3ED] rounded-xl p-6 space-y-5">
          {transcribeResult && (
            <div
              className={`p-3.5 rounded-lg border flex items-start justify-between gap-3 text-xs ${
                transcribeResult.transcription_failed || transcribeResult.translation_failed
                  ? 'bg-[#FEF2F2] border-[#FECACA] text-[#B91C1C]'
                  : transcribeResult.quality_status !== 'ready_for_review' || transcribeResult.processing_mode === 'demo'
                  ? 'bg-[#FFFBEB] border-[#FDE68A] text-[#B45309]'
                  : 'bg-[#EFF4FF] border-[#BFDBFE] text-[#172B4D]'
              }`}
            >
              <div className="flex items-start gap-2.5">
                <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
                <div className="space-y-1">
                  <p className="font-semibold">{transcribeResult.honest_status_notice}</p>
                  <p className="text-[11px] font-mono text-[#64748B]">
                    Input:{' '}
                    {formatAsrOrInputLabel(
                      transcribeResult.input_source,
                      transcribeResult.asr_provider_used,
                      transcribeResult.asr_model_id
                    )}
                    {transcribeResult.processing_time_ms ? ` · ${transcribeResult.processing_time_ms}ms` : ''}
                  </p>
                  {transcribeResult.quality_warnings.length > 0 && (
                    <ul className="list-disc list-inside text-[11px] text-[#B45309] space-y-0.5">
                      {transcribeResult.quality_warnings.map((w, i) => (
                        <li key={i}>{w}</li>
                      ))}
                    </ul>
                  )}
                  {transcribeResult.asr_error && (
                    <p className="text-[#B91C1C]">Details: {transcribeResult.asr_error}</p>
                  )}
                </div>
              </div>

              <span
                className={`px-2 py-0.5 rounded border text-[11px] font-semibold whitespace-nowrap ${
                  qualityBadgeStyle[transcribeResult.quality_status]?.cls || qualityBadgeStyle.ready_for_review.cls
                }`}
              >
                {qualityBadgeStyle[transcribeResult.quality_status]?.label || 'Ready for review'}
              </span>
            </div>
          )}

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            <div className="space-y-3">
              {transcribeResult?.raw_transcript && (
                <div className="p-3 rounded-lg bg-[#F5F7FA] border border-[#DCE3ED] space-y-1">
                  <p className="text-[11px] font-semibold text-[#64748B]">
                    Original dictated text (preserved verbatim for auditability)
                  </p>
                  <p className="text-xs text-[#172B4D] whitespace-pre-line">{transcribeResult.raw_transcript}</p>
                </div>
              )}

              <FormField
                id="review-transcript"
                label={
                  transcribeResult?.input_source === 'wispr_flow_text_field'
                    ? `Verify & correct statement · Wispr Flow (${selectedLang?.name || patientLangCode})`
                    : `Verify & correct patient statement (${selectedLang?.native_name || patientLangCode})`
                }
                hint="Fix any speech-recognition errors (e.g. 'sar' vs 'sardi') before translating. MedLingo never silently changes your wording."
              >
                <textarea
                  id="review-transcript"
                  rows={5}
                  value={correctedTranscript}
                  onChange={e => setCorrectedTranscript(e.target.value)}
                  placeholder="Review or correct the patient's exact words..."
                  className={inputBaseClasses}
                />
              </FormField>

              <div className="flex justify-end">
                <Button
                  size="sm"
                  variant={pendingPostAsrTranslation ? 'primary' : 'secondary'}
                  loading={processing}
                  disabled={!correctedTranscript.trim()}
                  onClick={runPostReviewTranslation}
                  icon={<RefreshCw className="w-3.5 h-3.5" />}
                >
                  {pendingPostAsrTranslation ? 'Translate & extract clinical details' : 'Update translation & extracted fields'}
                </Button>
              </div>
            </div>

            <div className="space-y-1.5">
              <div className="flex flex-wrap items-center justify-between gap-2 text-xs font-semibold text-[#172B4D]">
                <span>
                  Clinician translation ({languages.find(l => l.code === clinicianLangCode)?.name || clinicianLangCode})
                </span>
                {transcribeResult && (() => {
                  const meta = getTranslationProviderMeta(
                    transcribeResult.translation_provider_used,
                    transcribeResult.translation_failed
                  );
                  return (
                    <span
                      className={`inline-flex items-center px-2 py-0.5 rounded border text-[11px] font-medium ${getBadgeClasses(
                        meta.tone
                      )}`}
                    >
                      {meta.label}
                    </span>
                  );
                })()}
              </div>
              {pendingPostAsrTranslation ? (
                <div className="p-4 rounded-lg bg-[#FFFBEB] border border-[#FDE68A] text-xs text-[#B45309] min-h-[130px] flex flex-col justify-center">
                  <p className="font-semibold">Awaiting patient transcript verification</p>
                  <p className="mt-1">
                    Review and correct the transcript on the left, then click &ldquo;Translate &amp; extract details&rdquo;.
                  </p>
                </div>
              ) : transcribeResult?.translation_failed ? (
                <div className="p-3.5 rounded-lg bg-[#FEF2F2] border border-[#FECACA] text-xs text-[#B91C1C] min-h-[130px]">
                  <p className="font-semibold">Translation unavailable</p>
                  <p className="mt-1">
                    {transcribeResult.translation_error || transcribeResult.uncertainty_notes}
                  </p>
                </div>
              ) : (
                <div className="p-3.5 rounded-lg bg-[#F5F7FA] border border-[#DCE3ED] text-sm text-[#172B4D] min-h-[130px] whitespace-pre-line">
                  {transcribeResult?.translated_transcript || '—'}
                </div>
              )}
              {transcribeResult && !transcribeResult.translation_failed && !pendingPostAsrTranslation && (
                <p className="text-xs text-[#64748B]">{transcribeResult.uncertainty_notes}</p>
              )}
            </div>
          </div>

          {transcribeResult && (
            <div className="pt-3 border-t border-[#DCE3ED] space-y-3">
              <p className="text-xs font-semibold text-[#172B4D]">
                Explicitly extracted information (missing details remain Not documented)
              </p>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-x-8">
                <PatientInfoRow
                  label="Primary concern"
                  value={transcribeResult.structured_summary.main_concern.value}
                  source={transcribeResult.structured_summary.main_concern.source}
                />
                <PatientInfoRow
                  label="Symptoms"
                  value={transcribeResult.structured_summary.symptoms.value}
                  source={transcribeResult.structured_summary.symptoms.source}
                />
                <PatientInfoRow
                  label="Duration"
                  value={transcribeResult.structured_summary.duration.value}
                  source={transcribeResult.structured_summary.duration.source}
                />
                <PatientInfoRow
                  label="Onset"
                  value={transcribeResult.structured_summary.onset.value}
                  source={transcribeResult.structured_summary.onset.source}
                />
                <PatientInfoRow
                  label="Severity"
                  value={transcribeResult.structured_summary.severity.value}
                  source={transcribeResult.structured_summary.severity.source}
                />
                <PatientInfoRow
                  label="Reported medication"
                  value={transcribeResult.structured_summary.previous_medication.value}
                  source={transcribeResult.structured_summary.previous_medication.source}
                />
                <PatientInfoRow
                  label="Reported allergies"
                  value={transcribeResult.structured_summary.allergies.value}
                  source={transcribeResult.structured_summary.allergies.source}
                />
                <PatientInfoRow
                  label="Other relevant details"
                  value={transcribeResult.structured_summary.relevant_history.value}
                  source={transcribeResult.structured_summary.relevant_history.source}
                />
              </div>

              {transcribeResult.unclear_spans.length > 0 && (
                <div className="p-3.5 rounded-lg bg-[#FFFBEB] border border-[#FDE68A] space-y-1">
                  <p className="text-xs font-semibold text-[#B45309]">
                    Ambiguous or uncertain wording flagged for confirmation
                  </p>
                  <ul className="list-disc list-inside text-xs text-[#92400E] space-y-0.5">
                    {transcribeResult.unclear_spans.map((u, i) => (
                      <li key={i}>
                        <strong>{u.phrase}</strong>: {u.reason} ({u.suggestion})
                      </li>
                    ))}
                  </ul>
                </div>
              )}

              {transcribeResult.follow_up_questions.length > 0 && (
                <div className="p-3.5 rounded-lg bg-[#F5F7FA] border border-[#DCE3ED] space-y-1">
                  <p className="text-xs font-semibold text-[#172B4D]">
                    Clarification questions for missing or ambiguous details
                  </p>
                  <ul className="list-disc list-inside text-xs text-[#64748B] space-y-0.5">
                    {transcribeResult.follow_up_questions.map((q, i) => (
                      <li key={i}>{q}</li>
                    ))}
                  </ul>
                </div>
              )}
            </div>
          )}

          <div className="flex items-center justify-between pt-3 border-t border-[#DCE3ED]">
            <Button variant="secondary" onClick={() => setStep(4)} icon={<ArrowLeft className="w-4 h-4" />}>
              Back
            </Button>
            <Button
              disabled={!correctedTranscript.trim() || pendingPostAsrTranslation}
              onClick={() => setStep(6)}
            >
              <span>Next: Patient confirmation</span>
              <ArrowRight className="w-4 h-4" />
            </Button>
          </div>
        </div>
      )}

      {/* STEP 6: Patient Confirmation */}
      {step === 6 && (
        <div className="bg-white border border-[#DCE3ED] rounded-xl p-6 space-y-5">
          <div>
            <h2 className="text-base font-semibold text-[#172B4D]">6. Patient confirmation</h2>
            <p className="text-xs text-[#64748B] mt-0.5">
              Verify the patient&apos;s statement below before registering this encounter for clinician review.
            </p>
          </div>

          <div className="p-4 rounded-lg bg-[#F5F7FA] border border-[#DCE3ED] text-sm text-[#172B4D] leading-relaxed whitespace-pre-line">
            {correctedTranscript}
          </div>

          <ConfirmationAction
            checked={patientConfirmed}
            onCheckedChange={setPatientConfirmed}
            checkboxLabel="I confirm that this statement accurately represents the symptoms and history I reported."
            actionLabel="Confirm & send to Language Bridge"
            onAction={handleFinalSubmit}
            loading={submitting}
            disabled={!correctedTranscript.trim()}
          />

          <div className="flex justify-start">
            <Button variant="secondary" onClick={() => setStep(5)} icon={<ArrowLeft className="w-4 h-4" />}>
              Edit statement
            </Button>
          </div>
        </div>
      )}
    </div>
  );
};
