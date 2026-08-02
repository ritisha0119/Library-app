"""Phase 4 of LoreQ's enrichment priority order: gradual background
enrichment of the rest of the ~257K-book local catalog, beyond the 92
priority books (database/enrich_priority.py) and whatever Recommendations/
onboarding have already touched on-demand.

Explicitly NOT trying to enrich the whole database in one run -- processes
up to MAX_BOOKS_PER_RUN new books, in popularity order (so the books most
likely to actually surface in recommendations get done first), then stops
cleanly. Resumable by construction: every book is checked against
logic/enrichment.py's on-disk cache before an enrichment call is made, and
the popularity order is stable across runs, so the next invocation
naturally continues from wherever this one left off -- no separate
checkpoint file needed, and no work is ever repeated.

Usage:
    .venv/Scripts/python.exe database/enrich_remaining.py [max_books]

    max_books defaults to 1000. Pass a smaller number for a quick test run.
"""
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from logic import book_db, enrichment  # noqa: E402

DEFAULT_MAX_BOOKS_PER_RUN = 1000


def format_duration(seconds: float) -> str:
    if seconds < 60:
        return f"{seconds:.0f}s"
    if seconds < 3600:
        return f"{seconds / 60:.1f}m"
    return f"{seconds / 3600:.1f}h"


def main():
    max_books = int(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_MAX_BOOKS_PER_RUN

    book_db.ensure_loaded()
    total_books = len(book_db._by_id)
    already_enriched = sum(1 for book_id in book_db._by_id if enrichment.is_enriched(book_id))
    print(f"Local catalog: {total_books:,} books total")
    print(f"Already enriched (any source -- priority batch, on-demand, or prior background runs): {already_enriched:,}")
    print(f"This run will enrich up to {max_books:,} more, in popularity order.\n")

    if not enrichment.is_configured():
        print("Ollama is not reachable at localhost:11434 -- is `ollama serve` running? Aborting.")
        return

    processed, succeeded, failed = 0, 0, 0
    durations = []
    start = time.time()

    # _by_popularity is already sorted descending -- walking it in this
    # fixed order and skipping cached books is what makes this resumable
    # without a separate position file: the Nth still-uncached book in this
    # order is always the same book across runs, regardless of how many
    # prior runs (or on-demand enrichments from Recommendations/onboarding
    # in between) have happened.
    for book in book_db._by_popularity:
        if processed >= max_books:
            break
        if enrichment.is_enriched(book["id"]):
            continue

        processed += 1
        avg = sum(durations) / len(durations) if durations else None
        eta = format_duration(avg * (max_books - processed + 1)) if avg else "unknown"
        print(f"[{processed}/{max_books}] Current: {book['title']!r} by {book['author']!r} "
              f"| Completed this run: {succeeded} | Remaining this run: {max_books - processed + 1} "
              f"| Est. time remaining (this run): {eta}")

        t0 = time.time()
        try:
            result = enrichment.get_enriched_book(book["id"])
        except Exception as exc:
            print(f"    EXCEPTION: {exc}")
            failed += 1
            continue
        dt = time.time() - t0
        durations.append(dt)

        if result is None:
            print(f"    FAILED after {format_duration(dt)}")
            failed += 1
        else:
            print(f"    OK in {format_duration(dt)} -> genre={result.get('genre')}")
            succeeded += 1

    total_dt = time.time() - start
    now_enriched = sum(1 for book_id in book_db._by_id if enrichment.is_enriched(book_id))

    print("\n" + "=" * 60)
    print("PHASE 4 RUN COMPLETE (stopped cleanly)")
    print(f"Books processed this run: {processed}")
    print(f"Succeeded: {succeeded}  |  Failed: {failed}")
    if durations:
        print(f"Average time per book this run: {format_duration(sum(durations) / len(durations))}")
    print(f"Total wall time this run: {format_duration(total_dt)}")
    print(f"\nCatalog enrichment progress: {now_enriched:,}/{total_books:,} "
          f"({now_enriched / total_books * 100:.2f}%)")
    remaining = total_books - now_enriched
    if durations and remaining > 0:
        avg = sum(durations) / len(durations)
        print(f"At this run's average pace, fully enriching the remaining "
              f"{remaining:,} books would take approximately {format_duration(avg * remaining)} "
              f"of continuous processing across future runs.")
    print("\nRun this script again to continue with the next batch -- already-enriched "
          "books are skipped automatically, so nothing is ever repeated.")


if __name__ == "__main__":
    main()
