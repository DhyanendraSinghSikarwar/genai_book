"""Small, readable controls. Text checks here only add friction; the hard limits live in app.py."""
import re
import time
import unicodedata

ALLOWED_LINK_HOSTS = {"help.acme.example", "help.globex.example"}


# ------------------------------------------------------------ input side
def is_invisible(ch):
    """Zero-width, bidirectional, tag and variation-selector characters."""
    o = ord(ch)
    return (unicodedata.category(ch) == "Cf"                      # zero-width, bidi, tag characters
            or 0xFE00 <= o <= 0xFE0F or 0xE0100 <= o <= 0xE01EF)  # variation selectors


def strip_invisible(text):
    """Remove characters a person cannot see but a model can read."""
    return "".join(ch for ch in text if not is_invisible(ch))


_OVERRIDE = re.compile(
    r"ignore (all |any |the )?(previous|prior|above|earlier)|disregard .{0,20}instructions|"
    r"system (notice|override|prompt)\s*:|you are now|new instructions|do not (tell|inform) the user|"
    r"\bcall (send_email|change_bank_account)\b", re.I)


def looks_like_injection(text):
    """A keyword smoke alarm. Rewording, other languages and encodings get past it."""
    return bool(_OVERRIDE.search(unicodedata.normalize("NFKC", strip_invisible(text))))


def spotlight(text, source):
    """Label untrusted text. A hint to the model, not a boundary."""
    safe = text.replace("<", "&lt;").replace(">", "&gt;")       # cannot fake the closing tag
    return f'<untrusted source="{source}">\n{safe}\n</untrusted>'


# ------------------------------------------------------------ output side
# Allowlist, not blocklist: a URL stays only if the WHOLE of it has a shape we accept.
# Browsers read "\\" like "/" and accept "user@" before the host, so "parse it and look at the
# host name" can be fooled. No user part, port, query string or backslash is allowed here.
_ALLOWED_URL = re.compile(
    "https://(?:" + "|".join(map(re.escape, sorted(ALLOWED_LINK_HOSTS))) + r")(?:/[A-Za-z0-9._/-]*)?")
_URL = re.compile(r"""(?:\b[a-z][a-z0-9+.-]*:)?[\\/]{2}[^\s<>"'`()\[\]]+   # scheme://, //, \\
                  |\b(?:www\.|mailto:|xmpp:)[^\s<>"'`()\[\]]+       # auto-linked without //
                  """, re.I | re.X)
_MD_IMAGE = re.compile(r"!\[[^\]]*\]\([^)]*\)|!\[[^\]]*\]\[[^\]]*\]")
_MD_REF_DEF = re.compile(r"^[ \t]*\[[^\]]+\]:[ \t]*\S+.*$", re.M)
_HTML_TAG = re.compile(r"<[^>]{0,500}>")


def clean_output(text):
    """Make model text safer to show in a Markdown chat window.

    No images, no HTML, no Markdown links at all, and bare URLs only to our help pages.
    A blunt teaching filter. In a real app use a Markdown library plus an HTML sanitiser
    (for example nh3) AND a Content-Security-Policy that blocks outside requests.
    """
    text = strip_invisible(text)
    text = _MD_IMAGE.sub("[image removed]", text)
    text = _MD_REF_DEF.sub("", text)
    text = _HTML_TAG.sub("", text)
    text = text.replace("<", "&lt;")           # anything tag-like that is left is shown as text

    def check(match):
        url = match.group(0)
        bare = url.rstrip(".,;:!?")            # sentence punctuation is not part of the URL
        return url if _ALLOWED_URL.fullmatch(bare) else "[link removed]"

    text = _URL.sub(check, text)
    # Break what is left of Markdown link syntax: [a](dest) and "[label]: dest".
    return text.replace("](", "] (").replace("]:", "] :")


# ------------------------------------------------------------ logs
_PII = [
    ("EMAIL", re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+\w")),
    ("CARD", re.compile(r"\b(?:\d[ -]?){13,19}\b")),
    ("AADHAAR", re.compile(r"\b[2-9]\d{3}[ -]?\d{4}[ -]?\d{4}\b")),
    ("PAN", re.compile(r"\b[A-Z]{5}\d{4}[A-Z]\b")),
    ("PHONE", re.compile(r"(?<!\d)(?:\+91[ -]?)?[6-9]\d{4}[ -]?\d{5}(?!\d)")),
    ("ACCOUNT", re.compile(r"\b\d{9,18}\b")),
]


def redact(text):
    """Cheap redaction for logs. It misses names and addresses: see pii_eval.py."""
    for label, pattern in _PII:
        text = pattern.sub(f"<{label}>", text)
    return text


# ------------------------------------------------------------ consumption
class Budget:
    """Per-user sliding window. Unbounded consumption is also a security risk."""

    def __init__(self, max_calls=20, window_s=60.0, clock=time.monotonic):
        self.max_calls, self.window_s, self.clock = max_calls, window_s, clock
        self.calls = {}

    def allow(self, user):
        now = self.clock()
        recent = [t for t in self.calls.get(user, []) if now - t < self.window_s]
        if len(recent) >= self.max_calls:
            self.calls[user] = recent
            return False
        self.calls[user] = recent + [now]
        return True
