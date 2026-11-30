from __future__ import annotations
import re
from typing import List, Tuple
from ..schemas import StructuredIntakeSummary, StructuredField


def _is_negated(text_lower: str, token: str) -> bool:
    """Checks for Hindi, Hinglish, Bengali, Assamese, or English negation within the SAME clause.
    Splitting by clause punctuation/conjunctions prevents 'nahi hai, sirf khansi' from leaking
    negation across clauses, and preserves 'symptom kam nahi hua' as present.
    """
    esc = re.escape(token)
    clauses = [c.strip() for c in re.split(r"[.,;।\n?!]+|\b(?:aur|par|lekin|magar|sirf|but|and)\b|और|लेकिन|पर", text_lower) if c.strip()]
    for cl in clauses:
        if token not in cl:
            continue
        if re.search(rf"\b{esc}\s+(?:kam|theek)\s+nahi\b", cl):
            continue
        neg_before = re.search(
            rf"\b(?:no|not|without|never|don't|didn't|doesn't|haven't|hasn't|aren't|isn't|wasn't|nahi|नहीं|নেই|নাই)\s+(?:\S+\s+){{0,4}}{esc}\b",
            cl,
        )
        neg_after = re.search(rf"\b{esc}\s+(?:bhi\s+)?(?:nahi\s+hai|nahi\s+ho\s+rah|नहीं\s+है|নাই|নেই|nahi(?=[.,;\s]|$))\b", cl)
        if neg_before or neg_after:
            return True
    return False


def extract_explicit_intake_info(
    raw_transcript: str,
    translated_transcript: str = "",
) -> Tuple[StructuredIntakeSummary, List[str]]:
    """
    Strictly extracts ONLY explicitly stated information from patient-dictated or
    transcribed words across Assamese, Bengali, Hindi, Hinglish, and English.
    Never invents symptoms from ambiguous wording or infers medical diagnoses.
    Missing, ambiguous, or uncertain details stay 'Unknown / Not Documented' or
    explicitly flagged as requiring confirmation.
    """
    raw_clean = raw_transcript.strip()
    raw_lower = raw_clean.lower()
    combined = f"{raw_clean}\n{translated_transcript}".strip()
    lower = combined.lower()

    summary = StructuredIntakeSummary()
    missing: List[str] = []
    follow_ups: List[str] = []

    # Check if raw text contains ambiguous 'sar/sir' without explicit pain/heaviness/dizziness
    # Check if raw text contains ambiguous 'sar/sir' without explicit pain/heaviness/dizziness/cold qualifier
    ambiguous_sar = bool(
        re.search(r"\b(?:sar|sir)\b|सिर", raw_lower)
        and not re.search(
            r"\b(?:sar\s+dard|sir\s+dard|sar\s+mein\s+dard|sir\s+mein\s+dard|sar\s+dukh|sir\s+dukh|headache|head\s+pain|head\s+heaviness|heavy\s+head|sar\s+bhari|sir\s+bhari|bharipan|chakkar|sardi)\b|सिरदर्द|सिर\s*में?\s*दर्द|सिर\s*भारी|भारीपन|चक्कर",
            raw_lower,
        )
    )

    # Explicit uncertainty cue scoped to symptom phrases (avoid bleeding medication-only 'yaad nahi' into symptoms)
    symptom_uncertainty = False
    for cl in [c.strip().lower() for c in re.split(r"[.,;।\n?!]+", raw_clean) if c.strip()]:
        if re.search(r"\b(?:shayad|pakka nahi|not sure|maybe|confirm nahi)\b|शायद|पक्का नहीं", cl) and not re.search(
            r"\b(?:dawa|dawai|medicine|tablet|goli|paracetamol|crocin|dolo|calpol|ibuprofen|azithromycin|amoxicillin|aspirin)\b|दवा|दवाई",
            cl,
        ):
            symptom_uncertainty = True
    has_uncertainty = symptom_uncertainty

    # 1. Symptoms & Primary Concern (positive mentions only; distinguish explicitly denied symptoms)
    symptom_hits: List[str] = []
    denied_symptoms: List[str] = []
    symptom_patterns = [
        ("fever", ["fever", "জ্বৰ", "ज्वৰ", "बुखार", "bukhar", "bhukar", "জ্বর", "temperature"]),
        ("body ache", ["body ache", "body pain", "গা বিষ", "बदन दर्द", "badan dard", "sharir mein dard", "sharir dard", "গায়ে ব্যথা"]),
        ("cough", ["cough", "কাহ", "खांसी", "khansi", "khasi", "কাশি"]),
        ("stomach pain", ["stomach pain", "upper stomach pain", "abdominal pain", "পেটের", "পেট ব্যথা", "पेट दर्द", "pet mein dard", "pet dard"]),
        ("dizziness", ["dizziness", "lightheaded", "মাথা ঘোর", "चक्कर", "chakkar"]),
        ("head heaviness", ["sar bhari", "sir bhari", "bharipan", "head heaviness", "heavy head", "सिर भारी", "भारीपन"]),
        ("headache", ["headache", "head pain", "सिरदर्द", "सिर दर्द", "सिर में दर्द", "सिर दुख", "sar dard", "sir dard", "sar mein dard", "sir mein dard", "sar dukh", "sir dukh", "মাথা ব্যথা"]),
        ("weakness", ["weakness", "कमजोरी", "kamzori", "thakan", "fatigue", "দুর্বলতা"]),
        ("breathing difficulty", ["difficulty breathing", "shortness of breath", "breathless", "saans lene mein dikkat", "saans lene mein takleef", "saans phool", "উশাহ লোৱাত কষ্ট"]),
        ("sore throat", ["sore throat", "gale mein kharash", "gale mein dard"]),
        ("vomiting / nausea", ["vomiting", "nausea", "ulti", "ji machla"]),
        ("cold / runny nose", ["sardi", "jukham", "zukam", "cold"]),
    ]

    for label, tokens in symptom_patterns:
        # Never invent headache/dizziness/cold from NLLB output when raw transcript had ambiguous 'sar/sir'
        if label == "headache" and ambiguous_sar:
            continue
        if label == "cold / runny nose" and ambiguous_sar and not any(t in raw_lower for t in ("sardi", "jukham", "zukam", "cold")):
            continue
        if label == "dizziness" and ambiguous_sar and not any(t in raw_lower for t in ("chakkar", "dizziness", "lightheaded", "चक्कर")):
            continue
        # Never invent nausea/vomiting from NLLB mistranslation of Assamese 'গা বিষ' (body ache)
        if label == "vomiting / nausea" and "গা বিষ" in raw_clean and "বমি" not in raw_clean and not any(
            t in raw_lower for t in ("vomiting", "nausea", "ulti", "ji machla")
        ):
            continue

        # Check raw aliases + combined; a symptom explicitly negated in raw text cannot be overridden by translation
        matched_pos = False
        matched_neg = False
        for t in tokens:
            t_in_raw = t in raw_lower or t in raw_clean
            t_in_comb = t in lower or t in combined
            if t_in_raw or t_in_comb:
                if _is_negated(raw_lower, t) or _is_negated(lower, t):
                    matched_neg = True
                elif t_in_raw or not matched_neg:
                    matched_pos = True
                    break
        if matched_neg and not any((t in raw_lower or t in raw_clean) and not _is_negated(raw_lower, t) for t in tokens):
            denied_symptoms.append(label)
        elif matched_pos:
            symptom_hits.append(label)
        elif matched_neg:
            denied_symptoms.append(label)

    # Unspecified pain only when patient said dard/pain without specifying a body region
    if not any("pain" in s or "ache" in s for s in symptom_hits) and (
        re.search(r"\b(?:dard|pain)\b|दर्द", raw_lower)
        and not _is_negated(raw_lower, "dard")
        and not _is_negated(raw_lower, "pain")
    ):
        symptom_hits.append("pain (location not specified)")

    if symptom_hits:
        joined = ", ".join(symptom_hits)
        uncertainty_tag = " (reported with uncertainty — confirm)" if has_uncertainty else ""
        denied_tag = f" | Explicitly denied: {', '.join(denied_symptoms)}" if denied_symptoms else ""
        summary.main_concern = StructuredField(
            value=f"Patient reported: {joined}{uncertainty_tag}{denied_tag}",
            source="patient_reported",
        )
        summary.symptoms = StructuredField(
            value=f"{joined.capitalize()}{uncertainty_tag}",
            source="patient_reported",
        )
    else:
        missing.append("Primary concern / specific symptoms: Not documented")
        follow_ups.append("What is the main symptom or discomfort bringing you to the clinic today?")

    if ambiguous_sar:
        missing.append("Ambiguous 'sar / sir' statement without clear symptom qualifier — requires patient confirmation")
        follow_ups.append("You mentioned 'sar' — please confirm whether you mean headache pain, head heaviness, dizziness, or cold symptoms.")

    if has_uncertainty:
        missing.append("Patient expressed uncertainty in self-report — requires confirmation")

    # 2. Duration & Onset (explicitly stated numbers / Devanagari & Hinglish number words / relative time)
    duration_match = re.search(
        r"(\b\d+\s*(?:day|days|week|weeks|hour|hours|month|months|din|dino|dinon|hafte|mahine|ghante)\b"
        r"|\b(?:one|two|three|four|five|six|seven|ek|do|teen|char|panch|paanch|chhe|saat)\s+(?:day|days|week|weeks|din|dino|dinon|hafte)\b"
        r"|তিনিদিন|পাঁচ দিন|চাৰি দিন|चार दिनों|दो दिनों|तीन दिनों|पांच दिनों)",
        combined,
        re.IGNORECASE,
    )
    onset_match = re.search(
        r"(\byesterday\b|\blast night\b|\bthis morning\b|\bsince morning\b"
        r"|\bkal raat se\b|\bkal subah se\b|\bkal se\b|\bparso se\b|\baaj subah se\b|\bsubah se\b|\braat se\b"
        r"|\b\d{4}-\d{2}-\d{2}\b|\b\d{1,2}/\d{1,2}/\d{2,4}\b"
        r"|कल से|कल रात से|आज सुबह से)",
        combined,
        re.IGNORECASE,
    )
    if duration_match:
        dur_text = duration_match.group(0)
        summary.duration = StructuredField(value=f"Reported as {dur_text}", source="patient_reported")
        summary.onset = StructuredField(
            value=f"Started {onset_match.group(0)} ({dur_text} noted)" if onset_match else f"Started {dur_text} ago (per patient)",
            source="patient_reported",
        )
    elif onset_match:
        onset_text = onset_match.group(0)
        summary.onset = StructuredField(value=f"Started {onset_text} (per patient)", source="patient_reported")
        summary.duration = StructuredField(value=f"Since {onset_text}", source="patient_reported")
    else:
        missing.append("Symptom onset and duration: Not documented")
        follow_ups.append("When did these symptoms start, and have they been continuous or intermittent?")

    # 3. Severity (explicitly stated mild/moderate/severe Hindi/Hinglish/Bengali/Assamese/English)
    severity_match = re.search(
        r"\b(mild|slight|moderate|severe|intense|thoda sa|thodi si|thoda|halka sa|halki si|halka|bahut zyada|bohot zyada|bahut tez|kaafi tez|bahut|bohot|tez|zyada)\b|तेज|थोड़ा सा|हल्का|अल्प|অলপ|হালকা",
        combined,
        re.IGNORECASE,
    )
    if severity_match:
        summary.severity = StructuredField(
            value=f"Patient described as '{severity_match.group(0)}'" + (" (uncertain — confirm)" if has_uncertainty else ""),
            source="patient_reported",
        )
    else:
        missing.append("Patient-reported severity: Not documented")
        follow_ups.append("How mild or severe does this feel right now?")

    # 4. Reported Medication (split clauses so denied medicines are separated from taken medicines)
    raw_clauses = [c.strip() for c in re.split(r"[.,;।\n]+|\b(?:aur|par|lekin|sirf|but|and)\b", raw_clean, flags=re.IGNORECASE) if c.strip()]
    med_catalog = [
        ("paracetamol", ["paracetamol", "পেৰাচিটামল", "पैरासिटामोल"]),
        ("Crocin", ["crocin"]),
        ("Dolo", ["dolo"]),
        ("Calpol", ["calpol"]),
        ("Ibuprofen", ["ibuprofen"]),
        ("Combiflam", ["combiflam"]),
        ("Azithromycin", ["azithromycin"]),
        ("Amoxicillin", ["amoxicillin"]),
        ("Cetirizine", ["cetirizine"]),
        ("Aspirin", ["aspirin"]),
        ("ORS", ["ors"]),
    ]
    taken_meds: List[str] = []
    uncertain_meds: List[str] = []
    denied_meds: List[str] = []
    explicit_no_med = False
    uncertain_med_mention = False
    no_med_phrases = [
        "not taken any medicine",
        "have not taken",
        "no medicine",
        "no medication",
        "no tablets",
        "koi dawa nahi",
        "koi dawai nahi",
        "koi tablet nahi",
        "dawa nahi li",
        "dawai nahi li",
        "tablet nahi li",
        "medicine nahi li",
        "kuch nahi liya",
        "नहीं ली है",
        "কোনো ওষুধ খাইনি",
        "কোনো ঔষধ খোৱা নাই",
        "कोई दवा नहीं ली",
        "salt water gargles",
    ]
    for cl in raw_clauses:
        cl_lower = cl.lower()
        if any(p in cl_lower or p in cl for p in no_med_phrases):
            explicit_no_med = True
        cl_is_neg = bool(re.search(r"\b(?:nahi|nahi li|nahi liya|no|not)\b|नहीं|নেই|নাই", cl_lower))
        cl_is_uncertain = bool(
            re.search(r"\b(?:shayad|pakka nahi|pata nahi|yaad nahi|not sure|maybe|confirm nahi|kaunsi|kaun sa)\b|शायद|पता नहीं|याद नहीं", cl_lower)
        )
        if cl_is_uncertain and re.search(r"\b(?:dawa|dawai|medicine|tablet|goli|med|paracetamol|crocin|dolo|calpol|ibuprofen|azithromycin|amoxicillin|aspirin)\b|दवा|दवाई", cl_lower):
            uncertain_med_mention = True
        for med_name, aliases in med_catalog:
            if any(re.search(rf"\b{re.escape(a)}\b" if a.isascii() else re.escape(a), cl_lower if a.isascii() else cl) for a in aliases):
                dose_m = re.search(r"\b\d+(?:\.\d+)?\s*(?:mg|ml|mcg|g)\b", cl, re.IGNORECASE)
                label = f"{med_name} {dose_m.group(0)}" if dose_m else med_name
                if cl_is_neg and not cl_is_uncertain:
                    denied_meds.append(label)
                elif cl_is_uncertain:
                    uncertain_meds.append(label)
                else:
                    taken_meds.append(label)

    # If a medication was mentioned and a follow-up clause expresses standalone recall doubt (without allergy), mark uncertain
    has_standalone_med_doubt = any(
        re.search(r"\b(?:pakka yaad nahi|yaad nahi|pata nahi|not sure|confirm nahi)\b|पक्का याद नहीं|याद नहीं|पता नहीं", cl.lower())
        and not re.search(r"\b(?:allergy|allergies|reaction)\b|এলার্জি|এলাৰ্জী|एलर्जी", cl.lower())
        for cl in raw_clauses
    )
    if taken_meds and has_standalone_med_doubt:
        uncertain_meds.extend(taken_meds)
        taken_meds = []

    if taken_meds and not uncertain_meds:
        parts = [f"Patient stated taking {', '.join(taken_meds)}"]
        if denied_meds:
            parts.append(f"explicitly did not take {', '.join(denied_meds)}")
        summary.previous_medication = StructuredField(
            value=f"{'; '.join(parts)} prior to visit (verify exact name/dose in statement)",
            source="patient_reported",
        )
    elif uncertain_meds or uncertain_med_mention:
        med_desc = ", ".join(uncertain_meds) if uncertain_meds else "an unspecified medicine"
        summary.previous_medication = StructuredField(
            value=f"Uncertain — patient mentioned possible {med_desc} (requires confirmation)",
            source="unknown",
        )
        missing.append("Reported medication uncertain — requires clinician confirmation")
        follow_ups.append("Please confirm the exact name and dosage of any medicine taken before the visit.")
    elif explicit_no_med or denied_meds:
        denied_note = f" (specifically denied: {', '.join(denied_meds)})" if denied_meds else ""
        summary.previous_medication = StructuredField(
            value=f"Patient reported not taking medication prior to visit{denied_note}",
            source="patient_reported",
        )
    else:
        missing.append("Reported medication: Not documented")
        follow_ups.append("Have you taken any medicines, tablets, or home remedies for this before coming in?")

    # 5. Reported Allergies (uncertainty applies ONLY to clauses referencing allergies/reactions)
    allergy_uncertainty = any(
        (
            any(ak in cl.lower() or ak in cl for ak in ("allergy", "allergies", "reaction", "এলার্জি", "এলাৰ্জী", "एलर्जी"))
            and any(uk in cl.lower() or uk in cl for uk in ("do not remember", "yaad nahi", "pata nahi", "not sure", "unsure", "মনত নাই", "याद नहीं"))
        )
        or "do not remember if i have any allergies" in cl.lower()
        or "মনত নাই" in cl
        for cl in raw_clauses
    )
    if allergy_uncertainty:
        summary.allergies = StructuredField(
            value="Unknown — patient stated they are unsure / do not remember (requires confirmation)",
            source="unknown",
        )
        missing.append("Reported allergies uncertain (patient unsure — requires confirmation)")
        follow_ups.append("Have you ever had itching, swelling, or a reaction after taking any medicine or food?")
    elif any(
        k in lower or k in combined
        for k in [
            "no known",
            "no allergy",
            "no allergies",
            "not allergic",
            "koi allergy nahi",
            "allergy nahi hai",
            "allergy nahi",
            "allergy নাই",
            "অ্যালার্জি জানা নেই",
            "অ্যালার্জি নেই",
            "एलर्जी नहीं",
        ]
    ):
        summary.allergies = StructuredField(
            value="None reported by patient",
            source="patient_reported",
        )
    else:
        missing.append("Reported allergies: Not documented")
        follow_ups.append("Do you have any known allergies to medicines, foods, or injections?")

    # 6. Other Relevant Details / Medical History
    if any(k in lower for k in ["diabetes", "sugar", "hypertension", "blood pressure", "bp", "asthma", "pregnant", "thyroid"]):
        summary.relevant_history = StructuredField(
            value="Mentioned in patient statement (review original wording)",
            source="patient_reported",
        )
    else:
        missing.append("Other relevant details / past history: Not documented")
        follow_ups.append("Do you have any ongoing conditions such as blood pressure, diabetes, or asthma?")

    summary.missing_or_unclear = missing
    return summary, follow_ups
