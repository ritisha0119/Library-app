"""One-time helper: copy this machine's local data/*.json files into a real
Supabase account's rows, for the person who was using LoreQ locally before
multi-user auth existed.

Not imported by the app anywhere. Run by hand, once, after you've already
signed up for a LoreQ account (through the app's own Sign Up screen):

    python scripts/migrate_local_data.py --email you@example.com --password ...

This data was never on Streamlit Cloud to begin with (data/*.json is
gitignored) -- this is purely for carrying your own local dev-machine data
into your new account. It never deletes or modifies the local files, and it
only touches rows for the account you log into (upsert, same as the app
itself does), so running it twice is harmless.
"""

import argparse
import json
import sys
from pathlib import Path

from supabase import create_client

DATA_DIR = Path(__file__).resolve().parent.parent / "data"

# (local filename, destination table, expected top-level shape)
FILES = [
    ("user_profile.json", "user_profile", dict),
    ("books.json", "user_books", list),
    ("saved_moods.json", "user_saved_moods", list),
    ("recommendations_cache.json", "user_recs_cache", dict),
    ("disliked_books.json", "user_dislikes", list),
    ("journal.json", "user_journal", list),
    ("settings.json", "user_settings", dict),
]


def _load_secrets() -> tuple[str, str]:
    secrets_path = Path(__file__).resolve().parent.parent / ".streamlit" / "secrets.toml"
    if not secrets_path.exists():
        sys.exit(f"Missing {secrets_path} -- create it first (see README/setup instructions).")
    import tomllib

    with open(secrets_path, "rb") as f:
        secrets = tomllib.load(f)
    try:
        return secrets["SUPABASE_URL"], secrets["SUPABASE_ANON_KEY"]
    except KeyError as exc:
        sys.exit(f"{secrets_path} is missing {exc} -- see setup instructions.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--email", required=True)
    parser.add_argument("--password", required=True)
    args = parser.parse_args()

    url, anon_key = _load_secrets()
    client = create_client(url, anon_key)

    res = client.auth.sign_in_with_password({"email": args.email, "password": args.password})
    if res.session is None:
        sys.exit("Login failed -- check --email/--password (sign up in the app first if you haven't).")
    user_id = res.session.user.id
    print(f"Logged in as {args.email} ({user_id})\n")

    summary = []
    for filename, table, expected_type in FILES:
        path = DATA_DIR / filename
        if not path.exists():
            summary.append((filename, "skipped (no local file)"))
            continue
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, expected_type):
            summary.append((filename, f"skipped (expected {expected_type.__name__}, got {type(data).__name__})"))
            continue
        if not data:
            summary.append((filename, "skipped (empty)"))
            continue
        client.table(table).upsert({"user_id": user_id, "data": data}).execute()
        count = len(data) if isinstance(data, list) else len(data.keys())
        summary.append((filename, f"uploaded to {table} ({count} item(s))"))

    print("Migration summary:")
    for filename, result in summary:
        print(f"  {filename:<28} {result}")
    print("\nLocal files were not modified or deleted.")


if __name__ == "__main__":
    main()
