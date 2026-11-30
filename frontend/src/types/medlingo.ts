export type LanguageCategory = 'priority_india' | 'scheduled_india' | 'indian_mixed' | 'international';
export type CapabilityTier = 'verified_demo' | 'provider_ready' | 'experimental' | 'manual_assist';
export type EncounterStatus =
  | 'intake_draft'
  | 'awaiting_review'
  | 'clinician_reviewed'
  | 'care_approved'
  | 'completed';
export type FieldSource = 'patient_reported' | 'clinician_edited' | 'unknown';
export type ConfidenceLevel = 'high' | 'moderate' | 'low';
export type AcknowledgementStatus = 'pending' | 'understood' | 'needs_clarification';
export type ProcessingMode = 'live' | 'demo';
export type InputSource = 'wispr_flow_text_field' | 'optional_local_asr' | 'demo_scenario';
export type QualityStatus = 'ready_for_review' | 'needs_correction' | 'unable_to_transcribe_reliably';

export interface LanguageCapability {
  code: string;
  name: string;
  native_name: string;
  script: string;
  category: LanguageCategory;
  region_tags: string[];
  direction: 'ltr' | 'rtl';
  asr_available: boolean;
  translation_available: boolean;
  tts_available: boolean;
  supported_directions: string[];
  tested: boolean;
  experimental: boolean;
  capability_tier: CapabilityTier;
  asr_model_note: string;
  translation_model_note: string;
  tts_model_note: string;
}

export interface ClinicRegionPreset {
  id: string;
  name: string;
  description: string;
  priority_languages: string[];
}

export interface ClinicSettings {
  clinic_name: string;
  region_id: string;
  default_clinician_language: string;
  audio_retention_hours: number;
  auto_delete_expired_audio: boolean;
  updated_at?: string | null;
}

export interface StructuredField {
  value: string;
  source: FieldSource;
}

export interface StructuredIntakeSummary {
  main_concern: StructuredField;
  symptoms: StructuredField;
  onset: StructuredField;
  duration: StructuredField;
  severity: StructuredField;
  previous_medication: StructuredField;
  allergies: StructuredField;
  relevant_history: StructuredField;
  missing_or_unclear: string[];
}

export interface UnclearSpan {
  phrase: string;
  reason: string;
  suggestion: string;
}

export interface AuditEntry {
  timestamp: string;
  actor: 'patient' | 'clinician' | 'system';
  action: string;
  details: string;
}

export interface Encounter {
  id: string;
  synthetic_id: string;
  patient_name: string;
  age: number;
  gender: string;
  is_synthetic_demo: boolean;
  processing_mode?: ProcessingMode;
  input_source?: InputSource;
  consent_given: boolean;
  consent_timestamp?: string | null;
  audio_storage_consent: boolean;
  audio_file_name?: string | null;
  audio_url?: string | null;
  audio_duration_seconds: number;
  audio_expires_at?: string | null;

  patient_language_code: string;
  clinician_language_code: string;

  raw_transcript: string;
  patient_corrected_transcript: string;
  patient_confirmed: boolean;
  patient_confirmed_at?: string | null;
  asr_provider_used: string;
  asr_model_id?: string | null;
  asr_mode: 'live_model' | 'demo_fallback' | 'manual_input' | 'error';
  asr_confidence?: number | null;
  detected_language?: string | null;
  quality_status?: QualityStatus;
  quality_warnings?: string[];
  transcription_failed: boolean;
  unclear_spans: UnclearSpan[];

  translated_transcript: string;
  translation_provider_used: string;
  translation_model_id?: string | null;
  translation_failed?: boolean;
  translation_confidence: ConfidenceLevel;
  uncertainty_notes: string;
  structured_summary: StructuredIntakeSummary;
  follow_up_questions: string[];
  clinician_reviewed: boolean;
  clinician_name: string;
  clinician_notes: string;
  reviewed_at?: string | null;

  clinician_instructions_raw: string;
  medications_verbatim: string;
  follow_up_date: string;
  clinic_contact: string;
  instructions_approved: boolean;
  instructions_approved_at?: string | null;
  translated_care_summary: string;
  care_translation_confidence: ConfidenceLevel;
  safety_preservation_warnings: string[];
  patient_acknowledgement: AcknowledgementStatus;
  patient_acknowledged_at?: string | null;
  teach_back_transcript: string;
  teach_back_audio_url?: string | null;
  teach_back_recorded_at?: string | null;

  audit_trail: AuditEntry[];
  status: EncounterStatus;
  created_at: string;
  updated_at: string;
}

export interface IntakeTranscribeResponse {
  processing_mode: ProcessingMode;
  input_source: InputSource;
  selected_language: string;
  detected_language?: string | null;
  raw_transcript: string;
  translated_transcript: string;
  asr_provider_used: string;
  asr_model_id?: string | null;
  asr_mode: 'live_model' | 'demo_fallback' | 'manual_input' | 'error';
  asr_confidence?: number | null;
  asr_error?: string | null;
  quality_status: QualityStatus;
  quality_warnings: string[];
  audio_diagnostics?: Record<string, unknown> | null;
  processing_time_ms?: number | null;
  translation_provider_used: string;
  translation_model_id?: string | null;
  translation_failed: boolean;
  translation_error?: string | null;
  translation_confidence: ConfidenceLevel;
  uncertainty_notes: string;
  unclear_spans: UnclearSpan[];
  structured_summary: StructuredIntakeSummary;
  follow_up_questions: string[];
  transcription_failed: boolean;
  honest_status_notice: string;
}

export interface OperationalMetrics {
  total_intakes: number;
  awaiting_review: number;
  patient_confirmed_count: number;
  clinician_reviewed_count: number;
  care_summaries_approved: number;
  follow_up_items_recorded: number;
  manual_assist_needed: number;
  language_pairs: { pair: string; count: number }[];
  synthetic_demo_count: number;
}

export interface ProviderRuntimeStatus {
  api_keys_configured: boolean;
  whisper_local_available: boolean;
  whisper_model_cached?: boolean;
  indic_conformer_available: boolean;
  indic_trans2_available: boolean;
  nllb_200_available?: boolean;
  nllb_model_cached?: boolean;
  indic_tts_available: boolean;
  active_asr_mode: string;
  active_translation_mode: string;
  active_tts_mode: string;
  honest_capability_summary: string;
}

export interface CapabilitiesResponse {
  languages: LanguageCapability[];
  regions: ClinicRegionPreset[];
  runtime: ProviderRuntimeStatus;
}

export interface HealthResponse {
  status: string;
  service: string;
  disclaimer: string;
  expired_audio_purged: number;
  runtime: ProviderRuntimeStatus;
}
