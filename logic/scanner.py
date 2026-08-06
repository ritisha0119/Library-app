"""AI Bookshelf Scanner — best-effort OCR on a shelf photo.

Spine text is small, angled, and often blurry, so this is intentionally an
"assist," not a fully automatic feature: every guess must be confirmed by the
user (against a real Google Books match) before it's added to the library.
"""

import os
import re
import shutil

import pytesseract
from PIL import Image


def _configure_tesseract() -> bool:
    """Windows dev machines need an explicit path -- the installer doesn't
    put tesseract.exe on PATH. Linux (Streamlit Community Cloud, via
    packages.txt's `tesseract-ocr` apt package) and Mac (Homebrew) both
    install it onto PATH already, where pytesseract's own default
    tesseract_cmd="tesseract" finds it without any of this -- shutil.which
    here is only to make is_available() correctly report that."""
    candidates = [
        r"C:\Program Files\Tesseract-OCR\tesseract.exe",
        os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs", "Tesseract-OCR", "tesseract.exe"),
    ]
    for path in candidates:
        if path and os.path.exists(path):
            pytesseract.pytesseract.tesseract_cmd = path
            return True
    return shutil.which("tesseract") is not None


_TESSERACT_READY = _configure_tesseract()


def is_available() -> bool:
    return _TESSERACT_READY


def extract_raw_text(image: Image.Image) -> str:
    """Runs OCR on a bookshelf photo and returns the full raw text block, untouched.

    This is intentionally not split/cleaned per line — a title and author often land
    on separate OCR lines (or get jumbled across them), so the AI identification step
    needs the whole blob as context, not pre-chopped fragments.
    """
    if not _TESSERACT_READY:
        return ""
    try:
        return pytesseract.image_to_string(image)
    except Exception:
        return ""


def extract_text_guesses(image: Image.Image):
    """Runs OCR on a bookshelf photo and returns cleaned text-line guesses.

    Fallback path only, used when no Groq API key is configured for AI-powered
    identification (see logic/book_identifier.py) — much less accurate at
    handling misspellings than the AI pipeline.
    """
    if not _TESSERACT_READY:
        return []

    try:
        raw_text = pytesseract.image_to_string(image)
    except Exception:
        return []

    guesses = []
    for line in raw_text.split("\n"):
        cleaned = re.sub(r"[^A-Za-z0-9\s:'-]", "", line).strip()
        if len(cleaned) >= 4 and not cleaned.isdigit():
            guesses.append(cleaned)

    seen = set()
    unique = []
    for guess in guesses:
        key = guess.lower()
        if key not in seen:
            seen.add(key)
            unique.append(guess)
    return unique[:15]
