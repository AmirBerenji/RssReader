import csv
import sqlite3
import time
from datetime import datetime, timezone

from discover import discover, looks_relevant, clean_title
from extract import check, PROMPT_VERSION

DB_FILE = "publications.db"
CSV_FILE = "new_publications.csv"


def open_db():
    """Open (or create) the SQLite database file."""
    db = sqlite3.connect(DB_FILE)
    db.execute("""
        CREATE TABLE IF NOT EXISTS articles (
            title              TEXT PRIMARY KEY,
            source             TEXT,
            date               TEXT,
            link               TEXT,
            launched_item      TEXT,
            is_new_publication INTEGER,
            publication_name   TEXT,
            publisher          TEXT,
            topic              TEXT,
            checked_at         TEXT
        )
    """)
    # Older databases do not have this column yet: add it once.
    try:
        db.execute("ALTER TABLE articles ADD COLUMN prompt_version TEXT")
    except sqlite3.OperationalError:
        pass  # column already exists
    return db


def already_checked(db, title):
    """True if the LLM already checked this headline with the CURRENT prompt version."""
    row = db.execute(
        "SELECT 1 FROM articles WHERE title = ? AND prompt_version = ?", (title, PROMPT_VERSION)
    ).fetchone()
    return row is not None


def save(db, article, title, result):
    """Save one checked headline (or replace an older check). Commit right away."""
    db.execute(
        """INSERT OR REPLACE INTO articles
           (title, source, date, link, launched_item, is_new_publication,
            publication_name, publisher, topic, checked_at, prompt_version)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            title,
            article["source"],
            article["date"],
            article["link"],
            result.launched_item,
            int(result.is_new_publication),
            result.publication_name,
            result.publisher,
            result.topic,
            datetime.now(timezone.utc).isoformat(),
            PROMPT_VERSION,
        ),
    )
    db.commit()


def export_csv(db):
    """Write only the new publications to a CSV file that opens in Excel."""
    rows = db.execute("""
        SELECT publication_name, publisher, topic, title, source, date, link
        FROM articles
        WHERE is_new_publication = 1
        ORDER BY checked_at DESC
    """).fetchall()

    with open(CSV_FILE, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow(["publication_name", "publisher", "topic", "headline", "source", "date", "link"])
        writer.writerows(rows)
    return len(rows)


def main():
    db = open_db()

    # 1) Discover (cheap)
    articles = discover()
    # 2) Keyword pre-filter (cheap)
    candidates = [a for a in articles if looks_relevant(a["title"])]
    # 3) Skip headlines the LLM already checked before (saves time and money)
    todo = [a for a in candidates if not already_checked(db, clean_title(a["title"]))]

    print(f"\nPrompt {PROMPT_VERSION}  |  Found: {len(articles)}  |  After filter: {len(candidates)}  |  To check: {len(todo)}\n")

    # 4) LLM check (expensive) - only for new candidates
    start = time.perf_counter()
    for i, article in enumerate(todo, start=1):
        title = clean_title(article["title"])
        result = check(title, article["source"])
        save(db, article, title, result)

        mark = "✅" if result.is_new_publication else "  "
        print(f"[{i}/{len(todo)}] {mark} {title[:70]}")

    if todo:
        elapsed = time.perf_counter() - start
        print(f"\nLLM time: {elapsed:.0f}s ({elapsed / len(todo):.1f}s per headline)")

    # 5) Export
    count = export_csv(db)
    print(f"New publications in database: {count}  ->  {CSV_FILE}")


if __name__ == "__main__":
    main()
