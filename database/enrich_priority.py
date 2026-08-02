"""Phase 1 of LoreQ's enrichment priority order: enrich the 92 curated
BookTok/romantasy/thriller/fantasy titles added to the catalog in
database/shards/books_part_014.json.

Resumable by construction -- every book is checked against
logic/enrichment.py's on-disk cache before an enrichment call is made, so
re-running this script after an interruption costs nothing for books
already done and just continues with whatever's left. Safe to Ctrl+C at
any time between books (each save is flushed to disk immediately inside
logic/enrichment.py's get_enriched_book -- there is no partial-book state
to corrupt).

Usage:
    .venv/Scripts/python.exe database/enrich_priority.py
"""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from logic import enrichment  # noqa: E402

NEW_BOOKS_SHARD = ROOT / "database" / "shards" / "books_part_014.json"

REQUIRED_FIELDS = [
    "genre", "moods", "themes", "tropes", "pacing", "reading_difficulty",
    "emotional_intensity", "target_age", "writing_style", "character_focus",
    "ending_type", "recommended_for",
]


def is_complete(record: dict) -> bool:
    for field in REQUIRED_FIELDS:
        value = record.get(field)
        if value is None:
            return False
        if isinstance(value, (list, str)) and not value and field != "tropes":
            return False  # tropes may legitimately be [] ("0-5, [] if none apply")
    return True


def format_duration(seconds: float) -> str:
    if seconds < 60:
        return f"{seconds:.0f}s"
    if seconds < 3600:
        return f"{seconds / 60:.1f}m"
    return f"{seconds / 3600:.1f}h"


def main():
    with open(NEW_BOOKS_SHARD, encoding="utf-8") as f:
        books = json.load(f)

    to_process = [b for b in books if not enrichment.is_enriched(b["id"])]
    already_done = len(books) - len(to_process)
    print(f"Phase 1: {len(books)} priority books total")
    print(f"Already enriched: {already_done}")
    print(f"Remaining: {len(to_process)}\n")

    succeeded, failed = [], []
    durations = []

    for i, book in enumerate(to_process, 1):
        title, author, book_id = book["title"], book["author"], book["id"]
        avg = sum(durations) / len(durations) if durations else None
        eta = format_duration(avg * (len(to_process) - i + 1)) if avg else "unknown"
        print(f"[{i}/{len(to_process)}] Current: {title!r} by {author!r} "
              f"| Completed: {already_done + len(succeeded)} | Remaining: {len(to_process) - i + 1} "
              f"| Est. time remaining: {eta}")

        t0 = time.time()
        try:
            result = enrichment.get_enriched_book(book_id)
        except Exception as exc:
            print(f"    EXCEPTION: {exc}")
            failed.append((title, author, str(exc)))
            continue
        dt = time.time() - t0
        durations.append(dt)

        if result is None:
            print(f"    FAILED (no result) after {format_duration(dt)}")
            failed.append((title, author, "enrichment returned None"))
            continue
        if not is_complete(result):
            print(f"    INCOMPLETE after {format_duration(dt)}: missing required fields")
            failed.append((title, author, "incomplete fields"))
            continue

        print(f"    OK in {format_duration(dt)} -> genre={result['genre']}")
        succeeded.append(title)

    print("\n" + "=" * 60)
    print("PHASE 1 COMPLETE")
    print(f"Total priority books: {len(books)}")
    print(f"Already enriched before this run: {already_done}")
    print(f"Newly enriched this run: {len(succeeded)}")
    print(f"Failed: {len(failed)}")
    if durations:
        print(f"Average enrichment time this run: {format_duration(sum(durations) / len(durations))}")
    if failed:
        print("\nFailures:")
        for title, author, reason in failed:
            print(f"  - {title!r} by {author!r}: {reason}")

    final_done = sum(1 for b in books if enrichment.is_enriched(b["id"]))
    print(f"\nFinal: {final_done}/{len(books)} priority books now have cached enrichment.")


if __name__ == "__main__":
    main()
