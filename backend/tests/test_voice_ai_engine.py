import json
import os
import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

TMP_DIR = tempfile.mkdtemp(prefix="medlingo_voice_test_")
os.environ["MEDLINGO_DATA_DIR"] = TMP_DIR
os.environ["MEDLINGO_DB_PATH"] = str(Path(TMP_DIR) / "test_voice.db")

from app.main import app  # noqa: E402
from app.database import init_db  # noqa: E402
from app.providers.asr import assess_transcript_quality, detect_asr_runtime, MAX_AUDIO_BYTES  # noqa: E402
from app.providers.extractor import extract_explicit_intake_info  # noqa: E402
from app.providers.translation import detect_translation_runtime, translate_care_instructions, translate_clinical_text  # noqa: E402

FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures"
client = TestClient(app)


@pytest.fixture(autouse=True)
def clean_db():
    db_file = Path(os.environ["MEDLINGO_DB_PATH"])
    if db_file.exists():
        db_file.unlink()
    init_db(seed_demo=True)
    yield


def test_empty_recording_rejected_in_live_mode():
    res = client.post(
        "/api/intake/transcribe",
        data={
            "patient_language_code": "en",
            "clinician_language_code": "hi",
            "processing_mode": "live",
        },
        files={"audio_file": ("empty.webm", b"", "audio/webm")},
    )
    assert res.status_code == 200
    data = res.json()
    assert data["transcription_failed"] is True
    assert data["asr_mode"] == "error"
    assert "empty" in (data["asr_error"] or "").lower()
    assert data["asr_confidence"] is None


def test_invalid_audio_format_and_corrupted_bytes_rejected():
    res_ext = client.post(
        "/api/intake/transcribe",
        data={"patient_language_code": "as", "clinician_language_code": "en", "processing_mode": "live"},
        files={"audio_file": ("notes.txt", b"not real audio content at all" * 5, "text/plain")},
    )
    assert res_ext.status_code == 200
    d1 = res_ext.json()
    assert d1["transcription_failed"] is True
    assert d1["asr_mode"] == "error"

    res_corrupt = client.post(
        "/api/intake/transcribe",
        data={"patient_language_code": "as", "clinician_language_code": "en", "processing_mode": "live"},
        files={"audio_file": ("corrupt.wav", b"NOT_A_VALID_WAV_HEADER" * 20, "audio/wav")},
    )
    assert res_corrupt.status_code == 200
    d2 = res_corrupt.json()
    assert d2["transcription_failed"] is True
    assert d2["asr_mode"] == "error"


def test_oversized_audio_rejected():
    oversized = b"\x00" * (MAX_AUDIO_BYTES + 1024)
    res = client.post(
        "/api/intake/transcribe",
        data={"patient_language_code": "en", "clinician_language_code": "en", "processing_mode": "live"},
        files={"audio_file": ("huge.wav", oversized, "audio/wav")},
    )
    assert res.status_code == 200
    data = res.json()
    assert data["transcription_failed"] is True
    assert "exceeds maximum allowed size" in (data["asr_error"] or "")


def test_live_audio_upload_and_asr_english_and_hindi_and_bengali():
    rt = detect_asr_runtime()
    if not rt["whisper_model_cached"]:
        pytest.skip("Systran/faster-whisper-small weights not cached locally")

    # 1. Real English spoken audio -> optional local faster-whisper transcription (no fake % confidence)
    en_wav = FIXTURES_DIR / "english_intake.wav"
    assert en_wav.exists()
    res_en = client.post(
        "/api/intake/transcribe",
        data={
            "patient_language_code": "en",
            "clinician_language_code": "en",
            "processing_mode": "live",
            "skip_translation": "true",
        },
        files={"audio_file": ("english_intake.wav", en_wav.read_bytes(), "audio/wav")},
    )
    assert res_en.status_code == 200
    d_en = res_en.json()
    assert d_en["transcription_failed"] is False
    assert d_en["asr_mode"] == "live_model"
    assert d_en["asr_provider_used"] == "faster_whisper"
    assert "cough" in d_en["raw_transcript"].lower()
    assert d_en["asr_confidence"] is None
    assert d_en["quality_status"] == "ready_for_review"
    assert d_en["translation_provider_used"] == "pending_patient_review"
    assert d_en["audio_diagnostics"] is not None
    assert d_en["processing_time_ms"] is not None

    # 2. Real Hindi spoken audio -> faster-whisper transcription
    hi_wav = FIXTURES_DIR / "hindi_intake.wav"
    assert hi_wav.exists()
    res_hi = client.post(
        "/api/intake/transcribe",
        data={"patient_language_code": "hi", "clinician_language_code": "en", "processing_mode": "live"},
        files={"audio_file": ("hindi_intake.wav", hi_wav.read_bytes(), "audio/wav")},
    )
    assert res_hi.status_code == 200
    d_hi = res_hi.json()
    assert d_hi["transcription_failed"] is False
    assert d_hi["asr_mode"] == "live_model"
    assert len(d_hi["raw_transcript"].strip()) > 10

    # 3. Real Bengali spoken audio -> faster-whisper transcription
    bn_wav = FIXTURES_DIR / "bengali_intake.wav"
    assert bn_wav.exists()
    res_bn = client.post(
        "/api/intake/transcribe",
        data={"patient_language_code": "bn", "clinician_language_code": "en", "processing_mode": "live"},
        files={"audio_file": ("bengali_intake.wav", bn_wav.read_bytes(), "audio/wav")},
    )
    assert res_bn.status_code == 200
    d_bn = res_bn.json()
    assert d_bn["transcription_failed"] is False
    assert d_bn["asr_mode"] == "live_model"
    assert len(d_bn["raw_transcript"].strip()) > 5


def test_live_translation_nllb_assamese_bengali_hindi_and_failure_mode():
    # Verify unmapped/unsupported code reports honest translation_failed=True
    fail_res = translate_clinical_text("test sentence", source_lang="brx", target_lang="en", processing_mode="live")
    assert fail_res.translation_failed is True
    assert fail_res.translated_text == ""

    rt = detect_translation_runtime()
    if not rt["nllb_model_cached"]:
        pytest.skip("facebook/nllb-200-distilled-600M weights not cached locally")

    # Genuine Assamese -> English translation via NLLB-200 (never hardcoded demo)
    as_res = translate_clinical_text(
        "মোৰ যোৱা তিনিদিন ধৰি জ্বৰ আৰু গা বিষ হৈ আছে।",
        source_lang="as",
        target_lang="en",
        processing_mode="live",
    )
    assert as_res.translation_failed is False
    assert "nllb_200_local" in as_res.provider_used
    assert "fever" in as_res.translated_text.lower()

    # Genuine Bengali -> English translation via NLLB-200
    bn_res = translate_clinical_text(
        "গত পাঁচ দিন ধরে আমার পেটে ব্যথা হচ্ছে।",
        source_lang="bn",
        target_lang="en",
        processing_mode="live",
    )
    assert bn_res.translation_failed is False
    assert any(w in bn_res.translated_text.lower() for w in ("stomach", "abdomen", "belly", "pain"))

    # Genuine English -> Assamese translation via NLLB-200
    en_as_res = translate_clinical_text(
        "Drink plenty of clean water and rest well.",
        source_lang="en",
        target_lang="as",
        processing_mode="live",
    )
    assert en_as_res.translation_failed is False
    assert len(en_as_res.translated_text.strip()) > 5


def test_live_mode_persistence_with_audio_consent_and_confirmation():
    en_wav = FIXTURES_DIR / "english_intake.wav"
    payload = {
        "patient_name": "Live Audio Test (Synthetic)",
        "age": 44,
        "gender": "Female",
        "is_synthetic_demo": True,
        "processing_mode": "live",
        "consent_given": True,
        "audio_storage_consent": True,
        "patient_language_code": "en",
        "clinician_language_code": "hi",
        "raw_transcript": "I have had a dry cough and mild fever for four days.",
        "patient_corrected_transcript": "I have had a dry cough and mild fever for four days.",
        "patient_confirmed": True,
        "asr_provider_used": "faster_whisper",
        "asr_model_id": "Systran/faster-whisper-small",
        "asr_mode": "live_model",
        "asr_confidence": 0.91,
        "detected_language": "en",
        "transcription_failed": False,
        "audio_duration_seconds": 6,
    }
    res = client.post(
        "/api/encounters",
        data={"payload_json": json.dumps(payload)},
        files={"audio_file": ("english_intake.wav", en_wav.read_bytes(), "audio/wav")},
    )
    assert res.status_code == 201
    saved = res.json()
    assert saved["processing_mode"] == "live"
    assert saved["asr_model_id"] == "Systran/faster-whisper-small"
    assert saved["asr_confidence"] == pytest.approx(0.91)
    assert saved["audio_url"] is not None


def test_wispr_flow_hinglish_dictation_extraction_translation_and_after_visit():
    hinglish_text = (
        "Mujhe three days se fever aur body pain ho raha hai. "
        "Kal se cough bhi hai. Maine paracetamol li hai."
    )
    res = client.post(
        "/api/intake/translate",
        json={
            "text": hinglish_text,
            "patient_language_code": "hinglish",
            "clinician_language_code": "en",
            "processing_mode": "live",
            "input_source": "wispr_flow_text_field",
        },
    )
    assert res.status_code == 200
    data = res.json()
    assert data["input_source"] == "wispr_flow_text_field"
    assert data["raw_transcript"] == hinglish_text
    assert data["asr_confidence"] is None
    assert "Wispr Flow" in data["honest_status_notice"]
    assert "fever" in data["structured_summary"]["symptoms"]["value"].lower()
    assert "three days" in data["structured_summary"]["duration"]["value"].lower()
    assert "paracetamol" in data["structured_summary"]["previous_medication"]["value"].lower()
    assert data["structured_summary"]["allergies"]["source"] == "unknown"
    assert "Not Documented" in data["structured_summary"]["allergies"]["value"]
    assert len(data["follow_up_questions"]) >= 1

    rt = detect_translation_runtime()
    if rt["nllb_model_cached"]:
        assert data["translation_failed"] is False
        assert "fever" in data["translated_transcript"].lower()

    # Persist Wispr Flow encounter without any audio upload
    enc_payload = {
        "patient_name": "Rohan Verma (Synthetic)",
        "age": 29,
        "gender": "Male",
        "is_synthetic_demo": True,
        "processing_mode": "live",
        "input_source": "wispr_flow_text_field",
        "consent_given": True,
        "audio_storage_consent": False,
        "patient_language_code": "hinglish",
        "clinician_language_code": "en",
        "raw_transcript": hinglish_text,
        "patient_corrected_transcript": hinglish_text,
        "patient_confirmed": True,
        "asr_provider_used": "wispr_flow_text_field",
        "asr_mode": "manual_input",
        "asr_confidence": None,
        "quality_status": "ready_for_review",
        "audio_duration_seconds": 0,
    }
    c_res = client.post("/api/encounters", data={"payload_json": json.dumps(enc_payload)})
    assert c_res.status_code == 201
    enc = c_res.json()
    assert enc["input_source"] == "wispr_flow_text_field"
    assert enc["audio_url"] is None
    assert enc["patient_corrected_transcript"] == hinglish_text

    # Clinician dictates After-Visit instructions and generates patient visit card
    inst_res = client.put(
        f"/api/encounters/{enc['id']}/instructions",
        json={
            "clinician_instructions_raw": "Drink 3 litres of water daily and rest for 2 days.",
            "medications_verbatim": "Paracetamol 500 mg SOS",
            "follow_up_date": "2026-12-01",
            "clinic_contact": "Helpdesk 104",
            "approve_for_patient": True,
        },
    )
    assert inst_res.status_code == 200
    card = inst_res.json()
    assert card["instructions_approved"] is True
    assert "500 mg" in card["translated_care_summary"]
    assert "2026-12-01" in card["translated_care_summary"]


def test_quality_checks_flag_repetition_and_low_volume():
    q_loop, w_loop = assess_transcript_quality("কুরররররররররররররররর", "bn", "bn", {"duration_sec": 4.8, "mean_volume_db": -18.0})
    assert q_loop == "unable_to_transcribe_reliably"
    assert any("repeated character" in w.lower() for w in w_loop)

    q_quiet, w_quiet = assess_transcript_quality("hello", "en", "en", {"duration_sec": 5.0, "mean_volume_db": -42.0})
    assert q_quiet in ("needs_correction", "unable_to_transcribe_reliably")
    assert any("volume" in w.lower() or "short" in w.lower() for w in w_quiet)


def test_code_switching_negation_preservation_and_unit_warning():
    hinglish_neg = "Mujhe fever hai 3 days se aur body pain hai, par cough nahi hai. Maine koi dawa nahi li hai aur allergy nahi hai."
    ext, _ = extract_explicit_intake_info(hinglish_neg, "")
    assert "fever" in ext.symptoms.value.lower()
    assert "body ache" in ext.symptoms.value.lower()
    assert "cough" not in ext.symptoms.value.lower()
    assert "no" in ext.previous_medication.value.lower() or "not taking" in ext.previous_medication.value.lower()
    assert "none reported" in ext.allergies.value.lower()

    hi_neg_med = "मुझे 4 days से fever और headache है। मैंने Azithromycin 500 mg नहीं ली है, सिर्फ पानी पिया है।"
    ext_hi, _ = extract_explicit_intake_info(hi_neg_med, "")
    assert "not taking" in ext_hi.previous_medication.value.lower()

    rt = detect_translation_runtime()
    if rt["nllb_model_cached"]:
        tr = translate_clinical_text(hinglish_neg, "hinglish", "en", "live")
        assert tr.translation_failed is False
        assert "no allerg" in tr.translated_text.lower() or "not" in tr.translated_text.lower()

        _, _, care_warn = translate_care_instructions(
            "Do not take aspirin. Take plenty of warm fluids for 5 days and return if fever rises above 102°F.",
            "Tab. Paracetamol 500 mg SOS",
            "2026-12-03",
            "OPD Desk",
            "bn",
            source_lang="en",
        )
        assert any("°f" in w.lower() for w in care_warn)

