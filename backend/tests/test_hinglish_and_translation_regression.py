import os
import tempfile
from pathlib import Path

import pytest

TMP_DIR = tempfile.mkdtemp(prefix="medlingo_reg_test_")
os.environ.setdefault("MEDLINGO_DATA_DIR", TMP_DIR)
os.environ.setdefault("MEDLINGO_DB_PATH", str(Path(TMP_DIR) / "reg.db"))

from app.providers.extractor import extract_explicit_intake_info  # noqa: E402
from app.providers.hinglish import detect_hinglish_ambiguities, normalize_hinglish_to_hindi  # noqa: E402
from app.providers.translation import detect_translation_runtime, translate_clinical_text  # noqa: E402


# 26 realistic conversational Hinglish clinical regression cases
HINGLISH_REGRESSION_CASES = [
    # 1. Ambiguous "sar bhi lag rahi hai" + patient name + thoda sa bukhar + do dino se
    (
        "Mera naam Anshunav hai. Mujhe thoda sa bukhar hai, sar bhi lag rahi hai do dino se.",
        ["fever"],
        ["headache"],  # must NOT invent headache from ambiguous "sar bhi lag rahi hai"
        "दो दिनों से",
        ["Anshunav"],
    ),
    # 2. Explicit sar dard ho raha hai + kal subah se
    (
        "Mujhe sar dard ho raha hai kal subah se.",
        ["headache"],
        [],
        "सिरदर्द हो रहा है",
        ["headache", "yesterday"],
    ),
    # 3. Pet mein dard + severity bahut zyada + kal raat se
    (
        "Pet mein dard ho raha hai bahut zyada kal raat se.",
        ["stomach pain"],
        [],
        "पेट में दर्द हो रहा है",
        ["stomach"],
    ),
    # 4. Chakkar aa rahe hain + kamzori
    (
        "Mujhe chakkar aa rahe hain aur kamzori lag rahi hai.",
        ["dizziness", "weakness"],
        [],
        "चक्कर आ रहे हैं",
        ["dizz", "weak"],
    ),
    # 5. Saans lene mein dikkat + do din se
    (
        "Saans lene mein dikkat ho rahi hai do din se.",
        ["breathing difficulty"],
        [],
        "सांस लेने में दिक्कत",
        ["breath"],
    ),
    # 6. Mixed English + Hindi body pain + three days
    (
        "Mujhe three days se fever hai aur body pain bhi hai.",
        ["fever", "body ache"],
        [],
        "3 दिन से बुखार",
        ["fever"],
    ),
    # 7. Kal se sukhi khansi + explicitly denied fever
    (
        "Kal se sukhi khansi ho rahi hai, par bukhar nahi hai.",
        ["cough"],
        ["fever"],
        "बुखार नहीं है",
        ["cough", "no fever"],
    ),
    # 8. Denied medication + denied allergy
    (
        "Maine koi dawa nahi li hai aur mujhe koi allergy nahi hai.",
        [],
        ["fever"],
        "कोई दवा नहीं ली है",
        ["allerg", "med"],
    ),
    # 9. Paracetamol 500 mg + pain did not reduce
    (
        "Maine Paracetamol 500 mg li hai, par dard kam nahi hua.",
        ["pain"],
        [],
        "Paracetamol 500 mg",
        ["500 mg"],
    ),
    # 10. Age + ISO date 2026-11-26
    (
        "Meri umar 32 saal hai aur 2026-11-26 se bukhar hai.",
        ["fever"],
        [],
        "2026-11-26",
        ["32", "2026-11-26"],
    ),
    # 11. Explicit uncertainty (shayad, pakka nahi pata)
    (
        "Shayad thoda bukhar hai, pakka nahi pata.",
        ["fever"],
        [],
        "शायद",
        ["maybe"],
    ),
    # 12. Uncertain allergy recall
    (
        "Allergy yaad nahi hai, shayad pehle skin rash hua tha.",
        [],
        [],
        "याद नहीं है",
        ["remember"],
    ),
    # 13. Sore throat + cold + teen din se
    (
        "Gale mein kharash hai aur sardi lag rahi hai teen din se.",
        ["sore throat", "cold"],
        [],
        "गले में खराश",
        ["throat", "three days"],
    ),
    # 14. Denied chest pain + fatigue & weakness
    (
        "Seene mein dard nahi hai, bas thakan aur kamzori hai.",
        ["weakness"],
        ["chest"],
        "सीने में दर्द नहीं है",
        ["no chest pain"],
    ),
    # 15. Vomiting + nausea since morning
    (
        "Ulti aa rahi hai aur ji machla raha hai subah se.",
        ["vomiting / nausea"],
        [],
        "उल्टी आ रही है",
        ["morning"],
    ),
    # 16. Sleep & appetite disturbance
    (
        "Raat mein neend nahi aa rahi aur bhookh nahi lag rahi.",
        [],
        [],
        "नींद नहीं आ रही",
        ["sleep"],
    ),
    # 17. Crocin 650 mg + 102°F fever
    (
        "Crocin 650 mg khayi hai lekin 102°F bukhar abhi bhi hai.",
        ["fever"],
        [],
        "Crocin 650 mg",
        ["Crocin", "650 mg", "102°F"],
    ),
    # 18. Do hafte se + halka dard + koi tablet nahi li
    (
        "Do hafte se halka dard hai, koi tablet nahi li.",
        ["pain"],
        [],
        "दो हफ्ते से",
        ["two weeks"],
    ),
    # 19. Panch dino se + bahut tez severity
    (
        "Panch dino se bukhar hai aur badan dard bahut tez hai.",
        ["fever", "body ache"],
        [],
        "बहुत तेज़",
        ["five days"],
    ),
    # 20. Preserved female name Meera + mild cough + no allergy
    (
        "Mera naam Meera hai. Mujhe mild cough hai, allergy nahi hai.",
        ["cough"],
        [],
        "मेरा नाम Meera है",
        ["Meera", "cough"],
    ),
    # 21. Dolo 650 mg + kal
    (
        "Dolo 650 mg li thi kal, aaj fever kam lag raha hai.",
        ["fever"],
        [],
        "Dolo 650 mg",
        ["Dolo", "650 mg"],
    ),
    # 22. Char din se sir mein dard
    (
        "Char din se sir mein dard aur aankhon mein dard hai.",
        ["headache"],
        [],
        "चार दिन से",
        ["four days"],
    ),
    # 23. Parso se pet dard + dawa nahi li
    (
        "Parso se pet dard hai, bas paani piya hai, dawa nahi li.",
        ["stomach pain"],
        [],
        "दो दिन पहले से",
        ["stomach"],
    ),
    # 24. Intermittent chakkar
    (
        "Kabhi kabhi chakkar aana lagta hai jab khada hota hoon.",
        ["dizziness"],
        [],
        "चक्कर आने लगते हैं",
        ["dizz"],
    ),
    # 25. Explicitly denied Azithromycin 500 mg + taken ORS
    (
        "Azithromycin 500 mg nahi li hai, sirf ORS liya hai.",
        [],
        [],
        "Azithromycin 500 mg नहीं ली है",
        ["Azithromycin 500 mg", "ORS"],
    ),
    # 26. Mixed Devanagari + Romanized Hinglish + diabetes
    (
        "Lagatar खांसी और बुखार 5 days se, diabetes bhi hai.",
        ["fever", "cough"],
        [],
        "लगातार खांसी",
        ["diabetes"],
    ),
]


def test_hinglish_normalization_and_extraction_26_cases():
    assert len(HINGLISH_REGRESSION_CASES) >= 25
    rt = detect_translation_runtime()

    for sentence, expected_syms, forbidden_syms, expected_hi_sub, expected_en_sub in HINGLISH_REGRESSION_CASES:
        norm = normalize_hinglish_to_hindi(sentence)
        assert expected_hi_sub in norm, f"Normalization missing '{expected_hi_sub}' for: {sentence} -> {norm}"

        translated = ""
        if rt["nllb_model_cached"]:
            res = translate_clinical_text(sentence, "hinglish", "en", "live")
            assert res.translation_failed is False, f"Translation failed for: {sentence}"
            translated = res.translated_text
            for tok in expected_en_sub:
                assert tok.lower() in translated.lower(), (
                    f"Missing '{tok}' in translation of '{sentence}' -> '{translated}'"
                )

        ext, _ = extract_explicit_intake_info(sentence, translated)
        sym_lower = ext.symptoms.value.lower()
        for sym in expected_syms:
            assert sym in sym_lower, f"Expected symptom '{sym}' in '{ext.symptoms.value}' for '{sentence}'"
        for bad in forbidden_syms:
            assert bad not in sym_lower, f"Invented/denied symptom '{bad}' in '{ext.symptoms.value}' for '{sentence}'"


def test_ambiguous_sar_never_invents_headache_and_marks_confirmation():
    text = "Mera naam Anshunav hai. Mujhe thoda sa bukhar hai, sar bhi lag rahi hai do dino se."
    spans = detect_hinglish_ambiguities(text)
    assert any(s.phrase == "sar bhi lag rahi hai do dino se" for s in spans)

    rt = detect_translation_runtime()
    if rt["nllb_model_cached"]:
        tr = translate_clinical_text(text, "hinglish", "en", "live")
        assert tr.translation_failed is False
        # Free-text translation must NOT present guessed symptoms (headache/dizziness/cold) as confirmed
        lower_en = tr.translated_text.lower()
        assert "headache" not in lower_en
        assert "dizziness" not in lower_en
        assert "cold" not in lower_en
        assert "something involving my head for two days" in lower_en
        assert "sar bhi lag rahi hai do dino se" in tr.translated_text
        assert "Anshunav" in tr.translated_text
        assert any(u.phrase == "sar bhi lag rahi hai do dino se" for u in tr.unclear_spans)
        ext, followups = extract_explicit_intake_info(text, tr.translated_text)
    else:
        ext, followups = extract_explicit_intake_info(text, "")

    assert "fever" in ext.symptoms.value.lower()
    assert "headache" not in ext.symptoms.value.lower()
    assert "cold" not in ext.symptoms.value.lower()
    assert ext.duration.value == "2 days"
    assert ext.onset.value == "Started 2 days ago (per patient)"
    assert ext.severity.value == "Mild"
    assert any("sar" in m.lower() and "confirmation" in m.lower() for m in ext.missing_or_unclear)
    assert any("sar" in q.lower() for q in followups)

    # Specifically verify Azithromycin negation vs ORS intake
    ext_med, _ = extract_explicit_intake_info("Azithromycin 500 mg nahi li hai, sirf ORS liya hai.", "")
    assert "ors" in ext_med.previous_medication.value.lower()
    assert "did not take azithromycin" in ext_med.previous_medication.value.lower()


def test_safety_variants_headache_heaviness_cold_denied_and_uncertain_meds():
    rt = detect_translation_runtime()

    # 1. Explicit headache
    headache_txt = "Mujhe kal se sar dard ho raha hai."
    ext_h, _ = extract_explicit_intake_info(headache_txt, "")
    assert "headache" in ext_h.symptoms.value.lower()

    # 2. Head heaviness (distinct from headache)
    heavy_txt = "Do din se sar bhari lag raha hai."
    assert detect_hinglish_ambiguities(heavy_txt) == []
    ext_hv, _ = extract_explicit_intake_info(heavy_txt, "")
    assert "head heaviness" in ext_hv.symptoms.value.lower()
    assert "headache" not in ext_hv.symptoms.value.lower()

    # 3. Cold / sardi
    cold_txt = "Teen din se sardi lag rahi hai aur zukam hai."
    assert detect_hinglish_ambiguities(cold_txt) == []
    ext_c, _ = extract_explicit_intake_info(cold_txt, "")
    assert "cold" in ext_c.symptoms.value.lower()

    # 4. Explicitly denied symptoms
    denied_txt = "Mujhe bukhar nahi hai aur seene mein dard nahi hai, sirf sukhi khansi hai."
    ext_d, _ = extract_explicit_intake_info(denied_txt, "")
    assert "cough" in ext_d.symptoms.value.lower()
    assert "fever" not in ext_d.symptoms.value.lower()
    assert "explicitly denied: fever" in ext_d.main_concern.value.lower()

    # 5. Uncertain medication statement
    uncert_med_txt = "Shayad paracetamol 500 mg li thi, pakka yaad nahi hai."
    ext_um, _ = extract_explicit_intake_info(uncert_med_txt, "")
    assert ext_um.previous_medication.source == "unknown"
    assert "uncertain" in ext_um.previous_medication.value.lower()
    assert "confirmation" in ext_um.previous_medication.value.lower()

    # 6. Mixed Hindi-English medical statement with dosages, temperature, date & negation
    mixed_txt = "Mera naam Meera hai. 2026-11-26 se 102°F bukhar aur headache hai. Paracetamol 500 mg li hai, allergy nahi hai."
    if rt["nllb_model_cached"]:
        tr_heavy = translate_clinical_text(heavy_txt, "hinglish", "en", "live")
        assert "headache" not in tr_heavy.translated_text.lower()
        tr_cold = translate_clinical_text(cold_txt, "hinglish", "en", "live")
        assert "cold" in tr_cold.translated_text.lower()
        tr_mixed = translate_clinical_text(mixed_txt, "hinglish", "en", "live")
        assert "Meera" in tr_mixed.translated_text
        assert "2026-11-26" in tr_mixed.translated_text
        assert "102°F" in tr_mixed.translated_text
        assert "paracetamol" in tr_mixed.translated_text.lower()
        assert "500 mg" in tr_mixed.translated_text.lower()
        assert "no allerg" in tr_mixed.translated_text.lower() or "not" in tr_mixed.translated_text.lower()


def test_assamese_bengali_hindi_translations_do_not_regress():
    rt = detect_translation_runtime()
    if not rt["nllb_model_cached"]:
        pytest.skip("NLLB-200 weights not cached locally")

    # Assamese (specifically test 'গা বিষ' -> 'body ache', never 'nausea')
    as_res = translate_clinical_text(
        "মোৰ যোৱা তিনিদিন ধৰি জ্বৰ আৰু গা বিষ হৈ আছে। মই পেৰাচিটামল খাইছিলোঁ।",
        "as",
        "en",
        "live",
    )
    assert as_res.translation_failed is False
    assert "fever" in as_res.translated_text.lower()
    assert "body ache" in as_res.translated_text.lower()
    assert "nausea" not in as_res.translated_text.lower()
    ext_as, _ = extract_explicit_intake_info(
        "মোৰ যোৱা তিনিদিন ধৰি জ্বৰ আৰু গা বিষ হৈ আছে।",
        as_res.translated_text,
    )
    assert "body ache" in ext_as.symptoms.value.lower()
    assert "nausea" not in ext_as.symptoms.value.lower()

    # Bengali
    bn_res = translate_clinical_text(
        "গত তিন দিন ধরে আমার জ্বর আর কাশি হচ্ছে। কোনো ওষুধ খাইনি।",
        "bn",
        "en",
        "live",
    )
    assert bn_res.translation_failed is False
    assert "fever" in bn_res.translated_text.lower()
    assert "cough" in bn_res.translated_text.lower()

    # Hindi
    hi_res = translate_clinical_text(
        "पिछले चार दिनों से मुझे सिरदर्द और कमजोरी महसूस हो रही है। मैंने कोई दवा नहीं ली है।",
        "hi",
        "en",
        "live",
    )
    assert hi_res.translation_failed is False
    assert "headache" in hi_res.translated_text.lower()
    assert "not" in hi_res.translated_text.lower() or "no" in hi_res.translated_text.lower()


def test_first_person_preservation_and_clinical_consistency():
    rt = detect_translation_runtime()
    if not rt["nllb_model_cached"]:
        pytest.skip("NLLB-200 weights not cached locally")

    # 1. First-person Hindi with omitted pronouns
    hi_pro_drop = "तीन दिनों से तेज बुखार और सिरदर्द है। कोई दवा नहीं ली है।"
    tr_hi = translate_clinical_text(hi_pro_drop, "hi", "en", "live")
    assert tr_hi.translation_failed is False
    assert not any(bad in tr_hi.translated_text.lower() for bad in ("he ", "she ", "he's", "she's", "don 't"))
    assert "i " in tr_hi.translated_text.lower() or "i've" in tr_hi.translated_text.lower()

    # Negative control: genuine 3rd-person referent stays 3rd-person
    hi_third = "मेरे भाई को तीन दिन से बुखार है, उसने कोई दवा नहीं ली।"
    tr_3rd = translate_clinical_text(hi_third, "hi", "en", "live")
    assert "brother" in tr_3rd.translated_text.lower()

    # 2. First-person Hinglish medication statements (omitted pronoun)
    med_stmt = "Crocin 650 mg khayi hai lekin 102°F bukhar abhi bhi hai."
    tr_med = translate_clinical_text(med_stmt, "hinglish", "en", "live")
    ext_med, _ = extract_explicit_intake_info(med_stmt, tr_med.translated_text)
    assert "crocin" in tr_med.translated_text.lower() and "650 mg" in tr_med.translated_text.lower()
    assert "102°f" in tr_med.translated_text.lower()
    assert "he " not in tr_med.translated_text.lower()
    assert "crocin" in ext_med.previous_medication.value.lower()

    # 3. Uncertain medication intake ("Shayad" + "pakka yaad nahi hai")
    uncert = "Shayad paracetamol 500 mg li thi, pakka yaad nahi hai."
    tr_unc = translate_clinical_text(uncert, "hinglish", "en", "live")
    ext_unc, _ = extract_explicit_intake_info(uncert, tr_unc.translated_text)
    low_unc = tr_unc.translated_text.lower()
    assert "maybe" in low_unc or "perhaps" in low_unc or "may have" in low_unc
    assert "for sure" in low_unc or "remember" in low_unc
    assert "pack" not in low_unc
    assert "he " not in low_unc and "she " not in low_unc
    assert "don 't" not in low_unc
    assert "paracetamol" in low_unc and "500 mg" in low_unc
    assert ext_unc.previous_medication.source == "unknown"
    assert "uncertain" in ext_unc.previous_medication.value.lower()

    # 4. Explicitly denied medication
    denied_med = "Azithromycin 500 mg nahi li hai aur koi dawa nahi li hai."
    tr_den = translate_clinical_text(denied_med, "hinglish", "en", "live")
    ext_den, _ = extract_explicit_intake_info(denied_med, tr_den.translated_text)
    assert "not" in tr_den.translated_text.lower() or "no" in tr_den.translated_text.lower()
    assert "not taking medication" in ext_den.previous_medication.value.lower()

    # 5. Multiple symptoms in one sentence
    multi = "Mujhe fever, sukhi khansi, chakkar aur body pain hai 4 days se."
    tr_multi = translate_clinical_text(multi, "hinglish", "en", "live")
    ext_multi, _ = extract_explicit_intake_info(multi, tr_multi.translated_text)
    for sym in ("fever", "cough", "dizziness", "body ache"):
        assert sym in ext_multi.symptoms.value.lower()
    assert "4 days" in ext_multi.duration.value.lower()

    # 6. Past and present tense
    tenses = "Dolo 650 mg li thi kal, aaj bukhar abhi bhi ho raha hai."
    tr_ten = translate_clinical_text(tenses, "hinglish", "en", "live")
    assert "took" in tr_ten.translated_text.lower() or "taken" in tr_ten.translated_text.lower()
    assert "dolo" in tr_ten.translated_text.lower() and "650 mg" in tr_ten.translated_text.lower()
    assert "yesterday" in tr_ten.translated_text.lower()
    assert "he " not in tr_ten.translated_text.lower()


def test_asr_error_correction_audit_and_uncertainty_scoping():
    # 1. Medication uncertainty ("pakka yaad nahi hai") must NOT propagate to allergy extraction
    med_uncert = "Shayad paracetamol 500 mg li thi, pakka yaad nahi hai."
    ext_mu, _ = extract_explicit_intake_info(med_uncert, "")
    assert ext_mu.previous_medication.source == "unknown"
    assert "uncertain" in ext_mu.previous_medication.value.lower()
    assert ext_mu.allergies.value == "Unknown / Not Documented"
    assert "not documented" in ext_mu.allergies.value.lower()

    # Variant: med mentioned first, uncertainty in trailing clause
    med_uncert2 = "Paracetamol 500 mg li thi, par pakka yaad nahi hai."
    ext_mu2, _ = extract_explicit_intake_info(med_uncert2, "")
    assert ext_mu2.previous_medication.source == "unknown"
    assert "uncertain" in ext_mu2.previous_medication.value.lower()
    assert ext_mu2.allergies.value == "Unknown / Not Documented"

    # 2. Allergy uncertainty applies strictly when allergy itself is queried/uncertain
    alg_uncert = "Allergy yaad nahi hai."
    ext_au, _ = extract_explicit_intake_info(alg_uncert, "")
    assert ext_au.allergies.source == "unknown"
    assert "unsure" in ext_au.allergies.value.lower() or "remember" in ext_au.allergies.value.lower()

    # 3. ASR-like misrecognition ('sar' instead of 'sardi') followed by patient correction
    asr_misrec = "Mera naam Anshunav hai. Mujhe thoda sa bukhar hai, sar bhi lag rahi hai do dino se."
    patient_fixed = "Mera naam Anshunav hai. Mujhe thoda sa bukhar hai, sardi bhi lag rahi hai do dino se."
    rt = detect_translation_runtime()
    if rt["nllb_model_cached"]:
        tr_raw = translate_clinical_text(asr_misrec, "hinglish", "en", "live")
        assert "cold" not in tr_raw.translated_text.lower()
        assert "headache" not in tr_raw.translated_text.lower()
        assert any(u.phrase == "sar bhi lag rahi hai do dino se" for u in tr_raw.unclear_spans)

        # Patient corrects 'sar' -> 'sardi' and re-triggers translation + extraction
        tr_fixed = translate_clinical_text(patient_fixed, "hinglish", "en", "live")
        ext_fixed, _ = extract_explicit_intake_info(patient_fixed, tr_fixed.translated_text)
        assert not any("sar" in u.phrase.lower() for u in tr_fixed.unclear_spans)
        assert "cold" in ext_fixed.symptoms.value.lower()
        assert "fever" in ext_fixed.symptoms.value.lower()
        assert "cold" in tr_fixed.translated_text.lower()


def test_hindi_duration_normalization_false_ambiguity_and_clinical_fields():
    import re
    from app.providers.extractor import normalize_duration_phrase
    from app.providers.translation import _extract_unclear_spans

    # 1. Language-aware duration normalization (never one-off hardcoded)
    expected_durations = [
        ("मुझे एक दिन से बुखार है।", "1 day"),
        ("दो दिन से खांसी है।", "2 days"),
        ("दो दिनों से दर्द है।", "2 days"),
        ("तीन दिन से सिरदर्द है।", "3 days"),
        ("मुझे पिछले तीन दिनों से बुखार और सिरदर्द है।", "3 days"),
        ("चार दिन से बुखार है।", "4 days"),
        ("चार दिनों से कमजोरी है।", "4 days"),
        ("पाँच दिन से पेट दर्द है।", "5 days"),
        ("पांच दिन से खांसी है।", "5 days"),
        ("एक सप्ताह से बुखार है।", "1 week"),
        ("दो सप्ताह से खांसी है।", "2 weeks"),
        ("एक महीना से दर्द है।", "1 month"),
    ]
    for phrase, expected_en in expected_durations:
        assert normalize_duration_phrase(phrase) == expected_en, phrase

    # 2. Standard Hindi medical terms must NOT produce false ambiguity warnings
    stmt = "मुझे पिछले तीन दिनों से बुखार और सिरदर्द है। मैंने Crocin 500 mg ली है। मुझे किसी दवा से एलर्जी नहीं है।"
    assert _extract_unclear_spans(stmt) == []

    # Genuinely ambiguous or uncertain Hindi expressions MUST still be flagged
    assert any(u.phrase == "सिर" for u in _extract_unclear_spans("मुझे बुखार है, सिर भी लग रही है।"))
    assert any(u.phrase == "शायद" for u in _extract_unclear_spans("शायद मैंने Crocin ली थी।"))

    # 3. Full clinical extraction check (clean English clinical workspace, no Hindi leak, no invented fields)
    rt = detect_translation_runtime()
    if rt["nllb_model_cached"]:
        tr = translate_clinical_text(stmt, "hi", "en", "live")
        assert tr.translation_failed is False
        assert tr.unclear_spans == []
        low_tr = tr.translated_text.lower()
        assert "fever" in low_tr
        assert "headache" in low_tr
        assert "three days" in low_tr or "3 days" in low_tr
        assert "crocin" in low_tr and "500 mg" in low_tr
        assert "not allergic" in low_tr or "no allerg" in low_tr
        translated_for_ext = tr.translated_text
    else:
        translated_for_ext = ""

    ext, _ = extract_explicit_intake_info(stmt, translated_for_ext)
    assert ext.main_concern.value == "Fever and headache"
    assert ext.symptoms.value == "Fever, headache"
    assert ext.duration.value == "3 days"
    assert ext.onset.value == "Started 3 days ago (per patient)"
    assert ext.severity.value == "Unknown / Not Documented"
    assert ext.severity.source == "unknown"
    assert ext.previous_medication.value == "Crocin 500 mg (patient-reported; exact name and dose should be verified by clinician)"
    assert ext.allergies.value == "None reported by patient"
    assert ext.relevant_history.value == "Unknown / Not Documented"
    assert ext.relevant_history.source == "unknown"

    # Ensure zero Devanagari characters leaked into any normalized English clinical field
    for field_val in (
        ext.main_concern.value,
        ext.symptoms.value,
        ext.duration.value,
        ext.onset.value,
        ext.severity.value,
        ext.previous_medication.value,
        ext.allergies.value,
        ext.relevant_history.value,
    ):
        assert not re.search(r"[\u0900-\u097F]", field_val), f"Devanagari leaked into English field: {field_val}"
