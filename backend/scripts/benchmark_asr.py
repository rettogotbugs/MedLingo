"""
Reproducible ASR Benchmark Script for MedLingo Milestone 3.
Compares faster-whisper-small vs faster-whisper-medium across audio normalization,
language forcing vs auto-detection, and clinical Hinglish/Hindi initial prompts.
"""
import os
import re
import subprocess
import tempfile
import time
from pathlib import Path
from typing import Optional

from faster_whisper import WhisperModel

FIXTURES = Path(__file__).resolve().parent.parent / "tests" / "fixtures"
BENCH_DIR = FIXTURES / "benchmark"

CASES = [
    {
        "name": "hindi_intake",
        "path": FIXTURES / "hindi_intake.wav",
        "lang_hint": "hi",
        "expected": "मुझे पिछले चार दिनों से सिरदर्द और कमजोरी महसूस हो रही है। मैंने कोई दवा नहीं ली है।",
    },
    {
        "name": "english_intake",
        "path": FIXTURES / "english_intake.wav",
        "lang_hint": "en",
        "expected": "I have had a dry cough and mild fever for four days. I have no known drug allergies.",
    },
    {
        "name": "bengali_intake",
        "path": FIXTURES / "bengali_intake.wav",
        "lang_hint": "bn",
        "expected": "গত পাঁচ দিন ধরে আমার পেটে ব্যথা হচ্ছে এবং সকালে মাথা ঘোরছে।",
    },
    {
        "name": "hinglish_1",
        "path": BENCH_DIR / "hinglish_1.wav",
        "lang_hint": "hinglish",
        "expected": "Hi, yeh ek test hai, test test.",
    },
    {
        "name": "hinglish_2",
        "path": BENCH_DIR / "hinglish_2.wav",
        "lang_hint": "hinglish",
        "expected": "Mujhe three days se fever hai.",
    },
    {
        "name": "hinglish_3",
        "path": BENCH_DIR / "hinglish_3.wav",
        "lang_hint": "hinglish",
        "expected": "Mera head pain ho raha hai.",
    },
    {
        "name": "hinglish_4",
        "path": BENCH_DIR / "hinglish_4.wav",
        "lang_hint": "hinglish",
        "expected": "Kal se cough ho raha hai.",
    },
    {
        "name": "hinglish_5",
        "path": BENCH_DIR / "hinglish_5.wav",
        "lang_hint": "hinglish",
        "expected": "I have fever aur body pain.",
    },
]

HINDI_CLINICAL_PROMPT = (
    "Patient speaking Hindi about symptoms: सिरदर्द, बुखार, खांसी, कमजोरी, पेट दर्द, चक्कर, दवा, एलर्जी।"
)
HINGLISH_CLINICAL_PROMPT = (
    "Hi, yeh ek patient voice test hai. Mujhe three days se fever, cough, head pain aur body pain ho raha hai. "
    "Code-switched Hindi and English in Roman script: hai, raha, kal, mujhe, mera, aur, se."
)
BENGALI_CLINICAL_PROMPT = (
    "রোগী বাংলায় লক্ষণ বলছেন: জ্বর, পেটে ব্যথা, মাথা ঘোরা, কাশি, দুর্বলতা, ওষুধ, অ্যালার্জি।"
)


def compute_wer(reference: str, hypothesis: str) -> float:
    def _norm(s: str) -> list[str]:
        s = re.sub(r"[^\w\s\u0900-\u097F\u0980-\u09FF]", "", s.lower())
        return [w for w in s.split() if w]

    ref = _norm(reference)
    hyp = _norm(hypothesis)
    if not ref:
        return 0.0 if not hyp else 1.0
    dp = [[0] * (len(hyp) + 1) for _ in range(len(ref) + 1)]
    for i in range(len(ref) + 1):
        dp[i][0] = i
    for j in range(len(hyp) + 1):
        dp[0][j] = j
    for i in range(1, len(ref) + 1):
        for j in range(1, len(hyp) + 1):
            cost = 0 if ref[i - 1] == hyp[j - 1] else 1
            dp[i][j] = min(dp[i - 1][j] + 1, dp[i][j - 1] + 1, dp[i - 1][j - 1] + cost)
    return round(dp[len(ref)][len(hyp)] / len(ref), 3)


def normalize_wav(src: Path) -> Path:
    tmp = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
    dst = Path(tmp.name)
    tmp.close()
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-i",
            str(src),
            "-af",
            "highpass=f=80,loudnorm=I=-16:TP=-1.5:LRA=11",
            "-ar",
            "16000",
            "-ac",
            "1",
            "-f",
            "wav",
            str(dst),
        ],
        check=True,
        capture_output=True,
    )
    return dst


def run_config(model: WhisperModel, cfg_name: str, use_norm: bool, force_lang: bool, use_prompt: bool, vad: bool):
    print(f"\n================ CONFIG: {cfg_name} ================")
    total_wer = 0.0
    total_ms = 0.0
    for c in CASES:
        audio_path = normalize_wav(c["path"]) if use_norm else c["path"]
        try:
            lang_arg: Optional[str] = None
            if force_lang:
                lang_arg = "en" if c["lang_hint"] == "hinglish" else c["lang_hint"]
                if c["lang_hint"] == "hinglish":
                    lang_arg = "hi"  # simulate forcing Hindi on Hinglish

            prompt = None
            if use_prompt:
                if c["lang_hint"] == "hi":
                    prompt = HINDI_CLINICAL_PROMPT
                elif c["lang_hint"] == "hinglish":
                    prompt = HINGLISH_CLINICAL_PROMPT
                elif c["lang_hint"] == "bn":
                    prompt = BENGALI_CLINICAL_PROMPT

            t0 = time.perf_counter()
            segs, info = model.transcribe(
                str(audio_path),
                language=lang_arg,
                beam_size=5,
                temperature=0.0,
                condition_on_previous_text=False if use_prompt else True,
                vad_filter=vad,
                initial_prompt=prompt,
            )
            text = " ".join(s.text.strip() for s in segs if s.text.strip()).strip()
            dt_ms = (time.perf_counter() - t0) * 1000
            wer = compute_wer(c["expected"], text)
            total_wer += wer
            total_ms += dt_ms
            print(
                f"[{c['name']}] det={info.language} ({info.language_probability:.2f}) | "
                f"{dt_ms:.0f}ms | WER={wer:.3f} | out={text}"
            )
        finally:
            if use_norm and audio_path.exists():
                audio_path.unlink()

    print(f"--> AVG WER={total_wer / len(CASES):.3f} | TOTAL TIME={total_ms:.0f}ms")


def main():
    # Ensure quiet test file exists too
    quiet_path = BENCH_DIR / "hindi_quiet.webm"
    subprocess.run(
        [
            "ffmpeg", "-y", "-i", str(FIXTURES / "hindi_intake.wav"),
            "-af", "volume=-16dB", "-c:a", "libopus", str(quiet_path), "-loglevel", "error"
        ],
        check=True,
    )

    print("Loading faster-whisper-small...")
    small = WhisperModel("small", device="cpu", compute_type="int8")

    run_config(small, "1. small_baseline (forced lang, vad=True, no prompt, no norm)", use_norm=False, force_lang=True, use_prompt=False, vad=True)
    run_config(small, "2. small_forced_prompt (forced lang, beam=5, prompt, vad=False)", use_norm=False, force_lang=True, use_prompt=True, vad=False)
    run_config(small, "3. small_auto_detect_prompt (auto-detect, beam=5, prompt, vad=False)", use_norm=False, force_lang=False, use_prompt=True, vad=False)
    run_config(small, "4. small_normalized_prompt (loudnorm + auto-detect for hinglish, vad=False)", use_norm=True, force_lang=False, use_prompt=True, vad=False)

    print("\nDownloading/Loading faster-whisper-medium...")
    os.environ["HF_HUB_ENABLE_HF_TRANSFER"] = "0"
    medium = WhisperModel("medium", device="cpu", compute_type="int8")
    run_config(medium, "5. medium_normalized_prompt (loudnorm + prompt + auto-detect)", use_norm=True, force_lang=False, use_prompt=True, vad=False)

    # Also compare quiet WebM before and after loudnorm on small
    print("\n=== QUIET WEBM (-16dB) NORMALIZATION CHECK ===")
    for label, use_n in [("raw_quiet_webm", False), ("loudnorm_quiet_webm", True)]:
        p = normalize_wav(quiet_path) if use_n else quiet_path
        t0 = time.perf_counter()
        segs, info = small.transcribe(str(p), language="hi", beam_size=5, temperature=0.0, initial_prompt=HINDI_CLINICAL_PROMPT, vad_filter=False)
        txt = " ".join(s.text.strip() for s in segs)
        print(f"{label}: {(time.perf_counter()-t0)*1000:.0f}ms | WER={compute_wer(CASES[0]['expected'], txt):.3f} | {txt}")
        if use_n and p.exists():
            p.unlink()


if __name__ == "__main__":
    main()
