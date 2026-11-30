from __future__ import annotations
import json
import os
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import List, Optional

from .schemas import (
    ClinicSettings,
    Encounter,
    StructuredIntakeSummary,
    StructuredField,
    UnclearSpan,
    AuditEntry,
)
from .providers.translation import translate_clinical_text, translate_care_instructions
from .providers.extractor import extract_explicit_intake_info
from .providers.asr import DEMO_AUDIO_SCENARIOS

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.getenv("MEDLINGO_DATA_DIR", str(BASE_DIR / "data")))
AUDIO_DIR = DATA_DIR / "audio"
DB_PATH = Path(os.getenv("MEDLINGO_DB_PATH", str(DATA_DIR / "medlingo.db")))


def ensure_dirs() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    AUDIO_DIR.mkdir(parents=True, exist_ok=True)


def get_connection() -> sqlite3.Connection:
    ensure_dirs()
    conn = sqlite3.connect(str(DB_PATH), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def init_db(seed_demo: bool = True) -> None:
    conn = get_connection()
    cur = conn.cursor()

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS clinic_settings (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            clinic_name TEXT NOT NULL,
            region_id TEXT NOT NULL,
            default_clinician_language TEXT NOT NULL,
            audio_retention_hours INTEGER NOT NULL,
            auto_delete_expired_audio INTEGER NOT NULL,
            updated_at TEXT NOT NULL
        )
        """
    )

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS encounters (
            id TEXT PRIMARY KEY,
            synthetic_id TEXT NOT NULL,
            patient_name TEXT NOT NULL,
            age INTEGER NOT NULL,
            gender TEXT NOT NULL,
            is_synthetic_demo INTEGER NOT NULL,
            consent_given INTEGER NOT NULL,
            consent_timestamp TEXT,
            audio_storage_consent INTEGER NOT NULL,
            audio_file_name TEXT,
            audio_duration_seconds INTEGER NOT NULL DEFAULT 0,
            audio_expires_at TEXT,
            patient_language_code TEXT NOT NULL,
            clinician_language_code TEXT NOT NULL,
            raw_transcript TEXT NOT NULL,
            patient_corrected_transcript TEXT NOT NULL,
            patient_confirmed INTEGER NOT NULL DEFAULT 0,
            patient_confirmed_at TEXT,
            asr_provider_used TEXT NOT NULL,
            asr_mode TEXT NOT NULL,
            transcription_failed INTEGER NOT NULL DEFAULT 0,
            unclear_spans_json TEXT NOT NULL,
            translated_transcript TEXT NOT NULL,
            translation_provider_used TEXT NOT NULL,
            translation_confidence TEXT NOT NULL,
            uncertainty_notes TEXT NOT NULL,
            structured_summary_json TEXT NOT NULL,
            follow_up_questions_json TEXT NOT NULL,
            clinician_reviewed INTEGER NOT NULL DEFAULT 0,
            clinician_name TEXT NOT NULL,
            clinician_notes TEXT NOT NULL DEFAULT '',
            reviewed_at TEXT,
            clinician_instructions_raw TEXT NOT NULL DEFAULT '',
            medications_verbatim TEXT NOT NULL DEFAULT '',
            follow_up_date TEXT NOT NULL DEFAULT '',
            clinic_contact TEXT NOT NULL DEFAULT '',
            instructions_approved INTEGER NOT NULL DEFAULT 0,
            instructions_approved_at TEXT,
            translated_care_summary TEXT NOT NULL DEFAULT '',
            care_translation_confidence TEXT NOT NULL DEFAULT 'moderate',
            safety_preservation_warnings_json TEXT NOT NULL DEFAULT '[]',
            patient_acknowledgement TEXT NOT NULL DEFAULT 'pending',
            patient_acknowledged_at TEXT,
            teach_back_transcript TEXT NOT NULL DEFAULT '',
            teach_back_audio_file TEXT,
            teach_back_recorded_at TEXT,
            audit_trail_json TEXT NOT NULL,
            status TEXT NOT NULL,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
        """
    )

    # Safe incremental schema migration for Milestone 2 voice metadata columns
    existing_cols = {
        r[1] for r in cur.execute("PRAGMA table_info(encounters)").fetchall()
    }
    migrations = [
        ("processing_mode", "TEXT NOT NULL DEFAULT 'demo'"),
        ("input_source", "TEXT NOT NULL DEFAULT 'wispr_flow_text_field'"),
        ("asr_model_id", "TEXT"),
        ("asr_confidence", "REAL"),
        ("detected_language", "TEXT"),
        ("quality_status", "TEXT NOT NULL DEFAULT 'ready_for_review'"),
        ("quality_warnings_json", "TEXT NOT NULL DEFAULT '[]'"),
        ("translation_model_id", "TEXT"),
        ("translation_failed", "INTEGER NOT NULL DEFAULT 0"),
    ]
    for col_name, col_def in migrations:
        if col_name not in existing_cols:
            cur.execute(f"ALTER TABLE encounters ADD COLUMN {col_name} {col_def}")

    # Ensure legacy rows have truthful input_source provenance matching provider/mode
    cur.execute(
        "UPDATE encounters SET input_source = 'optional_local_asr' "
        "WHERE asr_provider_used = 'faster_whisper' AND input_source != 'optional_local_asr'"
    )
    cur.execute(
        "UPDATE encounters SET input_source = 'demo_scenario' "
        "WHERE (processing_mode = 'demo' OR asr_provider_used LIKE '%demo%') AND input_source != 'demo_scenario'"
    )

    # Seed default clinic settings if absent
    cur.execute("SELECT COUNT(*) FROM clinic_settings")
    if cur.fetchone()[0] == 0:
        cur.execute(
            """
            INSERT INTO clinic_settings (
                id, clinic_name, region_id, default_clinician_language,
                audio_retention_hours, auto_delete_expired_audio, updated_at
            ) VALUES (1, ?, ?, ?, ?, ?, ?)
            """,
            (
                "Guwahati Community Health Centre (Synthetic Sandbox)",
                "assam_northeast",
                "en",
                24,
                1,
                now_iso(),
            ),
        )

    # Seed clearly labelled synthetic India-first demo encounters if empty
    if seed_demo:
        cur.execute("SELECT COUNT(*) FROM encounters")
        if cur.fetchone()[0] == 0:
            _seed_synthetic_india_demos(cur)

    conn.commit()
    conn.close()


def _seed_synthetic_india_demos(cur: sqlite3.Cursor) -> None:
    ts_base = datetime.now(timezone.utc)

    # 1. Signature End-to-End Scenario: Assamese -> English
    as_raw = DEMO_AUDIO_SCENARIOS["assamese_fever"]["transcript"]
    as_trans = translate_clinical_text(as_raw, "as", "en", processing_mode="demo")
    as_summary, as_followups = extract_explicit_intake_info(as_raw, as_trans.translated_text)
    as_care_instr = "Drink plenty of clean water, rest well, and return immediately if breathing becomes difficult or fever lasts more than 2 days."
    as_meds = "Tab. Paracetamol 500 mg (as entered verbatim by clinician)"
    as_followup_date = "2026-11-30"
    as_contact = "Guwahati CHC Desk: +91-361-000-0100 (Synthetic)"
    as_care_summary, as_care_conf, as_warnings = translate_care_instructions(
        as_care_instr, as_meds, as_followup_date, as_contact, "as"
    )

    demo_1 = Encounter(
        id="enc-asm-001",
        synthetic_id="SYN-ASM-001",
        patient_name="Bikram Kalita (Synthetic Demo)",
        age=42,
        gender="Male",
        is_synthetic_demo=True,
        consent_given=True,
        consent_timestamp=(ts_base - timedelta(hours=3)).isoformat(),
        audio_storage_consent=True,
        audio_file_name=None,
        audio_duration_seconds=34,
        audio_expires_at=(ts_base + timedelta(hours=21)).isoformat(),
        patient_language_code="as",
        clinician_language_code="en",
        raw_transcript=as_raw,
        patient_corrected_transcript=as_raw,
        patient_confirmed=True,
        patient_confirmed_at=(ts_base - timedelta(hours=2, minutes=50)).isoformat(),
        asr_provider_used="deterministic_demo_scenario",
        asr_mode="demo_fallback",
        transcription_failed=False,
        unclear_spans=as_trans.unclear_spans,
        translated_transcript=as_trans.translated_text,
        translation_provider_used=as_trans.provider_used,
        translation_confidence=as_trans.confidence,
        uncertainty_notes=as_trans.uncertainty_notes,
        structured_summary=as_summary,
        follow_up_questions=as_followups,
        clinician_reviewed=True,
        clinician_name="Dr. Ananya Sharma (Synthetic)",
        clinician_notes="Clarified allergy history verbally via nurse; no known drug reactions noted during exam.",
        reviewed_at=(ts_base - timedelta(hours=2)).isoformat(),
        clinician_instructions_raw=as_care_instr,
        medications_verbatim=as_meds,
        follow_up_date=as_followup_date,
        clinic_contact=as_contact,
        instructions_approved=True,
        instructions_approved_at=(ts_base - timedelta(hours=1, minutes=50)).isoformat(),
        translated_care_summary=as_care_summary,
        care_translation_confidence=as_care_conf,
        safety_preservation_warnings=as_warnings,
        patient_acknowledgement="understood",
        patient_acknowledged_at=(ts_base - timedelta(hours=1, minutes=40)).isoformat(),
        teach_back_transcript="মই পৰ্যাপ্ত পানী খাম, জিৰণি ল'ম আৰু ২ দিনৰ বেছি জ্বৰ থাকিলে ৩০ নৱেম্বৰত আহিম।",
        teach_back_recorded_at=(ts_base - timedelta(hours=1, minutes=35)).isoformat(),
        audit_trail=[
            AuditEntry(
                timestamp=(ts_base - timedelta(hours=3)).isoformat(),
                actor="patient",
                action="Voice Intake Confirmed (Assamese)",
                details="Patient provided informed consent and confirmed Assamese transcript.",
            ),
            AuditEntry(
                timestamp=(ts_base - timedelta(hours=2)).isoformat(),
                actor="clinician",
                action="Clinician Reviewed Language Bridge",
                details="Verified English translation and checked unclear Assamese term 'গা বিষ'.",
            ),
            AuditEntry(
                timestamp=(ts_base - timedelta(hours=1, minutes=50)).isoformat(),
                actor="clinician",
                action="Approved After-Visit Care Instructions",
                details="Approved Assamese translated care summary with verbatim medication & date.",
            ),
        ],
        status="completed",
        created_at=(ts_base - timedelta(hours=3)).isoformat(),
        updated_at=(ts_base - timedelta(hours=1, minutes=35)).isoformat(),
    )

    # 2. Second Language Pair Demo: Bengali -> Hindi (Awaiting Clinician Review)
    bn_raw = DEMO_AUDIO_SCENARIOS["bengali_stomach"]["transcript"]
    bn_trans = translate_clinical_text(bn_raw, "bn", "hi", processing_mode="demo")
    bn_summary, bn_followups = extract_explicit_intake_info(bn_raw, bn_trans.translated_text)

    demo_2 = Encounter(
        id="enc-ben-002",
        synthetic_id="SYN-BEN-002",
        patient_name="Ananya Chatterjee (Synthetic Demo)",
        age=36,
        gender="Female",
        is_synthetic_demo=True,
        consent_given=True,
        consent_timestamp=(ts_base - timedelta(hours=1)).isoformat(),
        audio_storage_consent=False,
        audio_file_name=None,
        audio_duration_seconds=28,
        patient_language_code="bn",
        clinician_language_code="hi",
        raw_transcript=bn_raw,
        patient_corrected_transcript=bn_raw,
        patient_confirmed=True,
        patient_confirmed_at=(ts_base - timedelta(minutes=55)).isoformat(),
        asr_provider_used="deterministic_demo_scenario",
        asr_mode="demo_fallback",
        transcription_failed=False,
        unclear_spans=bn_trans.unclear_spans,
        translated_transcript=bn_trans.translated_text,
        translation_provider_used=bn_trans.provider_used,
        translation_confidence=bn_trans.confidence,
        uncertainty_notes=bn_trans.uncertainty_notes,
        structured_summary=bn_summary,
        follow_up_questions=bn_followups,
        clinician_reviewed=False,
        clinician_name="Dr. Rajeshwari Verma (Synthetic)",
        clinician_notes="",
        audit_trail=[
            AuditEntry(
                timestamp=(ts_base - timedelta(hours=1)).isoformat(),
                actor="patient",
                action="Voice Intake Confirmed (Bengali)",
                details="Patient confirmed Bengali transcript; audio storage declined (transcript only).",
            )
        ],
        status="awaiting_review",
        created_at=(ts_base - timedelta(hours=1)).isoformat(),
        updated_at=(ts_base - timedelta(minutes=55)).isoformat(),
    )

    # 3. Third Demo: Hindi -> English (Clinician Reviewed, Pending After-Visit Approval)
    hi_raw = DEMO_AUDIO_SCENARIOS["hindi_headache"]["transcript"]
    hi_trans = translate_clinical_text(hi_raw, "hi", "en", processing_mode="demo")
    hi_summary, hi_followups = extract_explicit_intake_info(hi_raw, hi_trans.translated_text)

    demo_3 = Encounter(
        id="enc-hin-003",
        synthetic_id="SYN-HIN-003",
        patient_name="Ramesh Verma (Synthetic Demo)",
        age=51,
        gender="Male",
        is_synthetic_demo=True,
        consent_given=True,
        consent_timestamp=(ts_base - timedelta(minutes=40)).isoformat(),
        audio_storage_consent=False,
        audio_duration_seconds=22,
        patient_language_code="hi",
        clinician_language_code="en",
        raw_transcript=hi_raw,
        patient_corrected_transcript=hi_raw,
        patient_confirmed=True,
        patient_confirmed_at=(ts_base - timedelta(minutes=35)).isoformat(),
        asr_provider_used="deterministic_demo_scenario",
        asr_mode="demo_fallback",
        transcription_failed=False,
        unclear_spans=hi_trans.unclear_spans,
        translated_transcript=hi_trans.translated_text,
        translation_provider_used=hi_trans.provider_used,
        translation_confidence=hi_trans.confidence,
        uncertainty_notes=hi_trans.uncertainty_notes,
        structured_summary=hi_summary,
        follow_up_questions=hi_followups,
        clinician_reviewed=True,
        clinician_name="Dr. Ananya Sharma (Synthetic)",
        clinician_notes="Reviewed morning headache intake; ready to prepare Hindi discharge instructions.",
        reviewed_at=(ts_base - timedelta(minutes=15)).isoformat(),
        audit_trail=[
            AuditEntry(
                timestamp=(ts_base - timedelta(minutes=35)).isoformat(),
                actor="patient",
                action="Voice Intake Confirmed (Hindi)",
                details="Patient confirmed Hindi transcript.",
            ),
            AuditEntry(
                timestamp=(ts_base - timedelta(minutes=15)).isoformat(),
                actor="clinician",
                action="Clinician Reviewed Intake",
                details="Verified structured extraction and follow-up items.",
            ),
        ],
        status="clinician_reviewed",
        created_at=(ts_base - timedelta(minutes=40)).isoformat(),
        updated_at=(ts_base - timedelta(minutes=15)).isoformat(),
    )

    for enc in (demo_1, demo_2, demo_3):
        save_encounter(enc, cur=cur)


def _row_to_encounter(row: sqlite3.Row) -> Encounter:
    audio_file = row["audio_file_name"]
    audio_url = f"/api/encounters/{row['id']}/audio" if audio_file else None
    tb_file = row["teach_back_audio_file"]
    tb_url = f"/api/encounters/{row['id']}/teach-back-audio" if tb_file else None

    return Encounter(
        id=row["id"],
        synthetic_id=row["synthetic_id"],
        patient_name=row["patient_name"],
        age=row["age"],
        gender=row["gender"],
        is_synthetic_demo=bool(row["is_synthetic_demo"]),
        processing_mode=row["processing_mode"] if "processing_mode" in row.keys() and row["processing_mode"] else "demo",
        consent_given=bool(row["consent_given"]),
        consent_timestamp=row["consent_timestamp"],
        audio_storage_consent=bool(row["audio_storage_consent"]),
        audio_file_name=audio_file,
        audio_url=audio_url,
        audio_duration_seconds=row["audio_duration_seconds"],
        audio_expires_at=row["audio_expires_at"],
        patient_language_code=row["patient_language_code"],
        clinician_language_code=row["clinician_language_code"],
        raw_transcript=row["raw_transcript"],
        patient_corrected_transcript=row["patient_corrected_transcript"],
        patient_confirmed=bool(row["patient_confirmed"]),
        patient_confirmed_at=row["patient_confirmed_at"],
        asr_provider_used=row["asr_provider_used"],
        input_source=row["input_source"] if "input_source" in row.keys() and row["input_source"] else "wispr_flow_text_field",
        asr_model_id=row["asr_model_id"] if "asr_model_id" in row.keys() else None,
        asr_mode=row["asr_mode"],
        asr_confidence=row["asr_confidence"] if "asr_confidence" in row.keys() else None,
        detected_language=row["detected_language"] if "detected_language" in row.keys() else None,
        quality_status=row["quality_status"] if "quality_status" in row.keys() and row["quality_status"] else "ready_for_review",
        quality_warnings=json.loads(row["quality_warnings_json"]) if "quality_warnings_json" in row.keys() and row["quality_warnings_json"] else [],
        transcription_failed=bool(row["transcription_failed"]),
        unclear_spans=[UnclearSpan(**u) for u in json.loads(row["unclear_spans_json"])],
        translated_transcript=row["translated_transcript"],
        translation_provider_used=row["translation_provider_used"],
        translation_model_id=row["translation_model_id"] if "translation_model_id" in row.keys() else None,
        translation_failed=bool(row["translation_failed"]) if "translation_failed" in row.keys() else False,
        translation_confidence=row["translation_confidence"],
        uncertainty_notes=row["uncertainty_notes"],
        structured_summary=StructuredIntakeSummary(**json.loads(row["structured_summary_json"])),
        follow_up_questions=json.loads(row["follow_up_questions_json"]),
        clinician_reviewed=bool(row["clinician_reviewed"]),
        clinician_name=row["clinician_name"],
        clinician_notes=row["clinician_notes"],
        reviewed_at=row["reviewed_at"],
        clinician_instructions_raw=row["clinician_instructions_raw"],
        medications_verbatim=row["medications_verbatim"],
        follow_up_date=row["follow_up_date"],
        clinic_contact=row["clinic_contact"],
        instructions_approved=bool(row["instructions_approved"]),
        instructions_approved_at=row["instructions_approved_at"],
        translated_care_summary=row["translated_care_summary"],
        care_translation_confidence=row["care_translation_confidence"],
        safety_preservation_warnings=json.loads(row["safety_preservation_warnings_json"]),
        patient_acknowledgement=row["patient_acknowledgement"],
        patient_acknowledged_at=row["patient_acknowledged_at"],
        teach_back_transcript=row["teach_back_transcript"],
        teach_back_audio_url=tb_url,
        teach_back_recorded_at=row["teach_back_recorded_at"],
        audit_trail=[AuditEntry(**a) for a in json.loads(row["audit_trail_json"])],
        status=row["status"],
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


def save_encounter(enc: Encounter, cur: Optional[sqlite3.Cursor] = None, teach_back_audio_file: Optional[str] = None) -> None:
    own_conn = None
    if cur is None:
        own_conn = get_connection()
        cur = own_conn.cursor()

    cur.execute(
        """
        INSERT OR REPLACE INTO encounters (
            id, synthetic_id, patient_name, age, gender, is_synthetic_demo,
            consent_given, consent_timestamp, audio_storage_consent,
            audio_file_name, audio_duration_seconds, audio_expires_at,
            patient_language_code, clinician_language_code,
            raw_transcript, patient_corrected_transcript, patient_confirmed, patient_confirmed_at,
            asr_provider_used, asr_mode, transcription_failed, unclear_spans_json,
            translated_transcript, translation_provider_used, translation_confidence, uncertainty_notes,
            structured_summary_json, follow_up_questions_json,
            clinician_reviewed, clinician_name, clinician_notes, reviewed_at,
            clinician_instructions_raw, medications_verbatim, follow_up_date, clinic_contact,
            instructions_approved, instructions_approved_at,
            translated_care_summary, care_translation_confidence, safety_preservation_warnings_json,
            patient_acknowledgement, patient_acknowledged_at,
            teach_back_transcript, teach_back_audio_file, teach_back_recorded_at,
            audit_trail_json, status, created_at, updated_at,
            processing_mode, input_source, asr_model_id, asr_confidence, detected_language,
            quality_status, quality_warnings_json, translation_model_id, translation_failed
        ) VALUES (
            ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?,
            ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?,
            ?, ?, ?, ?, ?, ?, ?, ?, ?
        )
        """,
        (
            enc.id,
            enc.synthetic_id,
            enc.patient_name,
            enc.age,
            enc.gender,
            int(enc.is_synthetic_demo),
            int(enc.consent_given),
            enc.consent_timestamp,
            int(enc.audio_storage_consent),
            enc.audio_file_name,
            enc.audio_duration_seconds,
            enc.audio_expires_at,
            enc.patient_language_code,
            enc.clinician_language_code,
            enc.raw_transcript,
            enc.patient_corrected_transcript,
            int(enc.patient_confirmed),
            enc.patient_confirmed_at,
            enc.asr_provider_used,
            enc.asr_mode,
            int(enc.transcription_failed),
            json.dumps([u.model_dump() for u in enc.unclear_spans], ensure_ascii=False),
            enc.translated_transcript,
            enc.translation_provider_used,
            enc.translation_confidence,
            enc.uncertainty_notes,
            json.dumps(enc.structured_summary.model_dump(), ensure_ascii=False),
            json.dumps(enc.follow_up_questions, ensure_ascii=False),
            int(enc.clinician_reviewed),
            enc.clinician_name,
            enc.clinician_notes,
            enc.reviewed_at,
            enc.clinician_instructions_raw,
            enc.medications_verbatim,
            enc.follow_up_date,
            enc.clinic_contact,
            int(enc.instructions_approved),
            enc.instructions_approved_at,
            enc.translated_care_summary,
            enc.care_translation_confidence,
            json.dumps(enc.safety_preservation_warnings, ensure_ascii=False),
            enc.patient_acknowledgement,
            enc.patient_acknowledged_at,
            enc.teach_back_transcript,
            teach_back_audio_file,
            enc.teach_back_recorded_at,
            json.dumps([a.model_dump() for a in enc.audit_trail], ensure_ascii=False),
            enc.status,
            enc.created_at,
            enc.updated_at,
            enc.processing_mode,
            enc.input_source,
            enc.asr_model_id,
            enc.asr_confidence,
            enc.detected_language,
            enc.quality_status,
            json.dumps(enc.quality_warnings, ensure_ascii=False),
            enc.translation_model_id,
            int(enc.translation_failed),
        ),
    )

    if own_conn:
        own_conn.commit()
        own_conn.close()


def list_encounters() -> List[Encounter]:
    conn = get_connection()
    rows = conn.execute("SELECT * FROM encounters ORDER BY created_at DESC").fetchall()
    conn.close()
    return [_row_to_encounter(r) for r in rows]


def get_encounter(encounter_id: str) -> Optional[Encounter]:
    conn = get_connection()
    row = conn.execute("SELECT * FROM encounters WHERE id = ?", (encounter_id,)).fetchone()
    conn.close()
    return _row_to_encounter(row) if row else None


def delete_encounter_record(encounter_id: str) -> bool:
    enc = get_encounter(encounter_id)
    if not enc:
        return False
    if enc.audio_file_name:
        audio_path = AUDIO_DIR / enc.audio_file_name
        if audio_path.exists():
            audio_path.unlink()
    conn = get_connection()
    conn.execute("DELETE FROM encounters WHERE id = ?", (encounter_id,))
    conn.commit()
    conn.close()
    return True


def get_clinic_settings() -> ClinicSettings:
    conn = get_connection()
    row = conn.execute("SELECT * FROM clinic_settings WHERE id = 1").fetchone()
    conn.close()
    if not row:
        return ClinicSettings(updated_at=now_iso())
    return ClinicSettings(
        clinic_name=row["clinic_name"],
        region_id=row["region_id"],
        default_clinician_language=row["default_clinician_language"],
        audio_retention_hours=row["audio_retention_hours"],
        auto_delete_expired_audio=bool(row["auto_delete_expired_audio"]),
        updated_at=row["updated_at"],
    )


def update_clinic_settings(settings: ClinicSettings) -> ClinicSettings:
    updated = settings.model_copy(update={"updated_at": now_iso()})
    conn = get_connection()
    conn.execute(
        """
        UPDATE clinic_settings
        SET clinic_name = ?, region_id = ?, default_clinician_language = ?,
            audio_retention_hours = ?, auto_delete_expired_audio = ?, updated_at = ?
        WHERE id = 1
        """,
        (
            updated.clinic_name,
            updated.region_id,
            updated.default_clinician_language,
            updated.audio_retention_hours,
            int(updated.auto_delete_expired_audio),
            updated.updated_at,
        ),
    )
    conn.commit()
    conn.close()
    return updated


def purge_expired_audio() -> int:
    """DPDP privacy-by-design cleanup: removes expired audio files automatically."""
    settings = get_clinic_settings()
    if not settings.auto_delete_expired_audio:
        return 0
    now = now_iso()
    conn = get_connection()
    rows = conn.execute(
        "SELECT id, audio_file_name FROM encounters WHERE audio_file_name IS NOT NULL AND audio_expires_at IS NOT NULL AND audio_expires_at <= ?",
        (now,),
    ).fetchall()
    deleted_count = 0
    for row in rows:
        path = AUDIO_DIR / row["audio_file_name"]
        if path.exists():
            path.unlink()
        conn.execute(
            "UPDATE encounters SET audio_file_name = NULL, audio_expires_at = NULL WHERE id = ?",
            (row["id"],),
        )
        deleted_count += 1
    conn.commit()
    conn.close()
    return deleted_count
