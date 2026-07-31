"""Reading progress stats — books, pages, streaks, goals."""

from datetime import date, timedelta

from logic import storage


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
