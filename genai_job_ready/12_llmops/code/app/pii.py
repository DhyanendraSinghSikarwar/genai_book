"""Pattern-based masking. It catches formats, not meaning: names and addresses get through."""
import re

PATTERNS = [
    ("EMAIL", re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b")),
    ("API_KEY", re.compile(r"\b(?:sk-[A-Za-z0-9_-]{16,}|AKIA[0-9A-Z]{16}|gh[pousr]_[A-Za-z0-9]{30,})\b")),
    ("PAN", re.compile(r"\b[A-Z]{5}\d{4}[A-Z]\b")),
    ("CARD", re.compile(r"\b(?:\d[ -]?){13,19}\b")),
    ("AADHAAR", re.compile(r"\b\d{4}[ -]?\d{4}[ -]?\d{4}\b")),
    ("PHONE", re.compile(r"(?<![\w-])(?:\+\d{1,3}[ -]?)?\d{5}[ -]?\d{5}(?![\w-])")),
]


def _luhn(digits):
    total = 0
    for i, ch in enumerate(reversed(digits)):
        n = int(ch) * (2 if i % 2 else 1)
        total += n - 9 if n > 9 else n
    return total % 10 == 0


def redact(text):
    for label, pattern in PATTERNS:
        def mask(m, label=label):
            if label == "CARD" and not _luhn(re.sub(r"\D", "", m.group())):
                return m.group()
            return f"<{label}>" + (" " if m.group().endswith(" ") else "")
        text = pattern.sub(mask, text)
    return text
