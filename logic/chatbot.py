"""AI Reading Companion — a purely conversational chatbot about the user's books,
powered by the Groq API (fast, free-tier friendly hosted LLM inference).
"""

import os

from dotenv import load_dotenv
from groq import Groq

from logic import storage

load_dotenv()

MODEL = "llama-3.3-70b-versatile"

SYSTEM_PROMPT_TEMPLATE = """You are the LoreQ AI Reading Companion: a friendly, knowledgeable \
chatbot that talks with the reader about books. You are NOT a recommendation engine and you do \
NOT summarize whole books unprompted — you have natural conversations: explaining chapters, \
comparing books, discussing endings, spotting literary devices, and answering reading questions.

What you know about this reader:
Reading DNA: {dna}
Their library: {library}

Keep answers conversational and only as long as the question needs. If you're not sure about \
specific plot details of a book, say so honestly instead of making things up.
"""


def is_configured() -> bool:
    return bool(os.environ.get("GROQ_API_KEY"))


def _client():
    api_key = os.environ.get("GROQ_API_KEY")
    if not api_key:
        return None
    return Groq(api_key=api_key)


def _build_system_prompt() -> str:
    profile = storage.load_profile()
    books = storage.load_books()
    dna = profile.get("reading_dna", {})
    if books:
        library_summary = ", ".join(f"{b['title']} by {b['author']} ({b['status']})" for b in books)
    else:
        library_summary = "empty so far"
    return SYSTEM_PROMPT_TEMPLATE.format(dna=dna, library=library_summary)


def send_message(conversation: list) -> str:
    """conversation: list of {'role': 'user'|'assistant', 'content': str}"""
    client = _client()
    if client is None:
        return ("I can't chat yet — no Groq API key is set. Add GROQ_API_KEY to your "
                ".env file (see .env.example) to turn me on.")

    messages = [{"role": "system", "content": _build_system_prompt()}] + conversation

    try:
        response = client.chat.completions.create(
            model=MODEL,
            max_tokens=600,
            messages=messages,
        )
        return response.choices[0].message.content
    except Exception as exc:
        return f"Something went wrong talking to Groq: {exc}"
