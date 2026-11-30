from __future__ import annotations
import json
import os
import re
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from typing import Optional, List, Literal
from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse

from .database import (
    AUDIO_DIR,
    delete_encounter_record,
    get_clinic_settings,
    get_connection,
    get_encounter,
    init_db,
    list_encounters,
    now_iso,
    purge_expired_audio,
    save_encounter,
    update_clinic_settings,
)
from .language_registry import (
    CLINIC_REGION_PRESETS,
    LANGUAGE_REGISTRY,
    get_language_or_default,
)
from .providers.asr import detect_asr_runtime, transcribe_audio_or_fallback
from .providers.extractor import extract_explicit_intake_info
from .providers.safety import validate_non_diagnostic_ai_output
from .providers.translation import (
    detect_translation_runtime,
    translate_care_instructions,
    translate_clinical_text,
)
from .schemas import (
    AfterVisitInstructionsRequest,
    AuditEntry,
    ClinicSettings,
    CreateEncounterRequest,
    Encounter,
    InputSource,
    IntakeTranscribeResponse,
    IntakeTranslateRequest,
    OperationalMetrics,
    PatientAcknowledgementRequest,
    ProviderRuntimeStatus,
    TeachBackRequest,
    UpdateBridgeReviewRequest,
)

@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db(seed_demo=True)
    purge_expired_audio()
    yield


app = FastAPI(
    title="MedLingo API — Healthcare Without Language Barriers",
    description="India-first multilingual clinical communication backend (zero-key out-of-the-box).",
    version="2.0.0",
    lifespan=lifespan,
)

_default_cors = (
    "http://localhost:3000,http://localhost:3001,http://localhost:5173,"
    "http://127.0.0.1:3000,http://127.0.0.1:3001,http://127.0.0.1:5173"
)
_cors_origins = [
    o.strip()
    for o in os.getenv("MEDLINGO_CORS_ORIGINS", _default_cors).split(",")
    if o.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization"],
)


@app.exception_handler(Exception)
async def unhandled_exception_handler(_request: Request, _exc: Exception):
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error", "code": "internal_error"},
    )


def _runtime_status() -> ProviderRuntimeStatus:
    asr_rt = detect_asr_runtime()
    trans_rt = detect_translation_runtime()
    api_keys = bool(asr_rt["openai_api_key"] or trans_rt["openai_api_key"])
    whisper_ok = bool(asr_rt["faster_whisper"] or asr_rt["openai_whisper"])
    whisper_cached = bool(asr_rt.get("whisper_model_cached"))
    indic_asr = bool(asr_rt["indic_conformer"])
    indic_trans = bool(trans_rt["indic_trans2"])
    nllb_ok = bool(trans_rt.get("nllb_200_available"))
    nllb_cached = bool(trans_rt.get("nllb_model_cached"))

    active_asr = (
        f"faster_whisper ({asr_rt.get('whisper_repo')})"
        if whisper_cached
        else "indic_conformer"
        if indic_asr
        else "manual_and_demo_only (run install_models.py for live ASR)"
    )
    active_trans = (
        f"nllb_200 ({trans_rt.get('nllb_repo')})"
        if nllb_cached
        else "indic_trans2"
        if indic_trans
        else "demo_fallback_weights_not_cached (run install_models.py --nllb-only)"
        if nllb_ok
        else "demo_fallback_base_image (optional NLLB-200 runtime not installed)"
    )

    if whisper_cached and nllb_cached:
        capability_summary = (
            "Wispr Flow text dictation primary (zero-key); local NLLB-200 translation and optional faster-whisper ASR active."
        )
    elif nllb_cached:
        capability_summary = (
            "Wispr Flow text dictation primary (zero-key); local NLLB-200 translation active (local faster-whisper ASR optional / not cached)."
        )
    elif nllb_ok:
        capability_summary = (
            "Wispr Flow text dictation primary (zero-key); NLLB-200 runtime installed but model weights not cached (demo fallback active)."
        )
    else:
        capability_summary = (
            "Wispr Flow text dictation primary (zero-key); optional NLLB-200 and faster-whisper runtimes not installed in base image (demo fallback active)."
        )

    return ProviderRuntimeStatus(
        api_keys_configured=api_keys,
        whisper_local_available=whisper_ok,
        whisper_model_cached=whisper_cached,
        indic_conformer_available=indic_asr,
        indic_trans2_available=indic_trans,
        nllb_200_available=nllb_ok,
        nllb_model_cached=nllb_cached,
        indic_tts_available=False,
        active_asr_mode=active_asr,
        active_translation_mode=active_trans,
        active_tts_mode="browser_web_speech_api_and_text_card",
        honest_capability_summary=capability_summary,
    )


@app.get("/api/health")
def health_check():
    purged = purge_expired_audio()
    return {
        "status": "ok",
        "service": "medlingo-backend",
        "disclaimer": (
            "MedLingo assists with multilingual communication and patient information organisation. "
            "It does not diagnose conditions or replace professional medical judgement."
        ),
        "expired_audio_purged": purged,
        "runtime": _runtime_status().model_dump(),
    }


@app.get("/api/capabilities")
def get_capabilities():
    return {
        "languages": [lang.model_dump() for lang in LANGUAGE_REGISTRY],
        "regions": [r.model_dump() for r in CLINIC_REGION_PRESETS],
        "runtime": _runtime_status().model_dump(),
    }


@app.get("/api/settings", response_model=ClinicSettings)
def read_settings():
    return get_clinic_settings()


@app.put("/api/settings", response_model=ClinicSettings)
def save_settings(payload: ClinicSettings):
    return update_clinic_settings(payload)


@app.post("/api/intake/transcribe", response_model=IntakeTranscribeResponse)
async def transcribe_and_extract_intake(
    patient_language_code: str = Form("hinglish"),
    clinician_language_code: str = Form("en"),
    processing_mode: Literal["live", "demo"] = Form("live"),
    input_source: InputSource = Form("optional_local_asr"),
    skip_translation: bool = Form(False),
    manual_transcript: Optional[str] = Form(None),
    demo_scenario_id: Optional[str] = Form(None),
    audio_file: Optional[UploadFile] = File(None),
):
    audio_bytes: Optional[bytes] = None
    filename: Optional[str] = None
    content_type: Optional[str] = None
    if audio_file is not None:
        audio_bytes = await audio_file.read()
        filename = audio_file.filename
        content_type = audio_file.content_type

    effective_mode: Literal["live", "demo"] = (
        "demo" if (processing_mode == "demo" or demo_scenario_id) else "live"
    )
    effective_source: InputSource = (
        "demo_scenario"
        if effective_mode == "demo"
        else "wispr_flow_text_field"
        if (manual_transcript and manual_transcript.strip() and audio_bytes is None)
        else input_source
    )

    def _run_pipeline():
        asr_res = transcribe_audio_or_fallback(
            language_code=patient_language_code,
            processing_mode=effective_mode,
            audio_bytes=audio_bytes,
            filename=filename,
            content_type=content_type,
            manual_transcript=manual_transcript,
            demo_scenario_id=demo_scenario_id,
            input_source=effective_source,
        )

        if asr_res.transcription_failed or not asr_res.transcript.strip():
            empty_struct, empty_followups = extract_explicit_intake_info("", "")
            return IntakeTranscribeResponse(
                processing_mode=effective_mode,
                input_source=asr_res.input_source,
                selected_language=patient_language_code,
                detected_language=asr_res.detected_language,
                raw_transcript="",
                translated_transcript="",
                asr_provider_used=asr_res.provider_used,
                asr_model_id=asr_res.model_id,
                asr_mode=asr_res.asr_mode,
                asr_confidence=None,
                asr_error=asr_res.error_message,
                quality_status=asr_res.quality_status,
                quality_warnings=asr_res.quality_warnings,
                audio_diagnostics=asr_res.audio_diagnostics,
                processing_time_ms=asr_res.processing_time_ms,
                translation_provider_used="skipped_due_to_asr_failure",
                translation_model_id=None,
                translation_failed=True,
                translation_error="Translation skipped because speech recognition did not produce text.",
                translation_confidence="low",
                uncertainty_notes=asr_res.honest_status_notice,
                unclear_spans=[],
                structured_summary=empty_struct,
                follow_up_questions=empty_followups,
                transcription_failed=True,
                honest_status_notice=asr_res.honest_status_notice,
            )

        if skip_translation:
            prelim_struct, prelim_followups = extract_explicit_intake_info(asr_res.transcript, "")
            return IntakeTranscribeResponse(
                processing_mode=effective_mode,
                input_source=asr_res.input_source,
                selected_language=patient_language_code,
                detected_language=asr_res.detected_language,
                raw_transcript=asr_res.transcript,
                translated_transcript="",
                asr_provider_used=asr_res.provider_used,
                asr_model_id=asr_res.model_id,
                asr_mode=asr_res.asr_mode,
                asr_confidence=None,
                asr_error=asr_res.error_message,
                quality_status=asr_res.quality_status,
                quality_warnings=asr_res.quality_warnings,
                audio_diagnostics=asr_res.audio_diagnostics,
                processing_time_ms=asr_res.processing_time_ms,
                translation_provider_used="pending_patient_review",
                translation_model_id=None,
                translation_failed=False,
                translation_error=None,
                translation_confidence="moderate",
                uncertainty_notes="Review and correct the transcript below before triggering clinical translation.",
                unclear_spans=[],
                structured_summary=prelim_struct,
                follow_up_questions=prelim_followups,
                transcription_failed=asr_res.transcription_failed,
                honest_status_notice=asr_res.honest_status_notice,
            )

        trans_res = translate_clinical_text(
            text=asr_res.transcript,
            source_lang=patient_language_code,
            target_lang=clinician_language_code,
            processing_mode=effective_mode,
        )

        structured, follow_ups = extract_explicit_intake_info(
            raw_transcript=asr_res.transcript,
            translated_transcript=trans_res.translated_text,
        )

        safety_flags = validate_non_diagnostic_ai_output(trans_res.translated_text)
        uncertainty_notes = trans_res.uncertainty_notes
        if safety_flags:
            uncertainty_notes = f"{uncertainty_notes} | Safety check: {'; '.join(safety_flags)}"

        return IntakeTranscribeResponse(
            processing_mode=effective_mode,
            input_source=asr_res.input_source,
            selected_language=patient_language_code,
            detected_language=asr_res.detected_language,
            raw_transcript=asr_res.transcript,
            translated_transcript=trans_res.translated_text,
            asr_provider_used=asr_res.provider_used,
            asr_model_id=asr_res.model_id,
            asr_mode=asr_res.asr_mode,
            asr_confidence=None,
            asr_error=asr_res.error_message,
            quality_status=asr_res.quality_status,
            quality_warnings=asr_res.quality_warnings,
            audio_diagnostics=asr_res.audio_diagnostics,
            processing_time_ms=asr_res.processing_time_ms,
            translation_provider_used=trans_res.provider_used,
            translation_model_id=trans_res.model_id,
            translation_failed=trans_res.translation_failed,
            translation_error=trans_res.error_message,
            translation_confidence=trans_res.confidence,
            uncertainty_notes=uncertainty_notes,
            unclear_spans=trans_res.unclear_spans,
            structured_summary=structured,
            follow_up_questions=follow_ups,
            transcription_failed=asr_res.transcription_failed,
            honest_status_notice=asr_res.honest_status_notice,
        )

    return await run_in_threadpool(_run_pipeline)


@app.post("/api/intake/translate", response_model=IntakeTranscribeResponse)
async def translate_dictated_or_reviewed_intake(payload: IntakeTranslateRequest):
    """
    Primary Wispr Flow processing route + post-review translation step for optional local ASR.
    Zero dependency on local Whisper model weights. Preserves original text verbatim.
    """
    cleaned = payload.text.strip()
    if not cleaned:
        raise HTTPException(status_code=400, detail="Please enter or dictate the patient's concern first.")
    if len(cleaned) > 10000:
        raise HTTPException(status_code=400, detail="Dictated intake statement exceeds the 10,000-character limit.")

    def _run_translate():
        trans_res = translate_clinical_text(
            text=cleaned,
            source_lang=payload.patient_language_code,
            target_lang=payload.clinician_language_code,
            processing_mode=payload.processing_mode,
        )
        structured, follow_ups = extract_explicit_intake_info(
            raw_transcript=cleaned,
            translated_transcript=trans_res.translated_text,
        )
        safety_flags = validate_non_diagnostic_ai_output(trans_res.translated_text)
        uncertainty_notes = trans_res.uncertainty_notes
        if safety_flags:
            uncertainty_notes = f"{uncertainty_notes} | Safety check: {'; '.join(safety_flags)}"

        is_wispr = payload.input_source == "wispr_flow_text_field"
        notice = (
            "Patient-dictated text supplied through Wispr Flow (browser text field). Original wording and script preserved."
            if is_wispr
            else "Patient-reviewed text translated and structured for clinician bridge."
        )
        return IntakeTranscribeResponse(
            processing_mode=payload.processing_mode,
            input_source=payload.input_source,
            selected_language=payload.patient_language_code,
            detected_language=payload.detected_language or payload.patient_language_code,
            raw_transcript=payload.raw_transcript or cleaned,
            translated_transcript=trans_res.translated_text,
            asr_provider_used=payload.asr_provider_used or ("wispr_flow_text_field" if is_wispr else "manual_entry"),
            asr_model_id=payload.asr_model_id,
            asr_mode=payload.asr_mode or "manual_input",
            asr_confidence=None,
            asr_error=None,
            quality_status=payload.quality_status or "ready_for_review",
            quality_warnings=payload.quality_warnings or [],
            audio_diagnostics=payload.audio_diagnostics,
            processing_time_ms=payload.processing_time_ms,
            translation_provider_used=trans_res.provider_used,
            translation_model_id=trans_res.model_id,
            translation_failed=trans_res.translation_failed,
            translation_error=trans_res.error_message,
            translation_confidence=trans_res.confidence,
            uncertainty_notes=uncertainty_notes,
            unclear_spans=trans_res.unclear_spans,
            structured_summary=structured,
            follow_up_questions=follow_ups,
            transcription_failed=False,
            honest_status_notice=notice,
        )

    return await run_in_threadpool(_run_translate)


@app.get("/api/encounters", response_model=List[Encounter])
def get_all_encounters():
    purge_expired_audio()
    return list_encounters()


@app.post("/api/encounters", response_model=Encounter, status_code=201)
async def create_encounter(
    payload_json: str = Form(...),
    audio_file: Optional[UploadFile] = File(None),
):
    try:
        req = CreateEncounterRequest(**json.loads(payload_json))
    except Exception as exc:
        raise HTTPException(status_code=422, detail=f"Invalid encounter payload: {exc}")

    if not req.consent_given:
        raise HTTPException(
            status_code=400,
            detail="Explicit informed consent is required before saving patient intake data.",
        )

    settings = get_clinic_settings()
    enc_id = f"enc-{uuid.uuid4().hex[:8]}"
    syn_id = f"SYN-{req.patient_language_code.upper()}-{uuid.uuid4().hex[:4].upper()}"
    ts = now_iso()

    saved_audio_name: Optional[str] = None
    audio_expires_at: Optional[str] = None
    if audio_file is not None and req.audio_storage_consent:
        ext = ".webm"
        if audio_file.filename and "." in audio_file.filename:
            safe_ext = re.sub(r"[^a-z0-9]", "", audio_file.filename.rsplit(".", 1)[-1].lower())
            if safe_ext in {"webm", "wav", "mp3", "m4a", "ogg", "mp4"}:
                ext = f".{safe_ext}"
        saved_audio_name = f"{enc_id}{ext}"
        content = await audio_file.read()
        if content:
            (AUDIO_DIR / saved_audio_name).write_bytes(content)
            audio_expires_at = (
                datetime.now(timezone.utc) + timedelta(hours=settings.audio_retention_hours)
            ).isoformat()
        else:
            saved_audio_name = None

    effective_transcript = req.patient_corrected_transcript.strip() or req.raw_transcript.strip()
    trans_res = await run_in_threadpool(
        lambda: translate_clinical_text(
            text=effective_transcript,
            source_lang=req.patient_language_code,
            target_lang=req.clinician_language_code,
            processing_mode=req.processing_mode,
        )
    )

    if req.structured_summary is not None:
        structured = req.structured_summary
        follow_ups = req.follow_up_questions or []
    else:
        structured, follow_ups = extract_explicit_intake_info(
            raw_transcript=effective_transcript,
            translated_transcript=trans_res.translated_text,
        )

    audit = [
        AuditEntry(
            timestamp=ts,
            actor="patient",
            action="Informed Consent & Intake Submitted",
            details=(
                f"Language: {get_language_or_default(req.patient_language_code).name}. "
                f"Audio storage consent: {'Yes' if req.audio_storage_consent else 'No (transcript only)'}."
            ),
        )
    ]
    if req.patient_confirmed:
        corrected_flag = (
            " Patient edited transcript; original input preserved verbatim for auditability."
            if req.raw_transcript.strip() and req.raw_transcript.strip() != effective_transcript
            else ""
        )
        audit.append(
            AuditEntry(
                timestamp=ts,
                actor="patient",
                action="Patient Confirmed Transcript",
                details=f"Patient reviewed and confirmed intake text prior to clinician bridge.{corrected_flag}",
            )
        )

    encounter = Encounter(
        id=enc_id,
        synthetic_id=syn_id,
        patient_name=req.patient_name,
        age=req.age,
        gender=req.gender,
        is_synthetic_demo=req.is_synthetic_demo,
        processing_mode=req.processing_mode,
        input_source=req.input_source,
        consent_given=req.consent_given,
        consent_timestamp=ts,
        audio_storage_consent=req.audio_storage_consent,
        audio_file_name=saved_audio_name,
        audio_url=f"/api/encounters/{enc_id}/audio" if saved_audio_name else None,
        audio_duration_seconds=req.audio_duration_seconds,
        audio_expires_at=audio_expires_at,
        patient_language_code=req.patient_language_code,
        clinician_language_code=req.clinician_language_code,
        raw_transcript=req.raw_transcript,
        patient_corrected_transcript=effective_transcript,
        patient_confirmed=req.patient_confirmed,
        patient_confirmed_at=ts if req.patient_confirmed else None,
        asr_provider_used=req.asr_provider_used,
        asr_model_id=req.asr_model_id,
        asr_mode=req.asr_mode,
        asr_confidence=req.asr_confidence,
        detected_language=req.detected_language,
        quality_status=req.quality_status,
        quality_warnings=req.quality_warnings,
        transcription_failed=req.transcription_failed,
        unclear_spans=trans_res.unclear_spans,
        translated_transcript=trans_res.translated_text,
        translation_provider_used=trans_res.provider_used,
        translation_model_id=trans_res.model_id,
        translation_failed=trans_res.translation_failed,
        translation_confidence=trans_res.confidence,
        uncertainty_notes=trans_res.uncertainty_notes,
        structured_summary=structured,
        follow_up_questions=follow_ups,
        audit_trail=audit,
        status="awaiting_review",
        created_at=ts,
        updated_at=ts,
    )
    save_encounter(encounter)
    return encounter


@app.get("/api/encounters/{encounter_id}", response_model=Encounter)
def read_encounter(encounter_id: str):
    enc = get_encounter(encounter_id)
    if not enc:
        raise HTTPException(status_code=404, detail="Encounter not found")
    return enc


@app.get("/api/encounters/{encounter_id}/audio")
def stream_encounter_audio(encounter_id: str):
    enc = get_encounter(encounter_id)
    if not enc or not enc.audio_file_name:
        raise HTTPException(status_code=404, detail="No stored audio file for this encounter")
    path = AUDIO_DIR / enc.audio_file_name
    if not path.exists():
        raise HTTPException(status_code=404, detail="Audio file has expired or been deleted")
    return FileResponse(path)


@app.delete("/api/encounters/{encounter_id}/audio")
def delete_encounter_audio(encounter_id: str):
    enc = get_encounter(encounter_id)
    if not enc:
        raise HTTPException(status_code=404, detail="Encounter not found")
    if enc.audio_file_name:
        path = AUDIO_DIR / enc.audio_file_name
        if path.exists():
            path.unlink()
    ts = now_iso()
    updated = enc.model_copy(
        update={
            "audio_file_name": None,
            "audio_url": None,
            "audio_expires_at": None,
            "audio_storage_consent": False,
            "updated_at": ts,
            "audit_trail": enc.audit_trail
            + [
                AuditEntry(
                    timestamp=ts,
                    actor="system",
                    action="Audio Deleted (DPDP Retention Control)",
                    details="Stored audio recording permanently removed; structured record retained.",
                )
            ],
        }
    )
    save_encounter(updated)
    return updated


@app.delete("/api/encounters/{encounter_id}")
def delete_encounter(encounter_id: str):
    deleted = delete_encounter_record(encounter_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Encounter not found")
    return {"deleted": True, "id": encounter_id}


@app.put("/api/encounters/{encounter_id}/bridge", response_model=Encounter)
async def update_language_bridge_review(encounter_id: str, payload: UpdateBridgeReviewRequest):
    enc = get_encounter(encounter_id)
    if not enc:
        raise HTTPException(status_code=404, detail="Encounter not found")

    ts = now_iso()
    target_lang = payload.clinician_language_code or enc.clinician_language_code
    translated_text = payload.translated_transcript
    provider_used = enc.translation_provider_used
    translation_model_id = enc.translation_model_id
    translation_failed = enc.translation_failed
    confidence = enc.translation_confidence
    uncertainty_notes = enc.uncertainty_notes
    unclear_spans = enc.unclear_spans

    # Re-translate dynamically if clinician switched their preferred language
    if payload.clinician_language_code and payload.clinician_language_code != enc.clinician_language_code:
        source_text = enc.patient_corrected_transcript or enc.raw_transcript
        re_trans = await run_in_threadpool(
            lambda: translate_clinical_text(
                text=source_text,
                source_lang=enc.patient_language_code,
                target_lang=target_lang,
                processing_mode=enc.processing_mode,
            )
        )
        translated_text = re_trans.translated_text
        provider_used = re_trans.provider_used
        translation_model_id = re_trans.model_id
        translation_failed = re_trans.translation_failed
        confidence = re_trans.confidence
        uncertainty_notes = re_trans.uncertainty_notes
        unclear_spans = re_trans.unclear_spans

    new_audit = list(enc.audit_trail)
    new_audit.append(
        AuditEntry(
            timestamp=ts,
            actor="clinician",
            action="Clinician Reviewed & Updated Bridge" if payload.mark_reviewed else "Bridge Draft Updated",
            details=f"Clinician language: {get_language_or_default(target_lang).name}.",
        )
    )

    new_status = "clinician_reviewed" if payload.mark_reviewed and enc.status == "awaiting_review" else enc.status

    updated = enc.model_copy(
        update={
            "clinician_language_code": target_lang,
            "clinician_name": payload.clinician_name or enc.clinician_name,
            "clinician_notes": payload.clinician_notes if payload.clinician_notes is not None else enc.clinician_notes,
            "translated_transcript": translated_text if translated_text is not None else enc.translated_transcript,
            "translation_provider_used": provider_used,
            "translation_model_id": translation_model_id,
            "translation_failed": translation_failed,
            "translation_confidence": confidence,
            "uncertainty_notes": uncertainty_notes,
            "unclear_spans": unclear_spans,
            "structured_summary": payload.structured_summary or enc.structured_summary,
            "clinician_reviewed": True if payload.mark_reviewed else enc.clinician_reviewed,
            "reviewed_at": ts if payload.mark_reviewed else enc.reviewed_at,
            "audit_trail": new_audit,
            "status": new_status,
            "updated_at": ts,
        }
    )
    save_encounter(updated)
    return updated


@app.put("/api/encounters/{encounter_id}/instructions", response_model=Encounter)
def save_after_visit_instructions(encounter_id: str, payload: AfterVisitInstructionsRequest):
    enc = get_encounter(encounter_id)
    if not enc:
        raise HTTPException(status_code=404, detail="Encounter not found")

    if not payload.clinician_instructions_raw.strip():
        raise HTTPException(status_code=400, detail="Clinician instructions text cannot be empty.")

    ts = now_iso()
    care_summary, care_conf, warnings = translate_care_instructions(
        instructions_raw=payload.clinician_instructions_raw,
        medications_verbatim=payload.medications_verbatim,
        follow_up_date=payload.follow_up_date,
        clinic_contact=payload.clinic_contact,
        target_lang=enc.patient_language_code,
        source_lang=enc.clinician_language_code,
    )

    new_audit = list(enc.audit_trail)
    new_audit.append(
        AuditEntry(
            timestamp=ts,
            actor="clinician",
            action="After-Visit Instructions Approved" if payload.approve_for_patient else "After-Visit Instructions Drafted",
            details=(
                f"Prepared in {get_language_or_default(enc.patient_language_code).name}. "
                f"Clinician approval: {'Approved' if payload.approve_for_patient else 'Pending'}."
            ),
        )
    )

    new_status = "care_approved" if payload.approve_for_patient else enc.status
    if payload.approve_for_patient and enc.patient_acknowledgement != "pending":
        new_status = "completed"

    updated = enc.model_copy(
        update={
            "clinician_name": payload.clinician_name,
            "clinician_instructions_raw": payload.clinician_instructions_raw.strip(),
            "medications_verbatim": payload.medications_verbatim.strip(),
            "follow_up_date": payload.follow_up_date.strip(),
            "clinic_contact": payload.clinic_contact.strip(),
            "instructions_approved": payload.approve_for_patient,
            "instructions_approved_at": ts if payload.approve_for_patient else None,
            "translated_care_summary": care_summary,
            "care_translation_confidence": care_conf,
            "safety_preservation_warnings": warnings,
            "audit_trail": new_audit,
            "status": new_status,
            "updated_at": ts,
        }
    )
    save_encounter(updated)
    return updated


@app.post("/api/encounters/{encounter_id}/acknowledge", response_model=Encounter)
def acknowledge_care_instructions(encounter_id: str, payload: PatientAcknowledgementRequest):
    enc = get_encounter(encounter_id)
    if not enc:
        raise HTTPException(status_code=404, detail="Encounter not found")
    if not enc.instructions_approved:
        raise HTTPException(
            status_code=400,
            detail="Instructions must be approved by a clinician before patient acknowledgement.",
        )

    ts = now_iso()
    new_audit = list(enc.audit_trail) + [
        AuditEntry(
            timestamp=ts,
            actor="patient",
            action=f"Patient Acknowledgement: {payload.status}",
            details=(
                "Patient indicated understanding of after-visit steps."
                if payload.status == "understood"
                else "Patient requested staff clarification on instructions."
            ),
        )
    ]

    updated = enc.model_copy(
        update={
            "patient_acknowledgement": payload.status,
            "patient_acknowledged_at": ts,
            "status": "completed" if payload.status == "understood" else enc.status,
            "audit_trail": new_audit,
            "updated_at": ts,
        }
    )
    save_encounter(updated)
    return updated


@app.post("/api/encounters/{encounter_id}/teach-back", response_model=Encounter)
def record_patient_teach_back(encounter_id: str, payload: TeachBackRequest):
    enc = get_encounter(encounter_id)
    if not enc:
        raise HTTPException(status_code=404, detail="Encounter not found")

    ts = now_iso()
    new_audit = list(enc.audit_trail) + [
        AuditEntry(
            timestamp=ts,
            actor="patient",
            action="Patient Teach-Back Recorded (For Staff Review)",
            details="Captured patient restatement in own words. Not automatically graded.",
        )
    ]
    updated = enc.model_copy(
        update={
            "teach_back_transcript": payload.teach_back_transcript.strip(),
            "teach_back_recorded_at": ts,
            "audit_trail": new_audit,
            "updated_at": ts,
        }
    )
    save_encounter(updated)
    return updated


@app.get("/api/reports/metrics", response_model=OperationalMetrics)
def get_operational_metrics():
    all_encounters = list_encounters()
    pair_counts: dict[str, int] = {}
    for e in all_encounters:
        p_lang = get_language_or_default(e.patient_language_code).name
        c_lang = get_language_or_default(e.clinician_language_code).name
        key = f"{p_lang} → {c_lang}"
        pair_counts[key] = pair_counts.get(key, 0) + 1

    language_pairs = [
        {"pair": k, "count": v}
        for k, v in sorted(pair_counts.items(), key=lambda item: item[1], reverse=True)
    ]

    return OperationalMetrics(
        total_intakes=len(all_encounters),
        awaiting_review=sum(1 for e in all_encounters if not e.clinician_reviewed),
        patient_confirmed_count=sum(1 for e in all_encounters if e.patient_confirmed),
        clinician_reviewed_count=sum(1 for e in all_encounters if e.clinician_reviewed),
        care_summaries_approved=sum(1 for e in all_encounters if e.instructions_approved),
        follow_up_items_recorded=sum(1 for e in all_encounters if e.follow_up_date.strip()),
        manual_assist_needed=sum(
            1 for e in all_encounters if e.transcription_failed or e.translation_confidence == "low"
        ),
        language_pairs=language_pairs,
        synthetic_demo_count=sum(1 for e in all_encounters if e.is_synthetic_demo),
    )
