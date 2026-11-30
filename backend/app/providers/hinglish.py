from __future__ import annotations
import re
from typing import Dict, List, Tuple
from ..schemas import UnclearSpan

# Multi-word & contextual Hinglish -> grammatical Hindi rules ordered longest-first.
# Carefully preserves meaning, negation, severity, duration, and ambiguity without inventing symptoms.
HINGLISH_PHRASE_RULES: List[Tuple[str, str]] = [
    # Patient identity
    (r"\bmera naam\b", "मेरा नाम"),
    (r"\bmeri umar\b", "मेरी उम्र"),
    (r"\bmy name is\b", "मेरा नाम"),

    # Negated medication & allergy statements (must run before generic positive rules)
    (r"\bkoi dawa nahi li hai\b", "कोई दवा नहीं ली है"),
    (r"\bkoi dawa nahi li\b", "कोई दवा नहीं ली"),
    (r"\bkoi dawai nahi li hai\b", "कोई दवाई नहीं ली है"),
    (r"\bkoi dawai nahi li\b", "कोई दवाई नहीं ली"),
    (r"\bdawa nahi li hai\b", "दवा नहीं ली है"),
    (r"\bdawa nahi li\b", "दवा नहीं ली"),
    (r"\bdawai nahi li hai\b", "दवाई नहीं ली है"),
    (r"\bdawai nahi li\b", "दवाई नहीं ली"),
    (r"\bmedicine nahi li hai\b", "दवा नहीं ली है"),
    (r"\bmedicine nahi li\b", "दवा नहीं ली"),
    (r"\bkuch nahi liya\b", "कुछ नहीं लिया"),
    (r"\bkoi allergy nahi hai\b", "कोई एलर्जी नहीं है"),
    (r"\bkoi allergy nahi\b", "कोई एलर्जी नहीं"),
    (r"\ballergy nahi hai\b", "एलर्जी नहीं है"),
    (r"\ballergy nahi\b", "एलर्जी नहीं"),
    (r"\bno known drug allergies\b", "किसी दवा से कोई एलर्जी नहीं है"),
    (r"\bno known allergies\b", "कोई एलर्जी नहीं है"),

    # Uncertainty & memory gaps (preserve explicitly as uncertain)
    (r"\bmujhe yaad nahi hai\b", "मुझे याद नहीं है"),
    (r"\bpakka yaad nahi hai\b", "पक्का याद नहीं है"),
    (r"\bpakka yaad nahi\b", "पक्का याद नहीं"),
    (r"\byaad nahi hai\b", "याद नहीं है"),
    (r"\byaad nahi\b", "याद नहीं"),
    (r"\bpakka nahi pata\b", "पक्का नहीं पता"),
    (r"\bconfirm nahi hai\b", "पक्का नहीं है"),
    (r"\bpata nahi hai\b", "पता नहीं है"),
    (r"\bpata nahi\b", "पता नहीं"),
    (r"\bnot sure\b", "पक्का नहीं"),
    (r"\bkaunsi\b", "कौन सी"),
    (r"\bkaun sa\b", "कौन सा"),
    (r"\bnaam yaad nahi\b", "नाम याद नहीं"),
    (r"\bshayad\b", "शायद"),
    (r"\bpakka\b", "पक्का"),
    (r"\bho sakta hai\b", "हो सकता है"),

    # Respiratory, neurological, GI & systemic symptom phrases
    (r"\bsaans lene mein dikkat ho rahi hai\b", "सांस लेने में दिक्कत हो रही है"),
    (r"\bsaans lene mein dikkat\b", "सांस लेने में दिक्कत"),
    (r"\bsaans lene mein takleef\b", "सांस लेने में तकलीफ"),
    (r"\bsaans phool rahi hai\b", "सांस फूल रही है"),
    (r"\bsaans phoolna\b", "सांस फूलना"),
    (r"\bdifficulty breathing\b", "सांस लेने में कठिनाई"),
    (r"\bshortness of breath\b", "सांस फूलना"),
    (r"\bsar bhari lag raha hai\b", "सिर में भारीपन लग रहा है"),
    (r"\bsir bhari lag raha hai\b", "सिर में भारीपन लग रहा है"),
    (r"\bsar bhari lag rahi hai\b", "सिर में भारीपन लग रहा है"),
    (r"\bsir bhari lag rahi hai\b", "सिर में भारीपन लग रहा है"),
    (r"\bsar bhari hai\b", "सिर में भारीपन है"),
    (r"\bsir bhari hai\b", "सिर में भारीपन है"),
    (r"\bsar mein bharipan hai\b", "सिर में भारीपन है"),
    (r"\bsir mein bharipan hai\b", "सिर में भारीपन है"),
    (r"\bsar mein bharipan\b", "सिर में भारीपन"),
    (r"\bsir mein bharipan\b", "सिर में भारीपन"),
    (r"\bsar bhari\b", "सिर भारी"),
    (r"\bsir bhari\b", "सिर भारी"),
    (r"\bhead heaviness\b", "सिर में भारीपन"),
    (r"\bheavy head\b", "सिर भारी"),
    (r"\bsar dukh raha hai\b", "सिर दुख रहा है"),
    (r"\bsir dukh raha hai\b", "सिर दुख रहा है"),
    (r"\bsar dard ho raha hai\b", "सिरदर्द हो रहा है"),
    (r"\bsir dard ho raha hai\b", "सिरदर्द हो रहा है"),
    (r"\bsar mein dard ho raha hai\b", "सिर में दर्द हो रहा है"),
    (r"\bsir mein dard ho raha hai\b", "सिर में दर्द हो रहा है"),
    (r"\bsar mein dard\b", "सिर में दर्द"),
    (r"\bsir mein dard\b", "सिर में दर्द"),
    (r"\bsar dard\b", "सिरदर्द"),
    (r"\bsir dard\b", "सिरदर्द"),
    (r"\bhead pain\b", "सिर दर्द"),
    (r"\bheadache\b", "सिरदर्द"),
    (r"\bpet mein dard ho raha hai\b", "पेट में दर्द हो रहा है"),
    (r"\bpet mein dard\b", "पेट में दर्द"),
    (r"\bpet dard\b", "पेट दर्द"),
    (r"\bstomach pain\b", "पेट दर्द"),
    (r"\bchakkar aa rahe hain\b", "चक्कर आ रहे हैं"),
    (r"\bchakkar aa raha hai\b", "चक्कर आ रहा है"),
    (r"\bchakkar aana lagta hai\b", "चक्कर आने लगते हैं"),
    (r"\bchakkar aana\b", "चक्कर आना"),
    (r"\bchakkar\b", "चक्कर"),
    (r"\bdizziness\b", "चक्कर आना"),
    (r"\bseene mein dard\b", "सीने में दर्द"),
    (r"\bchest pain\b", "सीने में दर्द"),
    (r"\bgale mein kharash\b", "गले में खराश"),
    (r"\bgale mein dard\b", "गले में दर्द"),
    (r"\bsore throat\b", "गले में खराश"),
    (r"\bulti aa rahi hai\b", "उल्टी आ रही है"),
    (r"\bulti ho rahi hai\b", "उल्टी हो रही है"),
    (r"\bulti\b", "उल्टी"),
    (r"\bvomiting\b", "उल्टी"),
    (r"\bji machlana\b", "जी मिचलाना"),
    (r"\bji machla raha hai\b", "जी मिचला रहा है"),
    (r"\bnausea\b", "जी मिचलाना"),
    (r"\bbadan dard\b", "शरीर में दर्द"),
    (r"\bsharir mein dard\b", "शरीर में दर्द"),
    (r"\bbody pain\b", "शरीर में दर्द"),
    (r"\bbody ache\b", "शरीर में दर्द"),
    (r"\bneend nahi aa rahi\b", "नींद नहीं आ रही"),
    (r"\bbhookh nahi lag rahi\b", "भूख नहीं लग रही"),
    (r"\bsukhi khansi\b", "सूखी खांसी"),
    (r"\bdry cough\b", "सूखी खांसी"),
    (r"\bsardi jukham\b", "सर्दी जुकाम"),
    (r"\bsardi lag rahi hai\b", "सर्दी लग रही है"),
    (r"\bthand lag rahi hai\b", "ठंड लग रही है"),
    (r"\bzukam\b", "जुकाम"),
    (r"\bjukham\b", "जुकाम"),
    (r"\bsardi\b", "सर्दी"),

    # Severity qualifiers
    (r"\bbahut zyada\b", "बहुत ज़्यादा"),
    (r"\bbohot zyada\b", "बहुत ज़्यादा"),
    (r"\bbahut tez\b", "बहुत तेज़"),
    (r"\bkaafi tez\b", "काफी तेज़"),
    (r"\bkam nahi hua hai\b", "कम नहीं हुआ है"),
    (r"\bkam nahi hua\b", "कम नहीं हुआ"),
    (r"\bthoda sa\b", "थोड़ा सा"),
    (r"\bthodi si\b", "थोड़ी सी"),
    (r"\bhalka sa\b", "हल्का सा"),
    (r"\bhalki si\b", "हल्की सी"),
    (r"\bthoda\b", "थोड़ा"),
    (r"\bhalka\b", "हल्का"),
    (r"\bmild\b", "हल्का"),
    (r"\bmoderate\b", "मध्यम"),
    (r"\bsevere\b", "गंभीर"),
    (r"\bbahut\b", "बहुत"),
    (r"\bbohot\b", "बहुत"),
    (r"\bkaafi\b", "काफी"),
    (r"\bzyada\b", "ज़्यादा"),
    (r"\btez\b", "तेज़"),
    (r"\bkam\b", "कम"),

    # Duration & onset expressions
    (r"\bkal raat se\b", "बीती रात से"),
    (r"\bkal subah se\b", "बीते कल सुबह से"),
    (r"\bkal shaam se\b", "बीते कल शाम से"),
    (r"\bkal se\b", "बीते कल से"),
    (r"\byesterday\b", "बीते कल"),
    (r"\bparso se\b", "दो दिन पहले से"),
    (r"\baaj subah se\b", "आज सुबह से"),
    (r"\bsubah se\b", "सुबह से"),
    (r"\braat se\b", "रात से"),
    (r"\braat mein\b", "रात में"),
    (r"\bek din se\b", "एक दिन से"),
    (r"\bek dino se\b", "एक दिन से"),
    (r"\bdo din se\b", "दो दिन से"),
    (r"\bdo dino se\b", "दो दिनों से"),
    (r"\bdo dinon se\b", "दो दिनों से"),
    (r"\bteen din se\b", "तीन दिन से"),
    (r"\bteen dino se\b", "तीन दिनों से"),
    (r"\bchar din se\b", "चार दिन से"),
    (r"\bchar dino se\b", "चार दिनों से"),
    (r"\bpanch din se\b", "पांच दिन से"),
    (r"\bpaanch din se\b", "पांच दिन से"),
    (r"\bpanch dino se\b", "पांच दिनों से"),
    (r"\bchhe din se\b", "छह दिन से"),
    (r"\bsaat din se\b", "सात दिन से"),
    (r"\bek hafte se\b", "एक हफ्ते से"),
    (r"\bdo hafte se\b", "दो हफ्ते से"),
    (r"\bek saptah se\b", "एक सप्ताह से"),
    (r"\bdo saptah se\b", "दो सप्ताह से"),
    (r"\bek mahine se\b", "एक महीने से"),
    (r"\bek mahina se\b", "एक महीने से"),
    (r"\bdo mahine se\b", "दो महीने से"),
    (r"\bone day\b", "1 दिन"),
    (r"\btwo days\b", "2 दिन"),
    (r"\bthree days\b", "3 दिन"),
    (r"\bfour days\b", "4 दिन"),
    (r"\bfive days\b", "5 दिन"),
    (r"\bsix days\b", "6 दिन"),
    (r"\bseven days\b", "7 दिन"),
    (r"\bfor (\d+) days\b", r"\1 दिनों से"),
    (r"\bfor (\d+) day\b", r"\1 दिन से"),
    (r"\blagatar\b", "लगातार"),
    (r"\bkabhi kabhi\b", "कभी-कभी"),
    (r"\baaj\b", "आज"),
    (r"\bsubah\b", "सुबह"),
    (r"\bshaam\b", "शाम"),
    (r"\braat\b", "रात"),

    # Verbs, negation & auxiliary clauses
    (r"\bnahi ho raha hai\b", "नहीं हो रहा है"),
    (r"\bnahi ho rahi hai\b", "नहीं हो रही है"),
    (r"\bnahi aa raha hai\b", "नहीं आ रहा है"),
    (r"\bnahi aa rahe hain\b", "नहीं आ रहे हैं"),
    (r"\bnahi lag rahi hai\b", "नहीं लग रही है"),
    (r"\bnahi lag raha hai\b", "नहीं लग रहा है"),
    (r"\bnahi li hai\b", "नहीं ली है"),
    (r"\bnahi liya hai\b", "नहीं लिया है"),
    (r"\bnahi khaya\b", "नहीं खाया"),
    (r"\bnahi li\b", "नहीं ली"),
    (r"\bnahi liya\b", "नहीं लिया"),
    (r"\bnahi hua\b", "नहीं हुआ"),
    (r"\bnahi hai\b", "नहीं है"),
    (r"\bho raha hai\b", "हो रहा है"),
    (r"\bho rahi hai\b", "हो रही है"),
    (r"\bho rahe hain\b", "हो रहे हैं"),
    (r"\baa raha hai\b", "आ रहा है"),
    (r"\baa rahi hai\b", "आ रही है"),
    (r"\baa rahe hain\b", "आ रहे हैं"),
    (r"\bchakkar aana lagta hai\b", "चक्कर आते हैं"),
    (r"\blag raha hai\b", "लग रहा है"),
    (r"\blag rahi hai\b", "लग रही है"),
    (r"\blag rahe hain\b", "लग रहे हैं"),
    (r"\blagta hai\b", "लगता है"),
    (r"\bkhada hota hoon\b", "खड़ा होता हूँ"),
    (r"\bkhadi hoti hoon\b", "खड़ी होती हूँ"),
    (r"\bhota hoon\b", "होता हूँ"),
    (r"\bjab\b", "जब"),
    (r"\bkhayi hai\b", "खाई है"),
    (r"\bkhaya hai\b", "खाया है"),
    (r"\bkha li hai\b", "खा ली है"),
    (r"\bhua tha\b", "हुआ था"),
    (r"\bhui thi\b", "हुई थी"),
    (r"\bli thi\b", "ली थी"),
    (r"\bli hai\b", "ली है"),
    (r"\bliya hai\b", "लिया है"),
    (r"\bpiya hai\b", "पिया है"),
    (r"\bchal raha hai\b", "चल रहा है"),
    (r"\bbhi hai\b", "भी है"),
    (r"\bhi hai\b", "ही है"),
    (r"\bkal\b", "बीते कल"),
    (r"\bsaal\b", "साल"),

    # Core vocabulary & English medical loanwords
    (r"\bbukhar\b", "बुखार"),
    (r"\bbhukar\b", "बुखार"),
    (r"\bfever\b", "बुखार"),
    (r"\bkhansi\b", "खांसी"),
    (r"\bkhasi\b", "खांसी"),
    (r"\bcough\b", "खांसी"),
    (r"\bkamzori\b", "कमजोरी"),
    (r"\bweakness\b", "कमजोरी"),
    (r"\bthakan\b", "थकान"),
    (r"\bfatigue\b", "थकान"),
    (r"\bdard\b", "दर्द"),
    (r"\bpain\b", "दर्द"),
    (r"\bdikkat\b", "दिक्कत"),
    (r"\btakleef\b", "तकलीफ"),
    (r"\bpareshaani\b", "परेशानी"),
    (r"\ballergies\b", "एलर्जी"),
    (r"\ballergy\b", "एलर्जी"),
    (r"\bdawai\b", "दवाई"),
    (r"\bdawa\b", "दवा"),
    (r"\bmedicine\b", "दवा"),
    (r"\bgoli\b", "गोली"),
    (r"\btablet\b", "टैबलेट"),
    (r"\bpaani\b", "पानी"),
    (r"\bpani\b", "पानी"),
    (r"\bkhana\b", "खाना"),
    (r"\bkhaney\b", "खाने"),
    (r"\bmere\b", "मेरे"),
    (r"\bmeri\b", "मेरी"),
    (r"\bmera\b", "मेरा"),
    (r"\bmujhe\b", "मुझे"),
    (r"\bmujhko\b", "मुझको"),
    (r"\bmaine\b", "मैंने"),
    (r"\bi have\b", "मुझे"),
    (r"\bnaam\b", "नाम"),
    (r"\bsar\b", "सिर"),
    (r"\bsir\b", "सिर"),
    (r"\bpet\b", "पेट"),
    (r"\bgale\b", "गले"),
    (r"\bgala\b", "गला"),
    (r"\bkamar\b", "कमर"),
    (r"\bghutne\b", "घुटने"),
    (r"\bseena\b", "सीना"),
    (r"\baankh\b", "आंख"),
    (r"\baankhon\b", "आंखों"),
    (r"\bkaan\b", "कान"),
    (r"\bnaak\b", "नाक"),
    (r"\bhaath\b", "हाथ"),
    (r"\bpair\b", "पैर"),
    (r"\bsaans\b", "सांस"),
    (r"\bdinon\b", "दिनों"),
    (r"\bdino\b", "दिनों"),
    (r"\bdin\b", "दिन"),
    (r"\bdays\b", "दिन"),
    (r"\bday\b", "दिन"),
    (r"\bhafte\b", "हफ्ते"),
    (r"\bweeks\b", "हफ्ते"),
    (r"\bweek\b", "हफ्ता"),
    (r"\bmahine\b", "महीने"),
    (r"\bghante\b", "घंटे"),
    (r"\bbaar\b", "बार"),
    (r"\bnahi\b", "नहीं"),
    (r"\bkoi\b", "कोई"),
    (r"\bkuch\b", "कुछ"),
    (r"\baur\b", "और"),
    (r"\bpar\b", "लेकिन"),
    (r"\blekin\b", "लेकिन"),
    (r"\bmagar\b", "मगर"),
    (r"\bsirf\b", "सिर्फ"),
    (r"\bbas\b", "बस"),
    (r"\bbhi\b", "भी"),
    (r"\bmein\b", "में"),
    (r"\bme\b", "में"),
    (r"\bse\b", "से"),
    (r"\bke baad\b", "के बाद"),
    (r"\bke saath\b", "के साथ"),
    (r"\bpehle\b", "पहले"),
    (r"\babhi\b", "अभी"),
    (r"\bphir\b", "फिर"),
    (r"\bya\b", "या"),
    (r"\bhai\b", "है"),
    (r"\bhain\b", "हैं"),
    (r"\btha\b", "था"),
    (r"\bthi\b", "थी"),
    (r"\bdo\b", "दो"),
    (r"\bteen\b", "तीन"),
    (r"\bchar\b", "चार"),
    (r"\bpanch\b", "पांच"),
    (r"\bpaanch\b", "पांच"),
    (r"\bchhe\b", "छह"),
    (r"\bsaat\b", "सात"),
    (r"\baath\b", "आठ"),
    (r"\bnau\b", "नौ"),
    (r"\bdas\b", "दस"),
    (r"\bek\b", "एक"),
]


def _protect_clinical_entities(text: str) -> Tuple[str, Dict[str, str]]:
    """
    Replaces patient names, ISO/slash dates, temperatures, and drug names+dosages
    with opaque tokens prior to Hinglish normalization so they remain verbatim.
    """
    tokens: Dict[str, str] = {}
    protected = text

    def _stash(match: re.Match) -> str:
        key = f"__ENT{len(tokens)}__"
        tokens[key] = match.group(0)
        return key

    # 1. Patient name immediately after "mera naam / my name is / naam" (name capture stays case-sensitive!)
    def _stash_name(match: re.Match) -> str:
        prefix = match.group(1)
        name = match.group(2)
        key = f"__ENT{len(tokens)}__"
        tokens[key] = name
        return f"{prefix}{key}"

    protected = re.sub(
        r"\b((?:[Mm]era\s+[Nn]aam|[Mm]y\s+[Nn]ame\s+[Ii]s|[Nn]aam)\s+)([A-Z][a-zA-Z'-]{1,30}(?:\s+[A-Z][a-zA-Z'-]{1,30})?)(?=\s+(?:hai|is)\b|[.,]|$)",
        _stash_name,
        protected,
    )

    # 2. ISO / numeric dates (e.g. 2026-11-26, 26/11/2026)
    protected = re.sub(r"\b\d{4}-\d{2}-\d{2}\b|\b\d{1,2}/\d{1,2}/\d{2,4}\b", _stash, protected)

    # 3. Temperatures (e.g. 102°F, 99.5 F, 38.4°C)
    protected = re.sub(r"\b\d{2,3}(?:\.\d+)?\s*°?\s*[FC]\b", _stash, protected)

    # 4. Medication names (case-insensitive) + optional numeric dosage
    med_names = (
        r"Paracetamol|Crocin|Dolo|Calpol|Ibuprofen|Combiflam|Azithromycin|Amoxicillin|"
        r"Cetirizine|Allegra|Pan-?D|Pantoprazole|Metformin|Aspirin|ORS|Montelukast|Augmentin"
    )
    protected = re.sub(
        rf"\b(?:{med_names})(?:\s+\d+(?:\.\d+)?\s*(?:mg|ml|mcg|g|tab|tablets?))?\b",
        _stash,
        protected,
        flags=re.IGNORECASE,
    )
    # Standalone dosage units like "500 mg"
    protected = re.sub(r"\b\d+(?:\.\d+)?\s*(?:mg|ml|mcg|g)\b", _stash, protected, flags=re.IGNORECASE)

    return protected, tokens


def _restore_entities(text: str, tokens: Dict[str, str]) -> str:
    out = text
    for key, val in tokens.items():
        out = out.replace(key, val)
    return out


def normalize_hinglish_to_hindi(text: str) -> str:
    """
    Context-aware Hinglish-to-Devanagari normalizer strictly for internal NLLB-200 input.
    Protects patient names, dates, temperatures, and medication dosages verbatim while
    converting conversational Hinglish syntax, severity, duration, negation, and
    uncertainty phrases into clean Hindi without inventing unstated clinical terms.
    """
    protected, tokens = _protect_clinical_entities(text)
    out = protected
    for pattern, repl in HINGLISH_PHRASE_RULES:
        out = re.sub(pattern, repl, out, flags=re.IGNORECASE)
    out = out.replace("परसों से", "दो दिन पहले से")
    restored = _restore_entities(out, tokens)
    with_subj = supply_first_person_hindi_context(restored)
    # Use Devanagari danda '।' for sentence endings (not decimals/dates) so hin_Deva NLLB decodes idiomatically
    return re.sub(r"(?<!\d)\.(?!\d)", "।", with_subj)


_EXPLICIT_SUBJECT_PATTERN = re.compile(
    r"(?:^|\s)(?:मैं|मैंने|मुझे|मुझको|मेरा|मेरी|मेरे|हम|हमें|हमने|वह|वे|उसने|उसे|उसको|"
    r"उन्होंने|उनको|उसकी|उसका|उनका|आप|तुम|भाई|बहन|माँ|माता|पिता|पापा|मम्मी|बेटा|बेटी|"
    r"बच्चा|बच्चे|मरीज|रोगी|डॉक्टर|पति|पत्नी|मेरा नाम|[A-Z][a-z]+(?:\s+है|\s+को))(?=\s|$)"
)

_THIRD_PERSON_RAW_PATTERN = re.compile(
    r"\b(?:he|she|they|him|her|his|their|brother|sister|mother|father|husband|wife|son|daughter|"
    r"child|patient|friend|woh|wo|usne|use|usko|unhone|unko|uski|uska|unki|unke|bhai|behen|"
    r"maa|pita|papa|mummy|beta|beti|bacha|bachcha|mareez)\b"
    r"|वह|वे|उसने|उसे|उसको|उन्होंने|उनको|उसकी|उसका|उनका|उनकी|भाई|बहन|माँ|माता|पिता|बेटा|बेटी|मरीज|रोगी",
    re.IGNORECASE,
)


def has_explicit_third_person_referent(text: str) -> bool:
    """Returns True when the patient is explicitly speaking about another person."""
    return bool(_THIRD_PERSON_RAW_PATTERN.search(text))


def supply_first_person_hindi_context(hindi_text: str) -> str:
    """
    Supplies implicit first-person pronouns ('मैंने' / 'मुझे') ONLY in pro-dropped Hindi clauses
    that lack an explicit grammatical subject and lack any third-person referent.
    This prevents NLLB-200 from hallucinating 'he' / 'she' / 'they' on first-person speech.
    """
    parts = re.split(r"(\s*(?:[.,;।?!]|(?:\s+(?:और|लेकिन|पर|मगर)\s+))\s*)", hindi_text)
    if len(parts) == 1:
        parts = [hindi_text]

    rebuilt: List[str] = []
    for idx, part in enumerate(parts):
        # Preserve separators as-is
        if idx % 2 == 1 or not part.strip():
            rebuilt.append(part)
            continue

        cl = part.strip()
        # Require a finite/aspectual verb or copula so standalone noun fragments stay untouched
        has_predicate = bool(
            re.search(
                r"(?:है|हैं|था|थी|थे|हुआ|हुई|हुए|रहा|रही|रहे|ली|लिया|खाई|खाया|पिया|पता|याद|आते|लगते)",
                cl,
            )
        )
        if not has_predicate or _EXPLICIT_SUBJECT_PATTERN.search(cl) or has_explicit_third_person_referent(cl):
            rebuilt.append(part)
            continue

        # Decide ergative 'मैंने' (ingestion/action) vs dative 'मुझे' (symptom/experience/memory)
        # Check for non-dative 'मैंने' predicates vs symptom states
        is_ingestion_clause = bool(
            re.search(r"(?:^|\s)(?:ली|लिया|खाई|खाया|पिया|पी|दिया|किया|नहीं ली|नहीं लिया|नहीं खाई|नहीं खाया)(?:\s|$|[.,;।?!])", cl)
        ) and not bool(re.search(r"(?:बुखार|दर्द|सिरदर्द|खांसी|चक्कर|सर्दी|जुकाम|दिक्कत|तकलीफ|कमजोरी|थकान)", cl))
        pronoun = "मैंने" if is_ingestion_clause else "मुझे"

        # Insert pronoun cleanly after optional leading modal adverb ("शायद ...")
        adv_match = re.match(r"^(शायद|लगता है|कल|बीते कल|आज|अभी)\s+(.*)$", cl)
        if adv_match and adv_match.group(1) == "शायद":
            fixed = f"{adv_match.group(1)} {pronoun} {adv_match.group(2)}"
        else:
            fixed = f"{pronoun} {cl}"

        leading_ws = part[: len(part) - len(part.lstrip())]
        trailing_ws = part[len(part.rstrip()) :]
        rebuilt.append(f"{leading_ws}{fixed}{trailing_ws}")

    return "".join(rebuilt)


_EXPLICIT_HEAD_QUALIFIERS = re.compile(
    r"\b(?:sar\s+dard|sir\s+dard|sar\s+mein\s+dard|sir\s+mein\s+dard|sar\s+dukh|sir\s+dukh|"
    r"headache|head\s+pain|head\s+heaviness|heavy\s+head|sar\s+bhari|sir\s+bhari|"
    r"bharipan|chakkar|dizziness|sardi)\b|सिरदर्द|सिर\s*में?\s*दर्द|सिर\s*भारी|भारीपन|चक्कर",
    re.IGNORECASE,
)

_DURATION_ENGLISH_MAP: List[Tuple[str, str]] = [
    (r"\bek din se\b|\bek dino se\b|\bone day\b", "for one day"),
    (r"\bdo din se\b|\bdo dino se\b|\bdo dinon se\b|\btwo days\b", "for two days"),
    (r"\bteen din se\b|\bteen dino se\b|\bthree days\b", "for three days"),
    (r"\bchar din se\b|\bchar dino se\b|\bfour days\b", "for four days"),
    (r"\bpanch din se\b|\bpaanch din se\b|\bpanch dino se\b|\bfive days\b", "for five days"),
    (r"\bkal subah se\b", "since yesterday morning"),
    (r"\bkal raat se\b", "since last night"),
    (r"\bkal se\b|\byesterday\b", "since yesterday"),
    (r"\bparso se\b", "since the day before yesterday"),
    (r"\baaj subah se\b|\bsubah se\b", "since this morning"),
]


def _render_neutral_head_clause(clause: str, target_lang: str = "en") -> str:
    """Renders an ambiguous head-related Hinglish clause conservatively without guessing symptoms."""
    lower = clause.lower()
    has_also = bool(re.search(r"\bbhi\b", lower))
    dur_en = ""
    for pat, label in _DURATION_ENGLISH_MAP:
        if re.search(pat, lower):
            dur_en = f" {label}"
            break
    if not dur_en:
        m = re.search(r"\b(\d+)\s*(?:din|dino|dinon|day|days)\s*(?:se)?\b", lower)
        if m:
            n = m.group(1)
            dur_en = f" for {n} {'day' if n == '1' else 'days'}"

    if target_lang == "hi":
        also_hi = "भी " if has_also else ""
        return (
            f"सिर से संबंधित कोई लक्षण {also_hi}बताया गया है, लेकिन सटीक समस्या स्पष्ट नहीं है "
            f"(मूल कथन: \"{clause.strip()}\")"
        )

    verb_phrase = "have also been experiencing" if has_also else "am experiencing"
    return (
        f"I {verb_phrase} something involving my head{dur_en}, "
        f"but the exact symptom is unclear [clinician clarification needed for: \"{clause.strip()}\"]."
    )


def analyze_hinglish_clauses(raw_text: str, target_lang: str = "en") -> Tuple[List[dict], List[UnclearSpan]]:
    """
    Splits Hinglish input into clauses and identifies ambiguous phrases that must NOT
    pass through free-text NLLB decoding as guessed symptoms (e.g., ambiguous 'sar/sir').
    Returns (clauses, unclear_spans) where each clause dict specifies:
      {'raw': str, 'is_ambiguous': bool, 'neutral_text': Optional[str], 'normalized_hi': str}
    """
    raw_clauses = [c.strip() for c in re.split(r"(?<=[.,;।?!])\s+|,\s*", raw_text.strip()) if c.strip()]
    clauses: List[dict] = []
    spans: List[UnclearSpan] = []

    for cl in raw_clauses:
        cl_no_punct = cl.rstrip(".,;।?!")
        cl_lower = cl_no_punct.lower()
        has_sar = bool(re.search(r"\b(?:sar|sir)\b|सिर", cl_lower))
        is_ambig_sar = has_sar and not bool(_EXPLICIT_HEAD_QUALIFIERS.search(cl_lower))

        if is_ambig_sar:
            neutral = _render_neutral_head_clause(cl_no_punct, target_lang=target_lang)
            clauses.append(
                {
                    "raw": cl,
                    "is_ambiguous": True,
                    "neutral_text": neutral,
                    "normalized_hi": cl_no_punct,
                }
            )
            spans.append(
                UnclearSpan(
                    phrase=cl_no_punct,
                    reason=(
                        f"Ambiguous phrase '{cl_no_punct}' mentions head ('sar/sir') without specifying a clear symptom "
                        "(e.g., headache pain, heaviness, dizziness, or cold); withheld from symptom guessing."
                    ),
                    suggestion="Confirm directly with the patient what sensation they mean.",
                )
            )
        else:
            clauses.append(
                {
                    "raw": cl,
                    "is_ambiguous": False,
                    "neutral_text": None,
                    "normalized_hi": normalize_hinglish_to_hindi(cl),
                }
            )

        # Link uncertain medication or general uncertainty phrases cleanly to exact clause
        if re.search(r"\b(?:shayad|pakka nahi|pata nahi|yaad nahi|not sure|confirm nahi)\b|शायद|पता नहीं|याद नहीं", cl_lower):
            spans.append(
                UnclearSpan(
                    phrase=cl_no_punct,
                    reason=f"Patient expressed uncertainty in '{cl_no_punct}'.",
                    suggestion="Clarify directly with the patient during consultation.",
                )
            )

    return clauses, spans


def detect_hinglish_ambiguities(raw_text: str) -> List[UnclearSpan]:
    """
    Detects ambiguous Hinglish phrasing or uncertainty markers linked to the exact original phrase
    so the UI and clinician are warned rather than guessing symptoms.
    """
    _, spans = analyze_hinglish_clauses(raw_text)
    return spans
