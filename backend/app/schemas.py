from __future__ import annotations
from typing import List, Optional, Literal, Dict
from pydantic import BaseModel, Field


LanguageCategory = Literal["priority_india", "scheduled_india", "indian_mixed", "international"]
CapabilityTier = Literal["verified_demo", "provider_ready", "experimental", "manual_assist"]
EncounterStatus = Literal[
    "intake_draft",
    "awaiting_review",
    "clinician_reviewed",
    "care_approved",
    "completed",
]
FieldSource = Literal["patient_reported", "clinician_edited", "unknown"]
ConfidenceLevel = Literal["high", "moderate", "low"]
AcknowledgementStatus = Literal["pending", "understood", "needs_clarification"]
ProcessingMode = Literal["live", "demo"]
InputSource = Literal["wispr_flow_text_field", "optional_local_asr", "demo_scenario"]
QualityStatus = Literal["ready_for_review", "needs_correction", "unable_to_transcribe_reliably"]


class LanguageCapability(BaseModel):
    code: str
    name: str
    native_name: str
    script: str
    category: LanguageCategory
    region_tags: List[str] = Field(default_factory=list)
    direction: Literal["ltr", "rtl"] = "ltr"
    asr_available: bool = False
    translation_available: bool = False
    tts_available: bool = False
    supported_directions: List[str] = Field(default_factory=list)
    tested: bool = False
    experimental: bool = True
    capability_tier: CapabilityTier = "manual_assist"
    asr_model_note: str = "Optional local AI4Bharat IndicConformer / Whisper not bundled in base image"
    translation_model_note: str = "Optional NLLB-200 / IndicTrans2 adapter"
    tts_model_note: str = "Browser Web Speech API / optional Indic TTS"


class ClinicRegionPreset(BaseModel):
    id: str
    name: str
    description: str
    priority_languages: List[str]


class ClinicSettings(BaseModel):
    clinic_name: str = "Guwahati Community Health Centre (Synthetic Sandbox)"
    region_id: str = "assam_northeast"
    default_clinician_language: str = "en"
    audio_retention_hours: int = 24
    auto_delete_expired_audio: bool = True
    updated_at: Optional[str] = None


class StructuredField(BaseModel):
    value: str = "Unknown / Not Documented"
    source: FieldSource = "unknown"


class StructuredIntakeSummary(BaseModel):
    main_concern: StructuredField = Field(default_factory=StructuredField)
    symptoms: StructuredField = Field(default_factory=StructuredField)
    onset: StructuredField = Field(default_factory=StructuredField)
    duration: StructuredField = Field(default_factory=StructuredField)
    severity: StructuredField = Field(default_factory=StructuredField)
    previous_medication: StructuredField = Field(default_factory=StructuredField)
    allergies: StructuredField = Field(default_factory=StructuredField)
    relevant_history: StructuredField = Field(default_factory=StructuredField)
    missing_or_unclear: List[str] = Field(default_factory=list)


class UnclearSpan(BaseModel):
    phrase: str
    reason: str
    suggestion: str


class AuditEntry(BaseModel):
    timestamp: str
    actor: Literal["patient", "clinician", "system"]
    action: str
    details: str


class Encounter(BaseModel):
    id: str
    synthetic_id: str
    patient_name: str
    age: int
    gender: str
    is_synthetic_demo: bool = True
    processing_mode: ProcessingMode = "demo"
    consent_given: bool
    consent_timestamp: Optional[str] = None
    audio_storage_consent: bool = False
    audio_file_name: Optional[str] = None
    audio_url: Optional[str] = None
    audio_duration_seconds: int = 0
    audio_expires_at: Optional[str] = None

    patient_language_code: str
    clinician_language_code: str

    # Workflow A: Intake
    raw_transcript: str = ""
    patient_corrected_transcript: str = ""
    patient_confirmed: bool = False
    patient_confirmed_at: Optional[str] = None
    input_source: InputSource = "wispr_flow_text_field"
    asr_provider_used: str = "wispr_flow_text_field"
    asr_model_id: Optional[str] = None
    asr_mode: Literal["live_model", "demo_fallback", "manual_input", "error"] = "manual_input"
    asr_confidence: Optional[float] = None
    detected_language: Optional[str] = None
    quality_status: QualityStatus = "ready_for_review"
    quality_warnings: List[str] = Field(default_factory=list)
    transcription_failed: bool = False
    unclear_spans: List[UnclearSpan] = Field(default_factory=list)

    # Workflow B: Language Bridge
    translated_transcript: str = ""
    translation_provider_used: str = "deterministic_clinical_phrase_engine"
    translation_model_id: Optional[str] = None
    translation_failed: bool = False
    translation_confidence: ConfidenceLevel = "moderate"
    uncertainty_notes: str = ""
    structured_summary: StructuredIntakeSummary = Field(default_factory=StructuredIntakeSummary)
    follow_up_questions: List[str] = Field(default_factory=list)
    clinician_reviewed: bool = False
    clinician_name: str = "Dr. Ananya Sharma (Synthetic)"
    clinician_notes: str = ""
    reviewed_at: Optional[str] = None

    # Workflow C: After-Visit Instructions
    clinician_instructions_raw: str = ""
    medications_verbatim: str = ""
    follow_up_date: str = ""
    clinic_contact: str = ""
    instructions_approved: bool = False
    instructions_approved_at: Optional[str] = None
    translated_care_summary: str = ""
    care_translation_confidence: ConfidenceLevel = "moderate"
    safety_preservation_warnings: List[str] = Field(default_factory=list)
    patient_acknowledgement: AcknowledgementStatus = "pending"
    patient_acknowledged_at: Optional[str] = None
    teach_back_transcript: str = ""
    teach_back_audio_url: Optional[str] = None
    teach_back_recorded_at: Optional[str] = None

    audit_trail: List[AuditEntry] = Field(default_factory=list)
    status: EncounterStatus = "awaiting_review"
    created_at: str
    updated_at: str


class IntakeTranscribeResponse(BaseModel):
    processing_mode: ProcessingMode
    input_source: InputSource = "wispr_flow_text_field"
    selected_language: str
    detected_language: Optional[str] = None
    raw_transcript: str
    translated_transcript: str
    asr_provider_used: str
    asr_model_id: Optional[str] = None
    asr_mode: Literal["live_model", "demo_fallback", "manual_input", "error"]
    asr_confidence: Optional[float] = None
    asr_error: Optional[str] = None
    quality_status: QualityStatus = "ready_for_review"
    quality_warnings: List[str] = Field(default_factory=list)
    audio_diagnostics: Optional[Dict[str, object]] = None
    processing_time_ms: Optional[int] = None
    translation_provider_used: str
    translation_model_id: Optional[str] = None
    translation_failed: bool = False
    translation_error: Optional[str] = None
    translation_confidence: ConfidenceLevel
    uncertainty_notes: str
    unclear_spans: List[UnclearSpan]
    structured_summary: StructuredIntakeSummary
    follow_up_questions: List[str]
    transcription_failed: bool = False
    honest_status_notice: str


class IntakeTranslateRequest(BaseModel):
    text: str
    patient_language_code: str = "hinglish"
    clinician_language_code: str = "en"
    processing_mode: ProcessingMode = "live"
    input_source: InputSource = "wispr_flow_text_field"
    raw_transcript: Optional[str] = None
    asr_provider_used: Optional[str] = None
    asr_model_id: Optional[str] = None
    asr_mode: Optional[Literal["live_model", "demo_fallback", "manual_input", "error"]] = None
    detected_language: Optional[str] = None
    quality_status: Optional[QualityStatus] = None
    quality_warnings: Optional[List[str]] = None
    audio_diagnostics: Optional[Dict[str, object]] = None
    processing_time_ms: Optional[int] = None


class CreateEncounterRequest(BaseModel):
    patient_name: str = "Anonymous Patient (Synthetic)"
    age: int = Field(ge=0, le=120, default=35)
    gender: str = "Unspecified"
    is_synthetic_demo: bool = True
    processing_mode: ProcessingMode = "live"
    input_source: InputSource = "wispr_flow_text_field"
    consent_given: bool
    audio_storage_consent: bool = False
    patient_language_code: str
    clinician_language_code: str = "en"
    raw_transcript: str
    patient_corrected_transcript: str
    patient_confirmed: bool = False
    asr_provider_used: str = "wispr_flow_text_field"
    asr_model_id: Optional[str] = None
    asr_mode: Literal["live_model", "demo_fallback", "manual_input", "error"] = "manual_input"
    asr_confidence: Optional[float] = None
    detected_language: Optional[str] = None
    quality_status: QualityStatus = "ready_for_review"
    quality_warnings: List[str] = Field(default_factory=list)
    transcription_failed: bool = False
    translation_provider_used: Optional[str] = None
    translation_model_id: Optional[str] = None
    translation_failed: bool = False
    audio_duration_seconds: int = 0
    audio_file_name: Optional[str] = None
    structured_summary: Optional[StructuredIntakeSummary] = None
    follow_up_questions: Optional[List[str]] = None


class UpdateBridgeReviewRequest(BaseModel):
    clinician_language_code: Optional[str] = None
    clinician_name: Optional[str] = None
    clinician_notes: Optional[str] = None
    translated_transcript: Optional[str] = None
    structured_summary: Optional[StructuredIntakeSummary] = None
    mark_reviewed: bool = True


class AfterVisitInstructionsRequest(BaseModel):
    clinician_instructions_raw: str
    medications_verbatim: str = ""
    follow_up_date: str = ""
    clinic_contact: str = ""
    approve_for_patient: bool = False
    clinician_name: str = "Dr. Ananya Sharma (Synthetic)"


class PatientAcknowledgementRequest(BaseModel):
    status: Literal["understood", "needs_clarification"]


class TeachBackRequest(BaseModel):
    teach_back_transcript: str


class OperationalMetrics(BaseModel):
    total_intakes: int
    awaiting_review: int
    patient_confirmed_count: int
    clinician_reviewed_count: int
    care_summaries_approved: int
    follow_up_items_recorded: int
    manual_assist_needed: int
    language_pairs: List[Dict[str, object]]
    synthetic_demo_count: int


class ProviderRuntimeStatus(BaseModel):
    api_keys_configured: bool
    whisper_local_available: bool
    whisper_model_cached: bool
    indic_conformer_available: bool
    indic_trans2_available: bool
    nllb_200_available: bool
    nllb_model_cached: bool
    indic_tts_available: bool
    active_asr_mode: str
    active_translation_mode: str
    active_tts_mode: str
    honest_capability_summary: str
