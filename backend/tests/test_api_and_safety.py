import json
import os
import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

# Configure isolated temporary SQLite DB for tests before importing app
TMP_DIR = tempfile.mkdtemp(prefix="medlingo_test_")
os.environ["MEDLINGO_DATA_DIR"] = TMP_DIR
os.environ["MEDLINGO_DB_PATH"] = str(Path(TMP_DIR) / "test_medlingo.db")

from app.main import app  # noqa: E402
from app.database import init_db  # noqa: E402
from app.providers.safety import validate_non_diagnostic_ai_output  # noqa: E402


@pytest.fixture(autouse=True)
def setup_clean_db():
    db_file = Path(os.environ["MEDLINGO_DB_PATH"])
    if db_file.exists():
        db_file.unlink()
    init_db(seed_demo=True)
    yield


client = TestClient(app)


def test_health_and_capabilities_zero_key():
    res = client.get("/api/health")
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "ok"
    assert "does not diagnose conditions" in data["disclaimer"]

    cap_res = client.get("/api/capabilities")
    assert cap_res.status_code == 200
    cap_data = cap_res.json()
    langs = cap_data["languages"]
    india_langs = [l for l in langs if l["category"] in ("priority_india", "scheduled_india")]
    intl_langs = [l for l in langs if l["category"] == "international"]

    # Must cover all 22 Scheduled Indian Languages + English + international
    assert len(india_langs) == 23  # 22 Scheduled Indian languages + English
    assert len(intl_langs) >= 8

    assamese = next(l for l in langs if l["code"] == "as")
    assert assamese["native_name"] == "অসমীয়া"
    assert assamese["tested"] is True


def test_consent_required_for_creating_encounter():
    payload = {
        "patient_name": "Test Patient (Synthetic)",
        "age": 40,
        "gender": "Female",
        "consent_given": False,
        "audio_storage_consent": False,
        "patient_language_code": "as",
        "clinician_language_code": "en",
        "raw_transcript": "মোৰ জ্বৰ হৈ আছে।",
        "patient_corrected_transcript": "মোৰ জ্বৰ হৈ আছে।",
        "patient_confirmed": True,
    }
    res = client.post("/api/encounters", data={"payload_json": json.dumps(payload)})
    assert res.status_code == 400
    assert "consent" in res.json()["detail"].lower()


def test_assamese_to_english_end_to_end_workflows():
    # Step 1 (Workflow A): Transcribe Assamese demo scenario
    t_res = client.post(
        "/api/intake/transcribe",
        data={
            "patient_language_code": "as",
            "clinician_language_code": "en",
            "demo_scenario_id": "assamese_fever",
        },
    )
    assert t_res.status_code == 200
    t_data = t_res.json()
    assert "জ্বৰ" in t_data["raw_transcript"]
    assert "fever" in t_data["translated_transcript"].lower()
    assert t_data["structured_summary"]["allergies"]["source"] == "unknown"
    assert len(t_data["follow_up_questions"]) >= 1

    # Step 2: Save encounter with real audio upload + consent
    payload = {
        "patient_name": "Juri Das (Synthetic)",
        "age": 31,
        "gender": "Female",
        "is_synthetic_demo": True,
        "consent_given": True,
        "audio_storage_consent": True,
        "patient_language_code": "as",
        "clinician_language_code": "en",
        "raw_transcript": t_data["raw_transcript"],
        "patient_corrected_transcript": t_data["raw_transcript"],
        "patient_confirmed": True,
        "asr_provider_used": t_data["asr_provider_used"],
        "asr_mode": t_data["asr_mode"],
        "audio_duration_seconds": 18,
    }
    c_res = client.post(
        "/api/encounters",
        data={"payload_json": json.dumps(payload)},
        files={"audio_file": ("intake.webm", b"FAKE_WEBM_BYTES_FOR_TEST", "audio/webm")},
    )
    assert c_res.status_code == 201
    enc = c_res.json()
    enc_id = enc["id"]
    assert enc["audio_url"] == f"/api/encounters/{enc_id}/audio"

    # Audio playback endpoint works
    aud_res = client.get(f"/api/encounters/{enc_id}/audio")
    assert aud_res.status_code == 200
    assert aud_res.content == b"FAKE_WEBM_BYTES_FOR_TEST"

    # Step 3 (Workflow B): Clinician switches language to Hindi and reviews
    b_res = client.put(
        f"/api/encounters/{enc_id}/bridge",
        json={
            "clinician_language_code": "hi",
            "clinician_notes": "Checked fever onset verbally.",
            "mark_reviewed": True,
        },
    )
    assert b_res.status_code == 200
    assert b_res.json()["clinician_reviewed"] is True
    assert b_res.json()["status"] == "clinician_reviewed"

    # Step 4 (Workflow C): Cannot acknowledge before clinician approval
    early_ack = client.post(
        f"/api/encounters/{enc_id}/acknowledge",
        json={"status": "understood"},
    )
    assert early_ack.status_code == 400

    # Clinician enters and approves instructions with preserved numeric values
    inst_res = client.put(
        f"/api/encounters/{enc_id}/instructions",
        json={
            "clinician_instructions_raw": "Drink plenty of clean water, rest well, and return if fever lasts more than 2 days.",
            "medications_verbatim": "Tab. Paracetamol 500 mg",
            "follow_up_date": "2026-12-02",
            "clinic_contact": "CHC Guwahati",
            "approve_for_patient": True,
        },
    )
    assert inst_res.status_code == 200
    inst_data = inst_res.json()
    assert inst_data["instructions_approved"] is True
    assert "500 mg" in inst_data["translated_care_summary"]
    assert "2026-12-02" in inst_data["translated_care_summary"]
    assert "চিকিৎসকৰ পৰামৰ্শ" in inst_data["translated_care_summary"]

    # Patient acknowledges & records teach-back
    ack_res = client.post(
        f"/api/encounters/{enc_id}/acknowledge",
        json={"status": "understood"},
    )
    assert ack_res.status_code == 200
    assert ack_res.json()["status"] == "completed"

    tb_res = client.post(
        f"/api/encounters/{enc_id}/teach-back",
        json={"teach_back_transcript": "মই পানী খাম আৰু ২ দিন জ্বৰ থাকিলে আহিম।"},
    )
    assert tb_res.status_code == 200
    assert "পানী খাম" in tb_res.json()["teach_back_transcript"]

    # DPDP audio deletion
    del_audio_res = client.delete(f"/api/encounters/{enc_id}/audio")
    assert del_audio_res.status_code == 200
    assert del_audio_res.json()["audio_url"] is None


def test_honest_error_when_invalid_audio_uploaded_in_live_mode():
    res = client.post(
        "/api/intake/transcribe",
        data={"patient_language_code": "brx", "clinician_language_code": "en", "processing_mode": "live"},
        files={"audio_file": ("bodo.webm", b"RAW_AUDIO_BYTES" * 10, "audio/webm")},
    )
    assert res.status_code == 200
    data = res.json()
    assert data["transcription_failed"] is True
    assert data["asr_mode"] == "error"
    assert "audio validation failed" in data["honest_status_notice"].lower()


def test_operational_metrics_and_safety_filter():
    m_res = client.get("/api/reports/metrics")
    assert m_res.status_code == 200
    m = m_res.json()
    assert m["total_intakes"] >= 3
    assert m["synthetic_demo_count"] >= 3
    assert any("Assamese → English" in lp["pair"] for lp in m["language_pairs"])

    flags = validate_non_diagnostic_ai_output("You have diabetes and should take 500 mg daily.")
    assert len(flags) >= 2


def test_runtime_status_honesty_and_fallback_distinction(monkeypatch):
    from app import main as app_main
    from app.providers import translation as tr

    fake_rt = {
        "nllb_200_available": False,
        "nllb_model_cached": False,
        "nllb_repo": "facebook/nllb-200-distilled-600M",
        "indic_trans2": False,
        "openai_api_key": False,
    }
    # Simulate base container without NLLB-200 cached
    monkeypatch.setattr(tr, "detect_translation_runtime", lambda: fake_rt)
    monkeypatch.setattr(app_main, "detect_translation_runtime", lambda: fake_rt)

    health_res = client.get("/api/health")
    assert health_res.status_code == 200
    rt = health_res.json()["runtime"]
    assert rt["nllb_200_available"] is False
    assert rt["nllb_model_cached"] is False
    assert "not installed in base image" in rt["honest_capability_summary"].lower()

    # Demo mode with arbitrary non-demo phrase must report translation_failed=True, never ML success
    demo_fb = client.post(
        "/api/intake/translate",
        json={
            "text": "Mujhe kal se tez bukhar aur kamzori lag rahi hai.",
            "patient_language_code": "hinglish",
            "clinician_language_code": "en",
            "processing_mode": "demo",
            "consent_given": True,
            "input_source": "wispr_flow_text_field",
        },
    )
    assert demo_fb.status_code == 200
    d_body = demo_fb.json()
    assert d_body["translation_failed"] is True
    assert d_body["translation_provider_used"] == "demo_fallback_no_model"

    # Live mode without NLLB-200 must report translation_unavailable and translation_failed=True
    live_fb = client.post(
        "/api/intake/translate",
        json={
            "text": "Mujhe kal se tez bukhar aur kamzori lag rahi hai.",
            "patient_language_code": "hinglish",
            "clinician_language_code": "en",
            "processing_mode": "live",
            "consent_given": True,
            "input_source": "wispr_flow_text_field",
        },
    )
    assert live_fb.status_code == 200
    l_body = live_fb.json()
    assert l_body["translation_failed"] is True
    assert l_body["translation_provider_used"] == "translation_unavailable"

    # Switching clinician language in Language Bridge must update translation_failed
    create_res = client.post(
        "/api/encounters",
        data={
            "payload_json": json.dumps(
                {
                    "patient_name": "Fallback Test Patient (Synthetic)",
                    "age": 35,
                    "gender": "Female",
                    "consent_given": True,
                    "audio_storage_consent": False,
                    "patient_language_code": "hi",
                    "clinician_language_code": "hi",
                    "raw_transcript": "मुझे बुखार है।",
                    "patient_corrected_transcript": "मुझे बुखार है।",
                    "patient_confirmed": True,
                    "processing_mode": "live",
                    "input_source": "wispr_flow_text_field",
                }
            )
        },
    )
    assert create_res.status_code == 201
    enc_id = create_res.json()["id"]
    assert create_res.json()["translation_failed"] is False

    switch_res = client.put(
        f"/api/encounters/{enc_id}/bridge",
        json={"clinician_language_code": "en", "mark_reviewed": False},
    )
    assert switch_res.status_code == 200
    assert switch_res.json()["translation_failed"] is True
    assert switch_res.json()["translation_provider_used"] == "translation_unavailable"


def test_temperature_safety_entity_preservation_and_upload_sanitization():
    from app.providers.translation import _enforce_temperature_and_entity_preservation

    # 1. Silent °F -> सेल्सियस / Celsius flip prevented in Hindi/Assamese/Bengali
    fixed_hi, notes_hi = _enforce_temperature_and_entity_preservation(
        "Return if fever rises above 101°F.",
        "अगर बुखार 101 डिग्री सेल्सियस से ऊपर जाए तो वापस आएं।",
        preserve_dates_and_doses=False,
    )
    assert "101°F" in fixed_hi
    assert "सेल्सियस" not in fixed_hi
    assert any("°F" in n for n in notes_hi)

    fixed_as, _ = _enforce_temperature_and_entity_preservation(
        "Return if fever rises above 101°F.",
        "জ্বৰ ১০১ ডিগ্ৰী ফাৰ্ষ্টগ্ৰিটৰ ওপৰলৈ উঠিলে আহক।",
        preserve_dates_and_doses=False,
    )
    assert "101°F" in fixed_as
    assert "ফাৰ্ষ্টগ্ৰিটৰ" not in fixed_as

    # 2. Dropped Bengali temperature (101.5°F) and dropped Hinglish date (28 Nov) restored verbatim
    fixed_bn, notes_bn = _enforce_temperature_and_entity_preservation(
        "আমার ১০১.৫°F জ্বর আছে কিন্তু কাশি নেই।",
        "I have a fever but no cough.",
        preserve_dates_and_doses=True,
    )
    assert "101.5°F" in fixed_bn
    assert any("101.5°F" in n for n in notes_bn)

    fixed_date, _ = _enforce_temperature_and_entity_preservation(
        "28 Nov ko Paracetamol 650 mg nahi li.",
        "I did not take Paracetamol 650 mg.",
        preserve_dates_and_doses=True,
    )
    assert "28 Nov" in fixed_date

    # 3. Malformed payload returns structured HTTP 422 & audio path traversal is sanitized
    bad_res = client.post("/api/encounters", data={"payload_json": "{not-valid-json"})
    assert bad_res.status_code == 422

    trav_res = client.post(
        "/api/encounters",
        data={
            "payload_json": json.dumps(
                {
                    "patient_name": "Path Safety Test (Synthetic)",
                    "age": 30,
                    "gender": "Male",
                    "consent_given": True,
                    "audio_storage_consent": True,
                    "patient_language_code": "en",
                    "clinician_language_code": "en",
                    "raw_transcript": "Test note.",
                    "patient_corrected_transcript": "Test note.",
                    "patient_confirmed": True,
                }
            )
        },
        files={"audio_file": ("../../etc/passwd.webm", b"RIFF0000WAVEfmt ", "audio/wav")},
    )
    assert trav_res.status_code == 201
    saved_file = trav_res.json()["audio_file_name"]
    assert saved_file is not None
    assert "/" not in saved_file and ".." not in saved_file
    assert saved_file.endswith(".webm")
