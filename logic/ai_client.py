"""Shared OpenRouter chat-completion client.

Same request/response handling as logic/journal.py's own hand-rolled
OpenRouter calls (logic/music_moods.py and logic/chatbot.py were migrated to
Groq -- see their module docstrings). Kept as its own module because
logic/enrichment.py needs the failure reason returned as a value (not a
module-level global) -- enrichment runs concurrently across many books at
once, and a shared global error variable gets overwritten by whichever
worker thread finishes last, making it useless for per-book diagnostics.
"""

import json
import os
import re

import requests
from dotenv import load_dotenv

load_dotenv()

OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"


def is_configured() -> bool:
    return bool(os.environ.get("OPENROUTER_API_KEY"))


def _extract_json_object(text: str) -> str:
    text = text.strip()
    match = re.search(r"\{.*\}", text, re.DOTALL)
    return match.group(0) if match else text


def call_openrouter(
    prompt: str,
    temperature: float = 0.6,
    max_tokens: int = 700,
    json_mode: bool = False,
    model: str = "openai/gpt-4o-mini",
    timeout: int = 30,
):
    """Returns (result, error, status_code) -- never raises.

    `result` is the parsed dict when json_mode=True, or the raw text
    otherwise; None on any failure. `error` is a human-readable message, or
    None on success. `status_code` is the HTTP status (None for a network-
    level failure before a response was received), exposed specifically so
    callers can branch on 429 for retry logic without string-sniffing an
    error message."""
    api_key = os.environ.get("OPENROUTER_API_KEY")
    if not api_key:
        return None, "Add OPENROUTER_API_KEY to .env to use AI features.", None

    payload = {
        "model": model, "temperature": temperature, "max_tokens": max_tokens,
        "messages": [{"role": "user", "content": prompt}],
    }
    if json_mode:
        payload["response_format"] = {"type": "json_object"}

    try:
        resp = requests.post(
            OPENROUTER_URL,
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            json=payload, timeout=timeout,
        )
    except requests.RequestException as exc:
        return None, f"Couldn't reach OpenRouter: {exc}", None

    if resp.status_code != 200:
        try:
            message = resp.json().get("error", {}).get("message", resp.text[:200])
        except ValueError:
            message = resp.text[:200]
        if resp.status_code == 429:
            return None, "OpenRouter's rate limit was hit.", 429
        return None, f"OpenRouter request failed ({resp.status_code}): {message}", resp.status_code

    try:
        content = resp.json()["choices"][0]["message"]["content"]
    except (KeyError, IndexError, ValueError) as exc:
        return None, f"OpenRouter returned an unexpected response: {exc}", resp.status_code

    if not json_mode:
        return content.strip(), None, resp.status_code
    try:
        return json.loads(_extract_json_object(content)), None, resp.status_code
    except ValueError as exc:
        return None, f"OpenRouter returned malformed JSON: {exc}", resp.status_code
