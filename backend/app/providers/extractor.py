from __future__ import annotations
import re
from typing import List, Optional, Tuple
from ..schemas import StructuredIntakeSummary, StructuredField

_INDIC_DIGITS_TO_ASCII = str.maketrans("०१२३४५६७८९০১২৩৪৫৬৭৮৯", "01234567890123456789")

_NUMBER_WORDS: dict[str, int] = {
    # English
    "a": 1,
    "an": 1,
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
    "eleven": 11,
    "twelve": 12,
    "fifteen": 15,
    "twenty": 20,
    "thirty": 30,
    # Hinglish / Romanized Hindi
    "ek": 1,
    "do": 2,
    "teen": 3,
    "char": 4,
    "chaar": 4,
    "panch": 5,
    "paanch": 5,
    "chhe": 6,
    "che": 6,
    "saat": 7,
    "aath": 8,
    "nau": 9,
    "das": 10,
    "gyarah": 11,
    "barah": 12,
    "pandrah": 15,
    "bees": 20,
    "tees": 30,
    # Hindi Devanagari
    "एक": 1,
    "दो": 2,
    "तीन": 3,
    "चार": 4,
    "पाँच": 5,
    "पांच": 5,
    "छह": 6,
    "छः": 6,
    "सात": 7,
    "आठ": 8,
    "नौ": 9,
    "दस": 10,
    "ग्यारह": 11,
    "बारह": 12,
    "पंद्रह": 15,
    "बीस": 20,
    "तीस": 30,
    # Bengali / Assamese
    "এক": 1,
    "এ": 1,
    "দুই": 2,
    "দু": 2,
    "তিন": 3,
    "তিনি": 3,
    "চার": 4,
    "চাৰি": 4,
    "পাঁচ": 5,
    "ছয়": 6,
    "সাত": 7,
    "আট": 8,
    "নয়": 9,
    "দশ": 10,
}

_UNIT_MAP: dict[str, str] = {
    "hour": "hour",
    "hours": "hour",
    "hr": "hour",
    "hrs": "hour",
    "ghanta": "hour",
    "ghante": "hour",
    "ghanto": "hour",
    "घंटा": "hour",
    "घंटे": "hour",
    "घंटों": "hour",
    "ঘণ্টা": "hour",
    "day": "day",
    "days": "day",
    "din": "day",
    "dino": "day",
    "dinon": "day",
    "दिन": "day",
    "दिनों": "day",
    "দিন": "day",
    "দিনে": "day",
    "week": "week",
    "weeks": "week",
    "hafta": "week",
    "hafte": "week",
    "hafto": "week",
    "saptah": "week",
    "सप्ताह": "week",
    "हफ्ता": "week",
    "हफ्ते": "week",
    "हफ़्ते": "week",
    "हफ्तों": "week",
    "हफ़्तों": "week",
    "সপ্তাহ": "week",
    "month": "month",
    "months": "month",
    "mahina": "month",
    "mahine": "month",
    "mahino": "month",
    "महीना": "month",
    "महीने": "month",
    "महीनों": "month",
    "মাস": "month",
    "year": "year",
    "years": "year",
    "saal": "year",
    "साल": "year",
    "वर्ष": "year",
    "বছর": "year",
}

_DURATION_REGEX = re.compile(
    r"(?:"
    r"(?:\b\d+|"
    r"\b(?:one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|fifteen|twenty|thirty|"
    r"ek|do|teen|char|chaar|panch|paanch|chhe|che|saat|aath|nau|das|gyarah|barah|pandrah|bees|tees)\b|"
    r"एक|दो|तीन|चार|पाँच|पांच|छह|छः|सात|आठ|नौ|दस|ग्यारह|बारह|पंद्रह|बीस|तीस|"
    r"এক|এ|দুই|দু|তিন|তিনি|চার|চাৰি|পাঁচ|ছয়|সাত|আট|নয়|দশ)"
    r"\s*"
    r"(?:hours?|hrs?|days?|weeks?|months?|years?|"
    r"ghant[aeo]|din(?:on|o)?|haft[aeo]|saptah|mahin[aeo]|saal|"
    r"घंट[ाेों]|दिन(?:ों)?|सप्ताह|हफ्त[ाेों]|हफ़्त[ेों]|महीन[ाेों]|साल|वर्ष|"
    r"ঘণ্টা|দিন(?:ে)?|সপ্তাহ|মাস|বছর)(?=$|[\s.,;।\n?!]))",
    re.IGNORECASE,
)

_COUNT_PART_REGEX = re.compile(
    r"^(\d+|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|fifteen|twenty|thirty|"
    r"ek|do|teen|char|chaar|panch|paanch|chhe|che|saat|aath|nau|das|gyarah|barah|pandrah|bees|tees|"
    r"एक|दो|तीन|चार|पाँच|पांच|छह|छः|सात|आठ|नौ|दस|ग्यारह|बारह|पंद्रह|बीस|तीस|"
    r"এক|এ|দুই|দু|তিন|তিনি|চার|চাৰি|পাঁচ|ছয়|সাত|আট|নয়|দশ)\s*(.+)$",
    re.IGNORECASE,
)


def normalize_duration_phrase(text: str) -> Optional[str]:
    """
    Normalizes an explicit duration expression across Hindi, Hinglish, Assamese,
    Bengali, and English into standardized English (e.g. 'तीन दिनों' -> '3 days',
    'एक सप्ताह' -> '1 week', 'एक महीना' -> '1 month').
    """
    ascii_text = text.translate(_INDIC_DIGITS_TO_ASCII)
    m = _DURATION_REGEX.search(ascii_text)
    if not m:
        return None
    matched = m.group(0).strip()
    parts = _COUNT_PART_REGEX.match(matched)
    if not parts:
        return None
    raw_num, raw_unit = parts.group(1).strip().lower(), parts.group(2).strip().lower()
    count = int(raw_num) if raw_num.isdigit() else _NUMBER_WORDS.get(raw_num)
    unit = _UNIT_MAP.get(raw_unit)
    if not count or not unit:
        return None
    plural = "" if count == 1 else "s"
    return f"{count} {unit}{plural}"


def _extract_normalized_onset(raw_text: str, translated_text: str) -> Tuple[Optional[str], Optional[str]]:
    """
    Returns (normalized_onset_phrase, fallback_duration_if_implied) in clean English.
    """
    combined = f"{raw_text}\n{translated_text}".strip()
    date_m = re.search(r"\b\d{4}-\d{2}-\d{2}\b|\b\d{1,2}/\d{1,2}/\d{2,4}\b", combined)
    if date_m:
        return f"on {date_m.group(0)}", None

    onset_rules: List[Tuple[str, str, Optional[str]]] = [
        (r"कल\s+रात\s+से|बीती\s+रात\s+से|\bkal\s+raat\s+se\b|\blast\s+night\b", "last night", None),
        (r"कल\s+सुबह\s+से|बीते\s+कल\s+सुबह\s+से|\bkal\s+subah\s+se\b|\byesterday\s+morning\b", "yesterday morning", None),
        (r"कल\s+शाम\s+से|बीते\s+कल\s+शाम\s+से|\bkal\s+shaam\s+se\b|\byesterday\s+evening\b", "yesterday evening", None),
        (r"आज\s+सुबह\s+से|\baaj\s+subah\s+se\b|\bsubah\s+se\b|\bthis\s+morning\b|\bsince\s+morning\b", "this morning", None),
        (r"रात\s+से|\braat\s+se\b", "last night", None),
        (r"परसों\s+से|दो\s+दिन\s+पहले\s+से|\bparso\s+se\b|\btwo\s+days\s+ago\b", "2 days ago", "2 days"),
        (r"कल\s+से|बीते\s+कल\s+से|\bkal\s+se\b|\byesterday\b", "yesterday", None),
    ]
    for pat, label, implied_dur in onset_rules:
        if re.search(pat, combined, flags=re.IGNORECASE):
            return label, implied_dur
    return None, None


def _is_negated(text_lower: str, token: str) -> bool:
    """Checks for Hindi, Hinglish, Bengali, Assamese, or English negation within the SAME clause.
    Splitting by clause punctuation/conjunctions prevents 'nahi hai, sirf khansi' from leaking
    negation across clauses, and preserves 'symptom kam nahi hua' as present.
    """
    esc = re.escape(token)
    clauses = [
        c.strip()
        for c in re.split(r"[.,;।\n?!]+|\b(?:aur|par|lekin|magar|sirf|but|and)\b|और|लेकिन|पर", text_lower)
        if c.strip()
    ]
    for cl in clauses:
        if token not in cl:
            continue
        if re.search(rf"\b{esc}\s+(?:kam|theek)\s+nahi\b", cl):
            continue
        neg_before = re.search(
            rf"(?:\b(?:no|not|without|never|don't|didn't|doesn't|haven't|hasn't|aren't|isn't|wasn't|nahi)\b|नहीं|নেই|নাই)\s+(?:\S+\s+){{0,4}}{esc}",
            cl,
        )
        neg_after = re.search(rf"{esc}\s+(?:bhi\s+|भी\s+)?(?:nahi\s+hai|nahi\s+ho\s+rah|नहीं\s+है|নাই|নেই|nahi(?=[.,;\s]|$))", cl)
        if neg_before or neg_after:
            return True
    return False


def _format_primary_concern(symptom_hits: List[str], denied_symptoms: List[str], has_uncertainty: bool) -> str:
    if len(symptom_hits) == 1:
        core = symptom_hits[0].capitalize()
    elif len(symptom_hits) == 2:
        core = f"{symptom_hits[0].capitalize()} and {symptom_hits[1]}"
    else:
        head = ", ".join(symptom_hits[:-1]).capitalize()
        core = f"{head}, and {symptom_hits[-1]}"

    extras: List[str] = []
    if has_uncertainty:
        extras.append("reported with uncertainty — confirm")
    if denied_symptoms:
        extras.append(f"explicitly denied: {', '.join(denied_symptoms)}")
    return f"{core} ({'; '.join(extras)})" if extras else core


def extract_explicit_intake_info(
    raw_transcript: str,
    translated_transcript: str = "",
) -> Tuple[StructuredIntakeSummary, List[str]]:
    """
    Strictly extracts ONLY explicitly stated information from patient-dictated or
    transcribed words across Assamese, Bengali, Hindi, Hinglish, and English,
    normalizing clinical fields into clean English while preserving the original
    transcript untouched elsewhere.
    """
    raw_clean = raw_transcript.strip()
    raw_lower = raw_clean.lower()
    combined = f"{raw_clean}\n{translated_transcript}".strip()
    lower = combined.lower()

    summary = StructuredIntakeSummary()
    missing: List[str] = []
    follow_ups: List[str] = []

    # Check if raw text contains ambiguous 'sar/sir/सिर' without explicit pain/heaviness/dizziness/cold qualifier
    ambiguous_sar = bool(
        re.search(r"\b(?:sar|sir)\b|सिर", raw_lower)
        and not re.search(
            r"\b(?:sar\s+dard|sir\s+dard|sar\s+mein\s+dard|sir\s+mein\s+dard|sar\s+dukh|sir\s+dukh|headache|head\s+pain|head\s+heaviness|heavy\s+head|sar\s+bhari|sir\s+bhari|bharipan|chakkar|sardi)\b|सिरदर्द|सिर\s*में?\s*दर्द|सिर\s*भारी|सिर\s*दुख|भारीपन|चक्कर",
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
        ("body ache", ["body ache", "body pain", "গা বিষ", "बदन दर्द", "शरीर में दर्द", "badan dard", "sharir mein dard", "sharir dard", "গায়ে ব্যথা"]),
        ("cough", ["cough", "কাহ", "खांसी", "ख़ांसी", "khansi", "khasi", "কাশি"]),
        ("stomach pain", ["stomach pain", "upper stomach pain", "abdominal pain", "পেটের", "পেটে ব্যথা", "পেট ব্যথা", "पेट दर्द", "पेट में दर्द", "pet mein dard", "pet dard"]),
        ("dizziness", ["dizziness", "lightheaded", "মাথা ঘোর", "चक्कर", "chakkar"]),
        ("head heaviness", ["sar bhari", "sir bhari", "bharipan", "head heaviness", "heavy head", "सिर भारी", "सिर में भारीपन", "भारीपन"]),
        ("headache", ["headache", "head pain", "सिरदर्द", "सिर दर्द", "सिर में दर्द", "सिर दुख", "sar dard", "sir dard", "sar mein dard", "sir mein dard", "sar dukh", "sir dukh", "মাথা ব্যথা"]),
        ("weakness", ["weakness", "कमजोरी", "कमज़ोरी", "kamzori", "thakan", "fatigue", "দুর্বলতা"]),
        ("breathing difficulty", ["difficulty breathing", "shortness of breath", "breathless", "saans lene mein dikkat", "saans lene mein takleef", "saans phool", "सांस लेने में दिक्कत", "सांस लेने में तकलीफ", "सांस फूल", "উশাহ লোৱাত কষ্ট"]),
        ("sore throat", ["sore throat", "gale mein kharash", "gale mein dard", "गले में खराश", "गले में दर्द"]),
        ("vomiting / nausea", ["vomiting", "nausea", "ulti", "ji machla", "उल्टी", "जी मिचला", "বমি"]),
        ("cold / runny nose", ["sardi", "jukham", "zukam", "cold", "सर्दी", "जुकाम"]),
    ]

    for label, tokens in symptom_patterns:
        if label == "headache" and ambiguous_sar:
            continue
        if label == "cold / runny nose" and ambiguous_sar and not any(t in raw_lower for t in ("sardi", "jukham", "zukam", "cold", "सर्दी", "जुकाम")):
            continue
        if label == "dizziness" and ambiguous_sar and not any(t in raw_lower for t in ("chakkar", "dizziness", "lightheaded", "चक्कर")):
            continue
        if label == "vomiting / nausea" and "গা বিষ" in raw_clean and "বমি" not in raw_clean and not any(
            t in raw_lower for t in ("vomiting", "nausea", "ulti", "ji machla", "उल्टी")
        ):
            continue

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
        and not _is_negated(raw_lower, "दर्द")
    ):
        symptom_hits.append("pain (location not specified)")

    if symptom_hits:
        joined = ", ".join(symptom_hits)
        uncertainty_tag = " (reported with uncertainty — confirm)" if has_uncertainty else ""
        summary.main_concern = StructuredField(
            value=_format_primary_concern(symptom_hits, denied_symptoms, has_uncertainty),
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

    # 2. Duration & Onset (language-aware normalization into clean English; never mix Hindi/Indic text)
    norm_dur = normalize_duration_phrase(raw_clean) or normalize_duration_phrase(translated_transcript)
    norm_onset, implied_dur = _extract_normalized_onset(raw_clean, translated_transcript)
    if not norm_dur and implied_dur:
        norm_dur = implied_dur

    if norm_dur:
        summary.duration = StructuredField(value=norm_dur, source="patient_reported")
        if norm_onset and norm_onset != f"{norm_dur} ago":
            summary.onset = StructuredField(
                value=f"Started {norm_onset} ({norm_dur} noted)",
                source="patient_reported",
            )
        else:
            summary.onset = StructuredField(
                value=f"Started {norm_dur} ago (per patient)",
                source="patient_reported",
            )
    elif norm_onset:
        onset_val = f"Started {norm_onset} (per patient)"
        summary.onset = StructuredField(value=onset_val, source="patient_reported")
        summary.duration = StructuredField(value=f"Since {norm_onset}", source="patient_reported")
    else:
        missing.append("Symptom onset and duration: Not documented")
        follow_ups.append("When did these symptoms start, and have they been continuous or intermittent?")

    # 3. Severity (normalized into clean English labels; never mix Devanagari/Hinglish into clinical fields)
    severity_levels: List[Tuple[str, str]] = [
        ("Severe", r"\b(?:severe|intense|bahut zyada|bohot zyada|bahut tez|kaafi tez|bahut|bohot|tez|zyada)\b|बहुत\s*ज़्यादा|बहुत\s*तेज़|काफी\s*तेज़|तेज|तेज़"),
        ("Moderate", r"\bmoderate\b|मध्यम"),
        ("Mild", r"\b(?:mild|slight|thoda sa|thodi si|thoda|halka sa|halki si|halka)\b|थोड़ा\s*सा|थोड़ी\s*सी|थोड़ा|हल्का\s*सा|हल्का|অলপ|হালকা"),
    ]
    matched_sev: Optional[str] = None
    for sev_label, sev_pat in severity_levels:
        if re.search(sev_pat, combined, flags=re.IGNORECASE):
            matched_sev = sev_label
            break
    if matched_sev:
        summary.severity = StructuredField(
            value=f"{matched_sev} (uncertain — confirm)" if has_uncertainty else matched_sev,
            source="patient_reported",
        )
    else:
        missing.append("Patient-reported severity: Not documented")
        follow_ups.append("How mild or severe does this feel right now?")

    # 4. Reported Medication (split clauses cleanly across Hindi/Hinglish/English conjunctions)
    raw_clauses = [
        c.strip()
        for c in re.split(r"[.,;।\n]+|\b(?:aur|par|lekin|sirf|but|and)\b|और|लेकिन|पर", raw_clean, flags=re.IGNORECASE)
        if c.strip()
    ]
    med_catalog = [
        ("Paracetamol", ["paracetamol", "পেৰাচিটামল", "पैरासिटामोल", "প্যারাসিটামল"]),
        ("Crocin", ["crocin", "क्रोसिन"]),
        ("Dolo", ["dolo", "डोलो"]),
        ("Calpol", ["calpol"]),
        ("Ibuprofen", ["ibuprofen"]),
        ("Combiflam", ["combiflam"]),
        ("Azithromycin", ["azithromycin", "एज़िथ्रोमाइसिन"]),
        ("Amoxicillin", ["amoxicillin", "एमोक्सिसिलिन"]),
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
        "कोई दवा नहीं ली",
        "কোনো ওষুধ খাইনি",
        "কোনো ঔষধ খোৱা নাই",
        "salt water gargles",
    ]
    for cl in raw_clauses:
        cl_lower = cl.lower()
        if any(p in cl_lower or p in cl for p in no_med_phrases):
            explicit_no_med = True
        cl_is_neg = bool(re.search(r"\b(?:nahi|nahi li|nahi liya|no|not)\b|नहीं|নেই|নাই|খাইনি", cl_lower))
        cl_is_uncertain = bool(
            re.search(r"\b(?:shayad|pakka nahi|pata nahi|yaad nahi|not sure|maybe|confirm nahi|kaunsi|kaun sa)\b|शायद|पता नहीं|याद नहीं", cl_lower)
        )
        if cl_is_uncertain and re.search(r"\b(?:dawa|dawai|medicine|tablet|goli|med|paracetamol|crocin|dolo|calpol|ibuprofen|azithromycin|amoxicillin|aspirin)\b|दवा|दवाई", cl_lower):
            uncertain_med_mention = True
        for med_name, aliases in med_catalog:
            if any(re.search(rf"\b{re.escape(a)}\b" if a.isascii() else re.escape(a), cl_lower if a.isascii() else cl) for a in aliases):
                dose_m = re.search(r"\b\d+(?:\.\d+)?\s*(?:mg|ml|mcg|g)\b", cl.translate(_INDIC_DIGITS_TO_ASCII), re.IGNORECASE)
                label = f"{med_name} {dose_m.group(0)}" if dose_m else med_name
                if cl_is_neg and not cl_is_uncertain:
                    denied_meds.append(label)
                elif cl_is_uncertain:
                    uncertain_meds.append(label)
                else:
                    taken_meds.append(label)

    has_standalone_med_doubt = any(
        re.search(r"\b(?:pakka yaad nahi|yaad nahi|pata nahi|not sure|confirm nahi)\b|पक्का याद नहीं|याद नहीं|पता नहीं", cl.lower())
        and not re.search(r"\b(?:allergy|allergies|reaction)\b|এলার্জি|এলাৰ্জী|एलर्जी", cl.lower())
        for cl in raw_clauses
    )
    if taken_meds and has_standalone_med_doubt:
        uncertain_meds.extend(taken_meds)
        taken_meds = []

    if taken_meds and not uncertain_meds:
        med_str = ", ".join(taken_meds)
        if denied_meds:
            summary.previous_medication = StructuredField(
                value=(
                    f"{med_str} (patient-reported; explicitly did not take {', '.join(denied_meds)}; "
                    "exact name and dose should be verified by clinician)"
                ),
                source="patient_reported",
            )
        else:
            summary.previous_medication = StructuredField(
                value=f"{med_str} (patient-reported; exact name and dose should be verified by clinician)",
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
    if any(k in lower for k in ["diabetes", "sugar", "hypertension", "blood pressure", "bp", "asthma", "pregnant", "thyroid", "मधुमेह", "शुगर", "दमा"]):
        summary.relevant_history = StructuredField(
            value="Mentioned in patient statement (review original wording)",
            source="patient_reported",
        )
    else:
        missing.append("Other relevant details / past history: Not documented")
        follow_ups.append("Do you have any ongoing conditions such as blood pressure, diabetes, or asthma?")

    summary.missing_or_unclear = missing
    return summary, follow_ups
