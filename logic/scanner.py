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


def _ocr_best_orientation(image: Image.Image) -> str:
    """Real spine text is printed running vertically, not horizontally --
    but Tesseract's default page segmentation assumes normally-oriented
    text and, given a photo where the only text runs sideways, reads it as
    near-total garbage rather than failing outright. That garbage then goes
    to the AI identification step, which (asked to name a real book from
    whatever text it's given) confidently guesses an unrelated real book/
    author that happens to fit the noise -- a wrong, high-confidence match
    with no obvious warning sign, rather than a clear "couldn't read this."

    Tried and confirmed directly: OCRing the same spine at 0/90/180/270 and
    comparing Tesseract's own per-word confidence (from image_to_data, not
    a guess) reliably separates the garbage orientations (~44% mean
    confidence) from the correct one (~95%), so this tries all four and
    keeps whichever the OCR engine itself was actually confident about.
    Falls back to the original, un-rotated single pass if every rotation
    comes back with no confident words at all (e.g. a genuinely blank or
    unreadable photo) -- never worse than the old behavior in that case."""
    best_text, best_score = "", -1.0
    for angle in (0, 90, 180, 270):
        rotated = image.rotate(angle, expand=True) if angle else image
        try:
            data = pytesseract.image_to_data(rotated, output_type=pytesseract.Output.DICT)
        except Exception:
            continue
        confidences = [float(c) for c in data.get("conf", []) if str(c) not in ("-1", "")]
        if not confidences:
            continue
        score = sum(confidences) / len(confidences)
        if score > best_score:
            try:
                text = pytesseract.image_to_string(rotated)
            except Exception:
                continue
            best_text, best_score = text, score
    if best_score < 0:
        try:
            return pytesseract.image_to_string(image)
        except Exception:
            return ""
    return best_text


def extract_raw_text(image: Image.Image) -> str:
    """Runs OCR on a bookshelf photo and returns the full raw text block, untouched.

    This is intentionally not split/cleaned per line — a title and author often land
    on separate OCR lines (or get jumbled across them), so the AI identification step
    needs the whole blob as context, not pre-chopped fragments.
    """
    if not _TESSERACT_READY:
        return ""
    try:
        return _ocr_best_orientation(image)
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
        raw_text = _ocr_best_orientation(image)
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
