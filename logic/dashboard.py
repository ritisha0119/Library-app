"""Reading progress stats — books, pages, streaks, goals."""

from datetime import date, timedelta

from logic import journal, library, storage


def get_stats() -> dict:
    books = storage.load_books()
    profile = storage.load_profile()

    return {
        "books_read": len([b for b in books if b["status"] == "read"]),
        "books_in_progress": len([b for b in books if b["status"] == "currently_reading"]),
        "total_books": len(books),
        "total_pages_read": sum(b.get("progress_pages", 0) for b in books),
        "reading_streak_days": profile.get("reading_streak_days", 0),
        "daily_goal_pages": profile.get("daily_goal_pages", 20),
        "pages_read_today": profile.get("pages_read_today", 0),
    }


def log_pages_read(pages_today: int) -> None:
    profile = storage.load_profile()
    today = date.today().isoformat()
    yesterday = (date.today() - timedelta(days=1)).isoformat()
    last_date = profile.get("last_read_date")

    if last_date == today:
        pass
    elif last_date == yesterday:
        profile["reading_streak_days"] = profile.get("reading_streak_days", 0) + 1
    else:
        profile["reading_streak_days"] = 1

    profile["last_read_date"] = today
    profile["pages_read_today"] = pages_today
    storage.save_profile(profile)


# ---------------------------------------------------------------------------
# Current Reading Goal — "Reading Journey" page. Additive on top of the
# stats/streak logic above; get_stats() and log_pages_read() are unchanged
# and still called exactly as before.
# ---------------------------------------------------------------------------

def get_current_goal(profile: dict, books: list) -> dict | None:
    """Resolves the active reading goal, or None if none is set / the book
    no longer exists (e.g. deleted from the library)."""
    book_id = profile.get("current_goal_book_id")
    if not book_id:
        return None
    book = next((b for b in books if b["id"] == book_id), None)
    if not book:
        return None

    total = book.get("total_pages") or 0
    progress = book.get("progress_pages") or 0
    percent = round((progress / total) * 100) if total else 0
    return {
        "book": book,
        "progress_pages": progress,
        "total_pages": total,
        "pages_remaining": max(total - progress, 0),
        "percent_complete": min(percent, 100),
        "target_date": profile.get("current_goal_target_date"),
        "daily_goal_pages": profile.get("daily_goal_pages", 20),
    }


def set_reading_goal(book_id: str, target_date: str | None = None) -> None:
    profile = storage.load_profile()
    profile["current_goal_book_id"] = book_id
    profile["current_goal_target_date"] = target_date
    storage.save_profile(profile)

    book = next((b for b in storage.load_books() if b["id"] == book_id), None)
    if not book:
        return
    updates = {}
    if book.get("status") != "currently_reading":
        updates["status"] = "currently_reading"
    if not book.get("date_started"):
        updates["date_started"] = date.today().isoformat()
    if updates:
        library.update_book(book_id, **updates)


def clear_reading_goal() -> None:
    profile = storage.load_profile()
    profile["current_goal_book_id"] = None
    profile["current_goal_target_date"] = None
    storage.save_profile(profile)


def reset_quiz() -> None:
    """Clears quiz_complete/reveal_pending so app.py's onboarding_active gate
    re-triggers onboarding on the next rerun. Shared by app.py's ?reset_quiz=
    URL handler and Reading Journey's "Retake Quiz" button -- one place that
    knows both flags have to clear together, so neither call site can flip
    quiz_complete back to False while leaving a stale reveal_pending=True
    behind (which would otherwise strand the user back on the reveal screen
    instead of restarting at "welcome")."""
    profile = storage.load_profile()
    profile["quiz_complete"] = False
    profile["reveal_pending"] = False
    storage.save_profile(profile)


def update_goal_progress(book_id: str, new_page: int, total_pages: int | None = None) -> dict:
    """Updates a book's progress, feeds the correct cumulative value into
    the existing log_pages_read (unchanged) so streak logic keeps working,
    and — if this completes the book — generates the Reading Capsule
    exactly once and clears the goal. Returns enough for the UI to drive
    the celebration -> capsule reveal -> new-goal-prompt sequence.

    `total_pages`, when given, corrects the book's page count -- lets the
    "Update Progress" dialog fill in a target that was never captured at
    add-time (e.g. a Google Books lookup that returned no pageCount)."""
    books = storage.load_books()
    book = next((b for b in books if b["id"] == book_id), None)
    if not book:
        return {"completed": False}

    if total_pages:
        library.update_book(book_id, total_pages=total_pages)
        book["total_pages"] = total_pages

    total = book.get("total_pages") or 0
    old_page = book.get("progress_pages") or 0
    new_page = max(0, min(new_page, total) if total else new_page)
    delta = max(new_page - old_page, 0)

    library.update_book(book_id, progress_pages=new_page)

    if delta > 0:
        profile = storage.load_profile()
        today = date.today().isoformat()
        carried_over = profile.get("pages_read_today", 0) if profile.get("last_read_date") == today else 0
        log_pages_read(carried_over + delta)

    completed = bool(total) and new_page >= total
    if not completed:
        return {"completed": False}

    library.update_book(book_id, status="read")
    profile = storage.load_profile()
    started = book.get("date_started")
    days_reading = 1
    if started:
        try:
            days_reading = max((date.today() - date.fromisoformat(started)).days, 1)
        except ValueError:
            days_reading = 1

    entries = journal.search_entries("", book_id=book_id)
    capsule = journal.generate_capsule(book, entries, profile.get("reading_streak_days", 0))
    library.update_book(book_id, reading_capsule=capsule)
    clear_reading_goal()

    return {
        "completed": True,
        "book": book,
        "days_reading": days_reading,
        "reflections_count": len(entries),
        "capsule": capsule,
    }


def get_encouragement_message(profile: dict) -> str:
    """Pure derivation from existing fields -- no new storage. If the last
    active day was yesterday, `pages_read_today` (despite its name) is
    exactly "pages read on that day", i.e. yesterday's count."""
    today = date.today().isoformat()
    yesterday = (date.today() - timedelta(days=1)).isoformat()
    last_date = profile.get("last_read_date")
    pages = profile.get("pages_read_today", 0)

    if last_date == today and pages:
        return f"You've read {pages} pages today. Keep going!"
    if last_date == yesterday and pages:
        return f"You read {pages} pages yesterday. Keep the story alive today."
    if last_date and last_date != today:
        return "One chapter today is better than none."
    return "Every page is a step further into the story."
