"""Measure how well the LLM step works, using hand-labelled headlines (golden.csv).

    python eval.py            -> run the CURRENT prompt again on every golden headline (slow)
    python eval.py --cached   -> score the answers already saved in publications.db (instant)
"""
import csv
import sqlite3
import sys
import time

from extract import check

DB_FILE = "publications.db"
GOLDEN_FILE = "golden.csv"


def load_golden():
    with open(GOLDEN_FILE, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def find_article(db, title_start):
    """Find the full headline in the database: exact match first, then 'starts with'."""
    row = db.execute(
        "SELECT title, source, is_new_publication FROM articles WHERE title = ?", (title_start,)
    ).fetchone()
    if row:
        return row
    rows = db.execute(
        "SELECT title, source, is_new_publication FROM articles WHERE title LIKE ? || '%'", (title_start,)
    ).fetchall()
    return rows[0] if len(rows) == 1 else None


def main():
    cached = "--cached" in sys.argv
    db = sqlite3.connect(DB_FILE)
    golden = load_golden()

    tp = fp = tn = fn = 0
    mistakes = []
    start = time.perf_counter()

    for item in golden:
        article = find_article(db, item["title_start"])
        if article is None:
            print(f"⚠️  not found in database: {item['title_start']}")
            continue

        title, source, saved_answer = article
        expected = item["expected"] == "yes"

        if cached:
            predicted = bool(saved_answer)
            launched = "-"
        else:
            result = check(title, source)
            predicted = result.is_new_publication
            launched = result.launched_item

        if predicted and expected:
            tp += 1
        elif predicted and not expected:
            fp += 1
            mistakes.append(("FALSE POSITIVE", title, launched, item["note"]))
        elif not predicted and not expected:
            tn += 1
        else:
            fn += 1
            mistakes.append(("MISSED", title, launched, item["note"]))

    elapsed = time.perf_counter() - start
    total = tp + fp + tn + fn
    precision = tp / (tp + fp) if tp + fp else 0
    recall = tp / (tp + fn) if tp + fn else 0

    print("\nMistakes:")
    for kind, title, launched, note in mistakes:
        print(f"  {kind:15} {title[:65]}")
        print(f"  {'':15} model said: {launched}  |  truth: {note or 'a new publication'}")

    print(f"\nHeadlines: {total}   TP={tp}  FP={fp}  TN={tn}  FN={fn}")
    print(f"Accuracy:  {(tp + tn) / total:.0%}")
    print(f"Precision: {precision:.0%}   (of the ones it said 'new', how many really are)")
    print(f"Recall:    {recall:.0%}   (of the real new ones, how many it found)")
    if not cached:
        print(f"Time:      {elapsed:.0f}s ({elapsed / total:.1f}s per headline)")


if __name__ == "__main__":
    main()
