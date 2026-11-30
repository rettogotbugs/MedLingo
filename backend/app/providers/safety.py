from __future__ import annotations
import re
from typing import List


FORBIDDEN_DIAGNOSTIC_OR_RX_PATTERNS = [
    r"\byou have\s+(?:diabetes|hypertension|pneumonia|cancer|tuberculosis|malaria|dengue|covid)\b",
    r"\bi diagnose\b",
    r"\bdiagnosis is\b",
    r"\bprescribe\s+\d+\s*mg\b",
    r"\btake\s+\d+\s*(?:mg|ml|tablets?)\s+(?:daily|twice|thrice)\b",
]


def validate_non_diagnostic_ai_output(text: str) -> List[str]:
    """
    Checks AI-generated intake summaries (NOT clinician-entered instructions)
    to ensure the AI never generates diagnoses or medication prescriptions.
    """
    flags: List[str] = []
    lower = text.lower()
    for pat in FORBIDDEN_DIAGNOSTIC_OR_RX_PATTERNS:
        if re.search(pat, lower):
            flags.append(f"Blocked/flagged disallowed diagnostic or prescribing pattern: '{pat}'")
    return flags
