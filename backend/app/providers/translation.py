from __future__ import annotations
import importlib.util
import os
import re
import threading
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import List, Optional, Tuple, Literal
from ..schemas import ConfidenceLevel, UnclearSpan
from ..language_registry import get_language_or_default
from .hinglish import (
    analyze_hinglish_clauses,
    has_explicit_third_person_referent,
    normalize_hinglish_to_hindi,
    supply_first_person_hindi_context,
)


@dataclass
class TranslationResult:
    translated_text: str
    source_language: str
    target_language: str
    provider_used: str
    model_id: Optional[str]
    translation_failed: bool
    error_message: Optional[str]
    confidence: ConfidenceLevel
    uncertainty_notes: str
    unclear_spans: List[UnclearSpan]


# Flores-200 language codes used by facebook/nllb-200-distilled-600M
NLLB_LANG_MAP = {
    "as": "asm_Beng",
    "bn": "ben_Beng",
    "hi": "hin_Deva",
    "en": "eng_Latn",
    "gu": "guj_Gujr",
    "kn": "kan_Knda",
    "ks": "kas_Arab",
    "mai": "mai_Deva",
    "ml": "mal_Mlym",
    "mni": "mni_Beng",
    "mr": "mar_Deva",
    "ne": "npi_Deva",
    "or": "ory_Orya",
    "pa": "pan_Guru",
    "sa": "san_Deva",
    "sat": "sat_Olck",
    "sd": "snd_Arab",
    "ta": "tam_Taml",
    "te": "tel_Telu",
    "ur": "urd_Arab",
    "ar": "arb_Arab",
    "fr": "fra_Latn",
    "es": "spa_Latn",
    "de": "deu_Latn",
    "ja": "jpn_Jpan",
    "zh": "zho_Hans",
    "pt": "por_Latn",
    "ru": "rus_Cyrl",
}

DEMO_CLINICAL_TRANSLATIONS = {
    ("as", "en"): [
        (
            "মোৰ যোৱা তিনিদিন ধৰি জ্বৰ আৰু গা বিষ হৈ আছে।",
            "I have been having fever and body ache for the last three days.",
        ),
        (
            "অলপ কাহো আছে কিন্তু উশাহ লোৱাত কষ্ট হোৱা নাই।",
            "There is a mild cough, but I do not have difficulty breathing.",
        ),
        (
            "মই আগতে পেৰাচিটামল দুবাৰ খাইছিলোঁ।",
            "I took paracetamol twice earlier.",
        ),
        (
            "মোৰ কিবা এলাৰ্জী আছে নেকি সেইটো মনত নাই।",
            "I do not remember if I have any allergies.",
        ),
    ],
    ("bn", "hi"): [
        (
            "গত পাঁচ দিন ধরে খাওয়ার পরে আমার পেটের উপরের দিকে ব্যথা হচ্ছে এবং সকালে হালকা মাথা ঘোরছে।",
            "पिछले पांच दिनों से खाना खाने के बाद मेरे पेट के ऊपरी हिस्से में दर्द हो रहा है और सुबह हल्का चक्कर आ रहा है।",
        ),
        (
            "আমি আগে কোনো ওষুধ খাইনি।",
            "मैंने पहले कोई दवा नहीं ली है।",
        ),
        (
            "আমার কোনো ওষুধের অ্যালার্জি জানা নেই।",
            "मुझे किसी दवा से एलर्जी की जानकारी नहीं है।",
        ),
    ],
    ("bn", "en"): [
        (
            "গত পাঁচ দিন ধরে খাওয়ার পরে আমার পেটের উপরের দিকে ব্যথা হচ্ছে এবং সকালে হালকা মাথা ঘোরছে।",
            "For the past five days, I have upper stomach pain after eating and mild morning dizziness.",
        ),
        (
            "আমি আগে কোনো ওষুধ খাইনি।",
            "I have not taken any medicine before this.",
        ),
        (
            "আমার কোনো ওষুধের অ্যালার্জি জানা নেই।",
            "I have no known medicine allergies.",
        ),
    ],
    ("hi", "en"): [
        (
            "पिछले चार दिनों से मुझे सुबह उठने पर तेज सिरदर्द और कमजोरी महसूस हो रही है।",
            "For the past four days, I have been feeling severe headache and weakness upon waking up in the morning.",
        ),
        (
            "मैंने कोई दवा नहीं ली है और मुझे किसी दवा से एलर्जी नहीं है।",
            "I have not taken any medication and I have no known drug allergies.",
        ),
    ],
    ("hinglish", "en"): [
        (
            "Mujhe three days se fever aur body pain ho raha hai. Kal se cough bhi hai. Maine paracetamol li hai aur koi allergy nahi hai.",
            "I have been having fever and body pain for three days. I also have a cough since yesterday. I took paracetamol and have no known allergies.",
        ),
    ],
}


def _normalize_hinglish_to_hindi(text: str) -> str:
    """Delegates to contextual Hinglish-to-Hindi normalizer preserving entities verbatim."""
    return normalize_hinglish_to_hindi(text)

# Only genuinely imprecise or clinically ambiguous colloquial Indic expressions belong here;
# standard medical terms (e.g. बुखार, सिरदर्द, खांसी, জ্বৰ) must NEVER trigger false ambiguity alerts.
INDIC_TOKEN_GLOSSARY = {
    "গা বিষ": ("body ache", "Colloquial Assamese term 'গা বিষ' (ga bikh); clarify exact body pain location and severity"),
    "মাথা ঘোরছে": ("dizziness", "Bengali 'মাথা ঘোরছে' — clarify spinning vertigo vs lightheadedness"),
}


def _hf_model_cached(repo_id: str) -> bool:
    if importlib.util.find_spec("huggingface_hub") is None:
        return False
    try:
        from huggingface_hub import snapshot_download  # type: ignore

        snapshot_download(repo_id=repo_id, local_files_only=True)
        return True
    except Exception:
        return False


def detect_translation_runtime() -> dict:
    nllb_repo = os.getenv("MEDLINGO_NLLB_MODEL", "facebook/nllb-200-distilled-600M")
    has_transformers = importlib.util.find_spec("transformers") is not None
    has_torch = importlib.util.find_spec("torch") is not None
    nllb_cached = has_transformers and has_torch and _hf_model_cached(nllb_repo)
    indic_trans_path = os.getenv("INDIC_TRANS2_MODEL_PATH", "").strip()
    return {
        "nllb_200_available": has_transformers and has_torch,
        "nllb_model_cached": nllb_cached,
        "nllb_repo": nllb_repo,
        "indic_trans2": bool(indic_trans_path and os.path.exists(indic_trans_path)),
        "openai_api_key": bool(os.getenv("OPENAI_API_KEY", "").strip()),
    }


def _extract_unclear_spans(text: str) -> List[UnclearSpan]:
    """
    Flags ONLY genuinely ambiguous, colloquial, or uncertain clinical expressions.
    Does not flag standard medical terms (e.g. बुखार, सिरदर्द, खांसी, कमजोरी).
    """
    spans: List[UnclearSpan] = []
    seen: set[str] = set()

    for token, (gloss, reason) in INDIC_TOKEN_GLOSSARY.items():
        if token in text and token not in seen:
            seen.add(token)
            spans.append(
                UnclearSpan(
                    phrase=token,
                    reason=reason,
                    suggestion=f"Clarify '{gloss}' details directly with patient.",
                )
            )

    # Flag genuine Hindi uncertainty markers (e.g. शायद, पक्का याद नहीं, पक्का नहीं पता)
    for m in re.finditer(r"(?:शायद|पक्का\s+(?:याद\s+नहीं|नहीं\s+पता)|याद\s+नहीं\s+है)", text):
        phrase = m.group(0).strip()
        if phrase not in seen:
            seen.add(phrase)
            spans.append(
                UnclearSpan(
                    phrase=phrase,
                    reason="Patient expressed uncertainty in Hindi statement",
                    suggestion="Confirm exact symptom, medication, or allergy detail directly with patient.",
                )
            )

    # Flag standalone ambiguous Hindi 'सिर' only when NOT qualified by दर्द/भारी/चक्कर/घूम
    if re.search(r"सिर", text) and not re.search(r"सिरदर्द|सिर\s*(?:में\s*)?दर्द|सिर\s*भारी|सिर\s*दुख|चक्कर|घूम", text):
        phrase = "सिर"
        if phrase not in seen:
            seen.add(phrase)
            spans.append(
                UnclearSpan(
                    phrase=phrase,
                    reason="Ambiguous reference to 'सिर' (head) without clear pain, heaviness, or dizziness qualifier",
                    suggestion="Clarify whether patient means headache, head heaviness, dizziness, or cold.",
                )
            )

    return spans


_INDIC_TO_ASCII_DIGITS = str.maketrans("०१२३४५६७८९০১২৩৪৫৬৭৮৯", "01234567890123456789")
_DIGIT_CHAR_CLASS = {
    "0": "[0०০]",
    "1": "[1१১]",
    "2": "[2२২]",
    "3": "[3३৩]",
    "4": "[4४৪]",
    "5": "[5५৫]",
    "6": "[6६৬]",
    "7": "[7७৭]",
    "8": "[8८৮]",
    "9": "[9९৯]",
    ".": r"\.",
}


def _to_ascii_digits(text: str) -> str:
    return text.translate(_INDIC_TO_ASCII_DIGITS)


def _num_regex(num_ascii: str) -> str:
    return "".join(_DIGIT_CHAR_CLASS.get(ch, re.escape(ch)) for ch in num_ascii)


def _extract_source_temperatures(source_text: str) -> List[Tuple[str, str]]:
    """Extracts explicit (numeric_value, canonical_unit '°F'|'°C') pairs from source text."""
    ascii_src = _to_ascii_digits(source_text)
    found: List[Tuple[str, str]] = []
    seen = set()
    patterns = [
        r"\b(\d+(?:\.\d+)?)\s*°\s*([FCfc])\b",
        r"\b(\d+(?:\.\d+)?)\s*(?:degrees?|डिग्री|ডিগ্ৰী|ডিগ্রি)\s*(Fahrenheit|फ़ारेनहाइट|फारेनहाइट|ফাৰেনহাইট|ফারেনহাইট|Celsius|सेल्सियस|চেলচিয়াছ|সেলসিয়াস|Centigrade)\b",
    ]
    for pat in patterns:
        for m in re.finditer(pat, ascii_src, flags=re.IGNORECASE):
            val = m.group(1)
            raw_unit = m.group(2).lower()
            unit = "°F" if raw_unit.startswith(("f", "फ़", "फ", "ফ")) else "°C"
            key = (val, unit)
            if key not in seen:
                seen.add(key)
                found.append(key)
    return found


def _enforce_temperature_and_entity_preservation(
    source_text: str,
    translated_text: str,
    preserve_dates_and_doses: bool = True,
) -> Tuple[str, List[str]]:
    """
    Prevents silent °F <-> °C unit conversions or garbled degree transliterations
    and restores any temperature, dosage, or calendar date dropped by neural translation.
    """
    out = translated_text.strip()
    notes: List[str] = []
    src_ascii = _to_ascii_digits(source_text)

    # 1. Temperature unit safety (°F vs °C)
    temps = _extract_source_temperatures(source_text)
    source_units = {u for _, u in temps}
    for val, unit in temps:
        n_pat = _num_regex(val)
        if unit == "°F" and "°C" not in source_units:
            wrong_pat = re.compile(
                rf"({n_pat})\s*(?:°\s*C\b|degrees?\s*(?:Celsius|Centigrade|C)\b|डिग्री\s*(?:सेल्सियस|फ़ारेनहाइट|फारेनहाइट)|ডিগ্ৰী\s*[^\s,।.!?\n]+|ডিগ্রি\s*[^\s,।.!?\n]+)",
                flags=re.IGNORECASE,
            )
            if wrong_pat.search(out):
                out = wrong_pat.sub(f"{val}°F", out)
                notes.append(f"Enforced exact temperature unit {val}°F to prevent silent °F/°C conversion or garbling.")
        elif unit == "°C" and "°F" not in source_units:
            wrong_pat = re.compile(
                rf"({n_pat})\s*(?:°\s*F\b|degrees?\s*(?:Fahrenheit|F)\b|डिग्री\s*(?:फ़ारेनहाइट|फारेनहाइट)|ডিগ্ৰী\s*ফাৰেন[^\s,।.!?\n]*|ডিগ্রি\s*ফারেন[^\s,।.!?\n]*)",
                flags=re.IGNORECASE,
            )
            if wrong_pat.search(out):
                out = wrong_pat.sub(f"{val}°C", out)
                notes.append(f"Enforced exact temperature unit {val}°C to prevent silent °C/°F conversion.")

        # If model dropped the temperature reading completely, append verbatim
        if not re.search(n_pat, out):
            out = f"{out} [Preserved temperature from original: {val}{unit}]".strip()
            notes.append(f"Restored dropped temperature {val}{unit} from original statement.")

    # 2. Check dropped dosages and explicit dates in intake translations
    if preserve_dates_and_doses:
        dropped_tokens: List[str] = []
        out_ascii = _to_ascii_digits(out).lower()

        for m in re.finditer(r"\b(\d+(?:\.\d+)?)\s*(mg|ml|mcg|iu)\b", src_ascii, flags=re.IGNORECASE):
            val, unit_str = m.group(1), m.group(2)
            if not re.search(rf"\b{re.escape(val)}\s*{re.escape(unit_str.lower())}\b", out_ascii):
                dropped_tokens.append(f"{val} {unit_str}")

        date_pat = (
            r"\b\d{4}-\d{2}-\d{2}\b|"
            r"\b\d{1,2}\s+(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec|"
            r"January|February|March|April|June|July|August|September|October|November|December|"
            r"नवंबर|नवम्बर|दिसंबर|নৱেম্বৰ|ডিচেম্বৰ|নভেম্বর|ডিসেম্বর)\b"
        )
        for m in re.finditer(date_pat, src_ascii, flags=re.IGNORECASE):
            tok = m.group(0).strip()
            day_or_iso = re.match(r"^\d{4}-\d{2}-\d{2}|\d{1,2}", tok)
            if day_or_iso and day_or_iso.group(0) not in out_ascii:
                dropped_tokens.append(tok)

        if dropped_tokens:
            unique_dropped = list(dict.fromkeys(dropped_tokens))
            out = f"{out} [Preserved clinical detail from original: {', '.join(unique_dropped)}]".strip()
            notes.append(f"Restored detail(s) dropped during translation: {', '.join(unique_dropped)}.")

    return out, notes


def _clean_english_translation(
    text: str,
    raw_source_text: str = "",
    enforce_first_person_if_no_third_person: bool = False,
) -> str:
    """
    Cleans SentencePiece contraction/punctuation spacing (e.g. "don 't" -> "don't")
    and applies a conservative first-person subject fallback ONLY when the original
    patient input contains zero third-person referents.
    """
    out = re.sub(r"\s+'(t|s|ve|re|ll|m|d)\b", r"'\1", text)
    out = re.sub(r"\s+([,.;:?!])", r"\1", out)
    out = re.sub(r"\s{2,}", " ", out).strip()

    if enforce_first_person_if_no_third_person and not has_explicit_third_person_referent(raw_source_text):
        # Conservative clause-level fallback when NLLB still guesses 'he/she' on pro-dropped self-report
        out = re.sub(r"\b(?:He's|She's)\s+had\b", "I've had", out)
        out = re.sub(r"\b(?:He's|She's)\s+got\b", "I have", out)
        out = re.sub(r"\b(?:He's|She's)\s+been\b", "I've been", out)
        out = re.sub(r"\b(?:He|She)\s+(took|had|has|was|felt|started|did|didn't|hasn't|haven't|haven)\b", lambda m: "I " + (
            "have" if m.group(1) == "has" else "haven't" if m.group(1) == "hasn't" else m.group(1)
        ), out)
        out = re.sub(r"\b(Maybe|Perhaps)\s+(?:he|she)\s+", r"\1 I ", out)
        out = re.sub(r"(?:^|(?<=[.!?]\s)|(?<=,\s))(?:he|she)\s+(took|had|has|didn't)\b", lambda m: "I " + ("have" if m.group(1) == "has" else m.group(1)), out)

    return out


class TranslationProvider(ABC):
    @abstractmethod
    def translate(self, text: str, source_lang: str, target_lang: str) -> TranslationResult:
        raise NotImplementedError


_NLLB_LOCK = threading.Lock()
_NLLB_STATE: dict = {}


class NLLB200TranslationProvider(TranslationProvider):
    """Local HuggingFace NLLB-200 neural translation provider (zero API keys)."""

    def __init__(self, model_id: Optional[str] = None) -> None:
        self.model_id = model_id or os.getenv("MEDLINGO_NLLB_MODEL", "facebook/nllb-200-distilled-600M")

    def _get_pipeline(self):
        import torch  # type: ignore
        from transformers import AutoModelForSeq2SeqLM, AutoTokenizer  # type: ignore

        allow_download = os.getenv("MEDLINGO_ALLOW_MODEL_DOWNLOAD", "false").lower() == "true"
        os.environ.setdefault("DISABLE_SAFETENSORS_CONVERSION", "1")
        with _NLLB_LOCK:
            if "model" not in _NLLB_STATE:
                try:
                    tokenizer = AutoTokenizer.from_pretrained(self.model_id, local_files_only=True)
                    model = AutoModelForSeq2SeqLM.from_pretrained(self.model_id, local_files_only=True)
                except Exception as cache_exc:
                    if not allow_download:
                        raise RuntimeError(
                            f"NLLB-200 weights for '{self.model_id}' are not in the local cache and "
                            "MEDLINGO_ALLOW_MODEL_DOWNLOAD is disabled. Run `python scripts/install_models.py --nllb-only` "
                            "or set MEDLINGO_ALLOW_MODEL_DOWNLOAD=true."
                        ) from cache_exc
                    tokenizer = AutoTokenizer.from_pretrained(self.model_id, local_files_only=False)
                    model = AutoModelForSeq2SeqLM.from_pretrained(self.model_id, local_files_only=False)
                device = "mps" if torch.backends.mps.is_available() else "cpu"
                model = model.to(device)
                model.eval()
                _NLLB_STATE["tokenizer"] = tokenizer
                _NLLB_STATE["model"] = model
                _NLLB_STATE["device"] = device
            return _NLLB_STATE["tokenizer"], _NLLB_STATE["model"], _NLLB_STATE["device"]

    def translate(self, text: str, source_lang: str, target_lang: str) -> TranslationResult:
        unclear = _extract_unclear_spans(text)
        src_nllb = NLLB_LANG_MAP.get(source_lang)
        tgt_nllb = NLLB_LANG_MAP.get(target_lang)
        if not src_nllb or not tgt_nllb:
            return TranslationResult(
                translated_text="",
                source_language=source_lang,
                target_language=target_lang,
                provider_used="nllb_200_unsupported_pair",
                model_id=self.model_id,
                translation_failed=True,
                error_message=f"Language pair {source_lang}->{target_lang} is not mapped for NLLB-200.",
                confidence="low",
                uncertainty_notes="Translation could not be completed for this language code.",
                unclear_spans=unclear,
            )

        try:
            import torch  # type: ignore

            tokenizer, model, device = self._get_pipeline()
            # Split into clean sentences/lines to preserve formatting and accuracy
            lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
            translated_lines: List[str] = []

            tokenizer.src_lang = src_nllb
            forced_bos = tokenizer.convert_tokens_to_ids(tgt_nllb)

            for line in lines:
                chunks = [c.strip() for c in re.split(r"(?<=[.!?।])\s+", line) if c.strip()]
                out_chunks: List[str] = []
                for chunk in chunks:
                    inputs = tokenizer(chunk, return_tensors="pt", truncation=True, max_length=512).to(device)
                    with torch.no_grad():
                        generated = model.generate(
                            **inputs,
                            forced_bos_token_id=forced_bos,
                            max_new_tokens=256,
                            num_beams=3,
                        )
                    decoded = tokenizer.batch_decode(generated, skip_special_tokens=True)[0].strip()
                    out_chunks.append(decoded)
                translated_lines.append(" ".join(out_chunks))

            final_text = "\n".join(translated_lines).strip()
            return TranslationResult(
                translated_text=final_text,
                source_language=source_lang,
                target_language=target_lang,
                provider_used=f"nllb_200_local_{device}",
                model_id=self.model_id,
                translation_failed=False,
                error_message=None,
                confidence="moderate",
                uncertainty_notes=(
                    "Translated locally by Python NLLB-200 neural model (Wispr Flow provides speech-to-text input only). "
                    "Limitation: general-domain NLLB-200 is not clinically fine-tuned; verify medical terms, dosages, and regional phrasing with the patient."
                ),
                unclear_spans=unclear,
            )
        except Exception as exc:
            return TranslationResult(
                translated_text="",
                source_language=source_lang,
                target_language=target_lang,
                provider_used="nllb_200_unavailable",
                model_id=self.model_id,
                translation_failed=True,
                error_message=str(exc),
                confidence="low",
                uncertainty_notes=(
                    f"Translation could not be completed ({exc}). "
                    "Run `python backend/scripts/install_models.py` to cache NLLB-200 locally or translate manually."
                ),
                unclear_spans=unclear,
            )


def translate_clinical_text(
    text: str,
    source_lang: str,
    target_lang: str,
    processing_mode: Literal["live", "demo"] = "live",
) -> TranslationResult:
    """
    Translates patient speech transcript separately from speech recognition.
    - Never uses hardcoded sample translations for live recordings.
    - When translation models are unavailable in live mode, explicitly flags `translation_failed=True`.
    """
    cleaned = text.strip()
    if not cleaned:
        return TranslationResult(
            translated_text="",
            source_language=source_lang,
            target_language=target_lang,
            provider_used="empty_input",
            model_id=None,
            translation_failed=True,
            error_message="No transcript text provided to translate.",
            confidence="low",
            uncertainty_notes="No source text available to translate.",
            unclear_spans=[],
        )

    unclear_spans = _extract_unclear_spans(cleaned)

    if source_lang == target_lang:
        return TranslationResult(
            translated_text=cleaned,
            source_language=source_lang,
            target_language=target_lang,
            provider_used="same_language_passthrough",
            model_id=None,
            translation_failed=False,
            error_message=None,
            confidence="high",
            uncertainty_notes="Source and clinician languages match.",
            unclear_spans=[],
        )

    effective_source = source_lang
    effective_target = target_lang
    model_input_text = cleaned
    hinglish_normalized = False
    hinglish_clauses = []

    if source_lang == "hinglish":
        effective_source = "hi"
        hinglish_clauses, ambig_spans = analyze_hinglish_clauses(cleaned, target_lang=target_lang)
        model_input_text = normalize_hinglish_to_hindi(cleaned)
        hinglish_normalized = True
        unclear_spans.extend(ambig_spans)
    elif source_lang == "hi" and target_lang == "en":
        # Supply implicit first-person subject only when pure Hindi self-report omits pronouns
        model_input_text = supply_first_person_hindi_context(cleaned.replace("परसों से", "दो दिन पहले से"))
    if target_lang == "hinglish":
        effective_target = "hi"

    # In DEMO MODE, check verified demo clinical translations first if matching exact demo script
    if processing_mode == "demo":
        pair = (source_lang, target_lang)
        if pair in DEMO_CLINICAL_TRANSLATIONS:
            translated = cleaned
            matched = 0
            for src_seg, tgt_seg in DEMO_CLINICAL_TRANSLATIONS[pair]:
                if src_seg in translated:
                    translated = translated.replace(src_seg, tgt_seg)
                    matched += 1
            if matched > 0:
                return TranslationResult(
                    translated_text=translated,
                    source_language=source_lang,
                    target_language=target_lang,
                    provider_used="demo_phrase_engine",
                    model_id="synthetic_demo_phrase_table",
                    translation_failed=False,
                    error_message=None,
                    confidence="moderate" if unclear_spans else "high",
                    uncertainty_notes="DEMO MODE (synthetic phrase table, not neural ML): Translated via preloaded demo phrase mapping.",
                    unclear_spans=unclear_spans,
                )

    # Same resolved NLLB language (e.g., Hinglish -> Hindi normalized view)
    if effective_source == effective_target:
        return TranslationResult(
            translated_text=model_input_text,
            source_language=source_lang,
            target_language=target_lang,
            provider_used="hinglish_hindi_normalizer" if hinglish_normalized else "same_language_passthrough",
            model_id=None,
            translation_failed=False,
            error_message=None,
            confidence="moderate" if hinglish_normalized else "high",
            uncertainty_notes=(
                "Code-switched Hinglish normalized to Hindi while preserving original dictated text verbatim."
                if hinglish_normalized
                else "Source and clinician languages match."
            ),
            unclear_spans=unclear_spans,
        )

    # Run genuine local NLLB-200 neural translation provider
    runtime = detect_translation_runtime()
    if runtime["nllb_200_available"]:
        # If Hinglish contains ambiguous clauses (e.g., ambiguous 'sar/sir'), translate non-ambiguous clauses
        # via NLLB-200 and insert neutral conservative wording for flagged clauses so NLLB cannot invent symptoms.
        if hinglish_normalized and any(c["is_ambiguous"] for c in hinglish_clauses):
            rendered_parts: List[str] = []
            provider = NLLB200TranslationProvider()
            used_provider = "nllb_200_local_cpu"
            used_model = provider.model_id
            for cl in hinglish_clauses:
                if cl["is_ambiguous"]:
                    rendered_parts.append(cl["neutral_text"])
                else:
                    cl_res = provider.translate(cl["normalized_hi"], effective_source, effective_target)
                    if cl_res.translation_failed:
                        if processing_mode == "live":
                            return cl_res
                        break
                    used_provider = cl_res.provider_used
                    used_model = cl_res.model_id
                    rendered_parts.append(cl_res.translated_text)
            if len(rendered_parts) == len(hinglish_clauses):
                ambig_phrases = "; ".join(f"'{s.phrase}'" for s in unclear_spans)
                joined = _clean_english_translation(
                    " ".join(rendered_parts).strip(),
                    raw_source_text=cleaned,
                    enforce_first_person_if_no_third_person=(effective_target == "en"),
                )
                return TranslationResult(
                    translated_text=joined,
                    source_language=source_lang,
                    target_language=target_lang,
                    provider_used=used_provider,
                    model_id=used_model,
                    translation_failed=False,
                    error_message=None,
                    confidence="moderate",
                    uncertainty_notes=(
                        f"Conservative clinical translation applied (Python NLLB-200 + Wispr Flow text input only). "
                        f"Clarification required for ambiguous/uncertain phrase(s): {ambig_phrases}."
                    ),
                    unclear_spans=unclear_spans,
                )

        nllb_res = NLLB200TranslationProvider().translate(model_input_text, effective_source, effective_target)
        if not nllb_res.translation_failed:
            nllb_res.source_language = source_lang
            nllb_res.target_language = target_lang
            if effective_target == "en":
                nllb_res.translated_text = _clean_english_translation(
                    nllb_res.translated_text,
                    raw_source_text=cleaned,
                    enforce_first_person_if_no_third_person=(source_lang in ("hi", "hinglish")),
                )
                # Fix known NLLB-200 Assamese clinical mistranslation where 'গা বিষ' (body ache) becomes 'nausea'
                if source_lang == "as" and "গা বিষ" in cleaned and "বমি" not in cleaned:
                    nllb_res.translated_text = re.sub(r"\bnausea\b", "body ache", nllb_res.translated_text, flags=re.IGNORECASE)
                    nllb_res.translated_text = re.sub(
                        r"\bsick of my stomach\b", "having body ache", nllb_res.translated_text, flags=re.IGNORECASE
                    )
                    nllb_res.uncertainty_notes = (
                        f"{nllb_res.uncertainty_notes} Corrected Assamese 'গা বিষ' (ga bikh) to 'body ache'."
                    )
            if unclear_spans:
                nllb_res.unclear_spans = unclear_spans
            guarded_text, guard_notes = _enforce_temperature_and_entity_preservation(
                source_text=cleaned,
                translated_text=nllb_res.translated_text,
                preserve_dates_and_doses=True,
            )
            nllb_res.translated_text = guarded_text
            if hinglish_normalized:
                ambig_note = (
                    f" Flagged {len(unclear_spans)} ambiguous/uncertain phrase(s) for clinician confirmation."
                    if unclear_spans
                    else ""
                )
                nllb_res.uncertainty_notes = (
                    "Hinglish statement normalized and translated by Python NLLB-200 (Wispr Flow supplies text input only). "
                    "Limitation: code-switched Hinglish terms can be mistranslated by general-domain models; verify nuances against original text."
                    + ambig_note
                )
            if guard_notes:
                nllb_res.uncertainty_notes = f"{nllb_res.uncertainty_notes} {' '.join(guard_notes)}".strip()
            return nllb_res
        if processing_mode == "live":
            return nllb_res

    # Demo mode fallback if NLLB-200 weights aren't downloaded
    if processing_mode == "demo":
        src_info = get_language_or_default(source_lang)
        tgt_info = get_language_or_default(target_lang)
        return TranslationResult(
            translated_text=(
                f"[Demo fallback ({src_info.name} → {tgt_info.name}) — Local NLLB-200 weights not cached]\n"
                f"Original text preserved: {cleaned}"
            ),
            source_language=source_lang,
            target_language=target_lang,
            provider_used="demo_fallback_no_model",
            model_id=None,
            translation_failed=True,
            error_message="Local translation model not cached.",
            confidence="low",
            uncertainty_notes="Local translation model weights are not cached; original statement preserved.",
            unclear_spans=unclear_spans,
        )

    return TranslationResult(
        translated_text="",
        source_language=source_lang,
        target_language=target_lang,
        provider_used="translation_unavailable",
        model_id=None,
        translation_failed=True,
        error_message="No local translation model available (install transformers/torch and cache NLLB-200).",
        confidence="low",
        uncertainty_notes="Translation could not be completed. Original transcript has been preserved.",
        unclear_spans=unclear_spans,
    )


def translate_care_instructions(
    instructions_raw: str,
    medications_verbatim: str,
    follow_up_date: str,
    clinic_contact: str,
    target_lang: str,
    source_lang: str = "en",
) -> Tuple[str, ConfidenceLevel, List[str]]:
    """
    Translates clinician-approved instructions into the patient's language while
    strictly preserving drug names, numbers, dosages, units, and dates verbatim.
    Uses local NLLB-200 when cached; clearly reports if translation model is unavailable.
    """
    lang = get_language_or_default(target_lang)
    warnings: List[str] = []

    inst_numbers = re.findall(
        r"\b\d+(?:\.\d+)?(?:\s*(?:°f|°c|mg|ml|mcg|g|days|day|times|hours|hr|tablet|tablets))?\b",
        instructions_raw,
        re.IGNORECASE,
    )
    med_numbers = re.findall(
        r"\b\d+(?:\.\d+)?(?:\s*(?:mg|ml|mcg|g|days|day|times|hours|hr|tablet|tablets))?\b",
        medications_verbatim,
        re.IGNORECASE,
    )

    if target_lang == "en":
        summary = (
            f"• Care Instructions: {instructions_raw.strip()}\n"
            f"• Clinician-Entered Medications (Exact): {medications_verbatim.strip() or 'None specified'}\n"
            f"• Follow-up Date: {follow_up_date.strip() or 'Not specified — ask clinic desk'}\n"
            f"• Clinic Contact: {clinic_contact.strip() or 'Not specified'}"
        )
        return summary, "high", warnings

    headers = {
        "as": {
            "care": "চিকিৎসকৰ পৰামৰ্শ",
            "meds": "চিকিৎসকে লিখা ঔষধ (অপৰিৱৰ্তিত)",
            "followup": "পৰৱৰ্তী সাক্ষাতৰ তাৰিখ",
            "contact": "ক্লিনিকৰ যোগাযোগ",
            "notice": "এইটো কেৱল চিকিৎসকে অনুমোদন কৰা নিৰ্দেশনাৰ সাৰাংশ। কোনো নতুন ঔষধ বা পৰিমাণ সলনি কৰা হোৱা নাই।",
        },
        "bn": {
            "care": "চিকিৎসকের অনুমোদিত নির্দেশাবলী",
            "meds": "চিকিৎসকের লেখা ওষুধ (অপরিবর্তিত)",
            "followup": "পরবর্তী সাক্ষাতের তারিখ",
            "contact": "ক্লিনিকের যোগাযোগ",
            "notice": "এটি চিকিৎসকের অনুমোদিত নির্দেশনার সহজ সারসংক্ষেপ। কোনো ডোজ বা ওষুধ পরিবর্তন করা হয়নি।",
        },
        "hi": {
            "care": "डॉक्टर द्वारा स्वीकृत देखभाल निर्देश",
            "meds": "डॉक्टर द्वारा लिखी गई दवाइयाँ (यथावत)",
            "followup": "अगली जाँच की तारीख",
            "contact": "क्लिनिक संपर्क",
            "notice": "यह केवल डॉक्टर द्वारा अनुमोदित निर्देशों का सरल सारांश है। किसी भी दवा या मात्रा में बदलाव नहीं किया गया है।",
        },
    }

    h = headers.get(
        target_lang,
        {
            "care": f"Clinician Instructions ({lang.name} / {lang.native_name})",
            "meds": "Clinician-Entered Medications (Verbatim)",
            "followup": "Follow-up Date",
            "contact": "Clinic Contact",
            "notice": f"Verify {lang.name} translation verbally with patient before discharge.",
        },
    )

    # Attempt genuine NLLB-200 translation of the care instructions body if cached locally
    effective_source_lang = "hi" if source_lang == "hinglish" else source_lang
    effective_target_lang = "hi" if target_lang == "hinglish" else target_lang
    model_body = _normalize_hinglish_to_hindi(instructions_raw.strip()) if source_lang == "hinglish" else instructions_raw.strip()
    rendered_instruction = instructions_raw.strip()
    confidence: ConfidenceLevel = "moderate"
    rt = detect_translation_runtime()
    if effective_source_lang == effective_target_lang:
        rendered_instruction = model_body if source_lang == "hinglish" else instructions_raw.strip()
        confidence = "high"
    elif rt["nllb_model_cached"] and effective_source_lang in NLLB_LANG_MAP and effective_target_lang in NLLB_LANG_MAP:
        nllb_out = NLLB200TranslationProvider().translate(model_body, effective_source_lang, effective_target_lang)
        if not nllb_out.translation_failed and nllb_out.translated_text:
            guarded_care, care_guard_notes = _enforce_temperature_and_entity_preservation(
                source_text=instructions_raw.strip(),
                translated_text=nllb_out.translated_text,
                preserve_dates_and_doses=False,
            )
            nllb_out.translated_text = guarded_care
            rendered_instruction = f"{guarded_care}\n(Clinician Original: {instructions_raw.strip()})"
            warnings.append(
                "Translation limitation: general-domain Python NLLB-200 translated instructions body; verify nuance verbally before patient discharge."
            )
            warnings.extend(care_guard_notes)
        else:
            warnings.append(
                "Fallback only (not ML-translated): local NLLB-200 translation failed for instructions body; clinician original text shown verbatim."
            )
            confidence = "low"
    else:
        warnings.append(
            f"Fallback only (not ML-translated): local NLLB-200 model unavailable or pair {source_lang}->{target_lang} unmapped; clinician original instructions preserved verbatim."
        )
        confidence = "low"

    if target_lang == "hinglish":
        h = {
            "care": "Doctor ke instructions / डॉक्टर द्वारा स्वीकृत निर्देश",
            "meds": "Prescribed medicines (Exact / यथावत)",
            "followup": "Follow-up date / अगली जाँच की तारीख",
            "contact": "Clinic contact",
            "notice": "Only clinician-approved instructions are shown. No medicine or dosage has been changed.",
        }

    summary = (
        f"• {h['care']}: {rendered_instruction}\n"
        f"• {h['meds']}: {medications_verbatim.strip() or 'None entered by clinician'}\n"
        f"• {h['followup']}: {follow_up_date.strip() or 'Not specified — ask clinic staff'}\n"
        f"• {h['contact']}: {clinic_contact.strip() or 'Not specified'}\n"
        f"• Note: {h['notice']}"
    )

    body_to_check = (
        nllb_out.translated_text
        if (
            effective_source_lang != effective_target_lang
            and rt.get("nllb_model_cached")
            and effective_source_lang in NLLB_LANG_MAP
            and effective_target_lang in NLLB_LANG_MAP
            and "nllb_out" in locals()
            and nllb_out.translated_text
        )
        else summary
    )
    trans_table_bn = str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯")
    trans_table_hi = str.maketrans("0123456789", "०१२३४५६७८९")

    for num in inst_numbers:
        if not num:
            continue
        digit_match = re.search(r"\d+(?:\.\d+)?", num)
        latin_digits = digit_match.group(0) if digit_match else ""
        digits_present = bool(latin_digits and latin_digits in body_to_check)
        localized_present = bool(
            latin_digits
            and (
                latin_digits.translate(trans_table_bn) in body_to_check
                or latin_digits.translate(trans_table_hi) in body_to_check
            )
        )
        if not (digits_present or localized_present):
            warnings.append(f"Verify preserved numeric value/unit '{num}' in translated summary.")

    for num in med_numbers:
        if num and num.lower() not in summary.lower():
            warnings.append(f"Verify preserved medication dosage '{num}' in visit card.")

    if "°f" in instructions_raw.lower() and "°f" not in body_to_check.lower() and "फ़ारेनहाइट" not in body_to_check and "ফাৰেনহাইট" not in body_to_check:
        warnings.append("Verify temperature unit (°F vs °C) in translated instructions — confirm verbally with patient.")

    return summary, confidence, warnings
