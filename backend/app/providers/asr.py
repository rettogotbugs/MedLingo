from __future__ import annotations
import importlib.util
import os
import re
import shutil
import subprocess
import tempfile
import threading
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Literal, Optional, Tuple

MAX_AUDIO_BYTES = 25 * 1024 * 1024  # 25 MB limit
ALLOWED_AUDIO_EXTENSIONS = {".webm", ".wav", ".mp3", ".ogg", ".m4a", ".mp4", ".flac", ".aac"}
ALLOWED_MIME_PREFIXES = ("audio/", "video/webm", "application/octet-stream")

QualityStatus = Literal["ready_for_review", "needs_correction", "unable_to_transcribe_reliably"]
InputSource = Literal["wispr_flow_text_field", "optional_local_asr", "demo_scenario"]

# Empirically benchmarked decoding profiles for optional local speech recognition
LANGUAGE_ASR_CONFIG: Dict[str, dict] = {
    "hi": {
        "whisper_lang": "hi",
        "prompt": "रोगी हिंदी में अपने लक्षण, दर्द, बुखार, सिरदर्द, कमजोरी, खांसी और दवाइयों के बारे में बता रहा है।",
        "expected_scripts": ("devanagari", "latin"),
    },
    "hinglish": {
        "whisper_lang": "hi",
        "prompt": (
            "Hi, yeh ek patient statement hai. Mujhe three days se fever hai, "
            "head pain ho raha hai, kal se cough aur body pain hai. Medicine nahi li."
        ),
        "expected_scripts": ("latin", "devanagari"),
    },
    "as": {
        "whisper_lang": "as",
        "prompt": "ৰোগীয়ে অসমীয়া ভাষাত জ্বৰ, গা বিষ, কাহ, মূৰৰ বিষ আৰু ঔষধৰ বিষয়ে কৈ আছে।",
        "expected_scripts": ("bengali_assamese", "latin"),
    },
    "as_en": {
        "whisper_lang": "as",
        "prompt": "Patient Assamese-English mixing: Mor 3 days pora fever aru body pain hoise.",
        "expected_scripts": ("bengali_assamese", "latin"),
    },
    "bn": {
        "whisper_lang": "bn",
        "prompt": "রোগী বাংলায় তাঁর উপসর্গ, জ্বর, ব্যথা, কাশি, মাথা ঘোরা ও ওষুধের বিবরণ দিচ্ছেন।",
        "expected_scripts": ("bengali_assamese", "latin"),
    },
    "bn_en": {
        "whisper_lang": "bn",
        "prompt": "Patient Bengali-English mixing: Amar 3 days theke fever ar body pain hochhe.",
        "expected_scripts": ("bengali_assamese", "latin"),
    },
    "en": {
        "whisper_lang": "en",
        "prompt": "Patient describing medical symptoms, fever, cough, pain, duration, medications, and drug allergies.",
        "expected_scripts": ("latin",),
    },
}


@dataclass
class ASRResult:
    transcript: str
    selected_language: str
    detected_language: Optional[str]
    provider_used: str
    model_id: Optional[str]
    asr_mode: Literal["live_model", "demo_fallback", "manual_input", "error"]
    confidence_score: Optional[float]  # Always None for primary/Wispr Flow; never fabricated as % accuracy
    transcription_failed: bool
    error_message: Optional[str]
    honest_status_notice: str
    input_source: InputSource = "optional_local_asr"
    quality_status: QualityStatus = "ready_for_review"
    quality_warnings: List[str] = field(default_factory=list)
    audio_diagnostics: Optional[Dict[str, object]] = None
    processing_time_ms: Optional[int] = None


DEMO_AUDIO_SCENARIOS = {
    "assamese_fever": {
        "language": "as",
        "transcript": (
            "মোৰ যোৱা তিনিদিন ধৰি জ্বৰ আৰু গা বিষ হৈ আছে। অলপ কাহো আছে কিন্তু উশাহ লোৱাত কষ্ট হোৱা নাই। "
            "মই আগতে পেৰাচিটামল দুবাৰ খাইছিলোঁ। মোৰ কিবা এলাৰ্জী আছে নেকি সেইটো মনত নাই।"
        ),
        "note": "DEMO MODE: Preloaded synthetic Assamese patient scenario (not a live microphone or Wispr dictation).",
    },
    "bengali_stomach": {
        "language": "bn",
        "transcript": (
            "গত পাঁচ দিন ধরে খাওয়ার পরে আমার পেটের উপরের দিকে ব্যথা হচ্ছে এবং সকালে হালকা মাথা ঘোরছে। "
            "আমি আগে কোনো ওষুধ খাইনি। আমার কোনো ওষুধের অ্যালার্জি জানা নেই।"
        ),
        "note": "DEMO MODE: Preloaded synthetic Bengali patient scenario (not a live microphone or Wispr dictation).",
    },
    "hindi_headache": {
        "language": "hi",
        "transcript": (
            "पिछले चार दिनों से मुझे सुबह उठने पर तेज सिरदर्द और कमजोरी महसूस हो रही है। "
            "मैंने कोई दवा नहीं ली है और मुझे किसी दवा से एलर्जी नहीं है।"
        ),
        "note": "DEMO MODE: Preloaded synthetic Hindi patient scenario (not a live microphone or Wispr dictation).",
    },
    "hinglish_fever": {
        "language": "hinglish",
        "transcript": (
            "Mujhe three days se fever aur body pain ho raha hai. Kal se cough bhi hai. "
            "Maine paracetamol li hai aur koi allergy nahi hai."
        ),
        "note": "DEMO MODE: Preloaded synthetic Hinglish patient scenario (not a live microphone or Wispr dictation).",
    },
    "english_cough": {
        "language": "en",
        "transcript": (
            "I have had a dry cough for six days, mostly at night. Severity feels moderate. "
            "I took warm salt water gargles only. No known drug allergies."
        ),
        "note": "DEMO MODE: Preloaded synthetic English patient scenario (not a live microphone or Wispr dictation).",
    },
}


def _whisper_cached(model_size: str) -> bool:
    """Checks if faster-whisper model weights are cached locally without network access."""
    if importlib.util.find_spec("faster_whisper") is None:
        return False
    try:
        from faster_whisper.utils import download_model  # type: ignore

        path = download_model(model_size, local_files_only=True)
        return bool(path and os.path.exists(path))
    except Exception:
        return False


def detect_asr_runtime() -> dict:
    has_faster_whisper = importlib.util.find_spec("faster_whisper") is not None
    has_whisper = importlib.util.find_spec("whisper") is not None
    model_size = os.getenv("WHISPER_MODEL_SIZE", "small")
    whisper_repo = f"Systran/faster-whisper-{model_size}"
    whisper_cached = has_faster_whisper and _whisper_cached(model_size)

    indic_conformer_path = os.getenv("INDIC_CONFORMER_MODEL_PATH", "").strip()
    has_indic_conformer = bool(indic_conformer_path and os.path.exists(indic_conformer_path))
    has_openai_key = bool(os.getenv("OPENAI_API_KEY", "").strip())
    has_ffmpeg = shutil.which("ffmpeg") is not None
    return {
        "faster_whisper": has_faster_whisper,
        "whisper_model_cached": whisper_cached,
        "whisper_repo": whisper_repo,
        "openai_whisper": has_whisper,
        "indic_conformer": has_indic_conformer,
        "openai_api_key": has_openai_key,
        "ffmpeg": has_ffmpeg,
    }


def analyze_audio_metrics(audio_path: Path) -> Dict[str, object]:
    """Extracts duration, sample rate, volume, and clipping diagnostics via ffprobe & ffmpeg."""
    metrics: Dict[str, object] = {
        "duration_sec": None,
        "sample_rate": None,
        "mean_volume_db": None,
        "max_volume_db": None,
        "clipping_detected": False,
        "normalization_applied": False,
    }
    ffprobe_bin = shutil.which("ffprobe")
    ffmpeg_bin = shutil.which("ffmpeg")

    if ffprobe_bin and audio_path.exists():
        try:
            probe = subprocess.run(
                [
                    ffprobe_bin,
                    "-v",
                    "error",
                    "-show_entries",
                    "stream=sample_rate:format=duration",
                    "-of",
                    "default=noprint_wrappers=1",
                    str(audio_path),
                ],
                capture_output=True,
                text=True,
                timeout=10,
            )
            for line in probe.stdout.splitlines():
                if line.startswith("sample_rate="):
                    val = line.split("=", 1)[1].strip()
                    if val.isdigit():
                        metrics["sample_rate"] = int(val)
                elif line.startswith("duration="):
                    val = line.split("=", 1)[1].strip()
                    try:
                        metrics["duration_sec"] = round(float(val), 2)
                    except ValueError:
                        pass
        except Exception:
            pass

    if ffmpeg_bin and audio_path.exists():
        try:
            vol = subprocess.run(
                [ffmpeg_bin, "-i", str(audio_path), "-af", "volumedetect", "-f", "null", "-"],
                capture_output=True,
                text=True,
                timeout=15,
            )
            stderr = vol.stderr or ""
            m_mean = re.search(r"mean_volume:\s*(-?\d+(?:\.\d+)?)\s*dB", stderr)
            m_max = re.search(r"max_volume:\s*(-?\d+(?:\.\d+)?)\s*dB", stderr)
            if m_mean:
                metrics["mean_volume_db"] = float(m_mean.group(1))
            if m_max:
                max_db = float(m_max.group(1))
                metrics["max_volume_db"] = max_db
                metrics["clipping_detected"] = max_db >= -0.1
        except Exception:
            pass

    return metrics


def validate_and_normalize_audio(
    audio_bytes: bytes,
    filename: Optional[str] = None,
    content_type: Optional[str] = None,
) -> Tuple[Path, Dict[str, object]]:
    """
    Validates uploaded/recorded audio bytes, analyzes volume/duration, and converts to 16kHz mono WAV.
    Applies loudnorm conditionally only when the clip is too quiet (mean < -22 dB or peak < -6 dB).
    Caller is responsible for unlinking the returned temporary WAV path.
    """
    if not audio_bytes or len(audio_bytes) < 64:
        raise ValueError("Audio recording is empty or too short to contain speech.")

    if len(audio_bytes) > MAX_AUDIO_BYTES:
        raise ValueError(f"Audio file exceeds maximum allowed size ({MAX_AUDIO_BYTES // (1024 * 1024)} MB).")

    ext = ".webm"
    if filename and "." in filename:
        ext = "." + filename.rsplit(".", 1)[-1].lower()
        if ext not in ALLOWED_AUDIO_EXTENSIONS:
            raise ValueError(f"Unsupported audio file extension '{ext}'. Allowed: {', '.join(sorted(ALLOWED_AUDIO_EXTENSIONS))}")

    if content_type and not any(content_type.lower().startswith(p) for p in ALLOWED_MIME_PREFIXES):
        raise ValueError(f"Unsupported audio content type '{content_type}'.")

    ffmpeg_bin = shutil.which("ffmpeg")
    if not ffmpeg_bin:
        raise ValueError("ffmpeg is not installed on the server to decode audio streams.")

    src_tmp = tempfile.NamedTemporaryFile(suffix=ext, delete=False)
    dst_tmp = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
    src_path = Path(src_tmp.name)
    dst_path = Path(dst_tmp.name)
    src_tmp.close()
    dst_tmp.close()

    try:
        src_path.write_bytes(audio_bytes)
        base_metrics = analyze_audio_metrics(src_path)
        mean_db = base_metrics.get("mean_volume_db")
        max_db = base_metrics.get("max_volume_db")

        needs_loudnorm = bool(
            (isinstance(mean_db, (int, float)) and mean_db < -22.0)
            or (isinstance(max_db, (int, float)) and max_db < -6.0)
        )
        af_chain = "highpass=f=80,loudnorm=I=-16:TP=-1.5:LRA=11" if needs_loudnorm else "highpass=f=80"

        proc = subprocess.run(
            [
                ffmpeg_bin,
                "-y",
                "-i",
                str(src_path),
                "-af",
                af_chain,
                "-ar",
                "16000",
                "-ac",
                "1",
                "-f",
                "wav",
                str(dst_path),
            ],
            capture_output=True,
            text=True,
            timeout=30,
        )
        if proc.returncode != 0 or not dst_path.exists() or dst_path.stat().st_size < 100:
            raise ValueError("Uploaded file is not a valid decodable audio recording.")

        final_metrics = analyze_audio_metrics(dst_path)
        final_metrics["normalization_applied"] = needs_loudnorm
        if final_metrics.get("duration_sec") is None and base_metrics.get("duration_sec") is not None:
            final_metrics["duration_sec"] = base_metrics["duration_sec"]
        return dst_path, final_metrics
    except subprocess.TimeoutExpired:
        if dst_path.exists():
            dst_path.unlink()
        raise ValueError("Audio decoding timed out.")
    except Exception:
        if dst_path.exists():
            dst_path.unlink()
        raise
    finally:
        if src_path.exists():
            src_path.unlink()


def assess_transcript_quality(
    transcript: str,
    selected_language: str,
    detected_language: Optional[str],
    audio_diagnostics: Optional[Dict[str, object]] = None,
) -> Tuple[QualityStatus, List[str]]:
    """
    Flags repetition loops, suspiciously short output, low audio volume, clipping,
    or script/language mismatches instead of reporting misleading confidence percentages.
    """
    warnings: List[str] = []
    cleaned = transcript.strip()
    diag = audio_diagnostics or {}
    duration = diag.get("duration_sec")
    mean_db = diag.get("mean_volume_db")

    if not cleaned:
        return "unable_to_transcribe_reliably", ["No intelligible speech could be transcribed."]

    # 1. Character repetition loop check (e.g. "কুররররর...")
    if re.search(r"(.)\1{5,}", cleaned):
        warnings.append("Detected repeated character sequence in transcription output.")

    # 2. Repeated word hallucination check (e.g. "the the the the" or "pain pain pain")
    words = cleaned.lower().split()
    if re.search(r"\b(\S{2,})\s+\1(?:\s+\1)+\b", cleaned, re.IGNORECASE):
        warnings.append("Detected repeated word sequence in transcription output.")

    # 3. Very low volume / silent audio check
    if isinstance(mean_db, (int, float)) and mean_db < -38.0:
        warnings.append(f"Very low microphone volume detected ({mean_db} dB).")
    if diag.get("clipping_detected"):
        warnings.append("Audio clipping detected; clarity may be reduced.")

    # 4. Suspiciously short transcript relative to duration
    if isinstance(duration, (int, float)) and duration >= 3.0 and len(words) < 3:
        warnings.append("Transcript is unusually short for audio duration; parts of speech may be missing.")

    # 5. Unexpected script mismatch (e.g. Devanagari or Thai output when Bengali/Assamese selected)
    has_thai = bool(re.search(r"[\u0E00-\u0E7F]", cleaned))
    has_deva = bool(re.search(r"[\u0900-\u097F]", cleaned))
    has_beng = bool(re.search(r"[\u0980-\u09FF]", cleaned))
    if has_thai:
        warnings.append("Unexpected non-target script characters detected; review transcript carefully.")
    if selected_language in ("as", "bn") and has_deva and not has_beng:
        warnings.append("Output script does not match selected Bengali-Assamese language; verify text.")

    if detected_language and selected_language in ("en", "hi", "bn", "as") and detected_language not in (selected_language,):
        warnings.append(f"Model detected '{detected_language}' while '{selected_language}' was selected.")

    # Decide honest quality bucket without pretending percentage certainty
    severe_repetition = any("repeated character sequence" in w.lower() for w in warnings)
    if severe_repetition or (len(warnings) >= 2 and len(words) <= 4):
        return "unable_to_transcribe_reliably", warnings
    if warnings:
        return "needs_correction", warnings
    return "ready_for_review", []


class ASRProvider(ABC):
    @abstractmethod
    def transcribe(
        self,
        wav_path: Path,
        language_code: str,
        audio_diagnostics: Optional[Dict[str, object]] = None,
    ) -> ASRResult:
        raise NotImplementedError


_WHISPER_LOCK = threading.Lock()
_WHISPER_CACHE: dict[str, object] = {}


class FasterWhisperASRProvider(ASRProvider):
    """Optional local CPU/int8 speech recognition via Systran/faster-whisper (zero external API keys)."""

    def __init__(self, model_size: Optional[str] = None) -> None:
        self.model_size = model_size or os.getenv("WHISPER_MODEL_SIZE", "small")
        self.model_id = f"Systran/faster-whisper-{self.model_size}"

    def _get_model(self):
        from faster_whisper import WhisperModel  # type: ignore

        allow_download = os.getenv("MEDLINGO_ALLOW_MODEL_DOWNLOAD", "false").lower() == "true"
        with _WHISPER_LOCK:
            if self.model_size not in _WHISPER_CACHE:
                _WHISPER_CACHE[self.model_size] = WhisperModel(
                    self.model_size,
                    device="cpu",
                    compute_type="int8",
                    local_files_only=not allow_download,
                )
            return _WHISPER_CACHE[self.model_size]

    def transcribe(
        self,
        wav_path: Path,
        language_code: str,
        audio_diagnostics: Optional[Dict[str, object]] = None,
    ) -> ASRResult:
        t0 = time.perf_counter()
        diag = audio_diagnostics or analyze_audio_metrics(wav_path)
        duration = diag.get("duration_sec")
        cfg = LANGUAGE_ASR_CONFIG.get(language_code, {})
        lang_arg = cfg.get("whisper_lang") or (language_code if len(language_code) == 2 else None)
        initial_prompt = cfg.get("prompt")
        use_vad = bool(isinstance(duration, (int, float)) and duration > 30.0)

        try:
            model = self._get_model()
            segments_iter, info = model.transcribe(
                str(wav_path),
                language=lang_arg,
                beam_size=5,
                temperature=(0.0, 0.2, 0.4),
                compression_ratio_threshold=2.2,
                condition_on_previous_text=False,
                vad_filter=use_vad,
                initial_prompt=initial_prompt,
            )
            segments = list(segments_iter)
            transcript = " ".join(seg.text.strip() for seg in segments if seg.text.strip()).strip()
            elapsed_ms = int((time.perf_counter() - t0) * 1000)
            detected = getattr(info, "language", language_code)

            if not transcript:
                return ASRResult(
                    transcript="",
                    selected_language=language_code,
                    detected_language=detected,
                    provider_used="faster_whisper",
                    model_id=self.model_id,
                    asr_mode="error",
                    confidence_score=None,
                    transcription_failed=True,
                    error_message="No intelligible speech detected in the audio recording.",
                    honest_status_notice="No speech was detected in the recording. Please record again clearly or dictate via Wispr Flow.",
                    input_source="optional_local_asr",
                    quality_status="unable_to_transcribe_reliably",
                    quality_warnings=["No intelligible speech detected in audio."],
                    audio_diagnostics=diag,
                    processing_time_ms=elapsed_ms,
                )

            quality_status, quality_warnings = assess_transcript_quality(
                transcript=transcript,
                selected_language=language_code,
                detected_language=detected,
                audio_diagnostics=diag,
            )

            status_label = {
                "ready_for_review": "Ready for review — please confirm wording before translating.",
                "needs_correction": "Needs correction — review flagged details before translating.",
                "unable_to_transcribe_reliably": "Unable to transcribe reliably — please re-record or type/dictate text manually.",
            }[quality_status]

            return ASRResult(
                transcript=transcript,
                selected_language=language_code,
                detected_language=detected,
                provider_used="faster_whisper",
                model_id=self.model_id,
                asr_mode="live_model",
                confidence_score=None,
                transcription_failed=False,
                error_message=None,
                honest_status_notice=f"Optional local ASR ({self.model_id}): {status_label}",
                input_source="optional_local_asr",
                quality_status=quality_status,
                quality_warnings=quality_warnings,
                audio_diagnostics=diag,
                processing_time_ms=elapsed_ms,
            )
        except Exception as exc:
            elapsed_ms = int((time.perf_counter() - t0) * 1000)
            return ASRResult(
                transcript="",
                selected_language=language_code,
                detected_language=None,
                provider_used="faster_whisper",
                model_id=self.model_id,
                asr_mode="error",
                confidence_score=None,
                transcription_failed=True,
                error_message=str(exc),
                honest_status_notice=(
                    f"Optional local ASR unavailable for {self.model_id}: {exc}. "
                    "Use Wispr Flow dictation in the primary text field instead."
                ),
                input_source="optional_local_asr",
                quality_status="unable_to_transcribe_reliably",
                quality_warnings=[str(exc)],
                audio_diagnostics=diag,
                processing_time_ms=elapsed_ms,
            )


def transcribe_audio_or_fallback(
    language_code: str,
    processing_mode: Literal["live", "demo"] = "live",
    audio_bytes: Optional[bytes] = None,
    filename: Optional[str] = None,
    content_type: Optional[str] = None,
    manual_transcript: Optional[str] = None,
    demo_scenario_id: Optional[str] = None,
    input_source: InputSource = "optional_local_asr",
) -> ASRResult:
    """
    Strict Live vs Demo vs Wispr Flow Dictation router.
    - Primary Wispr Flow text insertion: preserves exact dictated text/script without claiming audio receipt.
    - Demo Mode: preloaded synthetic scenarios only.
    - Optional Local ASR: validates audio bytes, normalizes via ffmpeg, runs FasterWhisper.
    """
    if manual_transcript and manual_transcript.strip():
        cleaned = manual_transcript.strip()
        is_wispr = input_source == "wispr_flow_text_field"
        return ASRResult(
            transcript=cleaned,
            selected_language=language_code,
            detected_language=language_code,
            provider_used="wispr_flow_text_field" if is_wispr else "manual_entry",
            model_id=None,
            asr_mode="manual_input",
            confidence_score=None,
            transcription_failed=False,
            error_message=None,
            honest_status_notice=(
                "Patient-dictated text supplied through Wispr Flow (browser text field). "
                "Original script and wording preserved without audio upload."
                if is_wispr
                else "Manual entry: Transcript provided directly by patient or clinic staff."
            ),
            input_source="wispr_flow_text_field",
            quality_status="ready_for_review",
            quality_warnings=[],
        )

    if processing_mode == "demo" or (demo_scenario_id and demo_scenario_id in DEMO_AUDIO_SCENARIOS):
        scenario_key = demo_scenario_id or {
            "as": "assamese_fever",
            "bn": "bengali_stomach",
            "hi": "hindi_headache",
            "hinglish": "hinglish_fever",
            "en": "english_cough",
        }.get(language_code)
        if scenario_key and scenario_key in DEMO_AUDIO_SCENARIOS:
            sc = DEMO_AUDIO_SCENARIOS[scenario_key]
            return ASRResult(
                transcript=sc["transcript"],
                selected_language=sc["language"],
                detected_language=sc["language"],
                provider_used="demo_scenario",
                model_id="synthetic_fixture",
                asr_mode="demo_fallback",
                confidence_score=None,
                transcription_failed=False,
                error_message=None,
                honest_status_notice=sc["note"],
                input_source="demo_scenario",
                quality_status="ready_for_review",
                quality_warnings=[],
            )
        return ASRResult(
            transcript="",
            selected_language=language_code,
            detected_language=None,
            provider_used="demo_scenario",
            model_id=None,
            asr_mode="error",
            confidence_score=None,
            transcription_failed=True,
            error_message=f"No synthetic demo scenario available for '{language_code}'.",
            honest_status_notice=f"No demo scenario exists for '{language_code}'. Dictate via Wispr Flow or upload optional audio.",
            input_source="demo_scenario",
            quality_status="unable_to_transcribe_reliably",
        )

    # LIVE OPTIONAL AUDIO MODE
    if audio_bytes is None:
        return ASRResult(
            transcript="",
            selected_language=language_code,
            detected_language=None,
            provider_used="live_audio_validator",
            model_id=None,
            asr_mode="error",
            confidence_score=None,
            transcription_failed=True,
            error_message="No audio recording or file was provided for optional local transcription.",
            honest_status_notice="No audio file supplied. Dictate directly with Wispr Flow in the primary field or upload an audio clip.",
            input_source="optional_local_asr",
            quality_status="unable_to_transcribe_reliably",
        )

    wav_path: Optional[Path] = None
    diagnostics: Dict[str, object] = {}
    try:
        wav_path, diagnostics = validate_and_normalize_audio(audio_bytes, filename=filename, content_type=content_type)
    except ValueError as val_err:
        return ASRResult(
            transcript="",
            selected_language=language_code,
            detected_language=None,
            provider_used="audio_validator",
            model_id=None,
            asr_mode="error",
            confidence_score=None,
            transcription_failed=True,
            error_message=str(val_err),
            honest_status_notice=f"Audio validation failed: {val_err}",
            input_source="optional_local_asr",
            quality_status="unable_to_transcribe_reliably",
            quality_warnings=[str(val_err)],
        )

    try:
        runtime = detect_asr_runtime()
        if not runtime["faster_whisper"]:
            return ASRResult(
                transcript="",
                selected_language=language_code,
                detected_language=None,
                provider_used="faster_whisper_missing",
                model_id=None,
                asr_mode="error",
                confidence_score=None,
                transcription_failed=True,
                error_message="faster-whisper package is not installed.",
                honest_status_notice="Optional local ASR engine not installed; use Wispr Flow text input instead.",
                input_source="optional_local_asr",
                quality_status="unable_to_transcribe_reliably",
                audio_diagnostics=diagnostics,
            )

        provider = FasterWhisperASRProvider()
        return provider.transcribe(wav_path, language_code, audio_diagnostics=diagnostics)
    finally:
        if wav_path and wav_path.exists():
            wav_path.unlink()
