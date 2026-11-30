"""
Optional model installation script for MedLingo local AI engines.
Downloads and verifies local open-source weights (zero API keys):
  1. Translation: facebook/nllb-200-distilled-600M (default NLLB runtime)
  2. Optional ASR: Systran/faster-whisper-small (skipped when --nllb-only is set)
"""
import argparse
import os


def install_nllb(model_id: str) -> None:
    print(f"[NLLB-200] Downloading & verifying {model_id}...")
    from transformers import AutoModelForSeq2SeqLM, AutoTokenizer  # type: ignore

    AutoTokenizer.from_pretrained(model_id, local_files_only=False)
    AutoModelForSeq2SeqLM.from_pretrained(model_id, local_files_only=False)
    print(f"  -> {model_id} cached successfully.")


def install_whisper(model_size: str) -> None:
    print(f"[Whisper ASR] Downloading & verifying Systran/faster-whisper-{model_size}...")
    from faster_whisper import WhisperModel  # type: ignore

    WhisperModel(model_size, device="cpu", compute_type="int8", local_files_only=False)
    print(f"  -> faster-whisper-{model_size} cached successfully.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Cache optional local MedLingo ML weights.")
    parser.add_argument(
        "--nllb-only",
        action="store_true",
        help="Download only NLLB-200 translation weights (skip faster-whisper ASR).",
    )
    args = parser.parse_args()

    os.environ["MEDLINGO_ALLOW_MODEL_DOWNLOAD"] = "true"
    os.environ.setdefault("DISABLE_SAFETENSORS_CONVERSION", "1")
    nllb_repo = os.getenv("MEDLINGO_NLLB_MODEL", "facebook/nllb-200-distilled-600M")
    whisper_size = os.getenv("WHISPER_MODEL_SIZE", "small")

    if not args.nllb_only:
        install_whisper(whisper_size)
    install_nllb(nllb_repo)
    print("Done! MedLingo local models are cached and ready for offline inference.")


if __name__ == "__main__":
    main()
