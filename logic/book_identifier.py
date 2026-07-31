"""AI-powered book identification — turns noisy OCR text into structured book guesses.

Raw bookshelf OCR is full of misspellings, partial words, and jumbled lines (e.g.
"wiKs ROWLING" really means the author "J.K. Rowling"). Searching Google Books with
that raw text directly returns unrelated nonsense. Instead, this module asks an LLM
(via Groq) to read the OCR text the way a human would — correcting mistakes and
recognizing famous authors/titles from partial or misspelled fragments — and turn it
into a structured list of book guesses *before* Google Books is ever searched.
"""

import json
import os
import re

from dotenv import load_dotenv
from groq import Groq

load_dotenv()

MODEL = "llama-3.3-70b-versatile"

PROMPT_TEMPLATE = """You are reading raw, error-prone OCR text captured from a photo of a \
bookshelf. Spine text is often cut off, misspelled, jumbled across lines, or written in \
inconsistent case (e.g. "wiKs ROWLING" really means the author "J.K. Rowling"). Multiple \
books are usually present in the same text.

Your job: identify every real book you can plausibly recognize from this text.
- Correct obvious OCR mistakes (misread letters, merged/split words, wrong case).
- Recognize famous authors and titles even when misspelled, abbreviated, or partial.
- Infer the most likely real title and author using your own knowledge of books.
- Give a confidence score from 0.0 to 1.0 for each guess, reflecting how sure you are \
this is a real, correctly identified book (not a guess pulled from thin air).
- Skip fragments you genuinely cannot connect to any real, existing book — never \
invent a title/author that doesn't exist.

OCR text:
\"\"\"
{raw_text}
\"\"\"

Respond with ONLY valid JSON in this exact shape, nothing else, no markdown fences:
{{"books": [{{"title": "string", "author": "string", "confidence": 0.93}}]}}
"""


def is_configured() -> bool:
    return bool(os.environ.get("GROQ_API_KEY"))


def _client():
    api_key = os.environ.get("GROQ_API_KEY")
    if not api_key:
        return None
    return Groq(api_key=api_key)


def _extract_json_object(text: str) -> str:
    text = text.strip()
    match = re.search(r"\{.*\}", text, re.DOTALL)
    return match.group(0) if match else text


def identify_books(raw_text: str) -> list:
    """Returns a list of {'title', 'author', 'confidence'} guesses, best first.
    Returns [] if no key is configured, the call fails, or nothing could be
    confidently identified — callers should treat that as "try the fallback path."
    """
    if not raw_text or not raw_text.strip():
        return []

    client = _client()
    if client is None:
        return []

    try:
        response = client.chat.completions.create(
            model=MODEL,
            temperature=0.2,
            max_tokens=1200,
            response_format={"type": "json_object"},
            messages=[
                {"role": "user", "content": PROMPT_TEMPLATE.format(raw_text=raw_text.strip())}
            ],
        )
        parsed = json.loads(_extract_json_object(response.choices[0].message.content))
    except Exception:
        return []

    books = parsed.get("books", [])
    if not isinstance(books, list):
        return []

    cleaned = []
    for b in books:
        if not isinstance(b, dict):
            continue
        title = str(b.get("title") or "").strip()
        author = str(b.get("author") or "").strip()
        if not title:
            continue
        try:
            confidence = float(b.get("confidence", 0.5))
        except (TypeError, ValueError):
            confidence = 0.5
        confidence = max(0.0, min(1.0, confidence))
        cleaned.append({"title": title, "author": author, "confidence": confidence})

    cleaned.sort(key=lambda b: b["confidence"], reverse=True)
    return cleaned
